"""Politika eğitimi — sağlam (robust) arama.

Her aday politikayı 5 müşteri hipotezinin hepsinde, AYNI rastgele tohumlarla koşturur (adil karşılaştırma).
Seçim ölçütü: ihlal = 0 olanlar arasında (ortalama gelir + en kötü hipotezdeki gelir) / 2 — yani hem genelde
iyi hem de gerçek müşteri en kötü hipotez gibi çıkarsa bile ayakta kalan politika.
Kazanan `agent/champion.json`'a yazılır; agent açılışta oradan yükler.

  python -m sim.optimize --reps 40
"""
from __future__ import annotations

import argparse
import itertools
import json
from datetime import datetime, timezone

from agent.policy import CHAMPION, Params
from sim.customer import HYPOTHESES
from sim.train import evaluate

BASELINES = {
    "v0 (ilk sürüm)": Params(budget_safety=0.9, list_margin=0.0, use_usfounder40=True, operator_founder=True),
    "platform önerisi (her kurucuya EARLY20)": Params(budget_safety=1.0, list_margin=99, use_usfounder40=False,
                                                      operator_founder=False),
    "hep liste fiyatı": Params(budget_safety=1.0, list_margin=0.0, use_usfounder40=False, operator_founder=True,
                               offer_if_over_budget=False),
}


def score(p: Params, reps: int) -> dict:
    per = {}
    viol = 0
    for h in HYPOTHESES:
        r = evaluate(p, reps, base_seed=10_000, model=h)
        per[h.name] = round(r["revenue_per_run"], 2)
        viol += r["violations"]
    vals = list(per.values())
    mean = sum(vals) / len(vals)
    return {"mean": round(mean, 2), "worst": min(vals), "robust": round((mean + min(vals)) / 2, 2),
            "per_hypothesis": per, "violations": viol}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=40)
    a = ap.parse_args()

    print(f"Hipotezler: {', '.join(h.name for h in HYPOTHESES)} · tekrar: {a.reps} × 24 lead\n")
    print("Referans politikalar:")
    base_scores = {}
    for name, p in BASELINES.items():
        s = score(p, a.reps)
        base_scores[name] = s
        print(f"  {name:42s} sağlam ${s['robust']:8.2f} · ort ${s['mean']:8.2f} · en kötü ${s['worst']:8.2f} · ihlal {s['violations']}")

    grid = itertools.product([0.7, 0.8, 0.9, 1.0, 1.1],          # budget_safety
                             [0.0, 0.05, 0.1, 0.2, 0.35, 99],      # list_margin (99 = liste fiyatı hiç)
                             [True, False])                        # use_usfounder40
    results = []
    for bs, lm, u40 in grid:  # operator_founder etkisiz çıktı (operatör bütçeleri < Founder fiyatı), aramadan çıkarıldı
        p = Params(budget_safety=bs, list_margin=lm, use_usfounder40=u40, operator_founder=True)
        s = score(p, a.reps)
        results.append((p, s))
    ok = [r for r in results if r[1]["violations"] == 0]
    ok.sort(key=lambda r: (r[1]["robust"], r[1]["mean"]), reverse=True)

    print(f"\n{len(results)} aday denendi, {len(ok)} tanesi 0 ihlal. İlk 8:")
    for p, s in ok[:8]:
        print(f"  sağlam ${s['robust']:8.2f} · ort ${s['mean']:8.2f} · en kötü ${s['worst']:8.2f} · {p.to_dict()}")

    best_p, best_s = ok[0]
    v0 = base_scores["v0 (ilk sürüm)"]["mean"]
    v0r = base_scores["v0 (ilk sürüm)"]["robust"]
    print(f"\nŞAMPİYON: {best_p.to_dict()}")
    print(f"  hipotez bazında: {best_s['per_hypothesis']}")
    print(f"  v0'a göre ortalama: ${v0:.2f} → ${best_s['mean']:.2f} ({(best_s['mean'] / v0 - 1) * 100:+.1f}%) · "
          f"sağlam skor: ${v0r:.2f} → ${best_s['robust']:.2f} ({(best_s['robust'] / v0r - 1) * 100:+.1f}%)")

    CHAMPION.write_text(json.dumps({
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "reps": a.reps, "hypotheses": [h.name for h in HYPOTHESES],
        "params": best_p.to_dict(), "score": best_s,
        "baselines": base_scores,
        "leaderboard": [{"params": p.to_dict(), **s} for p, s in ok[:15]],
    }, indent=2, ensure_ascii=False))
    print(f"  → {CHAMPION.relative_to(CHAMPION.parents[1])}")


if __name__ == "__main__":
    main()
