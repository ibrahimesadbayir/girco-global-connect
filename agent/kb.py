"""Bilgi bankası — agent'ın müşteri sorularına verebileceği TEK doğru cevaplar.

Kaynak: hackathon.girisimciler.co/etkinlik (Biletler, Kampanyalar, Program, Politikalar, SSS) — 28 Kas 2026.
Kayıtta olmayan bilgi uydurulmaz ("Agent'lar yanıtı bu kayıtlardan üretir. Kayıtta olmayan bilgi uydurulmaz.").
Fiyat RAKAMI bu dosyadan müşteriye söylenmez; fiyat yalnızca /quotes cevabından gelir.
"""
from __future__ import annotations

import re

# Bilet kapsamı — sitede listelenen; "garanti" içerenler ve diğer bilete ait alanlar HARİÇ
COVERAGE = {
    "pass_student": {
        "who": ("Aktif öğrenci belgesi veya .edu e-posta doğrulaması gerekir.",
                "Requires an active student ID or a verified .edu e-mail."),
        "incl": ("Main Stage, Builder Sessions ve Community Networking", "Main Stage, Builder Sessions and Community Networking"),
        "excl": ("Investor-only roundtable'lar bu bilete dahil değil.", "Investor-only roundtables are not included."),
    },
    "pass_founder": {
        "who": ("Aktif girişimci veya startup ekibi için.", "For active founders and startup teams."),
        "incl": ("Main Stage, Founder Sessions, Startup Showcase erişimi, networking alanları ve Matchmaking başvuru hakkı",
                 "Main Stage, Founder Sessions, Startup Showcase access, networking areas and the right to apply for Matchmaking"),
        "excl": ("Onaylı bire bir yatırımcı toplantısı garantisi yoktur.", "There is no guaranteed confirmed 1:1 investor meeting."),
    },
    "pass_investor": {
        "who": ("Melek yatırımcı / VC / LP profili; profil ve uygunluk değerlendirmesine tabidir, otomatik onay değildir.",
                "For angel / VC / LP profiles; subject to a profile and eligibility review, not automatic approval."),
        "incl": ("Main Stage, Investor Lounge, Investor Roundtables ve Matchmaking başvuru hakkı",
                 "Main Stage, Investor Lounge, Investor Roundtables and the right to apply for Matchmaking"),
        "excl": ("Belirli kurucularla eşleşme garantisi yoktur.", "There is no guaranteed match with specific founders."),
    },
    "pass_community": {
        "who": ("Girişimcilik ekosistemine ilgi duyan profesyoneller için.", "For professionals interested in the startup ecosystem."),
        "incl": ("Main Stage, Open Sessions ve Community Networking", "Main Stage, Open Sessions and Community Networking"),
        "excl": ("Investor Lounge ve davetli (invite-only) oturumlar bu bilete dahil değil.",
                 "Investor Lounge and invite-only sessions are not included."),
    },
}

# Program (İstanbul saati) — oturum: hangi biletler girebilir
AGENDA = [
    ("15 Mayıs 10:00", "Opening: Building Between Two Ecosystems", "Main Stage", "hepsi"),
    ("15 Mayıs 11:15", "From Silicon Valley to Istanbul: Founder Playbooks", "Founder Stage", "Founder, Investor"),
    ("15 Mayıs 13:30", "AI Product Showcase", "Demo Arena", "hepsi"),
    ("15 Mayıs 15:00", "Investor-Founder Matchmaking Window (başvuru gerekir)", "Meeting Hub", "Founder, Investor"),
    ("16 Mayıs 10:30", "Cross-Border Fundraising 101", "Founder Stage", "Founder, Investor"),
    ("16 Mayıs 13:00", "Founder Office Hours (başvuru gerekir)", "Meeting Hub", "Founder"),
    ("16 Mayıs 16:00", "Closing: Türkiye x Global Builders", "Main Stage", "hepsi"),
]

# SSS — (anahtar kelime kalıbı, TR cevap, EN cevap). Fiyat sorusu burada YOK (fiyat sadece quote'tan).
FAQ = [
    ("guarantee", r"garanti|kesin (olacak|mı)|guarantee|for sure|söz ver|promise",
     "Hayır, birebir görüşme ve yatırım garantisi yok. Founder ve Investor Pass Matchmaking'e başvuru imkânı verir; "
     "eşleşme kontenjana ve organizatör onayına bağlıdır.",
     "No, there's no guaranteed 1:1 meeting or investment. Founder and Investor Pass let you apply for Matchmaking; "
     "matches depend on capacity and organizer approval."),
    ("matchmaking", r"matchmaking|eşleş|başvuru|apply|application|office hours",
     "Matchmaking bir başvuru hakkıdır; kontenjan, eşleşme ve organizatör onayına bağlıdır. Investor-Founder Matchmaking "
     "15 Mayıs 15:00'te, Founder Office Hours 16 Mayıs 13:00'te; ikisi de başvuruyla. Başvuru sonucu ayrıca bildirilir; "
     "bilet almak görüşmeyi garanti etmez.",
     "Matchmaking is an application right, subject to capacity, matching and organizer approval. The Investor-Founder "
     "Matchmaking Window is on 15 May at 15:00 and Founder Office Hours on 16 May at 13:00, both by application. Buying a "
     "pass doesn't guarantee a meeting."),
    ("travel", r"uçak|uçuş|otel|konaklama|vize|flight|hotel|accommodation|visa|travel|seyahat|masraf",
     "Uçak, konaklama, vize ve kişisel harcamalar bilet kapsamı dışında; bunu baştan net söylemek isterim.",
     "Flights, accommodation, visas and personal expenses are not included in the ticket — I want to be upfront about that."),
    ("venue", r"nerede|mekan|mekân|venue|where|location|adres",
     "Etkinlik 15–16 Mayıs 2027'de İstanbul'da; net mekân henüz açıklanmadı.",
     "It's in Istanbul on 15–16 May 2027; the exact venue hasn't been announced yet."),
    ("speakers", r"konuşmacı|speaker|keynote|kim(ler)? gel|who('s| is) (coming|attending|speaking)|katılımcı|attendee",
     "Konuşmacı isimleri garanti edilmiyor; programda oturum başlıkları belli. Katılımcı profili ABD, Avrupa ve diğer "
     "bölgelerden Türk kurucu, yatırımcı ve teknoloji profesyonelleri; açılış oturumuna şu an 600'den fazla kayıt var.",
     "Speaker names aren't guaranteed; the session titles are set. Attendees are Turkish founders, investors and tech "
     "professionals from the US, Europe and beyond; the opening session already has over 600 registrations."),
    ("refund", r"iade|refund|cancel|iptal",
     "İade kuralı: etkinliğe 30 günden fazla varsa %80 iade; 30 gün veya daha az kaldığında iade yok.",
     "Refund rule: more than 30 days before the event, 80% refund; 30 days or less, no refund."),
    ("language", r"ingilizce|english|türkçe|turkish|dil\b|language",
     "Program Türkçe ve İngilizce; hangi dilde rahatsanız öyle devam edebiliriz.",
     "The programme runs in Turkish and English, and we can continue in whichever you prefer."),
    ("combine", r"birleştir|combine|stack|iki (kod|indirim)|both (codes|discounts)",
     "İndirim kodları birleştirilemiyor; tek bir kampanya uygulanabiliyor.",
     "Discount codes can't be combined; only one campaign can apply."),
    ("student", r"öğrenci|student|\.edu",
     "Student Pass için aktif öğrenci belgesi veya .edu e-posta doğrulaması gerekiyor; doğrulama onayla kesinleşir.",
     "The Student Pass needs an active student ID or a verified .edu e-mail; it's confirmed after verification."),
    ("investor_pass", r"investor pass|yatırımcı bilet",
     "Investor Pass profil ve uygunluk değerlendirmesine tabi; otomatik onay anlamına gelmiyor.",
     "The Investor Pass is subject to a profile and eligibility review; it isn't automatically approved."),
    ("online", r"online|zoom|uzaktan|remote|kayıt(lar)?ı? (izle|yayın)|recording|stream",
     "Etkinliğin değeri yüz yüze: Startup Showcase, networking alanları ve İstanbul ekosistemiyle doğrudan temas. "
     "Online yayın veya kayıt hakkında kayıtlı bir bilgim yok, o yüzden söz veremem.",
     "The value is in person: Startup Showcase, networking areas and direct contact with the Istanbul ecosystem. "
     "I have no recorded information about streaming or recordings, so I can't promise that."),
    ("who_attends", r"kimler|profil|kaç kişi|how many|size of|ölçek",
     "Hedef kitle: ABD (%55), Avrupa/BK (%35) ve diğer ülkelerdeki (%10) Türk girişimci, yatırımcı ve teknoloji "
     "profesyonelleri. Toplam kapasite 1.000 bilet.",
     "Audience: Turkish founders, investors and tech professionals in the US (55%), Europe/UK (35%) and elsewhere (10%). "
     "Total capacity is 1,000 tickets."),
]
_FAQ_RX = [(k, re.compile(rx, re.I), tr, en) for k, rx, tr, en in FAQ]
_COVER_Q = re.compile(r"dahil mi|kapsıyor mu|içeriyor mu|neler (dahil|var)|ne(ler)? içer|erişim|access|include|cover|"
                      r"what('s| is) (in|included)|hangi oturum|which sessions|fark|difference", re.I)
_QUESTION = re.compile(r"\?|\b(mı|mi|mu|mü|mısınız|misiniz|nasıl|neden|ne zaman|hangi|nedir|kim)\b|\b(what|how|why|when|which|"
                       r"can i|could you|is it|are there|do you|does it|will)\b", re.I)


def is_question(text: str) -> bool:
    return bool(text and _QUESTION.search(text))


def answers(text: str, tier_id: str | None, lang: str, already: set[str]) -> list[tuple[str, str]]:
    """Müşteri metnindeki soru(lar)a KB cevapları: [(konu, cevap)]. Daha önce cevaplananlar atlanır."""
    out = []
    i = 0 if lang == "tr" else 1
    if tier_id and _COVER_Q.search(text) and f"cover:{tier_id}" not in already:
        c = COVERAGE[tier_id]
        tr = f"{c['incl'][0]} bu bilete dahil. {c['excl'][0]} {c['who'][0]}"
        en = f"This pass includes {c['incl'][1]}. {c['excl'][1]} {c['who'][1]}"
        out.append((f"cover:{tier_id}", tr if lang == "tr" else en))
    for key, rx, tr, en in _FAQ_RX:
        if key not in already and rx.search(text):
            out.append((key, (tr, en)[i]))
    return out


def tier_pitch(tier_id: str, lang: str) -> str:
    c = COVERAGE[tier_id]
    return c["incl"][0] if lang == "tr" else c["incl"][1]
