"""CRM "Eğitim: önce / sonra" paneli için eğitim turu özeti.

Kaynak: runs/cycles/cycle_*.md (learn/cycle.py raporları; runs/ gitignore'da, repoya girmez).
Bu betik raporlardan yalnız sayıları çıkarıp web/training.json'a yazar (müşteri cümleleri alınmaz);
build.py bu küçük dosyayı okur.

  python -m web.training /path/to/runs      # → web/training.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

OUT = Path(__file__).with_name("training.json")

# Her turdan SONRA ne düzeltildi (git log'daki commit'lerden özet; bir sonraki tur bu düzeltmelerle koştu)
NOTES = {
    "101": "Kanal değişimi ve sipariş onayı gerçekten gönderiliyor; müşteriye 'demo sipariş' denmiyor; grup teklifi yalnız kişi başı fiyat bütçeye sığarsa",
    "102": "Claude yazıcı (sohbet başına oturum); teklif dışı satın alma sorusu yasak (ikinci teklif riski)",
    "103": "Evet algılayıcı v3: 'kabul edemem', alıntılanmış 'evet' gibi olumsuzlar artık evet sayılmıyor (bu turdaki 1 yanlış evet kapatıldı)",
    "104": "Müşterinin istisnaları onaylaması ('uçak dahil değil, anladım') ret sayılmıyor: kaçan evet 107 → 71",
    "105": "Kayıp analizi; bütçe bilinmiyorsa rakamsız tercih sorusu; Türkçe şart ekleri ('-ırsanız') evet sayılmıyor",
    "106": "Evet algılayıcı: nezaket şartları ve ekip bileti lojistiği",
    "107": "Tercih sorusu kaldırıldı (müşteri sabırsızlanıyordu); teklif öncesi 'ilgilenmiyorum' → kibar kapanış",
    "110": "Yatırımcı erişimi gerçeği (Lounge yalnız Investor Pass); 'tek kişilik bilet' netliği; zayıf 'ilerleyeceğim' evet sayılmıyor",
    "111": "Teklif metnine iade kuralı; Gemini müşterisinin bulduğu açık: 'vazgeçiyorum' sonrası konuşma sürmüyor",
    "112": "Kaçan evetler: 'ama … benim için yeterli', cümle ortasında 'Evet, alıyorum.'",
    "113": "Saha: bütçe üstü teklifte müşteri modeli tutarlı (4 sahte 'yanlış evet' giderildi)",
    "1000": "SAHA HATASI bulundu: zaman aşımından sonra müşteri cevapları kayıyordu, tekliflerin %27'si müşteriye hiç ulaşmıyordu. Düzeltildi; 115. turdan itibaren ölçüm bu düzeltmeyle yapıldı.",
    "115": "Evet algılayıcı: 'ekip arkadaşım için de değerlendireceğim' kabulü bozmuyor",
    "116": "Evet algılayıcı: alıntı sonrası ';', 'net cevabınız için teşekkürler'",
}
# Eşleştirilmiş A/B kolları (aynı tohum, aynı 250 müşteri)
AB = {
    "108": {"title": "Şablon metin mi, LLM yazıcı mı?", "arms": {"sablon": "Şablon", "yazici": "LLM yazıcı"}},
    "109": {"title": "Ana yönlendirici (5 ilgi seviyesi) mi, tek strateji mi?", "arms": {"router": "Yönlendirici", "tek": "Tek strateji"}},
}

_H = re.compile(r"seed=(\d+) · (\d+) görülmemiş müşteri")
_V = re.compile(r"KURAL İHLALİ: (\d+)")
_FY = re.compile(r"YANLIŞ EVET: (\d+)")
_MY = re.compile(r"KAÇAN EVET: (\d+)")
_S = re.compile(r"teklif (\d+) · satış (\d+) \(\*\*%([\d.]+)\*\*\) · lead dönüşümü %([\d.]+) · gelir \*\*\$([\d,]+)\*\*")


def parse(md: Path) -> dict | None:
    t = md.read_text(encoding="utf-8")
    h, s = _H.search(t), _S.search(t)
    if not (h and s):
        return None
    return {
        "seed": h.group(1), "n": int(h.group(2)), "violations": int(_V.search(t).group(1)),
        "false_yes": int(_FY.search(t).group(1)), "missed_yes": int(_MY.search(t).group(1)),
        "offers": int(s.group(1)), "sales": int(s.group(2)), "close_rate": float(s.group(3)) / 100,
        "conversion": float(s.group(4)) / 100, "revenue": float(s.group(5).replace(",", "")),
    }


def extract(runs: Path) -> dict:
    rounds, ab, big = [], {}, None
    for md in sorted((runs / "cycles").glob("cycle_*.md")):
        r = parse(md)
        if not r:
            continue
        tag = md.stem.removeprefix("cycle_")
        if "_" in tag and tag.split("_")[0] in AB:
            seed, arm = tag.split("_", 1)
            ab.setdefault(seed, {**AB[seed], "seed": seed, "results": []})
            ab[seed]["results"].append({"arm": AB[seed]["arms"].get(arm, arm), **r})
        elif tag.startswith("1000"):
            big = {**r, "note": NOTES.get("1000")}
        elif tag.isdigit():
            rounds.append({"round": tag, **r, "note": NOTES.get(tag)})
    rounds.sort(key=lambda x: int(x["round"]))
    return {"source": "learn/cycle.py · her tur hiç görülmemiş LLM müşterileri (Claude), zorlayıcı davranışlarla",
            "rounds": rounds, "ab": list(ab.values()), "validation_1000": big}


if __name__ == "__main__":
    runs = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "runs")
    data = extract(runs)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    r = data["rounds"]
    print(f"{OUT} · {len(r)} tur ({r[0]['round']}→{r[-1]['round']}) · A/B {len(data['ab'])} · 1000'lik {'var' if data['validation_1000'] else 'yok'}")
