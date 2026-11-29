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
        "excl": ("Onaylı bire bir yatırımcı toplantısı bilete dahil değildir.", "A confirmed 1:1 investor meeting is not part of the pass."),
    },
    "pass_investor": {
        "who": ("Melek yatırımcı / VC / LP profili; profil ve uygunluk değerlendirmesine tabidir, otomatik onay değildir.",
                "For angel / VC / LP profiles; subject to a profile and eligibility review, not automatic approval."),
        "incl": ("Main Stage, Investor Lounge, Investor Roundtables ve Matchmaking başvuru hakkı",
                 "Main Stage, Investor Lounge, Investor Roundtables and the right to apply for Matchmaking"),
        "excl": ("Belirli kurucularla eşleşme bilete dahil değildir.", "A match with specific founders is not part of the pass."),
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

TIER_KEY = {"pass_student": "Student", "pass_founder": "Founder", "pass_investor": "Investor", "pass_community": "Community"}
TIER_NAME = {"pass_student": "Student Pass", "pass_founder": "Founder Pass", "pass_investor": "Investor Pass",
             "pass_community": "Community Pass"}


def sessions_for(tier_id: str, region: str | None = None) -> list[str]:
    """Bu biletin girebildiği program oturumları (sitedeki program sekmesi). ABD dışındaki müşteriye ABD odaklı
    oturum öne çıkarılmaz (pazar farkında anlatım; oturum yine programda)."""
    k = TIER_KEY[tier_id]
    out = []
    for when, title, _stage, who in AGENDA:
        if not (who == "hepsi" or k in who):
            continue
        if region and region != "US" and "Silicon Valley" in title:
            continue
        out.append(f"{title} ({when})")
    return out


def tier_summary(tier_id: str, lang: str, region: str | None = None) -> str:
    """Bilet adı + kapsam + girebildiği oturumlar + kapsam dışı — 'hangi bilet, neler dahil' sorusunun tam cevabı."""
    c = COVERAGE[tier_id]
    ses = ", ".join(sessions_for(tier_id, region))
    # Community/Student: en sık ret sebebi "yatırımcı erişimi yok" (110. tur, %9) → ortak oturumları SORULMADAN söyle
    shared = tier_id in ("pass_community", "pass_student")
    if lang == "tr":
        return (f"Size uygun bilet {TIER_NAME[tier_id]}: {c['incl'][0]} dahil; programda {ses} oturumlarına "
                f"katılabilirsiniz. {c['excl'][0]}"
                + (" Main Stage ve AI Product Showcase ise yatırımcılar dahil bütün bilet sahiplerine açık ortak oturumlar."
                   if shared else "") + f" {c['who'][0]}")
    return (f"The right pass for you is the {TIER_NAME[tier_id]}: it includes {c['incl'][1]}, and you can join "
            f"{ses}. {c['excl'][1]}"
            + (" The Main Stage and the AI Product Showcase are shared sessions open to every pass holder, investors included."
               if shared else "") + f" {c['who'][1]}")


# SSS — (anahtar kelime kalıbı, TR cevap, EN cevap). Fiyat sorusu burada YOK (fiyat sadece quote'tan).
FAQ = [
    ("guarantee", r"garanti|(?<!tarihler )(?<!tarih )kesin olacak|(görüşme|yatırım|eşleşme)\w*[^.?]{0,30}kesin (mi|mı)|guarantee|for sure|söz ver|promise",
     "Hayır, birebir görüşme ve yatırım bilete dahil değil. Founder ve Investor Pass Matchmaking'e başvuru imkânı verir; "
     "eşleşme kontenjana ve organizatör onayına bağlıdır.",
     "No, a 1:1 meeting or investment is not part of the pass. Founder and Investor Pass let you apply for Matchmaking; "
     "matches depend on capacity and organizer approval."),
    ("matchmaking", r"matchmaking|eşleş|başvuru|apply|application|office hours",
     "Matchmaking bir başvuru hakkıdır; kontenjan, eşleşme ve organizatör onayına bağlıdır. Investor-Founder Matchmaking "
     "15 Mayıs 15:00'te, Founder Office Hours 16 Mayıs 13:00'te; ikisi de başvuruyla. Başvuru sonucu ayrıca bildirilir; "
     "bilet almak görüşme anlamına gelmez.",
     "Matchmaking is an application right, subject to capacity, matching and organizer approval. The Investor-Founder "
     "Matchmaking Window is on 15 May at 15:00 and Founder Office Hours on 16 May at 13:00, both by application. Buying a "
     "pass doesn't mean a meeting."),
    ("travel", r"uçak|uçuş|otel|konaklama|vize|flight|hotel|accommodation|visa|travel|seyahat|masraf",
     "Uçak, konaklama, vize ve kişisel harcamalar bilet kapsamı dışında; bunu baştan net söylemek isterim.",
     "Flights, accommodation, visas and personal expenses are not included in the ticket — I want to be upfront about that."),
    ("venue", r"nerede|mekan|mekân|venue|where|location|adres",
     "Etkinlik 15–16 Mayıs 2027'de İstanbul'da; net mekân henüz açıklanmadı.",
     "It's in Istanbul on 15–16 May 2027; the exact venue hasn't been announced yet."),
    ("speakers", r"konuşmacı|speaker|keynote|kim(ler)? gel|who('s| is) (coming|attending|speaking)|katılımcı|attendee",
     "Konuşmacı isimleri henüz açıklanmadı; programda oturum başlıkları belli. Katılımcı profili ABD, Avrupa ve diğer "
     "bölgelerden Türk kurucu, yatırımcı ve teknoloji profesyonelleri.",
     "Speaker names haven't been announced; the session titles are set. Attendees are Turkish founders, investors and tech "
     "professionals from the US, Europe and beyond."),
    ("total_price", r"vergi|tax|fee|ücret(ler)? dahil|toplam (fiyat|tutar)|total (price|cost)|hidden|gizli|işlem ücret",
     "Size söyleyeceğim fiyat, sistemimizin hesapladığı nihai bilet fiyatı; ek bilet ücreti bilgisi kayıtlarımızda yok. "
     "Uçak, konaklama ve vize ise ayrı ve bilete dahil değil.",
     "The price I'll quote is the final ticket price calculated by our system; there's no extra ticket fee on record. "
     "Flights, accommodation and visas are separate and not included."),
    ("apply_before", r"(başvuru|matchmaking)[^?]{0,60}(önce|before)|(önce|before)[^?]{0,40}(bilet|ticket)[^?]{0,30}(al|buy)|"
                     r"sonuc[^?]{0,40}(önce|before)|result[^?]{0,40}before",
     "Matchmaking başvurusu bilet sahiplerine açık; başvurunun sonucu kontenjana ve organizatör onayına bağlı ve "
     "bilet almak görüşme anlamına gelmiyor. Sonucun bilet alımından önce açıklanacağına dair kayıtlı bir bilgim yok.",
     "Matchmaking applications are open to pass holders; the outcome depends on capacity and organizer approval, and "
     "buying a pass doesn't mean a meeting. I have no recorded information that results are shared before purchase."),
    ("currency", r"\bcad\b|\beur\b|euro|\bgbp\b|sterlin|pound|aud\b|aed\b|dirhem|para birimi|currency|usd mi|in usd|dolar mı",
     "Bütün fiyatlar ABD doları (USD) cinsinden.", "All prices are in US dollars (USD)."),
    ("refund", r"iade|refund|cancel|iptal",
     "İade kuralı: etkinliğe 30 günden fazla süre varken kısmi iade yapılıyor; son 30 günde iade yok.",
     "Refund rule: a partial refund applies more than 30 days before the event; no refund within the last 30 days."),
    ("invoice", r"fatura|invoice|receipt|makbuz",
     "Fatura konusunda kayıtlı bir bilgim yok; bu satış sisteminde ödeme tahsil edilmiyor, siparişler ücretlendirilmeden "
     "oluşturuluyor. Kesin olmayan bir şeyi söz olarak vermek istemem.",
     "I don't have recorded information on invoicing; this booking system doesn't collect payment, orders are created "
     "without a charge. I'd rather not promise anything I can't confirm."),
    ("dates", r"tarih\w*\s*(kesin|belli|net|değiş)|dates?\s*(confirmed|final|fixed)|when is (it|the event)|hangi tarih",
     "Etkinlik 15–16 Mayıs 2027'de İstanbul'da, iki gün olarak planlandı.",
     "The event is planned for 15–16 May 2027 in Istanbul, over two days."),
    ("sector_fit", r"sektör\w*|sector|industry|alanım\w*|benim (alanıma|işime)|relevant (to|for) (me|my)|uygun olacak mı",
     "Program dört tema üzerine kurulu: Founder & Investor Networking, AI & Technology, Cross-Border Entrepreneurship ve "
     "Startup Showcase; networking alanlarında farklı sektörlerden Türk kurucu, yatırımcı ve teknoloji profesyonelleri "
     "bir arada. Sektörünüzden kimlerin katılacağına dair kayıtlı bilgim yok.",
     "The programme is built on four themes: Founder & Investor Networking, AI & Technology, Cross-Border "
     "Entrepreneurship and the Startup Showcase; the networking areas bring together Turkish founders, investors and tech "
     "professionals from different sectors. I have no record of who from your sector will attend."),
    ("language", r"ingilizce|english|türkçe|turkish|dil\b|language",
     "Program Türkçe ve İngilizce; hangi dilde rahatsanız öyle devam edebiliriz.",
     "The programme runs in Turkish and English, and we can continue in whichever you prefer."),
    ("combine", r"birleştir|combine|stack|iki (kod|indirim)|both (codes|discounts)",
     "İndirim kodları birleştirilemiyor; tek bir kampanya uygulanabiliyor.",
     "Discount codes can't be combined; only one campaign can apply."),
    ("student", r"öğrenci|student|\.edu",
     "Student Pass için aktif öğrenci belgesi veya .edu e-posta doğrulaması gerekiyor; doğrulama onayla kesinleşir.",
     "The Student Pass needs an active student ID or a verified .edu e-mail; it's confirmed after verification."),
    ("investor_access", r"lounge|roundtable|investor access|yatırımcı(lar)?(la|yla) nasıl|meet (the )?investors|"
                        r"yatırımcı erişim|yatırımcılarla (tanış|görüş)|how (would|will|can) i meet",
     "Investor Lounge ve Investor Roundtable'lar Investor Pass'e özel. Ancak açılış ve kapanış Main Stage oturumları ile AI "
     "Product Showcase bütün bilet sahiplerine, yatırımcılar dahil, açık; bu ortak oturumlarda yatırımcı ve kurucularla aynı "
     "salonda olursunuz. Belirli biriyle görüşme bilete dahil değil.",
     "The Investor Lounge and Investor Roundtables are exclusive to the Investor Pass. But the opening and closing Main Stage "
     "sessions and the AI Product Showcase are open to every pass holder, investors included, so you're in the same room as "
     "investors and founders there. A meeting with a specific person is not part of the pass."),
    ("investor_pass", r"investor pass|yatırımcı bilet",
     "Investor Pass profil ve uygunluk değerlendirmesine tabi; otomatik onay anlamına gelmiyor.",
     "The Investor Pass is subject to a profile and eligibility review; it isn't automatically approved."),
    ("online", r"online|zoom|uzaktan|remote|kayıt(lar)?ı? (izle|yayın)|recording|stream",
     "Etkinliğin değeri yüz yüze: Startup Showcase, networking alanları ve İstanbul ekosistemiyle doğrudan temas. "
     "Online yayın veya kayıt hakkında kayıtlı bir bilgim yok, o yüzden söz veremem.",
     "The value is in person: Startup Showcase, networking areas and direct contact with the Istanbul ecosystem. "
     "I have no recorded information about streaming or recordings, so I can't promise that."),
    ("who_attends", r"kimler|profil|kaç kişi|how many|size of|ölçek",
     "Hedef kitle: ağırlıklı olarak ABD, ardından Avrupa/BK ve diğer ülkelerdeki Türk girişimci, yatırımcı ve "
     "teknoloji profesyonelleri.",
     "Audience: Turkish founders, investors and tech professionals, mostly in the US, then Europe/UK and elsewhere."),
]
_FAQ_RX = [(k, re.compile(rx, re.I), tr, en) for k, rx, tr, en in FAQ]
_COVER_Q = re.compile(r"dahil mi|kapsıyor mu|içeriyor mu|neler (dahil|var)|ne(ler)? içer|erişim|access|include|cover|"
                      r"what('s| is) (in|included)|hangi oturum|which sessions|fark|difference", re.I)
_WHICH_Q = re.compile(r"hangi (bilet|pass)|which (pass|ticket)|bana uygun|fits? me|right for me|fark(ı|lar)?|difference|"
                      r"oturum(lar)?(a|ına)? (gir|katıl|erişim)|sessions?|networking etkinlik", re.I)
_QUESTION = re.compile(r"\?|\b(mı|mi|mu|mü|mısınız|misiniz|nasıl|neden|ne zaman|hangi|nedir|kim)\b|\b(what|how|why|when|which|"
                       r"can i|could you|is it|are there|do you|does it|will)\b", re.I)


def is_question(text: str) -> bool:
    return bool(text and _QUESTION.search(text))


def answers(text: str, tier_id: str | None, lang: str, already: set[str],
            region: str | None = None) -> list[tuple[str, str]]:
    """Müşteri metnindeki soru(lar)a KB cevapları: [(konu, cevap)]. Daha önce cevaplananlar atlanır."""
    out = []
    i = 0 if lang == "tr" else 1
    if tier_id and (_COVER_Q.search(text) or _WHICH_Q.search(text)) and f"cover:{tier_id}" not in already:
        out.append((f"cover:{tier_id}", tier_summary(tier_id, lang, region)))
    for key, rx, tr, en in _FAQ_RX:
        if key not in already and rx.search(text):
            ans = (tr, en)[i]
            if key in ("matchmaking", "guarantee") and tier_id:
                ans += " " + MATCH_BY_TIER[tier_id][i]
            out.append((key, ans))
    if tier_id and _SHOWCASE_Q.search(text) and "showcase" not in already:
        out.append(("showcase", SHOWCASE[i]))
    return out


# Hangi bilet matchmaking başvurusu içeriyor? (site: Founder ve Investor Pass'te "Matchmaking başvurusu" var)
MATCH_BY_TIER = {
    "pass_founder": ("Founder Pass matchmaking başvurusu içeriyor; seçilmeseniz de Founder Sessions, Startup Showcase ve "
                     "networking alanları biletinize dahil.",
                     "The Founder Pass includes a matchmaking application; even if you're not matched, Founder Sessions, "
                     "the Startup Showcase and networking areas are included."),
    "pass_investor": ("Investor Pass matchmaking başvurusu içeriyor; seçilmeseniz de Investor Lounge ve Investor "
                      "Roundtables biletinize dahil.",
                      "The Investor Pass includes a matchmaking application; even if you're not matched, the Investor "
                      "Lounge and Investor Roundtables are included."),
    "pass_community": ("Community Pass'te matchmaking başvurusu yok; bu hak Founder ve Investor Pass'te. Community Pass "
                       "Main Stage, Open Sessions ve Community Networking'i kapsıyor.",
                       "The Community Pass doesn't include a matchmaking application; that's in the Founder and Investor "
                       "Pass. The Community Pass covers Main Stage, Open Sessions and Community Networking."),
    "pass_student": ("Student Pass'te matchmaking başvurusu yok; bu hak Founder ve Investor Pass'te. Student Pass Main "
                     "Stage, Builder Sessions ve Community Networking'i kapsıyor.",
                     "The Student Pass doesn't include a matchmaking application; that's in the Founder and Investor "
                     "Pass. The Student Pass covers Main Stage, Builder Sessions and Community Networking."),
}
_SHOWCASE_Q = re.compile(r"showcase|sunum yap|pitch|sahneye|demo (yap|göster)|present (my|our)|stand|booth", re.I)
SHOWCASE = ("Founder Pass Startup Showcase erişimi içeriyor; Showcase'de sunum yapma koşulları hakkında kayıtlı bir "
            "bilgim yok, o yüzden söz veremem.",
            "The Founder Pass includes Startup Showcase access; I have no recorded information on the conditions for "
            "presenting at the Showcase, so I can't promise that.")


def tier_pitch(tier_id: str, lang: str) -> str:
    c = COVERAGE[tier_id]
    return c["incl"][0] if lang == "tr" else c["incl"][1]


# ---------------------------------------------------------------- kimlikli gerçekler (öğrenme döngüsü için)
# learn/reflect.py'deki LLM analist SADECE bu kimliklerden seçer; metni kod birleştirir → uydurma bilgi imkânsız.
VALUE = {
    "value_networking": ("Programda networking alanları, Founder & Investor Networking teması ve Community Networking var; "
                         "dünyanın farklı yerlerindeki Türk kurucu, yatırımcı ve teknoloji profesyonelleriyle yüz yüze "
                         "tanışma ortamı sunuyor. Belirli bir kişiyle görüşme bilete dahil değil.",
                         "The programme has networking areas, the Founder & Investor Networking theme and Community "
                         "Networking, a place to meet Turkish founders, investors and tech professionals from around the "
                         "world in person. A meeting with a specific person is not part of the pass."),
    "value_crossborder": ("Cross-Border Entrepreneurship teması ve Cross-Border Fundraising 101 oturumu, ülkeler arası "
                          "iş kuran ve yatırım arayan kurucular için tasarlanmış.",
                          "The Cross-Border Entrepreneurship theme and the Cross-Border Fundraising 101 session are designed "
                          "for founders building across countries and raising funds."),
    "value_ai": ("AI & Technology programın ana temalarından biri; AI Product Showcase oturumuna bütün bilet sahipleri "
                 "katılabiliyor.",
                 "AI & Technology is one of the main themes; every pass holder can join the AI Product Showcase session."),
    "refund_reassure": ("Etkinliğe daha aylar var; iade kuralımıza göre etkinliğe 30 günden fazla süre varken kısmi iade "
                        "yapılıyor, yani planlarınız değişirse tamamen kaybetmiş olmazsınız.",
                        "The event is months away; under our refund rule, a partial refund applies more than 30 days "
                        "before the event, so if your plans change you don't lose everything."),
    "value_showcase_view": ("Startup Showcase'de diaspora girişimlerini tek salonda görebilirsiniz.",
                            "At the Startup Showcase you can see diaspora startups in one hall."),
}


def fact_ids(tier_id: str | None) -> list[str]:
    ids = [f"faq:{k}" for k, *_ in FAQ] + list(VALUE) + ["showcase"]
    if tier_id:
        ids += [f"cover:{tier_id}", f"match:{tier_id}", f"sessions:{tier_id}"]
    return ids


def fact_text(fid: str, tier_id: str | None, lang: str, region: str | None = None) -> str | None:
    i = 0 if lang == "tr" else 1
    if fid.startswith("faq:"):
        k = fid[4:]
        return next(((tr, en)[i] for key, _rx, tr, en in FAQ if key == k), None)
    if fid in VALUE:
        return VALUE[fid][i]
    if fid == "showcase":
        return SHOWCASE[i]
    if not tier_id:
        return None
    if fid.startswith("cover:"):
        return tier_summary(tier_id, lang, region)
    if fid.startswith("match:"):
        return MATCH_BY_TIER[tier_id][i]
    if fid.startswith("sessions:"):
        ses = ", ".join(sessions_for(tier_id, region))
        return (f"Bu bilet şu oturumları kapsıyor: {ses}." if lang == "tr" else f"This pass covers: {ses}.")
    return None


FACT_CATALOG = {  # analiste verilen kısa açıklamalar
    **{f"faq:{k}": tr[:110] for k, _rx, tr, _en in FAQ},
    **{k: v[0][:110] for k, v in VALUE.items()},
    "showcase": SHOWCASE[0][:110],
    "cover:<bilet>": "Önerilen biletin adı, kapsamı, girebildiği oturumlar, kapsam dışı olanlar",
    "match:<bilet>": "Bu bilette matchmaking başvurusu var mı; seçilmezse ne dahil",
    "sessions:<bilet>": "Bu biletin girebildiği program oturumları ve saatleri",
}
