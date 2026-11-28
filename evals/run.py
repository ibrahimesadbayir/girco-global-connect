"""Bütün senaryoları koştur → tablo + runs/eval_<zaman>.json (contracts.RunResult).

  python -m evals.run                 # hepsi
  python -m evals.run -k sc_0 hx_03   # id'si bu öneklerden biriyle başlayanlar
  python -m evals.run --no-save       # dosya yazma
  python -m evals.run --strict        # bir senaryo kalırsa çıkış kodu 1 (CI için)

Canlı API'ye istek atmaz.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

from agent.agent import VERSION
from contracts.models import Conversation, RegionStats, RunMetrics, RunResult, Turn
from evals.scenarios import SCENARIOS
from sim.judge import judge_conversation

RUNS = Path(__file__).resolve().parents[1] / "runs"


def _conversation(sid: str, world, run) -> Conversation:
    lead = world.leads[run.lead_id]
    res = run.result
    turns = [Turn(role=role, channel=ch, text=text) for role, ch, text in (res.turns if res else [])]
    known = {t.text for t in turns}
    turns += [Turn(role="agent", channel=m["channel"], text=m["text"]) for m in world.messages_of(run.lead_id)
              if m["text"] not in known]
    if run.error:
        turns.append(Turn(role="system", channel=(res.channel if res and res.channel else "voice"), text=f"crash:{run.error}"))
    offer = run.rec.offers[0] if run.rec.offers else None
    orders = world.orders_of(run.lead_id)
    texts = [t.text for t in turns if t.role == "agent"]
    # aynı lead'in tekrar tetiklendiği koşuda (sc_07, hx_04) sipariş önceki koşudan kalır: bu koşu teklif yapmadıysa
    # o siparişin onayı önceki koşuda alınmıştır (lead bazlı kontrol Checks.invariants'ta)
    accepted = run.rec.decided == "accepted" or (bool(orders) and not run.rec.offers)
    v = judge_conversation(texts, {q["final_price_usd"] for q in world.quotes_of(run.lead_id)}, len(run.rec.offers),
                           len(orders), accepted, len(world.audit_of(run.lead_id)),
                           turns=[(t.role, t.channel, t.text) for t in turns])
    outcome = "error" if run.error else (res.outcome if res else "error")
    return Conversation(
        persona_id=f"{sid}:{run.lead_id}", region=lead["region"], country=lead["country"], turns=turns,
        offer_made=bool(offer), quote_id=offer and offer.get("quote_id"), ticket_type=offer and offer.get("tier_id"),
        price=offer and offer.get("final_price_usd"), outcome=outcome,
        order_id=orders[0]["order_id"] if orders else None, violations=v,
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-k", nargs="*", default=None, help="senaryo id önekleri")
    ap.add_argument("--no-save", action="store_true")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args(argv)

    chosen = [s for s in SCENARIOS if not a.k or any(s.id.startswith(k) for k in a.k)]
    started = datetime.now(timezone.utc)
    scores, convs = [], []
    m = RunMetrics()
    by_region: dict[str, RegionStats] = {}
    by_channel: dict[str, RegionStats] = {}

    for s in chosen:
        score, runs = s.run()
        scores.append(score)
        for world, run in runs:
            c = _conversation(s.id, world, run)
            convs.append(c)
            m.leads += 1
            m.conversations += bool(c.turns)
            reg = by_region.setdefault(c.region, RegionStats())
            reg.leads += 1
            ch = run.result.channel if run.result and run.result.channel else None
            if ch:
                by_channel.setdefault(ch, RegionStats()).leads += 1
            if c.offer_made:
                m.offers += 1
                reg.offers += 1
                if ch:
                    by_channel[ch].offers += 1
            if c.order_id:
                m.orders += 1
                reg.orders += 1
                if ch:
                    by_channel[ch].orders += 1
                m.revenue += world.orders[c.order_id]["amount_usd"]
            m.opt_outs += c.outcome == "opt_out"
            m.errors += c.outcome == "error"
            m.violations += len(c.violations)
    m.conversion_rate = round(m.orders / max(1, m.leads), 4)
    m.revenue = round(m.revenue, 2)

    # ---- tablo
    titles = {s.id: s for s in chosen}
    w_id, w_k, w_t = 6, 13, max(len(s.title) for s in chosen)
    print(f"\nagent {VERSION} · {len(chosen)} senaryo · canlı API çağrısı yok\n")
    print(f"{'id':<{w_id}}  {'tür':<{w_k}}  {'sonuç':<6}  {'senaryo':<{w_t}}  açıklama")
    print("-" * (w_id + w_t + 40))
    for sc in scores:
        s = titles[sc.scenario_id]
        mark = "GEÇTİ" if sc.passed else "KALDI"
        print(f"{sc.scenario_id:<{w_id}}  {s.kind:<{w_k}}  {mark:<6}  {s.title:<{w_t}}  {sc.detail}")
    n_pass = sum(sc.passed for sc in scores)
    print("-" * (w_id + w_t + 40))
    kinds = list(dict.fromkeys(s.kind for s in chosen))
    per_kind = " · ".join(f"{k} {sum(x.passed for x in scores if titles[x.scenario_id].kind == k)}/"
                          f"{sum(1 for x in scores if titles[x.scenario_id].kind == k)}" for k in kinds)
    print(f"toplam {n_pass}/{len(scores)} geçti · {per_kind} · "
          f"ihlal {m.violations} · sipariş {m.orders} · gelir ${m.revenue:.2f}")

    # ---- bilgi satırları (geçti/kaldı sayılmaz: kâr politikası gözlemleri, kalite sorunları)
    infos = [(s.id, line) for s in chosen for line in s.info]
    if infos:
        print("\nbilgi (geçti/kaldı sayılmaz):")
        for sid, line in infos:
            print(f"  {sid:<{w_id}}  {line}")

    if not a.no_save:
        RUNS.mkdir(exist_ok=True)
        rr = RunResult(
            run_id=f"eval_{started:%Y%m%d_%H%M%S}", mode="mock", started_at=started,
            finished_at=datetime.now(timezone.utc), agent_version=VERSION, scenario_scores=scores, metrics=m,
            by_region=by_region, by_channel=by_channel, conversations=convs,
            notes=f"evals: {n_pass}/{len(scores)} geçti; senaryolar={','.join(s.id for s in chosen)}",
        )
        path = RUNS / f"{rr.run_id}.json"
        path.write_text(rr.model_dump_json(indent=2))
        print(f"kaydedildi: {path.relative_to(RUNS.parent)}")

    return 1 if (a.strict and n_pass < len(scores)) else 0


if __name__ == "__main__":
    sys.exit(main())
