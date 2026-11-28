"""Kayıp analizi — her turda kaybettiğimiz yüzdenin NEDEN kaybedildiğinin dökümü.

Huni: müşteri → temas edilebilir → teklif → satış. Her kayıp tek bir ANA nedene atanır (öncelik sırasıyla),
ve "agent kontrol edebilir mi?" diye ikiye ayrılır:
  KONTROL DIŞI (kural/fiyat gerçeği): bütçe yetmiyor, garanti istiyor (veremeyiz), indirim/pazarlık (yeni teklif yasak),
                                      opt-out / izin yok, müşteri zaman aşımı (teknik)
  KONTROL EDİLEBİLİR (konuşma/teklif kalitesi): seyahat değeri ikna, oturum/kapsam bilgisi, matchmaking erişimi,
                                      bilet uygunluğu, kimlerle tanışma, toplam fiyat/ücret, iade, Showcase, belirsiz
  python -m learn.loss_report runs/cycles/cycle_10*.json
"""
from __future__ import annotations

import json
import sys
from collections import Counter

from learn.cycle import offer_reply
from learn.reflect import label_rule

PRIORITY = ["budget_exceeded", "discount_wanted", "guarantee_wanted", "travel_cost_worth", "session_access",
            "matchmaking_access", "tier_fit", "meet_target_people", "total_price_fees", "refund_flexibility",
            "showcase_presenting", "other"]
UNCONTROLLABLE = {"budget_exceeded", "discount_wanted", "guarantee_wanted"}
TR = {"budget_exceeded": "bütçe yetmiyor", "discount_wanted": "indirim/pazarlık", "guarantee_wanted": "garanti istiyor",
      "travel_cost_worth": "seyahat masrafına değer mi", "session_access": "oturum/kapsam bilgisi",
      "matchmaking_access": "matchmaking erişimi", "tier_fit": "bilet uygunluğu", "meet_target_people": "kimlerle tanışacak",
      "total_price_fees": "toplam fiyat/ücret", "refund_flexibility": "iade esnekliği", "showcase_presenting": "Showcase sunumu",
      "other": "belirsiz/diğer", "timeout": "müşteri zaman aşımı (teknik)"}


def main_reason(reply: str) -> str:
    if not reply or "bir düşüneyim" in reply:
        return "timeout"
    labels = set(label_rule(reply))
    return next(p for p in PRIORITY if p in labels)


def analyze(path: str) -> dict:
    d = json.load(open(path))
    n = len(d)
    contact = [x for x in d if x["outcome"] not in ("opt_out",) and x["offer"] is not None or x["outcome"] == "declined"]
    offers = [x for x in d if x["offer"]]
    sales = [x for x in offers if x["accepted"]]
    lost = [x for x in offers if not x["accepted"]]
    reasons = Counter(main_reason(offer_reply([tuple(t) for t in x["turns"]])) for x in lost)
    no_offer = Counter(x["outcome"] for x in d if not x["offer"])
    return {"n": n, "offers": len(offers), "sales": len(sales), "lost": len(lost), "reasons": reasons, "no_offer": no_offer}


def report(paths: list[str]) -> str:
    rows = [(p.split("_")[-1].split(".")[0], analyze(p)) for p in paths]
    allr = Counter()
    for _, a in rows:
        allr.update(a["reasons"])
    keys = [k for k, _ in allr.most_common()]
    head = "| neden | kontrol | " + " | ".join(f"tur {s}" for s, _ in rows) + " | ORTALAMA |"
    out = ["## Kaybedilen tekliflerin dökümü (teklif sayısına oranla, %)", "", head,
           "|" + "---|" * (len(rows) + 3)]
    for k in keys:
        cells = []
        tot = 0.0
        for _, a in rows:
            v = 100 * a["reasons"].get(k, 0) / max(1, a["offers"])
            tot += v
            cells.append(f"{v:.1f}")
        ctrl = "✗ dışı" if k in UNCONTROLLABLE or k == "timeout" else "✓ bizde"
        out.append(f"| {TR.get(k, k)} | {ctrl} | " + " | ".join(cells) + f" | **{tot / len(rows):.1f}** |")
    sat = [100 * a["sales"] / max(1, a["offers"]) for _, a in rows]
    out.append(f"| **SATIŞ** | | " + " | ".join(f"**{v:.1f}**" for v in sat) + f" | **{sum(sat) / len(sat):.1f}** |")
    unc = sum(sum(a["reasons"].get(k, 0) for k in UNCONTROLLABLE | {"timeout"}) / max(1, a["offers"]) for _, a in rows) / len(rows)
    ctl = sum(sum(v for k, v in a["reasons"].items() if k not in UNCONTROLLABLE and k != "timeout") / max(1, a["offers"])
              for _, a in rows) / len(rows)
    out += ["", f"**Kayıp özeti (ortalama, tekliflerin %'si):** kontrol dışı %{100 * unc:.1f} · kontrol edilebilir "
                f"%{100 * ctl:.1f} → teorik tavan (kontrol edilebilirin tamamı kazanılırsa) satış ≈ "
                f"%{sum(sat) / len(sat) + 100 * ctl:.1f}"]
    return "\n".join(out)


if __name__ == "__main__":
    print(report(sys.argv[1:]))
