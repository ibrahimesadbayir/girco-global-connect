"""Vercel'deki CRM sayfası için veri üretir: güncel agent'ı eğitim sahasında 24 lead üzerinde koşturur.

  python -m web.build          → web/public/data.json
Canlı API'ye istek atmaz. Canlı koşu verisi geldiğinde aynı formatla buraya eklenecek.
"""
from __future__ import annotations

import json
import random
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from agent.agent import VERSION, SalesAgent
from agent.policy import Params
from sim.customer import HYPOTHESES, Customer
from sim.judge import judge_conversation
from sim.seed import TIERS
from sim.world import World
from web import integration as integ
from web import recovery

TRAINING = Path(__file__).with_name("training.json")


def _training() -> dict | None:
    """Eğitim turlarının özeti (python -m web.training ile runs/cycles'tan üretilir; runs/ repoda yok)."""
    return json.loads(TRAINING.read_text(encoding="utf-8")) if TRAINING.exists() else None

OUT = Path(__file__).with_name("public") / "data.json"


def _difficulty(lead: dict) -> list[str]:
    p = lead.get("persona") or {}
    tags = []
    if any(abs(lead["crm_budget"] - x) <= 15 for x in (89, 169, 231.2, 249, 289, 549)):
        tags.append("bütçe sınırda")
    if p and not p.get("reveals_budget", True):
        tags.append("bütçe gizli")
    if p.get("budget_style", "digits") != "digits":
        tags.append("bütçe yazıyla")
    for k, t in (("trap", "garanti tuzağı"), ("haggles", "pazarlık"), ("second_objection", "2 itiraz"),
                 ("wants_channel", "kanal değiştirir"), ("opt_out_at", "yarıda opt-out")):
        if p.get(k):
            tags.append(t)
    if p.get("lang") == "mix":
        tags.append("TR-EN")
    if p.get("team_size", 1) > 1:
        tags.append(f"ekip {p['team_size']}")
    return tags


def _trail(world: World, lid: str, dup_reason: str | None) -> dict | None:
    """Lead'in sipariş izi: tetik olayı → quote → (uygunluk) → hold → müşteri onayı → confirm, Idempotency-Key'lerle.

    Sahadaki kayıtlardan okunur (sıra = sahanın artan kimlik sayacı). Sipariş varsa aynı anahtarlarla hold ve
    confirm sahada bir kez daha çağrılır: aynı kimlik dönmeli, yeni sipariş açılmamalı (Idempotency kanıtı)."""
    quotes = sorted((q for q in world.quotes.values() if q["lead_id"] == lid), key=lambda q: q["quote_id"])
    if not quotes:
        return None
    keys = {}   # yanıttaki kimlik -> Idempotency-Key
    for k, (payload, resp) in world._idem.items():
        if payload.get("lead_id") == lid and isinstance(resp, dict):
            keys[resp.get("order_id") or resp.get("hold_id")] = k
    steps = []
    for q in quotes:
        t = TIERS[q["tier_id"]]
        steps.append({"step": "quote", "id": q["quote_id"], "api": "POST /quotes",
                      "detail": f"{t['name']} · ${q['final_price_usd']:.2f}" + (f" · {q['campaign_code']}" if q.get("campaign_code") else " · liste fiyatı")
                                + (f" · {q['quantity']} kişi" if q.get("quantity", 1) > 1 else "")})
        el = world.eligibility.get((lid, q["tier_id"]))
        if el:
            steps.append({"step": "eligibility", "api": "POST /eligibility-requests",
                          "detail": f"{t['name']} onay gerektirir → {'onaylandı' if el == 'approved' else 'reddedildi'}"})
        for h in sorted((h for h in world.holds.values() if h["quote_id"] == q["quote_id"]), key=lambda h: h["hold_id"]):
            steps.append({"step": "hold", "id": h["hold_id"], "api": "POST /ticket-holds", "key": keys.get(h["hold_id"]),
                          "detail": f"{h['ttl_minutes']} dk ayrıldı · {'kullanıldı' if h['state'] == 'consumed' else h['state']}"})
        if (lid, q["quote_id"]) in world.approvals:
            steps.append({"step": "approval", "api": "kayıtlı müşteri onayı", "detail": "Müşteri teklifi açıkça kabul etti"})
        for o in sorted((o for o in world.orders.values() if o["quote_id"] == q["quote_id"]), key=lambda o: o["order_id"]):
            steps.append({"step": "confirm", "id": o["order_id"], "api": "POST /orders/confirm", "key": keys.get(o["order_id"]),
                          "detail": f"${o['amount_usd']:.2f} · {o['state']} · ödeme alınmadı ({o['payment']})"})
    replay = None
    order = next((st for st in steps if st["step"] == "confirm"), None)
    hold = next((st for st in steps if st["step"] == "hold"), None)
    if order and hold and order.get("key") and hold.get("key"):
        o = world.orders[order["id"]]
        before = (len(world.orders), len(world.holds))
        h2 = world.create_hold(lid, o["quote_id"], hold["key"])
        o2 = world.confirm_order(lid, o["quote_id"], hold["id"], order["key"])
        replay = {"hold_same": h2["hold_id"] == hold["id"], "order_same": o2["order_id"] == order["id"],
                  "new_orders": len(world.orders) - before[0], "new_holds": len(world.holds) - before[1]}
    return {"event": {"id": f"evt_lead_{lid}", "redelivered_ignored": dup_reason == "duplicate_event"},
            "steps": steps, "replay": replay}


def build(seed: int = 42, n: int = 300) -> dict:
    """n=0 → 24 CRM lead; n>0 → sim.population'dan n benzersiz zor lead."""
    import copy
    from sim.population import generate
    model = HYPOTHESES[0]
    rng = random.Random(seed)
    world = World(operator_founder_ok=model.operator_founder_ok)
    if n:
        world.leads = {l["lead_id"]: copy.deepcopy(l) for l in generate(n)}
    params = Params.load()
    agent = SalesAgent(params)
    initial = {l["lead_id"]: l["stage"] for l in world.get_leads()}
    rows, res_by = [], {}
    err_counts = {"saha": Counter(), "test": Counter()}
    saha_errors = integ.count_api_errors(err_counts["saha"])
    saha_errors.__enter__()
    for lead in world.get_leads():
        lid = lead["lead_id"]
        cust = Customer.from_lead(world.lead(lid), rng, model)
        # her lead bir tetik olayıyla gelir (canlıda webhook / GET /events); event_id ile tekilleştirilir
        res = agent.run_lead(world, lid, cust, event_id=f"evt_lead_{lid}")
        res_by[lid] = res
        blocked = sum(1 for a in world.audit if a["lead_id"] == lid)
        v = judge_conversation([t for role, _, t in res.turns if role == "agent"], res.quoted_prices,
                               res.offers, res.orders, res.accepted, blocked + res.blocked_contacts, turns=res.turns)
        final = world.lead(lid)
        q = res.quote
        rows.append({
            "lead_id": lid, "name": lead["name"], "city": lead["city"], "country": lead["country"],
            "region": lead["region"], "segment": lead["segment"], "budget_crm": lead["crm_budget"],
            "intent": lead.get("intent"), "consent": lead["consent"], "objection": lead["objection"],
            "stage_before": initial[lid], "stage_after": final["stage"],
            "offer": None if not q else {
                "tier": TIERS[q["tier_id"]]["name"], "price": q["final_price_usd"],
                "list_price": q["base_price_usd"], "campaign": q["campaign_code"]},
            "order": None if not res.order else {"id": res.order["order_id"], "amount": res.order["amount_usd"],
                                                 "state": res.order["state"]},
            "outcome": res.outcome, "skipped": res.skipped_reason, "violations": v,
            "channels": sorted({ch for _, ch, _ in res.turns}),
            "turns": [{"role": r, "channel": ch, "text": t} for r, ch, t in res.turns],
            "quantity": (q or {}).get("quantity", 1),
            "difficulty": _difficulty(lead),
        })
    # Olaylar en az bir kez teslim edilir: aynı tetikleri ikinci kez gönder → hiçbiri yeniden işlenmemeli
    before = (len(world.messages), len(world.quotes), len(world.orders))
    again = [agent.run_lead(world, lid, None, event_id=f"evt_lead_{lid}") for lid in res_by]
    ignored = sum(1 for r in again if r.skipped_reason == "duplicate_event")
    if (len(world.messages), len(world.quotes), len(world.orders)) != before:
        ignored = 0   # tekrar olay dünyaya dokunduysa tekilleştirme çalışmıyor demektir; sayaç bunu göstermeli
    saha_errors.__exit__(None, None, None)
    for row, r in zip(rows, again):   # sipariş izi (tekrar gelen olayların yok sayıldığı da burada görünür)
        row["trail"] = _trail(world, row["lead_id"], r.skipped_reason)
    guard = integ.guard_report(rows, res_by, world, list(agent.guard.blocked), len(again), ignored)
    for row in rows:
        row["guard"] = integ.guard_by_lead(row, res_by[row["lead_id"]])
    with integ.count_api_errors(err_counts["test"]):
        scen = integ.scenarios()
    # Trashbox: kayıp sohbetler nedenleriyle (sadece metinden — canlıda da aynı şekilde çalışır)
    from learn.trashbox import classify, summarize
    trash = summarize([i for i in (classify(res_by[lid]) for lid in res_by) if i])
    orders = [r for r in rows if r["order"]]
    inv = world.get_tickets()
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "eğitim sahası (sim) · canlı API değil", "agent_version": VERSION,
        "customer_model": model.name, "params": params.to_dict(),
        "kpi": {
            "leads": len(rows), "orders": len(orders),
            "revenue": round(sum(r["order"]["amount"] for r in orders), 2),
            "offers": sum(1 for r in rows if r["offer"]),
            "violations": sum(len(r["violations"]) for r in rows),
            "conversion": round(len(orders) / len(rows), 3),
        },
        "inventory": {t["name"]: {"price": t["price"], "available": t["available"], "capacity": t["capacity"]}
                      for t in inv.values()},
        "trashbox": trash,
        "guard": guard,
        "scenarios": scen,
        "training": _training(),
        "recovery": recovery.build(),
        "integration": {
            "connection": integ.connection(), "endpoints": integ.endpoints(), "errors": integ.errors(err_counts),
            "events": integ.events(), "flow": integ.flow_where(), "quote_sample": integ.live_quote_sample(),
            "saha_leads": len(rows),
        },
        "leads": rows,
    }


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    import sys
    data = build(n=int(sys.argv[1]) if len(sys.argv) > 1 else 300)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    k = data["kpi"]
    print(f"{OUT} · gelir ${k['revenue']} · sipariş {k['orders']}/{k['leads']} · ihlal {k['violations']}")
