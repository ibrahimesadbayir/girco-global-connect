"""Kâr odaklı teklif seçimi — tek teklif hakkı olduğu için ilk seferde doğru bilet + doğru fiyat.

Mantık: müşterinin alabileceği tüm (bilet, kampanya) seçeneklerini sırala, tahmini bütçeye sığan
EN PAHALI seçeneği öner. İndirim ancak liste fiyatı bütçeyi aşıyorsa devreye girer (çünkü indirimsiz
seçenek daha pahalı olduğu için önce o seçilir).
"""
from __future__ import annotations

from dataclasses import dataclass

from sim import seed


@dataclass
class Params:
    """Eğitimle ayarlanan parametreler."""
    budget_safety: float = 0.90      # bütçe söylenmediyse CRM bütçesinin bu katı kadar varsay
    offer_if_over_budget: bool = True  # hiçbir seçenek sığmıyorsa en ucuzunu yine de öner


def options_for(lead: dict, tiers: dict) -> list[dict]:
    """Bu lead'in uygun olduğu (bilet, kampanya) seçenekleri, fiyatla birlikte (yerel tahmin)."""
    out = []
    for tid, t in tiers.items():
        if t["available"] < 1 or lead["segment"] not in t["segments"]:
            continue
        out.append({"tier_id": tid, "campaign": None, "price": t["price"]})
        for code, c in seed.CAMPAIGNS.items():
            if tid in c["tiers"] and lead["region"] in c["regions"] and lead["segment"] in c["segments"]:
                out.append({"tier_id": tid, "campaign": code, "price": round(t["price"] * (1 - c["pct"]), 2)})
    return sorted(out, key=lambda o: o["price"], reverse=True)


def choose_offer(lead: dict, tiers: dict, budget_known: float | None, p: Params) -> dict | None:
    opts = options_for(lead, tiers)
    if not opts:
        return None
    budget = budget_known if budget_known is not None else lead["crm_budget"] * p.budget_safety
    for o in opts:                      # en pahalıdan ucuza
        if o["price"] <= budget:
            return o
    return opts[-1] if p.offer_if_over_budget else None
