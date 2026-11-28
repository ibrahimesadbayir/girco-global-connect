"""Kâr odaklı teklif seçimi — tek teklif hakkı olduğu için ilk seferde doğru bilet + doğru fiyat.

İki mod var (`Params.mode`):

  rule  Eski kural: seçenekleri pahalıdan ucuza dizer, (tahmini) bütçeye sığan ilkini seçer.
  ev    Beklenen gelir: her seçenek için  fiyat × tahmini kabul olasılığı  hesaplar, en yükseğini seçer.

Altın kural (CLAUDE.md, sc_02): müşteri bütçesini SÖYLEDİYSE bütçeye uyan en değerli seçenek önerilir;
indirim yalnızca liste fiyatı reddedilecekse kullanılır (bütçeyi aşıyorsa ya da bütçeye `known_list_margin`
kadar yakınsa — en fazla %10, sc_02'yi bozmayacak şekilde). `known_budget_strict=True` (varsayılan) bunu her
iki modda da zorlar — EV modeli yalnızca bütçe bilinmediğinde devreye girer.

Kabul tahmincisi (EV modu) — müşteri simülatörünün içini KOPYALAMAZ; agent'ın görebildiği dört sinyalden
kurulmuş, açıklanabilir bir modeldir:
  1) Bütçe tahmini  B̂ = CRM bütçesi × budget_safety × segment çarpanı × (1 + intent_budget·(niyet−65)/100)
  2) Sığma olasılığı  P(B ≥ fiyat): bütçe bilinmiyorsa lojistik eğri, merkez B̂, genişlik ev_spread;
     bütçe biliniyorsa 0/1.
  3) Fiyat rahatlığı  1 − duyarlılık × fiyat/B̂   (duyarlılık = ev_price_sens × (1 − ev_intent_damp·niyet));
     yüksek niyetli müşteri fiyata daha az duyarlı → liste fiyatına daha kolay gider.
  4) İndirim hakkı  müşterinin kampanya hakkı varken liste fiyatı verilirse × (1 − ev_list_penalty).
Parametreler `sim.optimize` ile 5 müşteri hipotezinde sağlam aranır ve `agent/champion.json`'a yazılır.
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable

from sim import seed

CHAMPION = Path(__file__).with_name("champion.json")


@dataclass
class Params:
    """Eğitimle ayarlanan parametreler. Varsayılanlar eski (v0/rule) davranışı korur."""
    # --- ortak
    mode: str = "rule"                 # "rule" | "ev"
    known_budget_strict: bool = True   # söylenen bütçe varsa: bütçeye uyan en değerli seçenek (altın kural)
    known_list_margin: float = 0.0     # altın kural toleransı: söylenen bütçe liste fiyatının ancak bu kadar
                                       # üstündeyse liste "reddedilmez" sayılır. Eğitimde ≤ 0.10 ile sınırlı
                                       # (sc_02: bütçe $320 → $289 liste kalmalı; 289 × 1.10 = 317.9 ≤ 320).
    use_usfounder40: bool = True       # %40 indirim (en düşük gelir) kullanılabilir mi
    operator_founder: bool = True      # operatöre Founder Pass öner (uygun değilse Community'ye düşülür)
    offer_if_over_budget: bool = True  # rule: hiçbir seçenek sığmıyorsa en ucuzunu yine de öner
    # --- bütçe söylenmediğinde tahmin
    budget_safety: float = 0.90        # CRM bütçesinin bu katı
    budget_mult_founder: float = 1.0   # segment çarpanları
    budget_mult_investor: float = 1.0
    budget_mult_operator: float = 1.0
    budget_mult_student: float = 1.0
    intent_budget: float = 0.0         # niyet 65'ten her +10 puan → tahmini bütçe × (1 + intent_budget·0.10)
    # --- rule modu eşikleri
    list_margin: float = 0.0           # liste fiyatı ancak tahmini bütçe ≥ fiyat × (1 + list_margin) ise
    intent_cut: float = 101.0          # niyet ≥ intent_cut → list_margin_hi kullanılır (101 = kapalı)
    list_margin_hi: float = 0.0        # yüksek niyetliye liste fiyatı eşiği
    # --- ev modu kabul tahmincisi
    ev_spread: float = 0.15            # bütçe belirsizliği (lojistik genişliği, B̂'ye oranla)
    ev_price_sens: float = 0.5         # fiyat/bütçe oranı arttıkça kabulün düşüşü
    ev_intent_damp: float = 0.5        # niyet 100'de duyarlılık bu oranda azalır
    ev_list_penalty: float = 0.2       # kampanya hakkı varken liste fiyatı → kabul × (1 − bu)
    acceptance_model: str = "builtin"  # ev modunda kabul tahmincisi: ACCEPTANCE_MODELS'teki ad
                                       # (örn. learn/'deki lojistik regresyon kendini burada kaydeder)

    @classmethod
    def load(cls) -> "Params":
        if CHAMPION.exists():
            d = json.loads(CHAMPION.read_text())
            return cls(**{k: v for k, v in d.get("params", {}).items() if k in cls.__dataclass_fields__})
        return cls()

    def to_dict(self) -> dict:
        return asdict(self)


def options_for(lead: dict, tiers: dict, p: Params) -> list[dict]:
    """Bu lead'in uygun olduğu (bilet, kampanya) seçenekleri, fiyatla birlikte (yerel tahmin)."""
    out = []
    for tid, t in tiers.items():
        if t["available"] < 1 or lead["segment"] not in t["segments"]:
            continue
        if tid == "pass_founder" and lead["segment"] == "operator" and not p.operator_founder:
            continue
        out.append({"tier_id": tid, "campaign": None, "price": t["price"]})
        for code, c in seed.CAMPAIGNS.items():
            if code == "USFOUNDER40" and not p.use_usfounder40:
                continue
            if tid in c["tiers"] and lead["region"] in c["regions"] and lead["segment"] in c["segments"]:
                out.append({"tier_id": tid, "campaign": code, "price": round(t["price"] - seed.discount_amount(t["price"], c), 2)})
    return sorted(out, key=lambda o: o["price"], reverse=True)


def estimate_budget(lead: dict, p: Params) -> float:
    """Bütçe söylenmediğinde tahmin: CRM bütçesi, segment ve niyet skoruna göre."""
    seg = getattr(p, f"budget_mult_{lead['segment']}", 1.0)
    intent = lead.get("intent", 65)
    return lead["crm_budget"] * p.budget_safety * seg * max(0.3, 1 + p.intent_budget * (intent - 65) / 100)


def accept_estimate(o: dict, lead: dict, budget_known: float | None, p: Params) -> float:
    """Kendi basit kabul tahminimiz (0–1). Simülatörün parametrelerini bilmez, kullanmaz."""
    price = o["price"]
    if budget_known is not None:
        b = budget_known
        fit = 1.0 if price <= b else 0.0
    else:
        b = estimate_budget(lead, p)
        z = (price / max(b, 1.0) - 1.0) / max(p.ev_spread, 1e-3)
        fit = 1.0 / (1.0 + math.exp(max(-60.0, min(60.0, z))))
    intent = lead.get("intent", 50) / 100
    sens = p.ev_price_sens * (1 - p.ev_intent_damp * intent)
    comfort = max(0.02, 1 - sens * price / max(b, 1.0))
    prob = fit * comfort
    if o["campaign"] is None and _has_campaign(lead, o["tier_id"], p):
        prob *= 1 - p.ev_list_penalty
    return prob


# ---------------------------------------------------------------- takılabilir kabul tahmincisi
# İmza: fn(option, lead, budget_known, params) -> 0..1
#   option = {"tier_id", "campaign", "price"} · lead = CRM kaydı (segment, region, crm_budget, intent…)
#   budget_known = müşterinin söylediği bütçe ya da None · params = Params (bütçe tahmini: estimate_budget)
AcceptanceFn = Callable[[dict, dict, "float | None", Params], float]
ACCEPTANCE_MODELS: dict[str, AcceptanceFn] = {"builtin": accept_estimate}


def register_acceptance_model(name: str, fn: AcceptanceFn) -> None:
    """Yeni bir kabul modeli kaydet; Params(acceptance_model=name) ile seçilir."""
    ACCEPTANCE_MODELS[name] = fn


def set_acceptance_estimator(fn: AcceptanceFn | None) -> None:
    """Kısayol: 'custom' adıyla kaydeder → Params(acceptance_model="custom").
    fn=None → kaydı siler (custom seçiliyse builtin'e düşülür)."""
    if fn is None:
        ACCEPTANCE_MODELS.pop("custom", None)
    else:
        ACCEPTANCE_MODELS["custom"] = fn


def _estimator(p: Params) -> AcceptanceFn:
    if p.acceptance_model == "logreg" and "logreg" not in ACCEPTANCE_MODELS:
        try:
            import learn.acceptance  # noqa: F401  — kendini kaydeder (öğrenilmiş model)
        except Exception:
            pass
    return ACCEPTANCE_MODELS.get(p.acceptance_model, accept_estimate)


def expected_revenue(o: dict, lead: dict, budget_known: float | None, p: Params) -> float:
    """fiyat × tahmini kabul olasılığı (seçili tahminciyle)."""
    prob = float(_estimator(p)(o, lead, budget_known, p))
    return o["price"] * max(0.0, min(1.0, prob))


def _choose_max_fit(opts: list[dict], lead: dict, budget: float, p: Params, margin_on: bool) -> dict | None:
    """Pahalıdan ucuza: bütçeye sığan ilk seçenek. margin_on=False → altın kural (known_list_margin toleransıyla)."""
    if margin_on:
        lm = p.list_margin_hi if lead.get("intent", 0) >= p.intent_cut else p.list_margin
    else:
        lm = p.known_list_margin
    for o in opts:
        margin = lm if (o["campaign"] is None and _has_campaign(lead, o["tier_id"], p)) else 0.0
        if o["price"] * (1 + margin) <= budget:
            return o
    return opts[-1] if p.offer_if_over_budget else None


SEGMENT_TIER = {"founder": "pass_founder", "investor": "pass_investor", "operator": "pass_community",
                "student": "pass_student"}


def choose_offer(lead: dict, tiers: dict, budget_known: float | None, p: Params,
                 exclude: set | None = None) -> dict | None:
    opts = [o for o in options_for(lead, tiers, p) if (o["tier_id"], o["campaign"]) not in (exclude or set())]
    if not opts:
        return None
    # Sitedeki "Segment → önerilen bilet" kuralı: önce müşterinin kendi segment bileti. Yatırımcıya Founder Pass
    # önermek ("yatırımcı olarak uygun muyum?") reddi getiriyor. Segment bileti bütçeye sığıyorsa sadece onun
    # seçenekleri (kampanyalı/kampanyasız) arasından seçilir; sığmıyorsa diğer biletlere bakılır.
    own = [o for o in opts if o["tier_id"] == SEGMENT_TIER.get(lead["segment"])]
    if own:
        ref = budget_known if budget_known is not None else max(estimate_budget(lead, p), lead["crm_budget"])
        if any(o["price"] <= ref * (1.0 if budget_known is not None else 1.05) for o in own):
            opts = own
    if budget_known is not None and p.known_budget_strict:
        return _choose_max_fit(opts, lead, budget_known, p, margin_on=False)
    if p.mode == "ev":
        scored = [(expected_revenue(o, lead, budget_known, p), o["price"], i, o)
                  for i, o in enumerate(opts)]
        best = max(scored, key=lambda s: (s[0], s[1], -s[2]))
        return best[3]
    budget = budget_known if budget_known is not None else estimate_budget(lead, p)
    return _choose_max_fit(opts, lead, budget, p, margin_on=True)


def _has_campaign(lead: dict, tier_id: str, p: Params) -> bool:
    return any(tier_id in c["tiers"] and lead["region"] in c["regions"] and lead["segment"] in c["segments"]
               and (code != "USFOUNDER40" or p.use_usfounder40) for code, c in seed.CAMPAIGNS.items())
