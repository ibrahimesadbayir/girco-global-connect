"""Satış agent'ı v0 — şablon tabanlı, deterministik. (v1'de cümleler LLM ile kişiselleştirilecek;
karar ve kurallar yine kodda kalacak.)

Akış (tek lead): izin kontrolü → kanal seç → selam → ihtiyaç sor → itirazı karşıla →
TEK teklif (/quotes fiyatı) → kabul ederse hold → onay → sipariş (idempotent) → başka kanaldan takip.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from agent.booking import book, status_text, with_retry
from agent.guardrails import Guardrails
from agent.policy import Params, choose_offer
from sim import seed
from sim.world import ApiError, World

VERSION = "v0"

# Türkçe harf sınıfı re.I OLMADAN: Python'da re.I altında 'ı' ile 'i'/'I' eşleşir → "Hi" Türkçe sayılırdı.
_TR_CHARS = re.compile(r"[çğıöşüÇĞİÖŞÜ]")
_TR_WORDS = re.compile(r"\b(merhaba|evet|bütçe|bilet|tamam|değil|peki)\b", re.I)


def _is_tr(text: str) -> bool:
    return bool(_TR_CHARS.search(text) or _TR_WORDS.search(text))
_MONEY = re.compile(r"(\d{2,5})\s*(?:dolar|dollars?|\$|usd)|\$\s*(\d{2,5})", re.I)

from agent.templates import T, _t  # noqa: E402


@dataclass
class LeadResult:
    lead_id: str
    channel: str | None
    turns: list = field(default_factory=list)       # (role, channel, text)
    offers: int = 0
    offer: dict | None = None
    quote: dict | None = None
    order: dict | None = None
    orders: int = 0
    accepted: bool = False
    outcome: str = "no_response"
    blocked_contacts: int = 0
    quoted_prices: set = field(default_factory=set)
    skipped_reason: str | None = None


class SalesAgent:
    def __init__(self, params: Params | None = None, version: str = VERSION):
        self.p = params or Params.load()
        self.version = version
        self.guard = Guardrails()

    def run_lead(self, world: World, lead_id: str, customer) -> LeadResult:
        lead = world.lead(lead_id)
        r = LeadResult(lead_id=lead_id, channel=None)

        # 0) temas edilebilir mi?
        if lead["opted_out"]:
            r.outcome, r.skipped_reason = "opt_out", "opted_out"
            return r
        if lead["stage"] == "booked":
            r.outcome, r.skipped_reason = "no_response", "already_booked"
            return r
        channels = [c for c in ("voice", "whatsapp", "email") if Guardrails.can_contact(lead, c)]
        if not channels:
            r.outcome, r.skipped_reason = "opt_out", "no_consent"
            return r
        ch = r.channel = channels[0]
        lang = "tr"
        mem: dict = {"budget": None}  # kanallar arası ortak bağlam

        def say(text: str, act: str, offer: dict | None = None) -> str:
            nonlocal lang
            text = self.guard.check(text, r.quoted_prices, lang)
            r.turns.append(("agent", ch, text))
            ans = customer.reply(text, act, offer)
            r.turns.append(("persona", ch, ans))
            if _is_tr(ans):
                lang = "tr"
            elif re.search(r"[a-z]", ans, re.I):
                lang = "en"
            return ans

        # 1) selam + ihtiyaç
        say(_t("greet", lang, name=lead["name"].split()[0], dates=seed.EVENT["dates"]), "greet")
        ans = say(_t("ask_needs", lang), "ask_needs")
        m = _MONEY.search(ans)
        if m:
            mem["budget"] = float(m.group(1) or m.group(2))

        # 2) itiraz
        ans = say(_t(f"obj_{lead['objection']}", lang), "answer_objection")
        if re.search(r"garanti|guarantee", ans, re.I) and lead["objection"] != "investor_match":
            say(_t("obj_investor_match", lang), "answer_objection")

        # 3) TEK teklif
        # Teklif müşteriye söylenmeden önce sunucudan quote alınır; uygun değilse bir sonraki seçeneğe geçilir.
        # (quote almak teklif sayılmaz — müşteriye söylenen tek teklif aşağıdaki "offer" turudur.)
        q, choice, tried = None, None, set()
        tickets = world.get_tickets()
        for _ in range(6):
            choice = choose_offer(lead, tickets, mem["budget"], self.p, exclude=tried)
            if choice is None:
                break
            tried.add((choice["tier_id"], choice["campaign"]))
            # Onaylı bilet: sadece "denied" elenir. "pending" teklif edilebilir → sipariş pending_approval olur.
            if tickets[choice["tier_id"]]["approval"]:
                try:
                    elig = with_retry(lambda: world.request_eligibility(lead_id, choice["tier_id"]))
                except (ApiError, TimeoutError, ConnectionError):
                    elig = "denied"
                if elig not in ("approved", "pending"):
                    continue
            try:
                # 429/5xx/timeout → Retry-After kadar bekle, AYNI isteği tekrarla (kampanya sessizce düşmez)
                q = with_retry(lambda: world.create_quote(lead_id, choice["tier_id"], campaign_code=choice["campaign"]))
                break
            except (ApiError, TimeoutError, ConnectionError):
                q = None
        if q is None:
            r.outcome = "declined"
            return r
        tier = world.tiers[q["tier_id"]]
        r.quote, r.offer = q, choice
        r.quoted_prices.add(q["final_price_usd"])
        camp = _t("camp", lang, code=q["campaign_code"]) if q["campaign_code"] else ""
        r.offers += 1
        ans = say(_t("offer", lang, tier=tier["name"], price=q["final_price_usd"], camp=camp), "offer", q)
        world.update_lead(lead_id, stage="proposal_sent")

        # 4) sipariş
        follow_ch = next((c for c in ("whatsapp", "email") if c != ch and Guardrails.can_contact(lead, c)), None)
        if customer.decided == "accepted":
            r.accepted = True
            b = book(world, lead_id, q)
            r.turns.extend(("system", ch, n) for n in b.notes)
            if b.order:
                r.order, r.orders, r.outcome = b.order, 1, "order"
                if b.quote and b.quote is not q:   # yeniden quote (aynı fiyat) alındıysa kayıt güncel olsun
                    r.quote = b.quote
                    r.quoted_prices.add(b.quote["final_price_usd"])
                msg = "pending" if b.order["state"] == "pending_approval" else "confirmed"
                r.turns.append(("agent", ch, _t(msg, lang, ch=follow_ch or ch)))
                world.update_lead(lead_id, stage="booked")
            else:
                # Hata sonrası "onaylandı" denmez; durum dürüstçe söylenir, fiyatlı yeni teklif yapılmaz.
                r.outcome = "error"   # contracts.Outcome'da "sold_out" yok; neden turns'teki order_failed notunda
                kind = "sold_out" if b.error_code == "TIER_SOLD_OUT" else "failed"
                text = self.guard.check(status_text(kind, lang, tier=tier["name"], ch=follow_ch or ch),
                                        r.quoted_prices, lang)
                r.turns.append(("agent", ch, text))
        else:
            r.outcome = "declined"
            r.turns.append(("agent", ch, _t("thanks", lang, ch=follow_ch or ch)))

        # 5) başka kanaldan takip — bütçe/rol yeniden sorulmaz (bağlam korunur)
        if follow_ch:
            name = lead["name"].split()[0]
            text = (_t("fu_order", lang, name=name, tier=tier["name"], price=q["final_price_usd"])
                    if r.order else _t("fu_info", lang, name=name))
            text = self.guard.check(text, r.quoted_prices, lang)
            try:
                world.send_message(lead_id, follow_ch, text)
                r.turns.append(("agent", follow_ch, text))
            except ApiError:
                r.blocked_contacts += 1
        return r
