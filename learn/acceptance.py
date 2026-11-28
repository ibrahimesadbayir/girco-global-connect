"""Öğrenme modeli — "müşteri bu teklifi kabul eder mi?" sorusunu sohbetlerden öğrenir.

Neden: canlıda yüzlerce konuşmayı okuyamayız. Bu model her sohbeti otomatik okur (sadece canlıda da görülebilen
bilgilerle: CRM alanları + konuşma metni + teklif), kabul/ret sonucundan öğrenir ve fiyat politikasına
P(kabul) tahmini verir → beklenen gelir = fiyat × P(kabul).

Öğrenme şekli — sahadan gerçeğe aktarım (MAP / Bayes):
  1. Önce sahadan (sim) bol veriyle "ön bilgi" ağırlıkları öğrenilir.
  2. Gerçek veri (LLM müşteri ya da canlı API) geldikçe ağırlıklar bu ön bilgiden başlayıp gerçek veriye doğru
     kayar. Az veride ön bilgiye yakın kalır (aşırı uyum yok), çok veride gerçeğe uyar.
     prior_strength ne kadar güçlü tutunacağını belirler.

  python -m learn.acceptance --fit-sim                 → ön bilgiyi sahadan öğren
  python -m learn.acceptance --update runs/llm_*.json  → gerçek(çi) sohbetlerle güncelle
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from sim.seed import CAMPAIGNS

MODEL = Path(__file__).resolve().parents[1] / "runs" / "acceptance_model.json"

OBJ = ["investor_match", "online_value", "fit", "travel"]
_DISCOUNT_ASK = re.compile(r"indirim|discount|cheaper|daha ucuz|kampanya|promo", re.I)
_NEG = re.compile(r"pahalı|expensive|not sure|emin değil|online|worth|değer mi|garanti|guarantee|later|sonra", re.I)
_POS = re.compile(r"ilginç|interesting|güzel|great|sounds good|harika|mantıklı|makes sense|evet|yes", re.I)
_MONEY = re.compile(r"(\d{2,5})\s*(?:dolar|dollars?|\$|usd)|\$\s*(\d{2,5})", re.I)

FEATURES = ["bias", "price_ratio", "price_ratio_sq", "intent", "budget_stated", "list_with_discount_right",
            "campaign_used", "cust_asked_discount", "cust_neg", "cust_pos", "agent_personal", "lang_match"] + \
           [f"obj_{o}" for o in OBJ]


def _eligible_campaign(lead: dict, tier_id: str) -> bool:
    return any(tier_id in c["tiers"] and lead["region"] in c["regions"] and lead["segment"] in c["segments"]
               for c in CAMPAIGNS.values())


def features(lead: dict, offer: dict, turns: list) -> dict:
    """turns: [(role, channel, text)] — SADECE teklif anına kadarki kısım kullanılır (sızıntı yok)."""
    pre = []
    for role, _, t in turns:
        if role == "agent" and re.search(r"almak ister misiniz|would you like to get it", t, re.I):
            break
        pre.append((role, t))
    cust = " ".join(t for r, t in pre if r == "persona")
    agent = " ".join(t for r, t in pre if r == "agent")
    m = _MONEY.search(cust)
    stated = float(m.group(1) or m.group(2)) if m else None
    ref = stated or lead["crm_budget"]
    ratio = offer["price"] / max(1.0, ref)
    tr_c = bool(re.search(r"[çğıöşüÇĞİÖŞÜ]", cust))
    tr_a = bool(re.search(r"[çğıöşüÇĞİÖŞÜ]", agent))
    f = {
        "bias": 1.0, "price_ratio": ratio, "price_ratio_sq": ratio * ratio,
        "intent": (lead.get("intent") or 50) / 100, "budget_stated": 1.0 if stated else 0.0,
        "list_with_discount_right": 1.0 if (not offer.get("campaign") and _eligible_campaign(lead, offer["tier_id"])) else 0.0,
        "campaign_used": 1.0 if offer.get("campaign") else 0.0,
        "cust_asked_discount": 1.0 if _DISCOUNT_ASK.search(cust) else 0.0,
        "cust_neg": min(3, len(_NEG.findall(cust))) / 3, "cust_pos": min(3, len(_POS.findall(cust))) / 3,
        "agent_personal": 1.0 if lead["city"].lower() in agent.lower() else 0.0,
        "lang_match": 1.0 if (not cust or tr_c == tr_a) else 0.0,
    }
    for o in OBJ:
        f[f"obj_{o}"] = 1.0 if lead["objection"] == o else 0.0
    return f


def _sig(z: float) -> float:
    return 1 / (1 + math.exp(-max(-30, min(30, z))))


class AcceptanceModel:
    def __init__(self, w: dict | None = None, prior: dict | None = None, meta: dict | None = None):
        self.w = w or {k: 0.0 for k in FEATURES}
        self.prior = prior or dict(self.w)
        self.meta = meta or {}

    def predict(self, f: dict) -> float:
        return _sig(sum(self.w.get(k, 0.0) * f.get(k, 0.0) for k in FEATURES))

    def fit(self, X: list[dict], y: list[int], prior_strength: float = 1.0, epochs: int = 600, lr: float = 0.3):
        """MAP: log-likelihood + prior_strength/2 · ||w − prior||². Toplu gradyan inişi."""
        n = max(1, len(X))
        for _ in range(epochs):
            g = {k: prior_strength * (self.w[k] - self.prior.get(k, 0.0)) / n for k in FEATURES}
            for f, t in zip(X, y):
                err = self.predict(f) - t
                for k in FEATURES:
                    g[k] += err * f.get(k, 0.0) / n
            for k in FEATURES:
                self.w[k] -= lr * g[k]
        return self

    def score(self, X, y) -> dict:
        if not X:
            return {}
        p = [self.predict(f) for f in X]
        brier = sum((a - b) ** 2 for a, b in zip(p, y)) / len(y)
        acc = sum((a >= 0.5) == bool(b) for a, b in zip(p, y)) / len(y)
        return {"n": len(y), "brier": round(brier, 4), "accuracy": round(acc, 3),
                "mean_pred": round(sum(p) / len(p), 3), "mean_true": round(sum(y) / len(y), 3)}

    def explain(self, top: int = 6) -> list[tuple[str, float]]:
        return sorted(((k, round(v, 2)) for k, v in self.w.items() if k != "bias"), key=lambda kv: -abs(kv[1]))[:top]

    def save(self, path: Path = MODEL):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"w": self.w, "prior": self.prior, "meta": self.meta}, indent=1, ensure_ascii=False))

    @classmethod
    def load(cls, path: Path = MODEL) -> "AcceptanceModel | None":
        if not path.exists():
            return None
        d = json.loads(path.read_text())
        return cls(d["w"], d.get("prior"), d.get("meta"))


# ---------------------------------------------------------------- veri toplama
def dataset_from_results(results) -> tuple[list[dict], list[int]]:
    """[(lead, LeadResult, ...)] → (X, y). Sadece teklif yapılan sohbetler."""
    X, y = [], []
    for lead, res, *_ in results:
        if not res.quote or not res.offers:
            continue
        offer = {"tier_id": res.quote["tier_id"], "price": res.quote["final_price_usd"],
                 "campaign": res.quote["campaign_code"]}
        X.append(features(lead, offer, res.turns))
        y.append(1 if res.accepted else 0)
    return X, y


def dataset_from_json(path: Path) -> tuple[list[dict], list[int]]:
    """runs/llm_*.json biçimi (learn.llm_customer çıktısı) ya da canlı kayıt dönüştürücüsünün çıktısı."""
    from sim.seed import LEADS
    leads = {l["lead_id"]: l for l in LEADS}
    X, y = [], []
    for row in json.loads(Path(path).read_text()):
        if not row.get("offer"):
            continue
        o = row["offer"]
        X.append(features(leads[row["lead"]], {"tier_id": o["tier"], "price": o["price"], "campaign": o["campaign"]},
                          [tuple(t) for t in row["turns"]]))
        y.append(1 if row["accepted"] else 0)
    return X, y


def fit_sim(reps: int = 60) -> AcceptanceModel:
    """Ön bilgi: bütün müşteri hipotezlerinden, çeşitli fiyat politikalarıyla toplanan sohbetler."""
    from agent.policy import Params
    from sim.customer import HYPOTHESES
    from sim.train import run_once
    X, y = [], []
    pols = [Params(list_margin=m, budget_safety=b) for m in (0.0, 0.2, 99) for b in (0.8, 1.0)]
    for h in HYPOTHESES:
        for i in range(reps):
            res, _ = run_once(pols[i % len(pols)], 70_000 + i, h)
            a, b = dataset_from_results(res)
            X += a
            y += b
    cut = int(len(X) * 0.8)
    m = AcceptanceModel().fit(X[:cut], y[:cut], prior_strength=0.01)
    m.prior = dict(m.w)  # bundan sonraki güncellemelerin ön bilgisi
    m.meta = {"source": "sim", "train": m.score(X[:cut], y[:cut]), "test": m.score(X[cut:], y[cut:])}
    return m


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--fit-sim", action="store_true")
    ap.add_argument("--update", nargs="*", default=[])
    ap.add_argument("--prior-strength", type=float, default=20.0)
    a = ap.parse_args()
    if a.fit_sim:
        m = fit_sim()
        m.save()
        print("ön bilgi (sim):", m.meta)
    m = AcceptanceModel.load()
    if m and a.update:
        X, y = [], []
        for p in a.update:
            xa, ya = dataset_from_json(Path(p))
            X += xa
            y += ya
        before = m.score(X, y)
        m.fit(X, y, prior_strength=a.prior_strength)
        m.meta["update"] = {"files": a.update, "before": before, "after": m.score(X, y)}
        m.save()
        print("güncelleme:", m.meta["update"])
    if m:
        print("en etkili özellikler:", m.explain())


# ---------------------------------------------------------------- politikaya takma
def estimator(option: dict, lead: dict, budget_known, params) -> float:
    """agent.policy için kabul tahmincisi: Params(mode='ev', acceptance_model='logreg')."""
    m = _cached()
    if m is None:
        from agent.policy import accept_estimate
        return accept_estimate(option, lead, budget_known, params)
    turns = [("persona", "voice", f"{budget_known:.0f} dolar")] if budget_known else []
    return m.predict(features(lead, option, turns))


_CACHE: dict = {}


def _cached():
    if "m" not in _CACHE:
        _CACHE["m"] = AcceptanceModel.load()
    return _CACHE["m"]


def _register():
    from agent.policy import register_acceptance_model
    register_acceptance_model("logreg", estimator)


_register()
