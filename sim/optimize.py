"""Politika eğitimi — sağlam (robust) arama, eğitim/test ayrımlı.

Her aday politika 5 müşteri hipotezinin hepsinde, AYNI rastgele tohumlarla koşturulur (adil karşılaştırma).
Seçim ölçütü: ihlal = 0 olanlar arasında (ortalama gelir + en kötü hipotezdeki gelir) / 2.

Aşırı uyuma karşı:
  * Arama yalnızca EĞİTİM tohumlarında yapılır (10_000+), şampiyon da onlarla seçilir.
  * Rapor tablosu (önce/sonra) hiç görülmemiş TEST tohumlarında (90_000+) hesaplanır.

Arama:
  1) Rastgele arama — rule ve ev modlarında geniş uzay (kaba, az tekrarla).
  2) En iyi adaylar daha çok tekrarla yeniden ölçülür.
  3) Koordinat inişi — en iyi 3 adaydan başlayıp her parametreyi ± adımla dener, adım yarılanır.
  4) Finalistler + referans politikalar test tohumlarında ölçülür → önce/sonra tablosu.
  5) Track D kanıtı: runs/trackd_<sürüm>_<zaman>.json (contracts.RunResult, agent_version farklı).

  python -m sim.optimize                  # varsayılan (≈1–2 dk, çok çekirdek)
  python -m sim.optimize --quick          # duman testi
  python -m sim.optimize --no-runs        # runs/ dosyası yazma
"""
from __future__ import annotations

import argparse
import json
import os
import random
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from agent.policy import CHAMPION, Params
from sim.customer import HYPOTHESES

TRAIN_SEED = 10_000
TEST_SEED = 90_000
RUNS = Path(__file__).resolve().parents[1] / "runs"

# Eski referans politikalar — her eğitimde yeniden ölçülür, silinmez.
BASELINES = {
    "v0 (ilk sürüm)": Params(mode="rule", budget_safety=0.9, list_margin=0.0, use_usfounder40=True,
                             operator_founder=True, known_budget_strict=False),
    "platform önerisi (her kurucuya EARLY20)": Params(mode="rule", budget_safety=1.0, list_margin=99,
                                                      use_usfounder40=False, operator_founder=False,
                                                      known_budget_strict=False),
    "hep liste fiyatı": Params(mode="rule", budget_safety=1.0, list_margin=0.0, use_usfounder40=False,
                               operator_founder=True, offer_if_over_budget=False, known_budget_strict=False),
    "eski şampiyon (bs=0.9, margin=0.2)": Params(mode="rule", budget_safety=0.9, list_margin=0.2,
                                                 use_usfounder40=True, operator_founder=True,
                                                 known_budget_strict=False),
}
OLD_CHAMP = "eski şampiyon (bs=0.9, margin=0.2)"

# Arama uzayı: (alt, üst) sürekli; liste = ayrık
SPACE_COMMON = {
    "budget_safety": (0.70, 1.20),
    "budget_mult_founder": (0.85, 1.15),
    "budget_mult_investor": (0.85, 1.15),
    "budget_mult_operator": (0.85, 1.15),
    "budget_mult_student": (0.85, 1.15),
    "intent_budget": (-0.5, 1.0),
    "known_list_margin": (0.0, 0.10),   # üst sınır sc_02 (bütçe $320 → liste $289) bozulmasın diye
    "use_usfounder40": [True, False],
}
SPACE_RULE = {
    "list_margin": (0.0, 0.5),
    "intent_cut": [60.0, 70.0, 80.0, 101.0],
    "list_margin_hi": (0.0, 0.5),
}
SPACE_EV = {
    "ev_spread": (0.03, 0.40),
    "ev_price_sens": (0.0, 1.2),
    "ev_intent_damp": (0.0, 1.0),
    "ev_list_penalty": (0.0, 0.8),
}


# ---------------------------------------------------------------- ölçüm
def score(p: Params, reps: int, base_seed: int = TRAIN_SEED) -> dict:
    from sim.train import evaluate  # alt süreçte içe aktarılır
    per, viol = {}, 0
    for h in HYPOTHESES:
        r = evaluate(p, reps, base_seed=base_seed, model=h)
        per[h.name] = round(r["revenue_per_run"], 2)
        viol += r["violations"]
    vals = list(per.values())
    mean = sum(vals) / len(vals)
    return {"mean": round(mean, 2), "worst": min(vals), "robust": round((mean + min(vals)) / 2, 2),
            "per_hypothesis": per, "violations": viol}


def _score_job(args):
    d, reps, base_seed = args
    return score(Params(**d), reps, base_seed)


def score_many(ps: list[Params], reps: int, base_seed: int, pool) -> list[dict]:
    jobs = [(p.to_dict(), reps, base_seed) for p in ps]
    return list(pool.map(_score_job, jobs)) if pool else [_score_job(j) for j in jobs]


def _key(s: dict) -> tuple:
    return (s["violations"] == 0, s["robust"], s["mean"])


# ---------------------------------------------------------------- arama
def _sample(rng: random.Random, mode: str) -> Params:
    space = {**SPACE_COMMON, **(SPACE_EV if mode == "ev" else SPACE_RULE)}
    d = {"mode": mode, "known_budget_strict": True, "operator_founder": True}
    for k, v in space.items():
        d[k] = rng.choice(v) if isinstance(v, list) else round(rng.uniform(*v), 3)
    return Params(**d)


def _neighbours(p: Params, frac: float) -> list[Params]:
    space = {**SPACE_COMMON, **(SPACE_EV if p.mode == "ev" else SPACE_RULE)}
    out = []
    for k, v in space.items():
        cur = getattr(p, k)
        if isinstance(v, list):
            out += [replace(p, **{k: x}) for x in v if x != cur]
        else:
            lo, hi = v
            step = (hi - lo) * frac
            for x in (cur - step, cur + step):
                x = round(min(hi, max(lo, x)), 3)
                if x != cur:
                    out.append(replace(p, **{k: x}))
    return out


def coordinate_descent(start: Params, s0: dict, reps: int, pool, passes: int = 3, frac: float = 0.15,
                       log=print) -> tuple[Params, dict]:
    best, bs = start, s0
    for it in range(passes):
        cands = _neighbours(best, frac)
        scores = score_many(cands, reps, TRAIN_SEED, pool)
        improved = False
        for c, s in zip(cands, scores):
            if _key(s) > _key(bs):
                best, bs, improved = c, s, True
        log(f"    iniş {it + 1}: adım %{frac * 100:.0f} · sağlam ${bs['robust']:.2f}{'  ↑' if improved else ''}")
        frac /= 2
    return best, bs


# ---------------------------------------------------------------- rapor
def _row(name: str, s: dict, ref: dict | None = None) -> str:
    per = " ".join(f"{v:8.2f}" for v in s["per_hypothesis"].values())
    d = f"{(s['robust'] / ref['robust'] - 1) * 100:+6.1f}%" if ref else "      "
    return f"  {name:44s} {s['robust']:8.2f} {d} {s['mean']:8.2f} {s['worst']:8.2f} │ {per} │ {s['violations']}"


def _header() -> str:
    hs = " ".join(f"{h.name[:8]:>8s}" for h in HYPOTHESES)
    return f"  {'politika':44s} {'sağlam':>8s} {'v0→':>7s} {'ort':>8s} {'en kötü':>8s} │ {hs} │ ihlal"


def write_trackd_runs(policies: dict[str, tuple[str, Params, dict]], seeds: int) -> list[Path]:
    """Her politika için 5 hipotez × `seeds` test tohumu → tek RunResult (agent_version farklı)."""
    from sim.train import to_run_result_multi
    RUNS.mkdir(exist_ok=True)
    stamp = f"{datetime.now(timezone.utc):%Y%m%d_%H%M%S}"
    plan = [(h, TEST_SEED + 500 + k) for h in HYPOTHESES for k in range(seeds)]
    paths = []
    for name, (version, p, s) in policies.items():
        rr = to_run_result_multi(
            p, plan, version,
            notes=(f"Track D önce/sonra · politika: {name} · params={p.to_dict()} · "
                   f"bu dosya: {len(HYPOTHESES)} hipotez × {seeds} test tohumu (her politikada aynı) · "
                   f"test seti ortalaması (koşu başı $): sağlam {s['robust']} · ort {s['mean']} · en kötü {s['worst']} · "
                   f"hipotez bazında {s['per_hypothesis']} · ihlal {s['violations']}"))
        rr.run_id = f"trackd_{version}_{stamp}"
        path = RUNS / f"{rr.run_id}.json"
        path.write_text(rr.model_dump_json(indent=2))
        paths.append(path)
    return paths


# ---------------------------------------------------------------- ana akış
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-random", type=int, default=240, help="rastgele aday sayısı (mod başına yarısı)")
    ap.add_argument("--reps-coarse", type=int, default=40)
    ap.add_argument("--reps", type=int, default=120, help="eğitim tekrar sayısı (ince ölçüm, iniş)")
    ap.add_argument("--reps-test", type=int, default=300)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--no-runs", action="store_true")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    a = ap.parse_args()
    if a.quick:
        a.n_random, a.reps_coarse, a.reps, a.reps_test = 16, 8, 16, 30

    rng = random.Random(a.seed)
    pool = ProcessPoolExecutor(a.workers) if a.workers > 1 else None
    print(f"Hipotezler: {', '.join(h.name for h in HYPOTHESES)} · eğitim tohumları {TRAIN_SEED}+ · "
          f"test tohumları {TEST_SEED}+ · {a.workers} çekirdek\n")

    # 1) rastgele arama (kaba)
    cands = [_sample(rng, "ev") for _ in range(a.n_random // 2)] + [_sample(rng, "rule") for _ in range(a.n_random // 2)]
    # tohum adaylar: eski şampiyon ve v0'ın altın kurallı hâlleri + EV varsayılanı
    cands += [replace(BASELINES[OLD_CHAMP], known_budget_strict=True),
              replace(BASELINES["v0 (ilk sürüm)"], known_budget_strict=True), Params(mode="ev")]
    print(f"1) rastgele arama: {len(cands)} aday × {a.reps_coarse} tekrar …")
    coarse = score_many(cands, a.reps_coarse, TRAIN_SEED, pool)
    ranked = sorted(zip(cands, coarse), key=lambda r: _key(r[1]), reverse=True)

    # 2) ince ölçüm: her moddan en iyiler
    top = [r for r in ranked if r[0].mode == "ev"][:8] + [r for r in ranked if r[0].mode == "rule"][:6]
    print(f"2) ince ölçüm: {len(top)} aday × {a.reps} tekrar …")
    fine = score_many([p for p, _ in top], a.reps, TRAIN_SEED, pool)
    fine_ranked = sorted(zip([p for p, _ in top], fine), key=lambda r: _key(r[1]), reverse=True)

    # 3) koordinat inişi: en iyi 2 EV + en iyi 1 rule
    starts = [r for r in fine_ranked if r[0].mode == "ev"][:2] + [r for r in fine_ranked if r[0].mode == "rule"][:1]
    finalists = list(fine_ranked)
    print("3) koordinat inişi:")
    seen = []
    for p0, s0 in starts:
        if s0 in seen:  # aynı kararları veren (aynı skor) başlangıcı tekrar inme
            continue
        seen.append(s0)
        print(f"  başlangıç [{p0.mode}] sağlam ${s0['robust']:.2f}")
        pb, sb = coordinate_descent(p0, s0, a.reps, pool, passes=2 if a.quick else 4)
        finalists.append((pb, sb))
    finalists.sort(key=lambda r: _key(r[1]), reverse=True)
    ok = [r for r in finalists if r[1]["violations"] == 0]
    champ_p, champ_train = ok[0]
    best_rule = next(r for r in ok if r[0].mode == "rule")

    # 4) test seti — referanslar + finalistler
    print(f"\n4) TEST tohumlarında ölçüm ({a.reps_test} tekrar, aramada hiç kullanılmadı) …")
    extra = {
        "yeni şampiyon": champ_p,
        "en iyi rule (altın kurallı)": best_rule[0],
        "şampiyon, altın kural KAPALI (deney, seçilemez)": replace(champ_p, known_budget_strict=False),
    }
    names = list(BASELINES) + list(extra)
    test_scores = dict(zip(names, score_many(list(BASELINES.values()) + list(extra.values()),
                                             a.reps_test, TEST_SEED, pool)))
    if pool:
        pool.shutdown()

    v0 = test_scores["v0 (ilk sürüm)"]
    print("\nÖNCE → SONRA (test seti, koşu başı gelir $, 24 lead):")
    print(_header())
    for n in names:
        print(_row(n, test_scores[n], v0))
    ct, ot = test_scores["yeni şampiyon"], test_scores[OLD_CHAMP]
    print(f"\nŞAMPİYON [{champ_p.mode}]: {champ_p.to_dict()}")
    print(f"  eğitim sağlam ${champ_train['robust']:.2f} · test sağlam ${ct['robust']:.2f} "
          f"(fark {(ct['robust'] / champ_train['robust'] - 1) * 100:+.1f}% → aşırı uyum göstergesi)")
    print(f"  eski şampiyona göre (test): sağlam {(ct['robust'] / ot['robust'] - 1) * 100:+.1f}% · "
          f"ort {(ct['mean'] / ot['mean'] - 1) * 100:+.1f}% · en kötü {(ct['worst'] / ot['worst'] - 1) * 100:+.1f}%")
    print(f"  v0'a göre (test): sağlam {(ct['robust'] / v0['robust'] - 1) * 100:+.1f}%")
    if ct["robust"] < ot["robust"]:
        print("  UYARI: yeni şampiyon test setinde eski şampiyonu geçemedi.")

    CHAMPION.write_text(json.dumps({
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "selection": "eğitim tohumlarında (ortalama + en kötü)/2, ihlal=0; rapor test tohumlarında",
        "seeds": {"train": TRAIN_SEED, "test": TEST_SEED},
        "reps": {"coarse": a.reps_coarse, "train": a.reps, "test": a.reps_test},
        "hypotheses": [h.name for h in HYPOTHESES],
        "params": champ_p.to_dict(),
        "score": ct, "score_train": champ_train,
        "baselines": {n: test_scores[n] for n in names if n != "yeni şampiyon"},
        "leaderboard": [{"params": p.to_dict(), **s} for p, s in ok[:15]],
    }, indent=2, ensure_ascii=False))
    print(f"  → {CHAMPION.relative_to(CHAMPION.parents[1])}")

    # 5) Track D kanıtı
    if not a.no_runs:
        pol = {
            "v0 (ilk sürüm)": ("policy-v0", BASELINES["v0 (ilk sürüm)"], test_scores["v0 (ilk sürüm)"]),
            "platform önerisi": ("policy-platform", BASELINES["platform önerisi (her kurucuya EARLY20)"],
                                 test_scores["platform önerisi (her kurucuya EARLY20)"]),
            "eski şampiyon": ("policy-v1-rule", BASELINES[OLD_CHAMP], ot),
            "yeni şampiyon": (f"policy-v2-{champ_p.mode}", champ_p, ct),
        }
        paths = write_trackd_runs(pol, seeds=1 if a.quick else 2)
        print("\n5) Track D kanıtı (runs/):")
        for pth in paths:
            print(f"  {pth.relative_to(RUNS.parent)}")


if __name__ == "__main__":
    main()
