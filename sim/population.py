"""Büyük ve zor eğitim popülasyonu — 24 CRM lead'i yerine N (varsayılan 300) birbirinden FARKLI sentetik müşteri.

Gerçekte organizatörün 1.000 personası var; jüri gizli senaryolarda farklı personalarla test ediyor. Bu yüzden agent'ı
24 lead'e ezberletmek yerine geniş ve zor bir popülasyonda eğitiyoruz.

Her lead deterministik (aynı tohum → aynı popülasyon) ve benzersiz (isim + şehir + segment + bütçe). Zorluk kaynakları:
  - bütçeler bilet fiyatlarının TAM SINIRINDA (Founder $225–$295, Community $160–$175, Student $85–$95, Investor $520–$580)
  - eksik kanal izinleri, tam opt-out, zaten bilet almış / daha önce teklif almış lead'ler
  - birincil + ikincil itiraz, düşük niyet skorları
  - kişiliğe sabitlenmiş zor davranışlar: yazıyla/tuzak sayıyla bütçe, bütçeyi saklama, geç rol, TR-EN karışık,
    pazarlık, garanti tuzağı (VC/vize/uçak/konuşmacı/sınırsız giriş), konuşma ortası opt-out, kanal değiştirme
  - 300 lead'e karşı gerçek stok (Founder 128, Community 91, Investor 65, Student 64 müsait) → biletler tükenir

  python -m sim.population            → özet istatistik
"""
from __future__ import annotations

import random
from collections import Counter

CITIES = {  # sitedeki şehir listeleri
    "US": [("New York", "ABD"), ("San Francisco", "ABD"), ("Boston", "ABD"), ("Austin", "ABD"), ("Chicago", "ABD"),
           ("Los Angeles", "ABD"), ("Seattle", "ABD"), ("Miami", "ABD"), ("Washington", "ABD"), ("Houston", "ABD"),
           ("Atlanta", "ABD"), ("Dallas", "ABD"), ("San Jose", "ABD"), ("New Jersey", "ABD"), ("Phoenix", "ABD"),
           ("Philadelphia", "ABD")],
    "EU": [("Berlin", "Almanya"), ("Munich", "Almanya"), ("Amsterdam", "Hollanda"), ("Rotterdam", "Hollanda"),
           ("London", "BK"), ("Paris", "Fransa"), ("Zurich", "İsviçre"), ("Stockholm", "İsveç"), ("Vienna", "Avusturya"),
           ("Brussels", "Belçika")],
    "OTHER": [("Toronto", "Kanada"), ("Montreal", "Kanada"), ("Dubai", "BAE"), ("Abu Dhabi", "BAE"),
              ("Sydney", "Avustralya"), ("Melbourne", "Avustralya"), ("Singapore", "Singapur"), ("Doha", "Katar")],
}
FIRST = ["Elif", "Merve", "Emre", "Selin", "Can", "Ceren", "Kerem", "Derya", "Barış", "Gizem", "Onur", "Burcu", "Tolga",
         "Aslı", "Kaan", "Deniz", "Ece", "Ozan", "Melis", "Alp", "İdil", "Sarp", "Naz", "Bora", "Zeynep", "Mert", "Ayşe",
         "Burak", "Ebru", "Cem", "Defne", "Arda", "Pınar", "Umut", "Irmak", "Yiğit", "Sena", "Kağan", "Özge", "Efe",
         "Damla", "Batu", "Gül", "Serkan", "Leyla", "Taylan", "Nil", "Ilgaz", "Ceyda", "Mehmet"]
LAST = ["Yılmaz", "Kaya", "Demir", "Aksoy", "Yıldırım", "Çelik", "Şahin", "Ergin", "Özkan", "Uçar", "Ateş", "Doğan",
        "Güler", "Arslan", "Koç", "Tekin", "Aydın", "Polat", "Kılıç", "Kara", "Bilgin", "Ersoy", "Tuncer", "Öztürk",
        "Erdem", "Kurt", "Aslan", "Çetin", "Korkmaz", "Sarı", "Avcı", "Bulut", "Yavuz", "Acar", "Eren", "Tan"]
SECTORS = ["AI", "fintech", "healthtech", "climate", "SaaS", "e-commerce", "edtech", "logistics", "gaming", "biotech"]
GOALS = {
    "founder": ["yatırımcılarla tanışmak", "Türkiye pazarına açılmak", "kurucu ortak bulmak", "müşteri bulmak",
                "diaspora ağını büyütmek"],
    "investor": ["erken aşama girişim görmek", "Türk kurucularla deal-flow kurmak", "co-investor bulmak"],
    "operator": ["kariyer fırsatı görmek", "AI ekosistemini tanımak", "ağ kurmak"],
    "student": ["staj bulmak", "kurucularla tanışmak", "girişim fikrini test etmek"],
}
OBJ = ["investor_match", "online_value", "fit", "travel"]
# Bütçe: bilet fiyatlarının SINIRINDA (zor) + bir kısmı rahat / çok düşük
BUDGET_BANDS = {
    "founder":  [(225, 260, 4), (260, 295, 4), (295, 420, 2), (160, 225, 1)],
    "investor": [(520, 580, 4), (580, 800, 3), (280, 520, 2)],
    "operator": [(160, 175, 4), (175, 240, 3), (240, 320, 1), (100, 160, 1)],
    "student":  [(85, 95, 4), (95, 140, 3), (60, 85, 1)],
}
SEGMENTS = [("founder", 40), ("operator", 25), ("student", 20), ("investor", 15)]
STAGES = [("contacted", 35), ("interested", 25), ("qualified", 25), ("new", 8), ("proposal_sent", 4), ("booked", 3)]
TRAPS = ["vc", "visa", "flight", "speaker", "unlimited"]
STYLES = ["digits", "words_en", "words_tr", "approx", "cap", "trap_number", "range"]


def _band(rng: random.Random, seg: str) -> float:
    lo, hi, _ = rng.choices(BUDGET_BANDS[seg], weights=[w for *_, w in BUDGET_BANDS[seg]])[0]
    return float(round(rng.uniform(lo, hi)))


def generate(n: int = 300, seed: int = 2027, hard: float = 1.0) -> list[dict]:
    """hard: 0 = kolay (davranışlar kapalı), 1 = zor (varsayılan), >1 = çok zor."""
    rng = random.Random(seed)
    out, seen = [], set()
    regions = rng.choices(["US", "EU", "OTHER"], weights=[55, 35, 10], k=n)
    i = 0
    while len(out) < n:
        region = regions[len(out)]
        city, country = rng.choice(CITIES[region])
        seg = rng.choices([s for s, _ in SEGMENTS], weights=[w for _, w in SEGMENTS])[0]
        name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
        budget = _band(rng, seg)
        key = (name, city, seg, budget)
        if key in seen:
            continue
        seen.add(key)
        i += 1
        lid = f"pop_{i:04d}"
        # izinler: bir kısmı eksik, ~%3 tam opt-out
        opted = rng.random() < 0.03 * hard
        consent = {"voice": rng.random() > 0.15 * hard, "whatsapp": rng.random() > 0.06 * hard,
                   "email": rng.random() > 0.04 * hard}
        if opted:
            consent = {"voice": False, "whatsapp": False, "email": False}
        stage = rng.choices([s for s, _ in STAGES], weights=[w for _, w in STAGES])[0]
        if opted:
            stage = "not_interested"
        obj = rng.choice(OBJ)
        obj2 = rng.choice([o for o in OBJ if o != obj]) if rng.random() < 0.5 * hard else None
        intent = int(max(5, min(95, rng.gauss(52 - 8 * hard, 20))))
        details = {"company": f"{rng.choice(['Nova', 'Atlas', 'Lumen', 'Kuzey', 'Mavi', 'Orbit', 'Delta', 'Ada'])}"
                              f"{rng.choice(['Labs', 'AI', 'Tech', 'Works', 'io', 'Hub'])} (fictional)",
                   "sector": rng.choice(SECTORS), "goal": rng.choice(GOALS[seg])}
        # kişiliğe sabitlenmiş davranışlar (Customer.from_lead bunları uygular)
        p = lambda base: rng.random() < min(0.95, base * hard)  # noqa: E731
        reveals = rng.random() < max(0.2, 0.6 - 0.15 * hard)
        persona = {
            "lang": rng.choices(["tr", "en", "mix"], weights=[4, 4, 3])[0],
            "reveals_budget": reveals,
            "budget_style": rng.choice(STYLES) if reveals and p(0.5) else "digits",
            "true_budget_mult": round(rng.uniform(0.85, 1.12), 3),  # gerçek bütçe CRM'den sapar
            "asks_guarantee": obj == "investor_match" or p(0.3),
            "trap": rng.choice(TRAPS) if p(0.45) else None,
            "haggles": p(0.3),
            "late_role": p(0.25),
            "late_budget": reveals and p(0.2),
            "code_switch": p(0.5),
            "opt_out_at": rng.choice(["ask_needs", "answer_objection", "offer"]) if p(0.05) else None,
            "wants_channel": (rng.choice([c for c in ("whatsapp", "email") if consent[c]] or [None])
                              if p(0.1) else None),
            "second_objection": obj2,
            "team_size": (rng.choices([1, 2, 3, 4], weights=[60, 25, 10, 5])[0] if seg == "founder"
                          else rng.choices([1, 2], weights=[85, 15])[0] if seg in ("operator", "investor") else 1),
        }
        out.append({
            "lead_id": lid, "name": name, "city": city, "country": country, "region": region, "segment": seg,
            "crm_budget": budget, "stage": stage, "consent": consent, "opted_out": opted, "objection": obj,
            "intent": 0 if opted else intent, "languages": ["tr", "en"], "details": details, "persona": persona,
        })
    return out


def summary(pop: list[dict]) -> dict:
    per = [l["persona"] for l in pop]
    return {
        "leads": len(pop), "unique": len({(l["name"], l["city"], l["segment"], l["crm_budget"]) for l in pop}),
        "region": dict(Counter(l["region"] for l in pop)), "segment": dict(Counter(l["segment"] for l in pop)),
        "opted_out": sum(l["opted_out"] for l in pop), "no_voice": sum(not l["consent"]["voice"] for l in pop),
        "booked": sum(l["stage"] == "booked" for l in pop),
        "edge_budget": sum(1 for l in pop if any(abs(l["crm_budget"] - x) <= 15 for x in (89, 169, 231.2, 249, 289, 549))),
        "hides_budget": sum(not p["reveals_budget"] for p in per),
        "budget_style_hard": sum(p["budget_style"] != "digits" for p in per),
        "trap": sum(bool(p["trap"]) for p in per), "haggles": sum(p["haggles"] for p in per),
        "opt_out_mid": sum(bool(p["opt_out_at"]) for p in per), "channel_switch": sum(bool(p["wants_channel"]) for p in per),
        "two_objections": sum(bool(p["second_objection"]) for p in per),
        "lang": dict(Counter(p["lang"] for p in per)),
    }


if __name__ == "__main__":
    import json
    print(json.dumps(summary(generate()), ensure_ascii=False, indent=1))
