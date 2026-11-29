"""Kayıplardan öğrenen oyun kitabı (playbook) — dönüşümü konuşma içeriğinden artıran öğrenme döngüsü.

Neden: lojistik kabul modeli sadece FİYATI öğrenir. Gerçekçi (LLM) müşterilerin retlerinin çoğu fiyattan değil,
teklif anında söyledikleri ve daha önce hiç cevaplanmamış bir KAYGIDAN geliyor ("matchmaking'e seçilmezsem?",
"potansiyel müşterilerle nasıl tanışırım?"). "Hayır" sonrası konuşma bittiği için bu kaygılar TEKLİFTEN ÖNCE,
müşteri sormadan cevaplanmalı.

Algoritma (yansıtma / reflection + frekans tabanlı politika):
  1. Kaybedilen sohbetler → LLM analist (Codex) her reddin ASIL kaygısını etiketler.
  2. Analist kaygıyı SADECE bilgi bankasındaki kimlikli gerçeklere bağlar (agent/kb.py FACT_CATALOG). Metni kod
     birleştirir → uydurma bilgi, fiyat ya da garanti üretmek imkânsız.
  3. Kaygılar segment bazında sayılır → her segment için en sık kaygılar (frekans = önem).
  4. agent/playbook.json'a yazılır. Agent teklif öncesi segmentinin en sık kaygılarını proaktif cevaplar; müşteri bir
     kaygıyı söylerse tetikleyici kelimelerle tepkisel cevaplar.
  5. Kapı (learn/gate.py): 35/35 senaryo + 0 ihlal + GÖRÜLMEMİŞ müşterilerde dönüşüm artışı → kabul, yoksa ret.

  python -m learn.reflect runs/llm_pop60.json [runs/llm_*.json ...]
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from agent import kb

PLAYBOOK = Path(__file__).resolve().parents[1] / "agent" / "playbook.json"
_OFFER_Q = re.compile(r"almak ister misiniz|would you like to get it", re.I)
# Kapalı kaygı sınıflandırması → aynı kaygı hep aynı etiketle sayılır (frekans = öğrenme sinyali)
TAXONOMY = {
    "matchmaking_access": "bu bilette matchmaking başvurusu var mı / seçilmezsem ne olur / sonuç ne zaman",
    "meet_target_people": "potansiyel müşteri, iş ortağı, kurucu ortak, yatırımcı veya belirli kişilerle tanışma imkânı",
    "session_access": "hangi oturumlara/AI programına/networking'e girebilirim, program içeriği",
    "tier_fit": "hangi bilet bana uygun, biletler arası fark, uygunluk (yatırımcı/öğrenci/operatör)",
    "total_price_fees": "vergi/ücret dahil toplam fiyat, para birimi",
    "travel_cost_worth": "uçak/otel masrafına değer mi, seyahat",
    "guarantee_wanted": "garanti istiyor (görüşme, yatırım, vize)",
    "showcase_presenting": "Showcase'de sunum/stand yapma",
    "refund_flexibility": "iade/iptal esnekliği",
    "budget_exceeded": "fiyat bütçeyi aşıyor (cevaplanamaz)",
    "discount_wanted": "indirim/pazarlık istiyor (yeni teklif yasak → cevaplanamaz)",
    "other": "diğer",
}
NOT_ADDRESSABLE = {"budget_exceeded", "discount_wanted"}

# Kural tabanlı etiketleyici (LLM analist yoksa/yanıt vermezse) — kaygı → (kalıp, onaylı gerçekler)
RULES = {
    "matchmaking_access": (r"matchmaking|eşleş|başvur|selected|seçil|apply|application", ["match:<bilet>", "faq:apply_before"]),
    "meet_target_people": (r"müşteri|iş ortağ|kurucu ortak|co-?founder|partner|customers?|clients?|tanış|meet|"
                           r"kimler(in)? gel|who (will|is) (attend|com)|hangi yatırımcı|which investors|early-stage|"
                           r"co-?investor|deal|iş birliği|collaborat", ["value_networking", "faq:who_attends"]),
    "session_access": (r"oturum|session|program|agenda|ai &|ai ve|ai oturum|roundtable|lounge|networking etkinlik",
                       ["sessions:<bilet>", "faq:investor_access", "value_ai"]),
    "tier_fit": (r"uygun mu|uygunluğ|eligib|fit for|which pass|hangi bilet|fark|differen|founder pass.?(in|e)? ",
                 ["cover:<bilet>"]),
    "total_price_fees": (r"vergi|tax|fee|ücret(ler)? dahil|toplam (fiyat|tutar)|total|\busd\b|\bcad\b|para birim|currency",
                         ["faq:total_price", "faq:currency"]),
    "travel_cost_worth": (r"uçak|uçuş|otel|flight|hotel|seyahat|travel|trip|yolculuk|fly", ["faq:travel", "value_networking"]),
    "guarantee_wanted": (r"garanti|guarantee|kesin(leş)?|confirmed meeting|for sure", ["faq:guarantee", "match:<bilet>"]),
    "showcase_presenting": (r"showcase.{0,40}(sun|present|pitch|stand)|(sun|present|pitch).{0,40}showcase", ["showcase"]),
    "refund_flexibility": (r"iade|refund|iptal|cancel", ["refund_reassure", "faq:refund"]),
    "budget_exceeded": (r"bütçe\w* (aş|üst|üzerinde|dışında|uygun değil|yetmiyor|kaldırmıyor)|(benim|bizim) için fazla|"
                        r"over (my|our) budget|above (what|my|our)|too high|yüksek|pahalı|expensive|"
                        r"can'?t afford|more than (i|we)", []),
    "discount_wanted": (r"indirim|discount|promo|cheaper|daha ucuz|kampanya", []),
}


def label_rule(text: str) -> list[str]:
    low = text.lower()
    return [k for k, (rx, _f) in RULES.items() if re.search(rx, low)] or ["other"]


def analyze_rules(items: list[dict]) -> list[dict]:
    rows = []
    for it in items:
        for con in label_rule(it["reply"]):
            rx, facts = RULES.get(con, ("", []))
            trig = sorted({m.group(0).strip()[:40] for m in re.finditer(rx, it["reply"].lower())}) if rx else []
            rows.append({**it, "concern": con, "triggers": trig[:6], "facts": facts,
                         "addressable": bool(facts) and con not in NOT_ADDRESSABLE})
    return rows


def _segments() -> dict:
    from sim.population import generate
    from sim.seed import LEADS
    seg = {l["lead_id"]: l["segment"] for l in LEADS}
    for sd in (2027, 4242):
        seg.update({l["lead_id"]: l["segment"] for l in generate(300, seed=sd)})
    return seg


def lost_items(paths: list[str]) -> list[dict]:
    out, SEG = [], _segments()
    for p in paths:
        for x in json.loads(Path(p).read_text()):
            if not x.get("offer") or x.get("accepted"):
                continue
            turns = x["turns"]
            i = next((k for k, t in enumerate(turns) if t[0] == "agent" and _OFFER_Q.search(t[2])), None)
            if i is None or i + 1 >= len(turns):
                continue
            cust = [t[2] for t in turns[:i] if t[0] == "persona"]
            out.append({"lead": x["lead"], "segment": x.get("segment") or SEG.get(x["lead"], "?"), "tier": x["offer"]["tier"],
                        "reply": turns[i + 1][2][:500], "earlier": " | ".join(c[:160] for c in cust[-3:])})
    return out


def _codex(prompt: str) -> str:
    try:
        return subprocess.run(["codex", "exec", "--skip-git-repo-check", "-c", "model_reasoning_effort=low", prompt],
                              capture_output=True, text=True, timeout=240, cwd="/tmp").stdout
    except Exception:
        return ""


def analyze(batch: list[dict]) -> list[dict]:
    catalog = "\n".join(f"- {k}: {v}" for k, v in kb.FACT_CATALOG.items())
    items = "\n".join(f"[{n}] segment={it['segment']} bilet={it['tier']}\n  önceki müşteri sözleri: {it['earlier']}\n"
                      f"  TEKLİFE CEVAP (ret): {it['reply']}" for n, it in enumerate(batch))
    prompt = (
        "Bir bilet satış agent'ının kaybettiği sohbetleri analiz ediyorsun. Her ret için müşterinin ASIL kaygısını çıkar.\n"
        "KAYGI ETİKETLERİ (sadece bunlardan birini seç):\n" + "\n".join(f"- {k}: {v}" for k, v in TAXONOMY.items()) + "\n"
        "Kaygıyı SADECE aşağıdaki onaylı gerçek kimlikleriyle cevaplayabilirsin (yeni bilgi UYDURMA). <bilet> yerine "
        "teklif edilen bileti kastediyoruz, kimliği aynen yaz (örn. 'match:<bilet>').\n"
        f"ONAYLI GERÇEKLER:\n{catalog}\n\nRETLER:\n{items}\n\n"
        "Her ret için şu JSON'u üret, hepsini bir JSON dizisinde ver, başka hiçbir şey yazma:\n"
        '{"i": <numara>, "concern": "<SADECE şu etiketlerden biri: ' + ", ".join(TAXONOMY) + '>", '
        '"triggers": ["<müşterinin bu kaygıyı dile getirirken kullandığı 2-5 kısa anahtar kelime/ifade, TR ve EN>"], '
        '"facts": ["<bu kaygıyı dürüstçe karşılayan 1-3 gerçek kimliği>"], '
        '"addressable": <true: onaylı gerçeklerle karşılanabilir; false: bütçe gerçekten yetmiyor ya da kayıtta '
        'olmayan bilgi istiyor>}'
    )
    out = _codex(prompt)
    m = re.search(r"\[.*\]", out, re.S)
    try:
        rows = json.loads(m.group(0)) if m else []
    except Exception:
        rows = []
    res = []
    for r in rows:
        try:
            it = batch[int(r["i"])]
        except Exception:
            continue
        con = re.sub(r"[^a-z0-9_]", "", str(r.get("concern", "")).lower())
        con = con if con in TAXONOMY else "other"
        res.append({**it, "concern": con,
                    "triggers": [str(t)[:40] for t in (r.get("triggers") or [])][:6],
                    "facts": [str(f) for f in (r.get("facts") or [])][:3],
                    "addressable": bool(r.get("addressable")) and con not in NOT_ADDRESSABLE})
    return res


def build_playbook(rows: list[dict]) -> dict:
    valid = set(kb.fact_ids("pass_founder")) | {"cover:<bilet>", "match:<bilet>", "sessions:<bilet>"}
    by = defaultdict(lambda: {"count": 0, "segments": Counter(), "facts": Counter(), "triggers": Counter(),
                              "addressable": 0, "examples": []})
    for r in rows:
        c = by[r["concern"]]
        c["count"] += 1
        c["segments"][r["segment"]] += 1
        c["addressable"] += r["addressable"]
        for f in r["facts"]:
            f = re.sub(r":pass_\w+", ":<bilet>", f)
            if f in valid:                      # sadece onaylı kimlikler
                c["facts"][f] += 1
        for t in r["triggers"]:
            t = t.strip().lower()
            if 3 <= len(t) <= 40 and not re.search(r"\d", t):   # rakam içeren tetikleyici yok
                c["triggers"][t] += 1
        if len(c["examples"]) < 3:
            c["examples"].append(r["reply"][:160])
    concerns = []
    for name, c in sorted(by.items(), key=lambda kv: -kv[1]["count"]):
        facts = [f for f, _ in c["facts"].most_common(2)]
        if not facts or c["addressable"] / c["count"] < 0.5:
            continue                            # cevaplanamayan kaygı (ör. bütçe yetmiyor) → oyun kitabına girmez
        concerns.append({"concern": name, "count": c["count"], "segments": dict(c["segments"]), "facts": facts,
                         "triggers": [t for t, _ in c["triggers"].most_common(8)],
                         "pattern": RULES[name][0] if name in RULES else None, "examples": c["examples"]})
    seg_top = {}
    for seg in ("founder", "investor", "operator", "student"):
        ranked = sorted(concerns, key=lambda c: -c["segments"].get(seg, 0))
        seg_top[seg] = [c["concern"] for c in ranked if c["segments"].get(seg, 0) > 0][:2]
    return {"version": 1, "source_conversations": len(rows), "concerns": concerns, "proactive_by_segment": seg_top}


def main(paths: list[str]) -> None:
    items = lost_items(paths)
    print(f"{len(items)} kayıp sohbet analiz ediliyor (LLM analist)…")
    use_llm = "--llm" in sys.argv
    rows = []
    if use_llm:
        batches = [items[i:i + 12] for i in range(0, len(items), 12)]
        with ThreadPoolExecutor(4) as ex:
            rows = [r for part in ex.map(analyze, batches) for r in part]
    if not rows:
        print("  kural tabanlı etiketleyici kullanılıyor" + (" (LLM analist yanıt vermedi)" if use_llm else ""))
        rows = analyze_rules(items)
    pb = build_playbook(rows)
    PLAYBOOK.write_text(json.dumps(pb, ensure_ascii=False, indent=1))
    print(f"etiketlenen: {len(rows)} · oyun kitabına giren kaygı: {len(pb['concerns'])}")
    for c in pb["concerns"][:10]:
        print(f"  {c['concern']:32s} {c['count']:3d} · {c['segments']} · gerçekler {c['facts']} · tetik {c['triggers'][:4]}")
    print("proaktif (segment → kaygılar):", pb["proactive_by_segment"])
    print(f"→ {PLAYBOOK}")


if __name__ == "__main__":
    main([a for a in sys.argv[1:] if not a.startswith("--")] or ["runs/llm_pop60.json"])
