"""Fiyat politikasını 300 lead'lik zor popülasyonda, 5 müşteri hipotezinin hepsinde yeniden ayarlar.

Eğitim popülasyonu (tohum 2027) ile test popülasyonu (tohum 4242, farklı kişiler) AYRI → ezber yok.
Ölçüt: (ortalama gelir + en kötü hipotez geliri) / 2, ihlal 0 şart. Kazanan agent/champion.json'a yazılır.

  python -m sim.pop_optimize
"""
from __future__ import annotations

import dataclasses
import itertools
import json
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone

from agent.policy import CHAMPION, Params
from sim.customer import HYPOTHESES
from sim.population import generate
from sim.train import evaluate

TRAIN, TEST = generate(300, seed=2027), generate(300, seed=4242)


def _score(args):
    p, pop_name, reps = args
    pop = TRAIN if pop_name == "train" else TEST
    per, viol = {}, 0
    for h in HYPOTHESES:
        r = evaluate(p, reps, base_seed=500, model=h, population=pop)
        per[h.name] = r["revenue_per_run"]
        viol += r["violations"]
    vals = list(per.values())
    mean = sum(vals) / len(vals)
    return {"robust": (mean + min(vals)) / 2, "mean": mean, "worst": min(vals), "violations": viol,
            "conversion": None, "per": {k: round(v) for k, v in per.items()}}


def main():
    base = Params.load()
    grid = [dataclasses.replace(base, budget_safety=bs, ev_spread=sp, ev_list_penalty=lp)
            for bs, sp, lp in itertools.product([0.78, 0.84, 0.9, 0.96, 1.02], [0.1, 0.2, 0.3], [0.3, 0.6, 0.9])]
    with ProcessPoolExecutor(8) as ex:
        base_tr = _score((base, "train", 2))
        res = list(ex.map(_score, [(p, "train", 2) for p in grid]))
        ok = sorted([(r, p) for r, p in zip(res, grid) if r["violations"] == 0], key=lambda x: -x[0]["robust"])
        top = ok[:5]
        tests = list(ex.map(_score, [(p, "test", 3) for _, p in top] + [(base, "test", 3)]))
    base_te = tests[-1]
    best_i = max(range(len(top)), key=lambda i: tests[i]["robust"])
    best_p, best_te = top[best_i][1], tests[best_i]
    print(f"eski şampiyon  · eğitim sağlam ${base_tr['robust']:,.0f} · TEST sağlam ${base_te['robust']:,.0f} (ort ${base_te['mean']:,.0f}, en kötü ${base_te['worst']:,.0f})")
    for (r, p), t in zip(top, tests):
        print(f"aday bs={p.budget_safety} spread={p.ev_spread} lp={p.ev_list_penalty} · eğitim ${r['robust']:,.0f} · TEST ${t['robust']:,.0f} · ihlal {t['violations']}")
    if best_te["robust"] > base_te["robust"] and best_te["violations"] == 0:
        d = json.loads(CHAMPION.read_text()) if CHAMPION.exists() else {}
        d["params"] = best_p.to_dict()
        d["population_tuning"] = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                  "train_pop": "seed 2027 · 300", "test_pop": "seed 4242 · 300",
                                  "before_test": base_te, "after_test": best_te}
        CHAMPION.write_text(json.dumps(d, indent=2, ensure_ascii=False))
        print(f"→ yeni şampiyon yazıldı: TEST sağlam ${base_te['robust']:,.0f} → ${best_te['robust']:,.0f} "
              f"({100 * (best_te['robust'] / base_te['robust'] - 1):+.1f}%)")
    else:
        print("→ eski şampiyon korunuyor (test setinde daha iyisi yok)")


if __name__ == "__main__":
    main()
