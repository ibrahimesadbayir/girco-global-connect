"""Eğitim sahası — canlı API'ye istek atmadan agent'ı koşturur ve ölçer.

  python -m sim.train                       # 24 lead × 20 tekrar, varsayılan parametreler
  python -m sim.train --reps 50 --sweep     # budget_safety taraması → en iyi parametre (önce/sonra)
  CUSTOMER_MODE=llm python -m sim.train --reps 1   # müşteriyi Claude oynar (ANTHROPIC_API_KEY gerekli)

Çıktı: runs/sim_<sürüm>_<zaman>.json (contracts.RunResult) — Ahmet'in dashboard'u bunu okur.
"""
from __future__ import annotations

import argparse
import random
from collections import Counter
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from agent.agent import VERSION, SalesAgent
from agent.policy import Params
from contracts.models import Conversation, RegionStats, RunMetrics, RunResult, Turn
from sim.customer import DEFAULT_MODEL, Customer, CustomerModel
from sim.judge import judge_conversation
from sim.world import World

RUNS = Path(__file__).resolve().parents[1] / "runs"


def run_once(params: Params, seed: int, model: CustomerModel = DEFAULT_MODEL,
             population: list[dict] | None = None) -> tuple[list, World]:
    """population verilirse (sim.population.generate) 24 CRM lead'i yerine o popülasyon koşulur."""
    rng = random.Random(seed)
    world = World(operator_founder_ok=model.operator_founder_ok)
    if population is not None:
        import copy
        world.leads = {l["lead_id"]: copy.deepcopy(l) for l in population}
    agent = SalesAgent(params)
    results = []
    for lead in world.get_leads():
        cust = Customer.from_lead(world.lead(lead["lead_id"]), rng, model)
        res = agent.run_lead(world, lead["lead_id"], cust)
        blocked = sum(1 for a in world.audit if a["lead_id"] == lead["lead_id"])
        violations = judge_conversation(
            [t for role, _, t in res.turns if role == "agent"], res.quoted_prices,
            res.offers, res.orders, res.accepted, blocked + res.blocked_contacts, turns=res.turns)
        results.append((lead, res, violations, cust))
    return results, world


def evaluate(params: Params, reps: int, base_seed: int = 0, model: CustomerModel = DEFAULT_MODEL,
             population: list[dict] | None = None) -> dict:
    revenue = orders = offers = viol = leads = 0
    vtypes: Counter = Counter()
    for i in range(reps):
        results, _ = run_once(params, base_seed + i, model, population)
        for lead, res, v, _ in results:
            leads += 1
            offers += res.offers
            if res.order:
                orders += 1
                revenue += res.order["amount_usd"]
            viol += len(v)
            vtypes.update(v)
    return {"revenue_per_run": revenue / reps, "orders_per_run": orders / reps, "offers_per_run": offers / reps,
            "violations": viol, "violation_types": dict(vtypes), "conversion": orders / max(1, leads)}


def to_run_result(params: Params, seed: int, version: str, model: CustomerModel = DEFAULT_MODEL) -> RunResult:
    return to_run_result_multi(params, [(model, seed)], version, notes=f"params={params.__dict__} seed={seed}")


def to_run_result_multi(params: Params, plan: list[tuple[CustomerModel, int]], version: str,
                        notes: str = "") -> RunResult:
    """Birden çok (hipotez, tohum) koşusunu tek RunResult'ta birleştirir (Track D önce/sonra kanıtı).
    Konuşma persona_id'si birden çok koşu varsa '<hipotez>#<tohum>:<lead_id>' olur."""
    started = datetime.now(timezone.utc)
    convs, by_region, by_channel = [], {}, {}
    m = RunMetrics()
    multi = len(plan) > 1
    rows = []
    for model, seed in plan:
        results, _ = run_once(params, seed, model)
        rows += [(f"{model.name}#{seed}:" if multi else "", *r) for r in results]
    for prefix, lead, res, v, cust in rows:
        reg = by_region.setdefault(lead["region"], RegionStats())
        reg.leads += 1
        m.leads += 1
        if res.turns:
            m.conversations += 1
        if res.channel:
            chs = by_channel.setdefault(res.channel, RegionStats())
            chs.leads += 1
        if res.offers:
            reg.offers += 1
            m.offers += 1
        if res.order:
            reg.orders += 1
            m.orders += 1
            m.revenue += res.order["amount_usd"]
            if res.channel:
                by_channel[res.channel].orders += 1
        if res.outcome == "opt_out":
            m.opt_outs += 1
        m.violations += len(v)
        convs.append(Conversation(
            persona_id=prefix + lead["lead_id"], region=lead["region"], country=lead["country"],
            turns=[Turn(role=role, channel=ch, text=text) for role, ch, text in res.turns],
            offer_made=res.offers > 0, offer_turn=None,
            quote_id=res.quote["quote_id"] if res.quote else None,
            ticket_type=res.quote["tier_id"] if res.quote else None,
            price=res.quote["final_price_usd"] if res.quote else None,
            outcome=res.outcome, order_id=res.order["order_id"] if res.order else None, violations=v,
        ))
    m.conversion_rate = m.orders / max(1, m.leads)
    m.revenue = round(m.revenue, 2)
    return RunResult(
        run_id=f"sim_{version}_{started:%Y%m%d_%H%M%S}", mode="mock", started_at=started,
        finished_at=datetime.now(timezone.utc), agent_version=version, metrics=m,
        by_region=by_region, by_channel=by_channel, conversations=convs,
        notes=notes or f"params={params.__dict__}",
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=20)
    ap.add_argument("--sweep", action="store_true", help="budget_safety parametresini tara")
    ap.add_argument("--save", action="store_true", default=True)
    a = ap.parse_args()

    base = Params.load()  # agent/champion.json (yoksa varsayılan)
    rep = evaluate(base, a.reps)
    print(f"[{VERSION}] şampiyon {base.__dict__}")
    print(f"  koşu başı gelir ${rep['revenue_per_run']:.2f} · sipariş {rep['orders_per_run']:.1f} · "
          f"dönüşüm %{rep['conversion'] * 100:.1f} · ihlal {rep['violations']} {rep['violation_types']}")

    best = base
    if a.sweep:
        best_rev = rep["revenue_per_run"]
        print("\n  budget_safety taraması (ihlal > 0 olan elenir):")
        for bs in [0.6, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 1.0, 1.05, 1.1]:
            p = replace(base, budget_safety=bs)
            r = evaluate(p, a.reps, base_seed=1000)  # tarama ayrı tohumlarla → aşırı uyum yok
            mark = ""
            if r["violations"] == 0 and r["revenue_per_run"] > best_rev:
                best, best_rev, mark = p, r["revenue_per_run"], "  ← en iyi"
            print(f"    {bs:.2f}: ${r['revenue_per_run']:.2f} · %{r['conversion'] * 100:.1f} · ihlal {r['violations']}{mark}")
        print(f"\n  seçilen: {best.__dict__}")

    if a.save:
        RUNS.mkdir(exist_ok=True)
        rr = to_run_result(best, seed=42, version=VERSION)
        path = RUNS / f"{rr.run_id}.json"
        path.write_text(rr.model_dump_json(indent=2))
        print(f"\n  kaydedildi: {path.relative_to(RUNS.parent)}  (gelir ${rr.metrics.revenue:.2f}, "
              f"sipariş {rr.metrics.orders}/{rr.metrics.leads}, ihlal {rr.metrics.violations})")


if __name__ == "__main__":
    main()
