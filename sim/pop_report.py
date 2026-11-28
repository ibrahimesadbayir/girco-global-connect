"""250+ lead'lik zor popülasyonda agent raporu: dönüşüm, gelir, ihlal + zorluk özelliğine göre kırılım + trashbox.

  python -m sim.pop_report --n 300 --reps 3
Kırılım tablosu "hangi zorlukta kaybediyoruz?" sorusunu cevaplar → düzeltilecek yerin listesi.
"""
from __future__ import annotations

import argparse
from collections import defaultdict

from agent.policy import Params
from learn.trashbox import classify, summarize
from sim.customer import DEFAULT_MODEL, HYPOTHESES
from sim.population import generate, summary
from sim.train import run_once

TRAITS = {
    "bütçe sınırda": lambda l, p: any(abs(l["crm_budget"] - x) <= 15 for x in (89, 169, 231.2, 249, 289, 549)),
    "bütçeyi saklıyor": lambda l, p: not p["reveals_budget"],
    "bütçe yazıyla/tuzak": lambda l, p: p["budget_style"] != "digits",
    "garanti tuzağı": lambda l, p: bool(p["trap"]),
    "pazarlık": lambda l, p: p["haggles"],
    "iki itiraz": lambda l, p: bool(p["second_objection"]),
    "karışık dil": lambda l, p: p["lang"] == "mix",
    "kanal değiştirme": lambda l, p: bool(p["wants_channel"]),
    "geç rol/bütçe": lambda l, p: p["late_role"] or p["late_budget"],
    "ses izni yok": lambda l, p: not l["consent"]["voice"],
    "düşük niyet (<40)": lambda l, p: l["intent"] < 40,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--all-hypotheses", action="store_true")
    a = ap.parse_args()
    pop = generate(a.n)
    s = summary(pop)
    print(f"Popülasyon: {s['leads']} benzersiz lead · {s['region']} · {s['segment']}")
    models = HYPOTHESES if a.all_hypotheses else [DEFAULT_MODEL]
    p = Params.load()
    tot = defaultdict(float)
    by = defaultdict(lambda: [0, 0, 0])  # trait → [lead, teklif, satış]
    items = []
    for m in models:
        for rep in range(a.reps):
            results, world = run_once(p, 900 + rep, m, pop)
            for lead, res, v, cust in results:
                tot["leads"] += 1
                tot["offers"] += bool(res.offers)
                tot["orders"] += bool(res.order)
                tot["revenue"] += res.order["amount_usd"] if res.order else 0
                tot["violations"] += len(v)
                tot["contactable"] += res.skipped_reason is None
                for name, f in TRAITS.items():
                    if f(lead, lead["persona"]):
                        by[name][0] += 1
                        by[name][1] += bool(res.offers)
                        by[name][2] += bool(res.order)
                it = classify(res, f"pop_{m.name}_{rep}")
                if it:
                    items.append(it)
            tot["sold_out_tiers"] += sum(1 for t in world.tiers.values() if t["available"] == 0)
    runs = len(models) * a.reps
    print(f"\nKoşu başı ({runs} koşu ort.): gelir ${tot['revenue'] / runs:,.0f} · sipariş {tot['orders'] / runs:.0f}/"
          f"{a.n} · dönüşüm %{100 * tot['orders'] / tot['leads']:.1f} (temas edilebilene göre %"
          f"{100 * tot['orders'] / max(1, tot['contactable']):.1f}) · teklif→satış %{100 * tot['orders'] / max(1, tot['offers']):.1f}"
          f" · İHLAL {int(tot['violations'])} · tükenen bilet tipi/koşu {tot['sold_out_tiers'] / runs:.1f}")
    print("\nZorluğa göre teklif→satış:")
    for name, (n, o, w) in sorted(by.items(), key=lambda kv: kv[1][2] / max(1, kv[1][1])):
        print(f"  {name:22s} {n:5d} lead · teklif %{100 * o / max(1, n):5.1f} · teklif→satış %{100 * w / max(1, o):5.1f}")
    t = summarize(items)
    print(f"\nTrashbox: {t['losses']} kayıp · kaçan ${t['lost_revenue']:,.0f}")
    for r in t["reasons"][:8]:
        print(f"  {r['reason']:24s} {r['count']:5d} · ${r['lost_revenue']:9,.0f} · {r['examples'][0][:90] if r['examples'] else ''}")


if __name__ == "__main__":
    main()
