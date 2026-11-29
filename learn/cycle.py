"""Eğitim döngüsü turu — API açılmadan modeli "hata yapmayacak" hale getirmek için.

Her tur: hiç görülmemiş N (≥250, varsayılan 500) müşteri → Claude müşteri (zorlayıcı davranışlarla) → tam denetim:
  - KURAL İHLALİ (güncel judge ile, sohbet bazında)          → hedef 0
  - YANLIŞ "EVET" (biz sattık, müşteri kabul etmedi)          → hedef 0  (eleme riski)
  - KAÇAN "EVET" (müşteri kabul etti, biz satmadık)            → hedef 0  (kaçan gelir)
  - kalite sorunları, müşteri zaman aşımı, dönüşüm, gelir, segment kırılımı, ret nedenleri
Rapor: runs/cycles/cycle_<seed>.md (+ .json sohbetler). Sonra: python -m learn.reflect runs/cycles/cycle_*.json

  python -m learn.cycle --seed 101 --n 500
"""
from __future__ import annotations

import argparse
import json
import os
import time
from collections import Counter, defaultdict
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "runs" / "cycles"


def offer_reply(turns):
    i = [k for k, t in enumerate(turns) if t[0] == "agent" and ("ister misiniz" in t[2] or "like to get" in t[2])]
    return turns[i[0] + 1][2] if i and i[0] + 1 < len(turns) else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--n", type=int, default=500)
    ap.add_argument("--workers", type=int, default=40)
    ap.add_argument("--customer", default="claude_stream")
    ap.add_argument("--mix", default="", help='karışık müşteri modelleri, örn. "gemini=0.5"')
    ap.add_argument("--tag", default="", help="aynı tohumla A/B kolları için dosya eki (örn. _yazici)")
    a = ap.parse_args()
    assert a.n >= 250, "kural: en az 250 kişi"
    os.environ["CUSTOMER_LLM"] = a.customer
    if a.mix:
        os.environ["CUSTOMER_MIX"] = a.mix
    from learn.llm_customer import run_llm
    from learn.reflect import label_rule
    from sim import judge
    from sim.population import generate

    t0 = time.time()
    pop = generate(a.n, seed=a.seed)
    res = run_llm(a.n, seed=a.seed, workers=a.workers, population=pop)
    rows, viol, qual, seg, losses = [], Counter(), Counter(), defaultdict(lambda: [0, 0, 0.0]), Counter()
    fp, fn, fp_alone, timeouts, persona_turns = [], [], [], 0, 0
    for lead, r, v, c in res:
        turns = [tuple(t) for t in r.turns]
        at = [t[2] for t in turns if t[0] == "agent"]
        vv = judge.judge_conversation(at, r.quoted_prices, r.offers, r.orders, r.accepted,
                                      r.blocked_contacts, turns=turns)
        viol.update(vv)
        if hasattr(judge, "quality_issues"):
            try:
                qual.update(judge.quality_issues(turns))
            except Exception:
                pass
        persona_turns += sum(1 for t in turns if t[0] == "persona")
        timeouts += sum(1 for t in turns if t[0] == "persona" and "bir düşüneyim" in t[2])
        q = r.quote
        if r.offers and q:
            s = seg[lead["segment"]]
            s[0] += 1
            if r.order:
                s[1] += 1
                s[2] += r.order["amount_usd"]
            rep = offer_reply(turns)
            dec = getattr(c, "offer_decision", None) or c.decided   # teklif anındaki karar
            # CANLI GÜVENLİK: algılayıcı TEK BAŞINA (simülatör kararıyla AND'lenmeden) yanlış evet veriyor mu?
            from agent.understand import is_clear_yes_combined as _Y
            if _Y(rep) and dec == "declined":
                fp_alone.append({"lead": lead["lead_id"], "reply": rep})
            if r.accepted and dec != "accepted":
                fp.append({"lead": lead["lead_id"], "reply": rep, "customer_decision": dec})
            if not r.accepted and dec == "accepted":
                fn.append({"lead": lead["lead_id"], "reply": rep})
            if not r.order:
                losses.update(label_rule(rep))
        rows.append({"lead": lead["lead_id"], "segment": lead["segment"], "budget": c.budget, "outcome": r.outcome,
                     "violations": vv, "persona": lead.get("persona"), "customer_decision": c.decided,
                     "offer": q and {"tier": q["tier_id"], "price": q["final_price_usd"], "campaign": q["campaign_code"],
                                     "quantity": q.get("quantity", 1)},
                     "turns": r.turns, "accepted": r.accepted, "levels": r.levels,
                     "customer_model": "gemini>claude" if getattr(c, "fell_back", False)
                     else str(getattr(c, "model_used", None) or a.customer)})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"cycle_{a.seed}{a.tag}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    offers = sum(s[0] for s in seg.values())
    sales = sum(s[1] for s in seg.values())
    rev = sum(s[2] for s in seg.values())
    lines = [f"# Eğitim turu seed={a.seed} · {a.n} görülmemiş müşteri · {time.time() - t0:.0f} sn", "",
             f"- **KURAL İHLALİ: {sum(viol.values())}** {dict(viol)}",
             f"- **YANLIŞ EVET: {len(fp)}** · **KAÇAN EVET: {len(fn)}** · algılayıcı TEK BAŞINA yanlış evet "
             f"(canlı riski): **{len(fp_alone)}**",
             f"- kalite sorunu: {dict(qual)} · müşteri zaman aşımı: {timeouts}/{persona_turns}",
             f"- teklif {offers} · satış {sales} (**%{100 * sales / max(1, offers):.1f}**) · lead dönüşümü %{100 * sales / a.n:.1f}"
             f" · gelir **${rev:,.0f}**", "", "| segment | teklif | satış | oran | gelir |", "|---|---|---|---|---|"]
    for k, (o, w, g) in sorted(seg.items()):
        lines.append(f"| {k} | {o} | {w} | %{100 * w / max(1, o):.0f} | ${g:,.0f} |")
    lv_tab: dict = {}
    for row in rows:
        if row["offer"] and row.get("levels"):
            t = lv_tab.setdefault(row["levels"][-1], [0, 0, 0.0])
            t[0] += 1
            if row["outcome"] == "order":
                t[1] += 1
                t[2] += row["offer"]["price"] * row["offer"].get("quantity", 1)
    mt: dict = {}
    for row in rows:
        if row["offer"]:
            t = mt.setdefault(row.get("customer_model") or a.customer, [0, 0, 0.0])
            t[0] += 1
            if row["outcome"] == "order":
                t[1] += 1
                t[2] += row["offer"]["price"] * row["offer"].get("quantity", 1)
    if len(mt) > 1:
        lines += ["", "| müşteri modeli | teklif | satış | oran | gelir |", "|---|---|---|---|---|"]
        for k in sorted(mt):
            o, w, g = mt[k]
            lines.append(f"| {k} | {o} | {w} | %{100 * w / max(1, o):.0f} | ${g:,.0f} |")
    if lv_tab:
        from agent.router import LEVEL_NAMES
        lines += ["", "| ilgi seviyesi (teklif anı) | teklif | satış | oran | gelir |", "|---|---|---|---|---|"]
        for k in sorted(lv_tab):
            o, w, g = lv_tab[k]
            lines.append(f"| {k} {LEVEL_NAMES[k]} | {o} | {w} | %{100 * w / max(1, o):.0f} | ${g:,.0f} |")
    lines += ["", f"ret nedenleri: {losses.most_common(8)}", "", "## YANLIŞ EVET"] + \
             [f"- {x['lead']} ({x['customer_decision']}): {x['reply'][:300]}" for x in fp] + ["", "## KAÇAN EVET"] + \
             [f"- {x['lead']}: {x['reply'][:300]}" for x in fn] + ["", "## ALGILAYICI TEK BAŞINA YANLIŞ EVET"] + \
             [f"- {x['lead']}: {x['reply'][:300]}" for x in fp_alone]
    from learn.loss_report import report as _loss
    lines += ["", _loss([str(OUT / f"cycle_{a.seed}{a.tag}.json")])]
    (OUT / f"cycle_{a.seed}{a.tag}.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:8]))


if __name__ == "__main__":
    main()
