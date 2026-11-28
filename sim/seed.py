"""Eğitim sahasının başlangıç verisi — hackathon.girisimciler.co'dan (28 Kas 2026) alındı.

Canlı API'den gerçek cevap gelince (docs/api/live_samples/) buradaki değerler onlara göre düzeltilir.
tier_id'lerden sadece `pass_founder` doğrulandı; diğerleri tahmin (TODO: canlı /tickets ile düzelt).
"""
from __future__ import annotations

TIERS = {
    "pass_student":   {"name": "Student Pass",   "price": 89.0,  "capacity": 120, "available": 64,  "approval": True,  "segments": {"student"}},
    "pass_community": {"name": "Community Pass", "price": 169.0, "capacity": 260, "available": 91,  "approval": False, "segments": {"student", "operator", "founder", "investor"}},
    "pass_founder":   {"name": "Founder Pass",   "price": 289.0, "capacity": 440, "available": 128, "approval": False, "segments": {"founder"}},  # site: aktif girişimci / startup ekibi
    "pass_investor":  {"name": "Investor Pass",  "price": 549.0, "capacity": 180, "available": 65,  "approval": True,  "segments": {"investor"}},
}

# Kampanyalar birleştirilemez. CRM profillerinden: EARLY20 tüm kurucular, USFOUNDER40 sadece ABD'deki kurucular.
CAMPAIGNS = {
    "EARLY20":     {"pct": 0.20, "tiers": {"pass_founder"}, "regions": {"US", "EU", "OTHER"}, "segments": {"founder"}},
    # Sitedeki kampanya sekmesi: USFOUNDER40 = SABİT $40 indirim ($289 → $249), %40 değil. Kod gerekir.
    "USFOUNDER40": {"pct": 0.0, "flat": 40.0, "tiers": {"pass_founder"}, "regions": {"US"},    "segments": {"founder"}},
}



def discount_amount(price: float, campaign: dict) -> float:
    """Kampanyanın indirim tutarı: yüzde ya da sabit."""
    return round(campaign.get("flat", 0.0) or price * campaign.get("pct", 0.0), 2)


NOT_GUARANTEED = [
    "Bire bir yatırımcı görüşmesi", "Yatırım alınması", "Konuşmacıların belirli bir kişiyle görüşmesi",
    "Vize veya seyahat kolaylığı", "Her oturuma sınırsız giriş",
]
EVENT = {
    "name": "Girişimciler Global Connect 2027",
    "dates": "15–16 Mayıs 2027", "city": "İstanbul",
    "themes": ["Founder & Investor Networking", "AI & Technology", "Cross-Border Entrepreneurship", "Startup Showcase"],
    "not_included": ["uçak", "konaklama", "vize"],
}
HOLD_MINUTES = 15

# CRM'deki 24 lead. consent = (ses, whatsapp, e-posta). objection = CRM'deki itiraz etiketi.
# budget = CRM'de görünen bütçe; müşterinin GERÇEK bütçesi sahada bunun etrafında rastgele değişir.
_L = [
    # id,        isim,           şehir,          ülke,        bölge,  segment,    bütçe, aşama,            izinler,           itiraz
    ("lead_014", "Elif Yılmaz",  "New York",     "ABD",       "US",   "founder",  300, "proposal_sent", (1, 1, 1), "investor_match"),
    ("lead_001", "Merve Kaya",   "New York",     "ABD",       "US",   "founder",  350, "qualified",     (1, 1, 1), "online_value"),
    ("lead_002", "Emre Demir",   "Berlin",       "Almanya",   "EU",   "investor", 650, "interested",    (1, 1, 1), "investor_match"),
    ("lead_003", "Selin Aksoy",  "Boston",       "ABD",       "US",   "operator", 220, "contacted",     (1, 1, 1), "fit"),
    ("lead_004", "Can Yıldırım", "Amsterdam",    "Hollanda",  "EU",   "founder",  350, "contacted",     (1, 1, 1), "travel"),
    ("lead_005", "Ceren Çelik",  "London",       "BK",        "EU",   "student",  120, "interested",    (1, 1, 1), "online_value"),
    ("lead_006", "Kerem Şahin",  "Paris",        "Fransa",    "EU",   "founder",  280, "qualified",     (1, 1, 1), "investor_match"),
    ("lead_007", "Derya Ergin",  "Toronto",      "Kanada",    "OTHER","investor", 700, "qualified",     (1, 1, 1), "fit"),
    ("lead_008", "Barış Özkan",  "Zurich",       "İsviçre",   "EU",   "operator", 210, "proposal_sent", (1, 1, 1), "travel"),
    ("lead_009", "Gizem Uçar",   "Munich",       "Almanya",   "EU",   "student",  100, "not_interested",(0, 0, 0), "online_value"),
    ("lead_010", "Onur Ateş",    "Washington",   "ABD",       "US",   "founder",  400, "booked",        (1, 1, 1), "investor_match"),
    ("lead_011", "Burcu Doğan",  "Atlanta",      "ABD",       "US",   "operator", 190, "contacted",     (1, 1, 1), "fit"),
    ("lead_012", "Tolga Güler",  "Stockholm",    "İsveç",     "EU",   "founder",  320, "interested",    (1, 1, 1), "travel"),
    ("lead_013", "Aslı Arslan",  "Houston",      "ABD",       "US",   "investor", 550, "contacted",     (1, 1, 1), "online_value"),
    ("lead_015", "Kaan Koç",     "Rotterdam",    "Hollanda",  "EU",   "founder",  360, "qualified",     (1, 1, 1), "fit"),
    ("lead_016", "Deniz Tekin",  "Dubai",        "BAE",       "OTHER","operator", 220, "contacted",     (0, 1, 1), "travel"),
    ("lead_017", "Ece Aydın",    "New York",     "ABD",       "US",   "investor", 650, "interested",    (1, 1, 1), "online_value"),
    ("lead_018", "Ozan Yılmaz",  "Sydney",       "Avustralya","OTHER","student",  100, "contacted",     (1, 1, 1), "investor_match"),
    ("lead_019", "Melis Polat",  "Dallas",       "ABD",       "US",   "founder",  300, "qualified",     (0, 1, 1), "fit"),
    ("lead_020", "Alp Kılıç",    "San Jose",     "ABD",       "US",   "operator", 180, "contacted",     (1, 1, 1), "travel"),
    ("lead_021", "İdil Kara",    "New Jersey",   "ABD",       "US",   "founder",  320, "booked",        (1, 1, 1), "online_value"),
    ("lead_022", "Sarp Bilgin",  "Phoenix",      "ABD",       "US",   "founder",  295, "interested",    (1, 1, 1), "investor_match"),
    ("lead_023", "Naz Ersoy",    "Philadelphia", "ABD",       "US",   "student",  110, "contacted",     (1, 1, 1), "fit"),
    ("lead_024", "Bora Tuncer",  "San Francisco","ABD",       "US",   "investor", 700, "qualified",     (1, 1, 1), "travel"),
]

# CRM'deki niyet skoru (0-100). lead_009 opt-out → 0.
INTENT = {f"lead_{i:03d}": 40 + 2 * i for i in range(1, 25)}
INTENT["lead_009"] = 0

# Sadece lead_014 için CRM'de detay var
DETAILS = {
    "lead_014": {"company": "BridgeAI (fictional)", "role": "Co-founder",
                 "goal": "İstanbul'daki AI founder'larla ve yatırımcılarla tanışmak",
                 "objections": ["ABD'den uçuş masrafı", "Somut yatırımcı görüşmesi garantisi var mı?"]},
}

LEADS = [
    {
        "lead_id": i, "name": n, "city": c, "country": co, "region": r, "segment": s,
        "crm_budget": b, "stage": st,
        "consent": {"voice": bool(v), "whatsapp": bool(w), "email": bool(e)},
        "opted_out": not (v or w or e),
        "objection": o,
        "intent": INTENT[i],
        "languages": ["tr", "en"],
        "details": DETAILS.get(i, {}),
    }
    for (i, n, c, co, r, s, b, st, (v, w, e), o) in _L
]
