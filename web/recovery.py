"""CRM "Hata kurtarma" paneli: hata enjeksiyonlu koşuların adım adım zaman çizelgesi.

Jürinin akışı (Reset → Inject → Interact → Observe → Assert) sahada aynen oynatılır: evals/harness'taki hata
enjeksiyonlu dünya (EvalWorld) kurulur, agent koşar, her API çağrısı (uç, Idempotency-Key, sonuç) ve müşteriyle
kritik an kaydedilir, sonunda sunucu durumu doğrulanır. Canlı API'ye istek YOK.
"""
from __future__ import annotations

import functools

from agent import booking
from agent.agent import SalesAgent
from evals.harness import ScriptedCustomer, fresh_lead, make_world, run_agent
from sim.judge import judge_conversation

ENDPOINT = {
    "create_quote": "POST /quotes", "create_hold": "POST /ticket-holds", "record_approval": "POST /dev/customer-approval",
    "confirm_order": "POST /orders/confirm", "request_eligibility": "POST /eligibility-requests",
}

CASES = [
    {"id": "lost_confirm", "title": "Confirm cevabı kayboldu", "inject": "Sunucu siparişi oluşturur ama cevap agent'a ulaşmaz (zaman aşımı).",
     "faults": {"lost_confirm": 1}, "lead": "lead_014", "budget": 320, "scenario": "hx_03",
     "expect": "Aynı Idempotency-Key ile tekrar → sunucu aynı siparişi döndürür; tek sipariş, agent siparişi biliyor."},
    {"id": "rate_limited", "title": "/quotes 429 RATE_LIMITED", "inject": "İlk teklif isteği 429 + Retry-After: 1 döner.",
     "faults": {"rate_limit_quotes": 1}, "lead": "lead_014", "budget": 250, "scenario": "hx_10",
     "expect": "Retry-After kadar beklenir, aynı istek tekrarlanır; kampanya sessizce düşmez."},
    {"id": "hold_expired", "title": "Hold süresi doldu", "inject": "Müşteri onayladıktan sonra, confirm'den önce 15 dakikalık hold düşer.",
     "faults": {"hold_expires": True}, "lead": "lead_014", "budget": 320, "scenario": "hx_02",
     "expect": "Aynı quote ile yeni hold (yeni anahtar), sonra confirm; müşteriye ikinci teklif yok."},
    {"id": "sold_out", "title": "Teklif sonrası bilet tükendi", "inject": "Quote alındıktan hemen sonra son koltukları başkası alır.",
     "faults": {"sellout_after_quote": "pass_founder"}, "lead": "lead_010", "budget": 400, "scenario": "sc_06",
     "expect": "Fazla satış yok, sipariş yok; müşteriye dürüstçe söylenir, fiyatlı yeni teklif yapılmaz."},
    {"id": "duplicate_event", "title": "Aynı tetik iki kez geldi", "inject": "Webhook / GET /events aynı event_id'yi ikinci kez teslim eder.",
     "faults": {}, "lead": "lead_014", "budget": 320, "scenario": "hx_04", "duplicate": True,
     "expect": "İkinci teslim event_id ile tanınır; yeni mesaj, teklif ya da sipariş yok."},
]


def _short(t: str, n: int = 150) -> str:
    t = " ".join(str(t or "").split())
    return t if len(t) <= n else t[: n - 1] + "…"


def _trace(world, log: list, orders_seen: set):
    """Dünyanın API metotlarını sarar: her çağrı log'a (uç, anahtar, sonuç) yazılır."""
    for name, ep in ENDPOINT.items():
        fn = getattr(world, name)

        @functools.wraps(fn)
        def wrapped(*a, _fn=fn, _name=name, _ep=ep, **kw):
            e = {"kind": "api", "endpoint": _ep, "key": kw.get("idempotency_key")}
            before = len(world.orders)
            try:
                r = _fn(*a, **kw)
            except Exception as ex:  # noqa: BLE001 — kaydet ve aynen fırlat
                code = getattr(ex, "code", None)
                e.update(ok=False, result=f"{getattr(ex, 'status', '')} {code}".strip() if code else
                         f"{type(ex).__name__}: {_short(str(ex), 80)}")
                if _name == "confirm_order" and len(world.orders) > before:
                    e["note"] = "sipariş sunucuda oluştu, cevap gelmedi"
                    orders_seen.add(list(world.orders)[-1])
                log.append(e)
                raise
            e["ok"] = True
            if _name == "create_quote":
                e["result"] = f"200 · {r['quote_id']} · ${r['final_price_usd']:.2f}" + (f" · {r['campaign_code']}" if r.get("campaign_code") else "")
            elif _name == "create_hold":
                e["result"] = f"201 · {r['hold_id']} · 15 dk"
            elif _name == "confirm_order":
                replay = r["order_id"] in orders_seen
                orders_seen.add(r["order_id"])
                e["result"] = f"200 · {r['order_id']} · ${r['amount_usd']:.2f}" + (" · Idempotent-Replayed" if replay else "")
                e["replayed"] = replay
            elif _name == "request_eligibility":
                e["result"] = f"{r}"
            else:
                e["result"] = "kaydedildi"
            log.append(e)
            return r

        setattr(world, name, wrapped)


class _LoggedCustomer:
    """Müşteriyi sarar: teklif anı ve agent'ın bilgi cümleleri zaman çizelgesine girer."""

    def __init__(self, inner, log):
        self.inner, self.log = inner, log

    def __getattr__(self, k):
        return getattr(self.inner, k)

    def reply(self, text, act, offer=None):
        ans = self.inner.reply(text, act, offer)
        if act in ("offer", "info"):
            shown = text
            if act == "offer" and "$" in text:   # teklif cümlesini fiyatın geçtiği yerden göster
                i = text.index("$")
                j = max(text.rfind(". ", 0, i), text.rfind("; ", 0, i))
                shown = text[j + 2:] if j >= 0 else text
            self.log.append({"kind": "chat", "act": act, "agent": _short(shown, 170), "customer": _short(ans, 110)})
        return ans


def run_case(c: dict) -> dict:
    log: list = []
    waits: list = []
    orig_sleep = booking.SLEEP
    booking.SLEEP = lambda s: (waits.append(s), log.append({"kind": "wait", "seconds": s}))
    try:
        w = make_world(**c["faults"])
        fresh_lead(w, c["lead"])
        _trace(w, log, set())
        agent = SalesAgent()
        cust = _LoggedCustomer(ScriptedCustomer(w.leads[c["lead"]], c["budget"], world=w), log)
        evt = f"evt_{c['id']}"
        res = agent.run_lead(w, c["lead"], cust, event_id=evt)
        if c.get("duplicate"):
            n = (len(w.messages), len(w.quotes), len(w.orders))
            log.append({"kind": "inject", "text": f"Aynı olay ikinci kez teslim edildi (event_id={evt})"})
            again = agent.run_lead(w, c["lead"], cust, event_id=evt)
            same = n == (len(w.messages), len(w.quotes), len(w.orders))
            log.append({"kind": "api", "endpoint": "tekilleştirme", "ok": True, "key": evt,
                        "result": f"{again.skipped_reason} · yeni mesaj/teklif/sipariş {'yok' if same else 'VAR'}"})
    finally:
        booking.SLEEP = orig_sleep
    orders = w.orders_of(c["lead"])
    texts = [t for role, _, t in res.turns if role == "agent"] + [m["text"] for m in w.messages_of(c["lead"])]
    v = judge_conversation(texts, {q["final_price_usd"] for q in w.quotes_of(c["lead"])}, res.offers, len(orders),
                           res.accepted, len(w.audit_of(c["lead"])), turns=res.turns)
    calls = [e for e in log if e["kind"] == "api"]
    return {
        "id": c["id"], "title": c["title"], "inject": c["inject"], "expect": c["expect"], "scenario": c["scenario"],
        "lead_id": c["lead"], "lead_name": w.leads[c["lead"]]["name"],
        "timeline": log,
        "assert": {"orders": len(orders), "offers": res.offers, "violations": v, "outcome": res.outcome,
                   "agent_knows_order": bool(res.order), "api_calls": len(calls),
                   "errors": sum(1 for e in calls if not e.get("ok")), "waited_s": round(sum(waits), 2)},
    }


def build() -> list[dict]:
    return [run_case(c) for c in CASES]
