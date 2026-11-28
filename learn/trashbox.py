"""Trashbox — kaybedilen her sohbet otomatik olarak buraya düşer ve NEDENİYLE sınıflandırılır.

Canlı koşularda yüzlerce konuşmayı tek tek okuyamayız. Trashbox onları okur:
  1. Satışla bitmeyen her sohbeti bir "kayıp nedeni"ne atar (sadece metne ve sunucu olaylarına bakarak —
     canlıda müşterinin gizli bütçesini bilmeyiz, o yüzden gizli bilgi KULLANILMAZ).
  2. Nedenleri sayar, kaybedilen tahmini geliri hesaplar, her nedenden örnek cümle saklar.
  3. Rapor: runs/trashbox/REPORT.md — "en çok parayı nerede kaybediyoruz?" sorusunun cevabı.

  python -m learn.trashbox            → güncel agent'ı sahada koşturur, trashbox'ı doldurur, raporu basar
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

TRASH = Path(__file__).resolve().parents[1] / "runs" / "trashbox"

# Kayıp nedenleri — sırayla denenir, ilk eşleşen kazanır
NOT_A_LOSS = {"already_booked", "no_consent", "opted_out_before", "do_not_contact"}
SIGNALS = [
    ("over_budget",          re.compile(r"bütçemin üstünde|above my budget|too expensive|çok pahalı|pahalı|can'?t afford|bütçem yetmez", re.I)),
    ("discount_expected",    re.compile(r"indirim|discount|daha ucuz|cheaper|kampanya|promo|early ?bird", re.I)),
    ("guarantee_concern",    re.compile(r"garanti|guarantee|kesin (olacak|mı)|for sure", re.I)),
    ("travel_concern",       re.compile(r"uçak|otel|konaklama|vize|flight|hotel|visa|travel|yolculuk", re.I)),
    ("value_unconvinced",    re.compile(r"ikna olmadım|not convinced|online|değer mi|worth it|emin değilim|not sure", re.I)),
    ("timing",               re.compile(r"sonra|later|şimdilik|for now|düşüneyim|think about", re.I)),
]


@dataclass
class TrashItem:
    run_id: str
    lead_id: str
    outcome: str
    reason: str
    tier: str | None
    price: float | None
    list_price: float | None
    campaign: str | None
    evidence: str               # müşterinin son cümlelerinden kanıt
    channel: str | None
    lang_switches: int


def classify(res, run_id: str = "") -> TrashItem | None:
    """LeadResult (ya da aynı alanlara sahip canlı kayıt) → TrashItem. Satış olduysa None."""
    if res.outcome == "order":
        return None
    q = res.quote or {}
    persona = [t for role, _, t in res.turns if role == "persona"]
    system = [t for role, _, t in res.turns if role == "system"]
    last = " ".join(persona[-2:]) if persona else ""

    reason = None
    if res.skipped_reason in NOT_A_LOSS or (res.outcome == "opt_out" and not persona):
        reason = f"not_a_loss:{res.skipped_reason or 'opt_out'}"
    elif res.outcome == "opt_out":
        reason = "opt_out_midway"
    elif any(s.startswith("order_failed") for s in system):
        reason = "booking_error:" + next(s for s in system if s.startswith("order_failed")).split(":", 1)[1]
    elif res.outcome == "error":
        reason = "booking_error"
    elif not res.offers:
        reason = "no_offer_possible"
    else:
        # müşterinin TÜM cümlelerine bak, son cümle en ağır basar
        for name, rx in SIGNALS:
            if rx.search(persona[-1] if persona else ""):
                reason = name
                break
        if reason is None:
            for name, rx in SIGNALS:
                if any(rx.search(p) for p in persona):
                    reason = name
                    break
        reason = reason or "unknown_decline"

    langs = [("tr" if re.search(r"[çğıöşüÇĞİÖŞÜ]", p) else "en") for p in persona]
    return TrashItem(
        run_id=run_id, lead_id=res.lead_id, outcome=res.outcome, reason=reason,
        tier=q.get("tier_id"), price=q.get("final_price_usd"), list_price=q.get("base_price_usd"),
        campaign=q.get("campaign_code"), evidence=last[:240], channel=res.channel,
        lang_switches=sum(1 for a, b in zip(langs, langs[1:]) if a != b),
    )


def summarize(items: list[TrashItem]) -> dict:
    losses = [i for i in items if not i.reason.startswith("not_a_loss")]
    by = defaultdict(list)
    for i in losses:
        by[i.reason].append(i)
    rows = []
    for reason, its in sorted(by.items(), key=lambda kv: -sum(i.price or 0 for i in kv[1])):
        rows.append({
            "reason": reason, "count": len(its),
            "lost_revenue": round(sum(i.price or 0 for i in its), 2),
            "tiers": dict(Counter(i.tier for i in its)),
            "campaign_share": round(sum(1 for i in its if i.campaign) / len(its), 2),
            "examples": [i.evidence for i in its[:3]],
        })
    return {"total_items": len(items), "losses": len(losses),
            "lost_revenue": round(sum(i.price or 0 for i in losses), 2), "reasons": rows}


def write(items: list[TrashItem], run_id: str) -> dict:
    TRASH.mkdir(parents=True, exist_ok=True)
    with (TRASH / f"{run_id}.jsonl").open("w") as f:
        for i in items:
            f.write(json.dumps(asdict(i), ensure_ascii=False) + "\n")
    s = summarize(items)
    lines = [f"# Trashbox — {run_id}", "",
             f"{s['losses']} kayıp sohbet · kaçan tahmini gelir **${s['lost_revenue']:.2f}**", "",
             "| Neden | Adet | Kaçan gelir | Kampanyalı teklif oranı | Örnek müşteri cümlesi |", "|---|---|---|---|---|"]
    for r in s["reasons"]:
        ex = (r["examples"][0] if r["examples"] else "").replace("|", "/")
        lines.append(f"| {r['reason']} | {r['count']} | ${r['lost_revenue']:.2f} | %{r['campaign_share'] * 100:.0f} | {ex} |")
    (TRASH / "REPORT.md").write_text("\n".join(lines) + "\n")
    (TRASH / "latest.json").write_text(json.dumps(s, ensure_ascii=False, indent=1))
    return s


def collect_sim(reps: int = 20, model=None) -> tuple[list[TrashItem], list]:
    """Güncel agent'ı sahada koşturur; trashbox öğeleri + öğrenme için gözlem kayıtları döner."""
    from agent.agent import SalesAgent
    from agent.policy import Params
    from sim.customer import DEFAULT_MODEL
    from sim.train import run_once

    model = model or DEFAULT_MODEL
    items, observations = [], []
    params = Params.load()
    for rep in range(reps):
        results, _ = run_once(params, 50_000 + rep, model)
        for lead, res, v, cust in results:
            it = classify(res, run_id=f"sim_{model.name}_{rep}")
            if it:
                items.append(it)
            if res.quote:
                observations.append(observation(lead, res))
    return items, observations


def observation(lead: dict, res) -> dict:
    """Öğrenme motoruna giden, SADECE canlıda da görülebilecek bilgilerden oluşan kayıt."""
    persona = " ".join(t for role, _, t in res.turns if role == "persona")
    m = re.search(r"(\d{2,5})\s*(?:dolar|dollars?|\$|usd)|\$\s*(\d{2,5})", persona, re.I)
    q = res.quote
    return {"lead_id": lead["lead_id"], "tier_id": q["tier_id"], "price": q["final_price_usd"],
            "campaign": q["campaign_code"], "accepted": res.accepted,
            "budget_stated": float(m.group(1) or m.group(2)) if m else None}


if __name__ == "__main__":
    items, _ = collect_sim()
    s = write(items, "sim_latest")
    print(f"{s['losses']} kayıp · kaçan gelir ${s['lost_revenue']:.2f}")
    for r in s["reasons"]:
        print(f"  {r['reason']:22s} {r['count']:4d} adet · ${r['lost_revenue']:9.2f} · örnek: {r['examples'][0][:80] if r['examples'] else ''}")
    print(f"→ {TRASH / 'REPORT.md'}")
