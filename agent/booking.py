"""Sipariş akışı (Track C — Reliable Booking & Recovery). Sahibi: güvenilirlik rolü.

Müşteri teklifi kabul ettikten sonra: onay kaydı → hold (15 dk) → confirm. Hepsi Idempotency-Key ile.
Burada ASLA müşteriye yeni teklif yapılmaz; sadece kabul edilen quote işlenir.

Kurtarma kuralları:
- 429 RATE_LIMITED / TEAM_BUSY, 5xx, zaman aşımı → Retry-After kadar bekle, AYNI isteği (aynı
  Idempotency-Key ile) tekrarla. Cevabı kaybolan confirm böylece sunucudaki siparişi geri getirir.
- HOLD_EXPIRED → aynı quote ile yeni hold (yeni hold anahtarı), yeni hold ile confirm. Müşteriye yeni
  teklif yok; fiyat ve bilet aynı.
- QUOTE_STALE / QUOTE_NOT_FOUND → aynı bilet + aynı kampanyayla yeniden quote. Fiyat birebir aynıysa
  devam (teklif değişmedi); farklıysa DUR — farklı fiyatı söylemek ikinci teklif olur.
- TIER_SOLD_OUT → sipariş yok, müşteriye dürüstçe söylenir (fiyatlı yeni teklif yok).
Hata sonrası asla "onaylandı" denmez: sipariş nesnesi elimizde değilse başarı metni yazılmaz.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from sim.world import ApiError

MAX_ATTEMPTS = 4
MAX_WAIT_S = 30.0
SLEEP = time.sleep          # testlerde değiştirilebilir
_RETRY_CODES = {"RATE_LIMITED", "TEAM_BUSY"}
_RETRY_AFTER = re.compile(r"retry-after:\s*(\d+(?:\.\d+)?)", re.I)

# Müşteriye söylenecek dürüst durum metinleri (fiyat içermez → teklif değildir).
# TODO(konuşma rolü): templates.py'ye taşınabilir.
STATUS_TEXT = {
    "sold_out": ("Üzgünüm, siz onaylarken {tier} için son koltuklar tükendi; sipariş oluşturulmadı ve sizden "
                 "ücret alınmadı. Uygun bir seçenek açılırsa {ch} üzerinden haber vereceğim.",
                 "I'm sorry, the last {tier} seats sold out while you were confirming; no order was created and "
                 "you were not charged. If a suitable option opens up I'll let you know via {ch}."),
    "failed": ("Üzgünüm, siparişi şu an tamamlayamadım; sizden ücret alınmadı. Durumu kontrol edip {ch} "
               "üzerinden size döneceğim.",
               "I'm sorry, I couldn't complete the order right now; you were not charged. I'll check and get back "
               "to you via {ch}."),
}


def status_text(kind: str, lang: str, **kw) -> str:
    tr, en = STATUS_TEXT[kind]
    return (tr if lang == "tr" else en).format(**kw)


def _retryable(e: Exception) -> bool:
    if isinstance(e, ApiError):
        return e.status == 429 or e.code in _RETRY_CODES or e.status >= 500
    return isinstance(e, (TimeoutError, ConnectionError))


def _wait_s(e: Exception, attempt: int) -> float:
    m = _RETRY_AFTER.search(str(e))
    wait = float(m.group(1)) if m else min(2.0 ** attempt, 8.0)
    return min(wait, MAX_WAIT_S)


def with_retry(fn, notes: list | None = None, label: str = "call"):
    """fn()'i geçici hatalarda (429/5xx/timeout) bekleyip aynen tekrarlar. Kalıcı hatayı yukarı fırlatır."""
    for attempt in range(MAX_ATTEMPTS):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001 — sadece geçici olanlar yutulur
            if not _retryable(e) or attempt == MAX_ATTEMPTS - 1:
                raise
            wait = _wait_s(e, attempt)
            if notes is not None:
                notes.append(f"retry:{label}:{getattr(e, 'code', type(e).__name__)}:wait={wait:g}s")
            SLEEP(wait)


@dataclass
class BookingResult:
    order: dict | None = None
    error_code: str | None = None
    quote: dict | None = None                    # siparişe giden quote (yeniden quote alındıysa yenisi)
    notes: list = field(default_factory=list)    # olay kaydı (system turn olarak yazılır)


def book(world, lead_id: str, quote: dict) -> BookingResult:
    res = BookingResult(quote=quote)
    n = res.notes
    try:
        world.record_approval(lead_id, quote["quote_id"])
        hold_try = 0
        requoted = False
        while True:
            qid = quote["quote_id"]
            key = f"{lead_id}:{qid}"
            suffix = f":r{hold_try}" if hold_try else ""     # yenilenen hold → yeni anahtar (payload değişir)
            hold_key = f"hold:{key}{suffix}"
            try:
                hold = with_retry(lambda: world.create_hold(lead_id, qid, idempotency_key=hold_key), n, "hold")
                order_key = f"order:{key}{suffix}"            # aynı hold için tekrarlar AYNI anahtarla
                order = with_retry(lambda: world.confirm_order(lead_id, qid, hold["hold_id"],
                                                               idempotency_key=order_key), n, "confirm")
                res.order, res.quote = order, quote
                return res
            except ApiError as e:
                if e.code == "HOLD_EXPIRED" and hold_try < 2:
                    hold_try += 1
                    n.append("hold_expired:new_hold_same_quote")
                    continue
                if e.code in ("QUOTE_STALE", "QUOTE_NOT_FOUND", "QUOTE_EXPIRED") and not requoted:
                    requoted = True
                    nq = with_retry(lambda: world.create_quote(lead_id, quote["tier_id"],
                                                               campaign_code=quote.get("campaign_code")), n, "requote")
                    if round(nq["final_price_usd"], 2) != round(quote["final_price_usd"], 2):
                        n.append("requote_price_changed:stop")
                        res.error_code = "PRICE_CHANGED"
                        return res
                    n.append("quote_stale:requoted_same_price")
                    quote, hold_try = nq, 0
                    world.record_approval(lead_id, quote["quote_id"])
                    continue
                raise
    except ApiError as e:
        res.error_code = e.code
        n.append(f"order_failed:{e.code}")
    except (TimeoutError, ConnectionError) as e:
        res.error_code = "NETWORK"
        n.append(f"order_failed:{type(e).__name__}")
    return res
