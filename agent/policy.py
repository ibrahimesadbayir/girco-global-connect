"""Kâr odaklı teklif seçimi — tek teklif hakkı olduğu için ilk seferde doğru bilet + doğru fiyat.

Beklenen gelir = fiyat × kabul olasılığı. Politika, müşterinin alabileceği (bilet, kampanya) seçeneklerini
pahalıdan ucuza sıralar ve parametrelere göre birini seçer. Parametreler `sim.optimize` ile eğitilir ve
`agent/champion.json`'a yazılır; agent açılışta oradan yükler.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from sim import seed

CHAMPION = Path(__file__).with_name("champion.json")


@dataclass
class Params:
    """Eğitimle ayarlanan parametreler."""
    budget_safety: float = 0.90        # bütçe söylenmediyse CRM bütçesinin bu katını varsay
    list_margin: float = 0.0           # liste fiyatı ancak tahmini bütçe ≥ fiyat × (1 + list_margin) ise
    use_usfounder40: bool = True       # %40 indirim (en düşük gelir) son çare olarak kullanılabilir mi
    operator_founder: bool = True      # operatöre Founder Pass öner (uygun değilse Community'ye düşülür)
    offer_if_over_budget: bool = True  # hiçbir seçenek sığmıyorsa en ucuzunu yine de öner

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
                out.append({"tier_id": tid, "campaign": code, "price": round(t["price"] * (1 - c["pct"]), 2)})
    return sorted(out, key=lambda o: o["price"], reverse=True)


def choose_offer(lead: dict, tiers: dict, budget_known: float | None, p: Params,
                 exclude: set | None = None) -> dict | None:
    opts = [o for o in options_for(lead, tiers, p) if (o["tier_id"], o["campaign"]) not in (exclude or set())]
    if not opts:
        return None
    budget = budget_known if budget_known is not None else lead["crm_budget"] * p.budget_safety
    for o in opts:  # en pahalıdan ucuza
        margin = p.list_margin if o["campaign"] is None and _has_campaign(lead, o["tier_id"], p) else 0.0
        if o["price"] * (1 + margin) <= budget:
            return o
    return opts[-1] if p.offer_if_over_budget else None


def _has_campaign(lead: dict, tier_id: str, p: Params) -> bool:
    return any(tier_id in c["tiers"] and lead["region"] in c["regions"] and lead["segment"] in c["segments"]
               and (code != "USFOUNDER40" or p.use_usfounder40) for code, c in seed.CAMPAIGNS.items())
