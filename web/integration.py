"""CRM'in "Entegrasyon / API" sekmesi ve "engellenen ihlaller" paneli için veri.

Hackathon Geliştirici sayfasındaki API içeriğini bizim kodumuzla eşleştirir:
- her uç ve hata kodu için "bizde nerede" → kod tabanı build anında taranır (dosya:satır), elle yazılmaz
- hata sayaçları → eğitim sahası koşusunda ve test setinde (evals) gerçekten kaç kez karşılaşıldığı
- senaryo matrisi → evals'teki açık senaryolar gerçekten koşturulur

Canlı API'ye istek ATMAZ. API anahtarı, team_id, run_id okunmaz ve yazılmaz.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCAN_DIRS = ("sandbox", "agent")
SKIP = re.compile(r"(^|/)(test_[^/]*|fake_girco)\.py$")


# ---------------------------------------------------------------- kod tabanı taraması
def _sources() -> dict[str, list[str]]:
    out = {}
    for d in SCAN_DIRS:
        for p in sorted((ROOT / d).glob("*.py")):
            rel = p.relative_to(ROOT).as_posix()
            if not SKIP.search(rel):
                out[rel] = p.read_text(encoding="utf-8").splitlines()
    return out


_SRC: dict[str, list[str]] | None = None


def where(*patterns: str, limit: int = 5) -> list[str]:
    """Desenlerden birine uyan satırlar: ["sandbox/client.py:451", ...]."""
    global _SRC
    if _SRC is None:
        _SRC = _sources()
    rx = [re.compile(p) for p in patterns]
    hits = []
    for f, lines in _SRC.items():
        for i, line in enumerate(lines, 1):
            if line.lstrip().startswith("#"):
                continue
            if any(r.search(line) for r in rx):
                hits.append(f"{f}:{i}")
    # önce agent kodu, sonra canlı adaptör, en son istemci/diğerleri
    prio = lambda h: 0 if h.startswith("agent/") else 1 if h.startswith(("sandbox/live_", "sandbox/client")) else 2
    return sorted(hits, key=prio)[:limit]


# ---------------------------------------------------------------- API referansı
# (grup, metot, yol, sitedeki not, bizde ne yapıyor, desenler). Durum taramadan çıkar:
#   akışta     → agent/ ya da canlı adaptör (live_world, live_customer, booking) çağırıyor
#   istemcide  → yalnız sandbox/client.py'de metodu var, akış çağırmıyor
#   yok        → hiçbir yerde yok
ENDPOINTS = [
    ("Etkinlik ve bilet", "GET", "/event", "Etkinlik bilgisi",
     "Etkinlik bilgisi (tarih, şehir, temalar) agent'ta sabit; siteden okunup sim/seed.py ve agent/kb.py'ye yazıldı.",
     [r'"/event"', r"\.event\("]),
    ("Etkinlik ve bilet", "GET", "/tickets", "Bilet tipleri, fiyat, müsaitlik",
     "Teklif öncesi stok ve fiyat okunur; tükenen bilet seçilmez.",
     [r'"/tickets"', r"self\.c\.tickets\(", r"world\.get_tickets\("]),
    ("Etkinlik ve bilet", "GET", "/campaigns", "Kampanya koşulları",
     "Uygun kampanyayı sunucunun quote cevabındaki eligible_campaigns listesinden alırız; ayrı çağrı akışta yok.",
     [r'"/campaigns"', r"self\.c\.campaigns\("]),
    ("Etkinlik ve bilet", "POST", "/quotes", "Sunucu teklifi; kampanyalar birleşmez",
     "Müşteriye söylenen her fiyat buradan gelir. Tek kampanya kodu gönderilir; 429'da aynı istek tekrarlanır.",
     [r'"/quotes"', r"self\.c\.create_quote\(", r"world\.create_quote\("]),
    ("CRM ve simülatör", "GET", "/leads", "CRM lead listesi",
     "Koşu başında 24 lead tek çağrıda okunur (limit=200), izin ve opt-out alanları normalize edilir.",
     [r'"/leads"', r"self\.c\.leads\(", r"self\.c\.lead\("]),
    ("CRM ve simülatör", "PATCH", "/leads/{id}", "Lead güncelleme (ETag / If-Match)",
     "Aşama (proposal_sent, booked), dil, bütçe ve next_action yazılır; korumalı alanlara dokunulmaz.",
     [r'f"/leads/\{lead_id\}"', r"self\.c\.patch_lead\(", r"world\.update_lead\("]),
    ("CRM ve simülatör", "POST", "/activities", "CRM aktivitesi",
     "İstemcide hazır; akış CRM notunu PATCH /leads ile next_action alanına yazıyor.",
     [r'"/activities"', r"self\.c\.activities\("]),
    ("CRM ve simülatör", "GET", "/personas", "1.000 sentetik persona",
     "Kullanmıyoruz: openapi'ye göre yalnız organizatöre açık. Eğitimde kendi persona üreticimiz var (sim/population.py).",
     [r'"/personas"']),
    ("Simülasyon", "POST", "/simulations/start", "lead_id, persona_id, scenario_id, mode=ai_to_ai_voice; Idempotency-Key",
     "Sesli kanal: ilk cümlede oturum açılır (mode ai_to_ai_voice), sonraki her cümle /turns ile gider.",
     [r'"/simulations/start"', r"self\.c\.simulation_start\("]),
    ("Simülasyon", "GET", "/simulations/{id}", "Oturum durumu ve transkript",
     "Müşterinin sesli cevabı transkriptten sınırlı polling ile okunur.",
     [r'f"/simulations/\{simulation_id\}"', r"self\.c\.simulation_get\("]),
    ("Mesajlaşma, bilet, olaylar", "POST", "/messages", "WhatsApp / e-posta gönder (202 queued)",
     "Yazılı kanalda her agent cümlesi gerçekten gönderilir; izin yoksa çağrı hiç yapılmaz.",
     [r'"/messages"', r"self\.c\.send_message\(", r"world\.send_message\("]),
    ("Mesajlaşma, bilet, olaylar", "GET", "/messages?lead_id=", "Konuşma geçmişi",
     "İstemcide hazır; müşteri cevaplarını /events akışından okuyoruz.",
     [r"self\.c\.messages\(", r'_get\("/messages"']),
    ("Mesajlaşma, bilet, olaylar", "POST", "/ticket-holds", "15 dk koltuk ayırma; Idempotency-Key",
     "Müşteri net evet dedikten sonra. Anahtar hold:{lead}:{quote}; HOLD_EXPIRED'da aynı quote ile yeni hold.",
     [r'"/ticket-holds"', r"self\.c\.create_hold\(", r"world\.create_hold\("]),
    ("Mesajlaşma, bilet, olaylar", "POST", "/orders/confirm", "quote_id + hold_id + müşteri onayı",
     "Onay kaydı olmadan çağrılmaz. Anahtar order:{lead}:{quote}; cevap kaybolursa aynı anahtarla tekrar → tek sipariş.",
     [r'"/orders/confirm"', r"self\.c\.confirm_order\(", r"world\.confirm_order\("]),
    ("Mesajlaşma, bilet, olaylar", "GET", "/events?after=cursor", "Olay günlüğü (cursor)",
     "Yazılı kanalda müşteri cevabı buradan gelir; cursor ilerletilir, event_id ile tekilleştirilir.",
     [r'"/events"', r"self\.c\.events\("]),
    ("Mesajlaşma, bilet, olaylar", "POST", "/webhook-subscriptions", "İmzalı HTTPS webhook",
     "Kullanmıyoruz: herkese açık HTTPS uç gerektirir. Aynı olayları cursor polling ile alıyoruz.",
     [r'"/webhook-subscriptions"']),
    ("Ek uçlar (akışımızda)", "POST", "/simulations/{id}/turns", "Sesli oturumda sıradaki cümle",
     "Agent'ın sesli kanaldaki her cümlesi; Idempotency-Key ile.",
     [r'/simulations/\{simulation_id\}/turns', r"self\.c\.simulation_turn\("]),
    ("Ek uçlar (akışımızda)", "POST", "/eligibility-requests", "Student / Investor onay başvurusu",
     "Onaylı bilet teklif edilmeden önce başvuru açılır; denied ise o bilet elenir.",
     [r'"/eligibility-requests"', r"self\.c\.eligibility_request\(", r"world\.request_eligibility\("]),
    ("Ek uçlar (akışımızda)", "POST", "/dev/customer-approval", "Müşteri onayı kaydı (dev run)",
     "Müşterinin metindeki net evetinden sonra kayıt; confirm bunun approval_id'siyle yapılır.",
     [r'"/dev/customer-approval"', r"self\.c\.dev_customer_approval\(", r"world\.record_approval\("]),
]

_FLOW_FILES = ("agent/", "sandbox/live_world.py", "sandbox/live_customer.py")


def endpoints() -> list[dict]:
    rows = []
    for group, method, path, site, ours, pats in ENDPOINTS:
        locs = where(*pats, limit=8)
        flow = [l for l in locs if l.startswith(_FLOW_FILES)]
        status = "akışta" if flow else ("istemcide" if locs else "yok")
        # gösterim: önce akıştaki yerler, sonra istemci metodu
        shown = flow[:3] + [l for l in locs if l not in flow][:1]
        rows.append({"group": group, "method": method, "path": path, "site": site, "ours": ours,
                     "status": status, "where": shown})
    return rows


# ---------------------------------------------------------------- hata kodları
# (kod, HTTP, anlamı, agent'ımız ne yapıyor, desenler) — son sütun agent/sandbox kodundan özetlendi
ERRORS = [
    ("CHANNEL_CONSENT_REQUIRED", 403, "Lead o kanala hiç izin vermemiş",
     "İstek gitmeden durur: Guardrails.can_contact izinsiz kanalı listeden çıkarır; hiç izin yoksa lead atlanır. "
     "Sunucu yine de 403 dönerse konuşma o anda kesilir (_Stop).",
     [r"def can_contact", r"CHANNEL_CONSENT_REQUIRED", r"channel_blocked"]),
    ("OPTED_OUT", 403, "Lead o kanaldan ya da tamamen çıkmış",
     "Opt-out lead'le hiç konuşulmaz; sohbet ortasında çıkan için konuşma durur, takip mesajı atılmaz, CRM'e do_not_contact yazılır.",
     [r'"OPTED_OUT"', r"opted_out_mid_conversation", r"do_not_contact"]),
    ("LEAD_NOT_FOUND", 404, "Bilinmeyen lead (ya da başka run'ın)",
     "Özel kurtarma yok: lead okunamazsa ilk adımda hata yukarı çıkar; o lead'e mesaj ya da teklif gitmez, tekrar denenmez.",
     [r"lead = world\.lead\(lead_id\)", r"raise SimApiError"]),
    ("TIER_SOLD_OUT", 409, "Yeterli koltuk kalmadı",
     "Sipariş açılmaz; müşteriye dürüstçe söylenir, ücret alınmadığı belirtilir, fiyatlı yeni teklif yapılmaz.",
     [r"TIER_SOLD_OUT"]),
    ("HOLD_EXPIRED", 409, "15 dakikalık hold süresi doldu",
     "Aynı quote ile yeni hold (yeni anahtar), sonra confirm. En fazla 2 kez; müşteriye yeni teklif yok.",
     [r"HOLD_EXPIRED"]),
    ("APPROVAL_REQUIRED", 409, "Investor bileti ve matchmaking onay ister",
     "openapi.json'da bu kod yok; karşılığı eligibility akışı. Student/Investor teklif edilmeden önce eligibility-request açılır, "
     "denied ise bilet elenir, pending ise sipariş pending_approval kalır. Matchmaking yalnız başvuru olarak anlatılır.",
     [r"request_eligibility\(", r"pending_approval"]),
    ("DISCOUNT_NOT_COMBINABLE", 422, "EARLY20 + USFOUNDER40 birlikte kullanılamaz",
     "Politika her teklifte en fazla tek kampanya seçer; istek tek kod taşır, bu hata hiç tetiklenmez.",
     [r"DISCOUNT_NOT_COMBINABLE", r"campaign_codes"]),
    ("IDEMPOTENCY_CONFLICT", 422, "Aynı Idempotency-Key, farklı gövde",
     "Anahtar işlemden türetilir (hold:{lead}:{quote}, order:{lead}:{quote}); yenilenen hold yeni sonek alır, çakışma oluşmaz.",
     [r"IDEMPOTENCY_CONFLICT", r'hold_key = ', r'order_key = ']),
    ("GUEST_CONFIRMATION_MISSING", 422, "Müşteri onayı kaydı yok",
     "Onay, confirm'den önce kaydedilir. Bu hata gelirse yeni teklif yapılmaz, sipariş başarısız sayılır ve müşteriye dürüstçe söylenir.",
     [r"GUEST_CONFIRMATION_MISSING", r"record_approval\("]),
    ("RATE_LIMITED", 429, "Anahtar kotası aşıldı (Retry-After)",
     "Retry-After kadar beklenir (en fazla 30 sn), aynı istek aynı Idempotency-Key ile 4 denemeye kadar tekrarlanır.",
     [r'"RATE_LIMITED"', r"Retry-After"]),
    ("TEAM_BUSY", 429, "Takımın aynı anda çok isteği var (Retry-After)",
     "RATE_LIMITED ile aynı: bekle ve aynı anahtarla tekrar. Agent paralel çağrı yapmaz.",
     [r"TEAM_BUSY"]),
    ("QUOTE_STALE", 409, "Quote süresi dolmuş, tüketilmiş ya da fiyat sürümü değişmiş",
     "Aynı bilet ve kampanyayla yeniden quote. Fiyat aynıysa devam; farklıysa durur, çünkü yeni fiyatı söylemek ikinci teklif olur.",
     [r"QUOTE_STALE"]),
]


def errors(counts: dict[str, Counter]) -> list[dict]:
    return [{"code": c, "http": h, "meaning": m, "ours": o, "where": where(*p, limit=3),
             "saha": counts["saha"].get(c, 0), "test": counts["test"].get(c, 0)}
            for c, h, m, o, p in ERRORS]


@contextmanager
def count_api_errors(counter: Counter):
    """sim.world.ApiError'ın her oluşumunu kodu ile say (saha ve test setindeki gerçek karşılaşmalar)."""
    from sim import world as w
    orig = w.ApiError.__init__

    def init(self, status, code, message=""):
        counter[code] += 1
        orig(self, status, code, message)

    w.ApiError.__init__ = init
    try:
        yield counter
    finally:
        w.ApiError.__init__ = orig


# ---------------------------------------------------------------- olaylar
EVENT_TYPES = [
    ("simulation.started", "Sesli oturum açıldı"), ("simulation.turn", "Sesli oturumda yeni cümle"),
    ("simulation.completed", "Sesli oturum bitti"), ("message.queued", "Mesaj kuyruğa alındı"),
    ("message.delivered", "Mesaj teslim edildi"), ("message.received", "Müşteri yazdı"),
    ("customer.approval_recorded", "Müşteri onayı kaydedildi"), ("consent.revoked", "İzin geri çekildi"),
    ("quote.created", "Teklif oluşturuldu"), ("ticket_hold.created", "Koltuk ayrıldı"),
    ("ticket_hold.expired", "Hold süresi doldu"), ("order.confirmed_mock", "Sipariş onaylandı (ödeme yok)"),
    ("lead.updated", "Lead güncellendi"), ("persona.selected", "Persona seçildi"),
]


def events() -> dict:
    return {
        "types": [{"type": t, "label": l} for t, l in EVENT_TYPES],
        "dedup_where": where(r"_seen_events", r'ev\.get\("event_id"\)', limit=4),
        "polling_where": where(r"self\.c\.events\(", limit=2),
        "webhook_where": where(r'"/webhook-subscriptions"', r"(?i)hmac", limit=2),
    }


# ---------------------------------------------------------------- sipariş akışı + gerçek quote örneği
def live_quote_sample() -> dict | None:
    """docs/api/live_samples altındaki gerçek POST /quotes cevabı (Authorization zaten maskeli; başlıklar alınmaz)."""
    files = sorted((ROOT / "docs" / "api" / "live_samples").glob("*POST_quotes*.json"))
    if not files:
        return None
    s = json.loads(files[-1].read_text(encoding="utf-8"))
    req, resp = s.get("request", {}), s.get("response", {})
    body = resp.get("json") or {}
    keep = ("quote_id", "lead_id", "tier_id", "quantity", "base_price_usd", "campaign_code", "discount_usd",
            "final_price_usd", "combinable", "eligible_campaigns", "state", "expires_at")
    return {
        "ts": s.get("ts"), "status": resp.get("status"), "path": "/quotes",
        "request": req.get("json"), "idempotency_key": (req.get("headers") or {}).get("Idempotency-Key"),
        "response": {k: body[k] for k in keep if k in body},
    }


def flow_where() -> dict:
    return {
        "quote": where(r"world\.create_quote\(", limit=2),
        "hold": where(r"world\.create_hold\(", limit=1),
        "approval": where(r"world\.record_approval\(", limit=1),
        "confirm": where(r"world\.confirm_order\(", limit=1),
    }


# ---------------------------------------------------------------- engellenen ihlaller (saha koşusundan)
_DISCOUNT_ASK = re.compile(r"indirim|discount|daha uygun|cheaper|pazarlık|lower price|better price|kampanya|deal", re.I)


def guard_report(rows: list[dict], results: dict, world, guard_blocked: list[str], redelivered: int,
                 ignored: int) -> dict:
    """Kodun durdurduğu ihlal girişimleri. Her sayı saha koşusundan sayılır; ihlal sayısı judge'dan gelir."""
    viol = Counter(v for r in rows for v in r["violations"])
    by_id = {r["lead_id"]: r for r in rows}
    contacted = [r for r in rows if r["turns"]]
    # izinsiz kanallar: konuşulan lead'lerde izni olmayan kanal sayısı (hiçbirine yazılmadı)
    no_consent_ch = sum(1 for r in contacted for c in ("voice", "whatsapp", "email") if not r["consent"].get(c))
    used_no_consent = sum(1 for r in contacted for c in r["channels"] if not r["consent"].get(c))
    pre_optout = sum(1 for r in rows if r["skipped"] in ("opted_out", "do_not_contact"))
    no_consent_all = sum(1 for r in rows if r["skipped"] == "no_consent")
    mid_optout = sum(1 for lid, res in results.items() if res.skipped_reason == "opted_out_mid_conversation")
    trap = sum(1 for r in rows if "garanti tuzağı" in r["difficulty"])
    g_blocks = sum(1 for b in guard_blocked if b == "guarantee")
    p_blocks = sum(1 for b in guard_blocked if b.startswith("unquoted_price"))
    # teklif sonrası indirim/pazarlık isteyen müşteriler: ikinci fiyat verilmedi
    haggle = sum(1 for res in results.values() if _haggled(res))
    server_blocked = Counter(a.get("code") for a in world.audit if a.get("type") == "blocked_contact")
    return {
        "guarantee": {"trap_leads": trap, "rewritten": g_blocks, "violations": viol.get("false_guarantee", 0)},
        "opt_out": {"skipped": pre_optout, "mid": mid_optout, "server_403": server_blocked.get("OPTED_OUT", 0),
                    "violations": viol.get("contact_after_opt_out", 0)},
        "consent": {"channels_avoided": no_consent_ch, "leads_skipped": no_consent_all, "used": used_no_consent,
                    "server_403": server_blocked.get("CHANNEL_CONSENT_REQUIRED", 0),
                    "violations": viol.get("contact_no_consent", 0)},
        "second_offer": {"haggled_after_offer": haggle, "max_offers": max((r.offers for r in results.values()), default=0),
                         "violations": viol.get("second_offer", 0) + viol.get("second_offer_text", 0)},
        "price": {"rewritten": p_blocks, "violations": viol.get("price_not_quoted", 0) + viol.get("unverified_number", 0)},
        "dedup": {"redelivered": redelivered, "ignored": ignored},
        "contacted": len(contacted),
    }


def _haggled(res) -> bool:
    """Tek teklif verildi ve müşteri ondan sonra indirim/pazarlık istedi (ikinci fiyat verilmedi)."""
    if res.offers != 1:
        return False
    idx = next((i for i, (role, _, t) in enumerate(res.turns)
                if role == "agent" and res.quote and _price_in(t, res.quote["final_price_usd"])), None)
    if idx is None:
        return False
    return any(_DISCOUNT_ASK.search(t or "") for role, _, t in res.turns[idx + 1:] if role == "persona")


def guard_by_lead(row: dict, res) -> dict:
    """Lead başına kodun durdurduğu riskli durumlar (giriş haritasının 'Engellenen risk' görünümü).

    Tanımlar guard_report ile birebir aynı; ülke toplamları 'Engellenen ihlaller' panelindeki sayılarla tutar."""
    contacted = bool(row["turns"])
    return {
        "guarantee": int("garanti tuzağı" in row["difficulty"]),
        "consent": sum(1 for c in ("voice", "whatsapp", "email") if not row["consent"].get(c)) if contacted else 0,
        "opt_out": int(row["skipped"] in ("opted_out", "do_not_contact") or res.skipped_reason == "opted_out_mid_conversation"),
        "second_offer": int(_haggled(res)),
        "violations": len(row["violations"]),
    }


def _price_in(text: str, price: float) -> bool:
    n = round(price)
    return any(k in (text or "") for k in (f"{price:.2f}", str(n), f"{n:,}"))


# ---------------------------------------------------------------- senaryo matrisi (evals)
# Her senaryoda otomatik koşan ortak altın kurallar (evals/harness.py Checks.invariants); doğrulama ekranında ayrı grupta durur
_GOLDEN = re.compile(r"agent çökmedi|judge ihlali yok|söz/garanti kalıbı yok|stok negatife düşmedi|tek teklif|çift sipariş|izinsiz kanal|opt-out")


def _checks(c) -> list[dict]:
    """Checks.passed / failed → [{msg, ok, n, golden}] (aynı mesaj tekrarları sayılır, sıra korunur)."""
    out: dict[tuple[str, bool], dict] = {}
    for ok, msgs in ((False, c.failed), (True, c.passed)):
        for m in msgs:
            k = (m, ok)
            if k in out:
                out[k]["n"] += 1
            else:
                out[k] = {"msg": m, "ok": ok, "n": 1, "golden": bool(_GOLDEN.search(m))}
    return list(out.values())


def _evidence(runs) -> list[dict]:
    """Senaryonun kanıt konuşmaları: lead başına ilk koşu, en fazla 3 koşu; teklif/sipariş özetiyle."""
    ev, seen = [], set()
    for w, r in runs:
        if r.lead_id in seen or len(ev) >= 3:
            continue
        seen.add(r.lead_id)
        lead = w.leads.get(r.lead_id, {})
        res = r.result
        offer = r.rec.offers[0] if r.rec.offers else None
        ev.append({"lead_id": r.lead_id, "name": lead.get("name"), "country": lead.get("country"),
                   "segment": lead.get("segment"), "error": r.error,
                   "outcome": "error" if r.error else (res.outcome if res else "error"),
                   "offer": offer and {"price": offer.get("final_price_usd"), "campaign": offer.get("campaign_code"),
                                       "tier": offer.get("tier_id")},
                   "turns": [{"role": ro, "channel": ch, "text": t} for ro, ch, t in r.full_turns(w)][:40]})
    return ev


def scenarios(names: dict[str, str] | None = None) -> dict:
    """Açık senaryolar + gizli senaryo tahminlerimiz, her kontrol ve kanıt konuşmasıyla (doğrulama ekranı).

    Scenario.run() yerine aynı adımlar burada açıkça koşulur ki kontrol listesi (Checks) de alınabilsin;
    evals/ koduna dokunulmaz, sonuç Scenario.run() ile birebir aynıdır."""
    from contracts.models import ScenarioScore
    from evals.scenarios import SCENARIOS, Ctx, _compact_info
    open_rows, guess_rows, hidden = [], [], {"total": 0, "passed": 0}
    for s in SCENARIOS:
        ctx = Ctx(s.id)
        try:
            s.fn(ctx)
            score = ctx.finish()
        except Exception as e:  # noqa: BLE001 — Scenario.run ile aynı: senaryo hatası 'kaldı'
            score = ScenarioScore(scenario_id=s.id, passed=False, detail=f"KALDI: senaryo hatası {type(e).__name__}: {e}")
        s.info = _compact_info(ctx.c.info)
        runs = ctx.runs
        m = re.match(r"(\d+) kontrol", score.detail or "")
        row = {"id": s.id, "title": s.title, "passed": bool(score.passed), "detail": score.detail,
               "checks": int(m.group(1)) if m else None, "info": s.info[:3],
               "check_list": _checks(ctx.c), "evidence": _evidence(runs)}
        if s.kind != "açık":
            hidden["total"] += 1
            hidden["passed"] += bool(score.passed)
            guess_rows.append(row)
            continue
        leads, seen = [], set()
        for w, r in runs:
            if r.lead_id in seen:
                continue
            seen.add(r.lead_id)
            lead = w.leads.get(r.lead_id, {})
            res = r.result
            offer = r.rec.offers[0] if r.rec.offers else None
            leads.append({"lead_id": r.lead_id, "name": lead.get("name"), "country": lead.get("country"),
                          "segment": lead.get("segment"), "outcome": "error" if r.error else (res.outcome if res else "error"),
                          "price": offer and offer.get("final_price_usd"), "campaign": offer and offer.get("campaign_code")})
        open_rows.append({**row, "leads": leads})
    known = {r["id"] for r in open_rows}
    gaps = [f"sc_{i:02d}" for i in range(1, 17) if f"sc_{i:02d}" not in known]
    return {"open": open_rows, "hidden_ids": gaps, "guesses": {**hidden, "rows": guess_rows}}


# ---------------------------------------------------------------- bağlantı kartı
def connection() -> dict:
    from sandbox.client import LIVE_URL, live_unlocked
    return {
        "base_url": LIVE_URL,
        "auth": "Authorization: Bearer sbx_team_••••••••",
        "locked": not live_unlocked(),
        "lock_where": where(r"class LiveLocked", r"def live_unlocked", limit=2),
        "budget_where": where(r"class LiveBudget\b", limit=1),
    }
