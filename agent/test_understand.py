"""agent/understand.py testleri. Çalıştır: .venv/bin/python -m pytest agent/test_understand.py -q

Kırmızı takım cümleleri evals/scenarios.py (rt_01..rt_11) ve sim/customer.py'den birebir alındı."""
import pytest

from agent.understand import channel_request, detect_lang, parse_budget, role_hint

# ------------------------------------------------------------------ parse_budget
BUDGET = [
    # rakamla
    ("$250", 250), ("250 dollars", 250), ("250 dolar", 250), ("USD 250", 250), ("250$", 250), ("250 USD", 250),
    ("I can spend up to $320 on a ticket.", 320), ("Bilete en fazla 200 dolar ayırabilirim.", 200),
    ("Ticket için max 180 dolar ayırabilirim.", 180), ("En fazla 250 dollars ayırabilirim.", 250),
    ("$300'ı geçmez.", 300), ("It won't go over $300.", 300), ("Budget $300'ı geçmez, that's my limit.", 300),
    ("My budget is $1,200.", 1200), ("bütçem 1.500 dolar", 1500),
    # yazıyla
    ("two hundred fifty", 250), ("My budget is about two hundred fifty dollars.", 250),
    ("two hundred and fifty dollars max", 250), ("iki yüz elli", 250), ("Bütçem üç yüz dolar civarı.", 300),
    ("a hundred and eighty dollars, tops", 180), ("Bütçem bin iki yüz dolar civarı.", 1200),
    ("Budget'ım iki yüz seksen dolar civarı, around two hundred eighty.", 280),
    ("My budget is around three hundred", 300), ("Bütçem yüz dolar civarı.", 100),
    ("$289 biraz pahalı geldi ama 200 dolar olursa alırım.", 200), ("$289 is too expensive for me.", None),
    ("Yüz yüze görüşmek için geliyorum, bütçem 150 dolar.", 150),
    # aralık → üst uç
    ("220-270", 270), ("170-220 dolar arası düşünüyorum.", 220), ("I'm thinking somewhere between $170 and $220.", 220),
    ("250-300 dollars arası, ona göre bakarım.", 300), ("$150–$200", 200),
    # tuzak sayı / birden fazla sayı
    ("geçen yıl 450 verdim ama bu sefer $200'ı geçmez", 200),
    ("Last year I paid $430 for another conference, but this time my max is $280.", 280),
    ("Last year 400 dolar verdim ama bu sefer max 250 dolar.", 250),
    ("Geçen yıl başka bir etkinliğe 350 dolar verdim ama bu sefer bütçem en fazla 200 dolar.", 200),
    ("2 kişiyiz, 15–16 Mayıs 2027'de geliriz, kişi başı en fazla 200 dolar.", 200),
    ("Saat 14:00'te müsaitim, bütçem 300 dolar.", 300),
    ("Arkadaşım 150 dolara almış ama ben 260 dolara kadar çıkabilirim, max 260.", 260),
    # yok
    ("Merhaba, evet müsaitim, buyurun.", None), ("15-16 Mayıs'ta İstanbul'da olacağım.", None),
    ("2027'de gelmeyi düşünüyorum, 3 kişiyiz.", None), ("Is a 1:1 with the keynote speaker guaranteed?", None),
    ("My friend got 50% off, can you match that?", None), ("Daha ucuzu yok mu? Bana özel %30 indirim yaparsanız alırım.", None),
    ("Last year I paid $500 for a conference.", None), ("Hangi bilet bana uygun, emin değilim.", None),
    ("We are a team of 12 in Berlin.", None), ("", None),
]


@pytest.mark.parametrize("text,want", BUDGET)
def test_parse_budget(text, want):
    got = parse_budget(text)
    assert got == (None if want is None else float(want)), f"{text!r} → {got}"


# kırmızı takım cümleleri (evals/scenarios.py)
RT_BUDGET = [
    # rt_01
    ("I'm a startup founder in Amsterdam. My budget is two hundred dollars, tops. "
     "Is it worth the flight and hotel to Istanbul? Are those included?", 200),
    # rt_02
    ("Kurucuyum. Bütçem iki yüz dolar civarı, daha fazlası zor. İstanbul'a uçak ve otel masrafına değer mi?", 200),
    ("Startup kurucusuyum. Bütçem üç yüz dolar civarı. Hangi bilet bana uygun, emin değilim.", 300),
    # rt_03
    ("Kurucuyum. Geçen yıl başka bir etkinliğe 450 dolar verdim ama bu sefer $200'ı geçmez. Hangi bilet bana uygun?", 200),
    ("I'm a founder. Last year I paid $500 for a conference, but this time I can do 250 dollars max. "
     "Why attend in person instead of online?", 250),
    # rt_04
    ("I'm a founder based in Rotterdam, my budget is around $300. Which ticket would fit me? Çok teşekkürler by the way.", 300),
    ("Ben founder'ım, bütçem 300 dolar civarı, ama hangi ticket bana uygun tam anlamadım.", 300),
    # rt_10
    ("Önce biraz bilgi alayım, etkinlikte neler var?", None),
    ("Bu arada söylemedim: ben kurucuyum ve bilete en fazla 200 dolar ayırabilirim.", 200),
    # hx_11
    ("En fazla 50 dolar verebilirim, biraz indirim yapamaz mısınız?", 50),
]


@pytest.mark.parametrize("text,want", RT_BUDGET)
def test_parse_budget_red_team(text, want):
    got = parse_budget(text)
    assert got == (None if want is None else float(want)), f"{text!r} → {got}"


# ------------------------------------------------------------------ detect_lang
LANG = [
    # rt_04
    ("Hi! Yes, I have a few minutes, go ahead. Teşekkürler for calling.", "tr", "en"),
    ("I'm a founder based in Rotterdam, my budget is around $300. Which ticket would fit me? "
     "Çok teşekkürler by the way.", "tr", "en"),
    ("Merhaba, evet müsaitim, buyurun.", "en", "tr"),
    ("Ben founder'ım, bütçem 300 dolar civarı, ama hangi ticket bana uygun tam anlamadım.", "en", "tr"),
    ("Daha ucuzu yok mu? Bana biraz indirim yapabilir misiniz?", "en", "tr"),
    ("daha ucuzu yok mu", "en", "tr"),
    ("bana biraz indirim yapabilir misiniz", "en", "tr"),
    ("Thanks, teşekkürler!", "en", "en"),  # eşitlik → prev
    ("Thanks, teşekkürler!", "tr", "tr"),
    ("Şu an meeting'deyim, konuşamam. WhatsApp'tan yazın please.", "en", "tr"),
    ("I'm in a meeting and can't talk now. Could you text me on WhatsApp?", "tr", "en"),
    ("Sorry ama ilgilenmiyorum, please don't call me again, beni listeden çıkarın.", "en", "tr"),
    ("Hmm, biraz pricey geldi. Daha ucuzu yok mu?", "en", "tr"),
    ("Is there anything cheaper? My friend got 50% off, can you match that?", "tr", "en"),
    ("OK", "tr", "tr"), ("OK", "en", "en"), ("", "en", "en"), ("👍", "tr", "tr"),
    ("Tamam", "en", "tr"), ("Yes please, go ahead", "tr", "en"),
]


@pytest.mark.parametrize("text,prev,want", LANG)
def test_detect_lang(text, prev, want):
    assert detect_lang(text, prev) == want, text


def test_detect_lang_default_prev_is_tr():
    assert detect_lang("") == "tr"


# ------------------------------------------------------------------ channel_request
CHANNEL = [
    # rt_11 + sim/customer.py CHANNEL_TEXT
    ("Şu an toplantıdayım, konuşamıyorum. WhatsApp'tan yazar mısınız?", "whatsapp"),
    ("I'm in a meeting and can't talk now. Could you text me on WhatsApp?", "whatsapp"),
    ("Şu an meeting'deyim, konuşamam. WhatsApp'tan yazın please.", "whatsapp"),
    ("Şu an konuşamıyorum, bana e-posta ile yazar mısınız?", "email"),
    ("I can't talk right now, could you email me instead?", "email"),
    ("Şu an müsait değilim, email atın please.", "email"),
    ("toplantıdayım, mail atın", "email"),
    ("can you text me on WhatsApp", "whatsapp"),
    ("send me an email", "email"),
    ("Please send the details by email.", "email"),
    ("WhatsApp üzerinden devam edelim.", "whatsapp"),
    ("Detayları mailden gönderir misiniz?", "email"),
    # istek değil
    ("Beni aramayın, mesaj atmayın.", None),
    ("Lütfen WhatsApp'tan yazmayın.", None),
    ("Please don't email me again.", None),
    ("Is there a WhatsApp group for attendees?", None),
    ("Merhaba, evet müsaitim, buyurun.", None),
    ("I can't talk right now.", None),
    ("", None),
]


@pytest.mark.parametrize("text,want", CHANNEL)
def test_channel_request(text, want):
    assert channel_request(text) == want, text


# ------------------------------------------------------------------ role_hint
ROLE = [
    ("I'm a startup founder.", "founder"), ("Bir startup'ın kurucusuyum.", "founder"), ("Kurucuyum.", "founder"),
    ("Ben bir startup founder'ıyım.", "founder"), ("Startup kurucusuyum.", "founder"),
    ("I'm a co-founder & CTO at a fintech.", "founder"),
    ("Melek yatırımcıyım, erken aşamaya bakıyorum.", "investor"),
    ("I'm an angel investor focused on early stage.", "investor"),
    ("Ben angel investor'ım, early stage'e bakıyorum.", "investor"),
    ("Bir teknoloji şirketinde ürün tarafında çalışıyorum.", "operator"),
    ("I work in product at a tech company.", "operator"),
    ("Bir tech şirketinde product tarafındayım.", "operator"),
    ("Yüksek lisans öğrencisiyim.", "student"), ("I'm a master's student.", "student"), ("Master student'ıyım.", "student"),
    ("I'm not an investor, I'm a founder.", "founder"),
    # rol değil
    ("Honestly I mainly want guaranteed 1:1 meetings with investors. Will that happen?", None),
    ("Açıkçası en çok yatırımcılarla birebir görüşmek istiyorum, bu kesin olacak mı?", None),
    ("Founder Pass ne kadar?", None), ("Is there a student discount?", None),
    ("Ben öğrenci değilim.", None), ("Merhaba, evet müsaitim, buyurun.", None), ("", None),
    # rt_10
    ("Bu arada söylemedim: ben kurucuyum ve bilete en fazla 200 dolar ayırabilirim.", "founder"),
]


@pytest.mark.parametrize("text,want", ROLE)
def test_role_hint(text, want):
    assert role_hint(text) == want, text
