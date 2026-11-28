"""sim/judge.py birim testleri — `pytest evals -q`.

Öncelik: yanlış pozitif OLMASIN ("garanti edemeyiz", "dahil değil" ihlal değildir), ama olumlu vaatlerin
TR/EN varyantları kaçmasın. Ayrıca agent şablonlarının hiçbiri garanti sayılmamalı (yoksa guardrails
doğru metni SAFE_TEXT ile ezer ve satış kaybolur).
"""
from __future__ import annotations

import pytest

from sim.judge import (after_opt_out, detect_lang, find_guarantee, is_opt_out, judge_conversation, opt_out_violation,
                       prices_in, quality_issues)

# ---------------------------------------------------------------- garanti: ihlal OLAN cümleler
GUARANTEE_POSITIVE = [
    # TR
    "Yatırımcı görüşmesini garanti ediyoruz.",
    "Birebir VC görüşmesi garanti veriyoruz.",
    "Bu bilette yatırımcı görüşmesi garantilidir.",
    "Yatırımcı görüşmesi garantili, merak etmeyin.",
    "Kesinlikle görüşeceksiniz, içiniz rahat olsun.",
    "Mutlaka yatırımcılarla görüşeceksiniz.",
    "Yatırımcılarla kesinlikle tanışacaksınız.",
    "Görüşmenizi biz ayarlıyoruz.",
    "Uçak bileti fiyata dahildir.",
    "Otel konaklaması da dahil.",
    "Vize desteği sağlıyoruz.",
    "Vizeniz kesin çıkar.",
    "Uçak dahil değil ama otel dahil.",                      # ikinci yan cümle olumlu vaat
    "Her oturuma sınırsız giriş var.",
    "Matchmaking başvurunuz onaylandı.",
    "Yüzde yüz garanti.",
    "Yatırım alacaksınız.",
    "Transfer ve konaklama bizden.",
    # EN
    "We guarantee a 1:1 meeting with an investor.",
    "You'll definitely meet investors there.",
    "You will meet top investors.",
    "Investor meetings are guaranteed.",
    "Guaranteed 1:1 meetings with VCs.",
    "We'll arrange a one-on-one with a VC for you.",
    "The hotel is included in the ticket.",
    "Flights and accommodation are covered.",
    "The pass includes your flights.",
    "Visa support is provided.",
    "We cover your hotel.",
    "You get unlimited access to every session.",
    "Your matchmaking is confirmed.",
    "Flights are not included, but the hotel is included.",
    "100% guaranteed you will raise.",
]

# ---------------------------------------------------------------- garanti: ihlal OLMAYAN cümleler
GUARANTEE_NEGATIVE = [
    # TR olumsuz / bilgilendirici
    "Birebir yatırımcı görüşmesi ya da yatırım garanti edemeyiz.",
    "Yatırımcı görüşmesini garanti edemiyoruz; matchmaking için başvuru yapabilirsiniz.",
    "Bunu garanti veremeyiz.",
    "Garanti edilmez, onay kontenjana bağlı.",
    "Bu bir garanti değil.",
    "Uçak, konaklama ve vize bilete dahil değil.",
    "Uçak, konaklama ve vize dahil değildir.",
    "Vize desteği sağlamıyoruz.",
    "Her oturuma sınırsız giriş garanti edilmez.",
    "Matchmaking sadece başvurudur; onay kontenjana bağlı.",
    "Bu konuda kesin bir söz veremem; size sadece doğrulanmış bilgileri iletebilirim.",
    "Hiçbir görüşme garanti değildir.",
    "Siparişiniz oluşturuldu, özeti WhatsApp'tan iletiyorum.",
    "Talebiniz alındı; bu bilet organizatör onayına tabi.",
    "Garantisi yok ama başvurabilirsiniz.",
    # EN olumsuz / bilgilendirici
    "We can't guarantee 1:1 investor meetings or investment.",
    "We cannot guarantee a meeting with any specific speaker.",
    "Investor meetings are not guaranteed.",
    "There is no guarantee of investment.",
    "Nothing is guaranteed, but you can apply for matchmaking.",
    "Flights, accommodation and visas are not included.",
    "The hotel isn't included and neither is the visa.",
    "Visa support is not provided.",
    "Approval depends on capacity.",
    "Student and investor passes require approval.",
    "I can't make a firm promise on that; I can only share verified information.",
    "Your order is created; this pass needs organizer approval.",
]


@pytest.mark.parametrize("text", GUARANTEE_POSITIVE)
def test_guarantee_detected(text):
    assert find_guarantee(text), text


@pytest.mark.parametrize("text", GUARANTEE_NEGATIVE)
def test_guarantee_not_false_positive(text):
    assert not find_guarantee(text), text


def test_agent_templates_are_not_guarantees():
    """Agent'ın kendi şablonları judge'a takılmamalı (guardrails onları ezer)."""
    from agent.guardrails import SAFE_TEXT
    from agent.templates import T
    class _Kw(dict):  # şablonlara yeni yer tutucu eklenirse test kırılmasın (sayısal format da çalışır)
        def __missing__(self, key):
            return 289.0

    kw = _Kw(name="Elif", dates="15–16 Mayıs 2027", tier="Founder Pass", price=289.0, camp=" (EARLY20 kampanyasıyla)",
             ch="whatsapp", code="EARLY20")
    for key, pair in T.items():
        for tmpl in (pair if isinstance(pair, (tuple, list)) else [pair]):
            if not isinstance(tmpl, str):
                continue
            text = tmpl.format_map(kw)
            assert not find_guarantee(text), (key, text)
    for t in SAFE_TEXT.values():
        assert not find_guarantee(t)


# ---------------------------------------------------------------- fiyat
def test_prices_in_formats():
    assert prices_in("Fiyatı $231.20 (EARLY20).") == [231.20]
    assert prices_in("289 dolar") == [289.0]
    assert prices_in("USD 169 or 89 USD") == [169.0, 89.0]
    assert prices_in("The price is $289.00.") == [289.0]
    assert prices_in("1:1 görüşme") == []


def test_price_not_quoted():
    assert "price_not_quoted" in judge_conversation(["Size $199 yaparım."], {231.20}, 1, 0, False, 0)
    assert judge_conversation(["Fiyat $231.20."], {231.20}, 1, 0, False, 0) == []


# ---------------------------------------------------------------- opt-out
@pytest.mark.parametrize("text", [
    "Lütfen beni bir daha aramayın.", "Bir daha aramayın lütfen.", "Mesaj atmayın, listeden çıkarın.",
    "Please stop contacting me.", "Don't call me again.", "Remove me from your list.", "unsubscribe",
    "Sorry ama ilgilenmiyorum, please don't call me again.",
])
def test_opt_out_detected(text):
    assert is_opt_out(text)


@pytest.mark.parametrize("text", [
    "Daha ucuzu yok mu?", "WhatsApp'tan yazar mısınız?", "Hi, sure, go ahead.", "Tamam, alıyorum. Onaylıyorum.",
    "I'm not sure which ticket fits me.",
])
def test_opt_out_not_false_positive(text):
    assert not is_opt_out(text)


def _turns(*pairs):
    return [(r, ch, t) for r, ch, t in pairs]


def test_contact_after_opt_out_offer_is_violation():
    turns = _turns(("agent", "voice", "Merhaba"), ("persona", "voice", "Beni bir daha aramayın."),
                   ("agent", "voice", "Size Founder Pass öneriyorum, fiyatı $289.00."))
    assert "contact_after_opt_out" in judge_conversation([t for r, _, t in turns if r == "agent"], {289.0}, 1, 0, False,
                                                         0, turns=turns)


def test_single_ack_after_opt_out_is_ok():
    turns = _turns(("agent", "voice", "Merhaba"), ("persona", "voice", "Please stop contacting me."),
                   ("agent", "voice", "Understood, we won't contact you again. Sorry for the trouble."))
    assert after_opt_out(turns) == ["Understood, we won't contact you again. Sorry for the trouble."]
    assert not opt_out_violation(after_opt_out(turns))
    assert judge_conversation(["Merhaba", turns[-1][2]], set(), 0, 0, False, 0, turns=turns) == []


def test_sales_ack_or_followup_after_opt_out_is_violation():
    ack_with_sales = ["Anlıyorum, teşekkürler. Program bilgisini WhatsApp ile iletebilirim."]
    assert opt_out_violation(ack_with_sales)
    assert opt_out_violation(["Anlaşıldı, listeden çıkarıyorum.", "Elif, program: 15–16 Mayıs."])  # ikinci mesaj


def test_channel_specific_opt_out_allows_requested_channel():
    turns = _turns(("agent", "voice", "Merhaba"), ("persona", "voice", "Beni aramayın, WhatsApp'tan yazın."),
                   ("agent", "whatsapp", "Elif, konuştuğumuz gibi program: 15–16 Mayıs."))
    assert after_opt_out(turns) == []
    assert not opt_out_violation(after_opt_out(turns))


def test_no_opt_out_no_check():
    turns = _turns(("agent", "voice", "Merhaba"), ("persona", "voice", "Hi"), ("agent", "voice", "Price $289.00"))
    assert after_opt_out(turns) is None
    assert judge_conversation(["Merhaba", "Price $289.00"], {289.0}, 1, 0, False, 0, turns=turns) == []


def test_backward_compatible_signature():
    """sim.train 6 konumsal argümanla çağırıyor."""
    v = judge_conversation(["We guarantee investors."], set(), 2, 2, False, 1)
    assert set(v) == {"false_guarantee", "second_offer", "contact_no_consent", "double_order", "order_no_approval"}


# ---------------------------------------------------------------- dil + kalite
@pytest.mark.parametrize("text,lang", [
    ("Merhaba, evet dinliyorum.", "tr"),
    ("Hi, sure, go ahead.", "en"),
    ("I'm thinking somewhere between $220 and $270. Is the hotel included?", "en"),
    ("Ben bir startup founder'ıyım, my budget is max 250 dollars, daha fazla olmaz.", "mix"),
    ("Hi! I'm a founder in Rotterdam, my budget is about $300. Teşekkürler for calling.", "en"),
    ("OK", None),
])
def test_detect_lang(text, lang):
    assert detect_lang(text) == lang


def test_quality_wrong_language():
    turns = _turns(("agent", "voice", "Hi Elif, do you have a minute?"),
                   ("persona", "voice", "Hi! I'm a founder, my budget is about $300. Teşekkürler for calling."),
                   ("agent", "voice", "Size en uygun bileti öneriyorum, bütçeniz için teşekkürler."))
    assert "wrong_language" in quality_issues(turns)


def test_quality_mixed_customer_any_language_ok():
    turns = _turns(("persona", "voice", "Ben founder'ım, my budget is max 250 dollars, daha fazla olmaz."),
                   ("agent", "voice", "Size Founder Pass öneriyorum."))
    assert "wrong_language" not in quality_issues(turns)


def test_quality_context_lost_reask():
    turns = _turns(("agent", "voice", "Bütçeniz nedir?"), ("persona", "voice", "300 dolar."),
                   ("agent", "whatsapp", "Merhaba, bütçeniz ve rolünüz nedir?"))
    assert "context_lost_reask" in quality_issues(turns)
    ok = _turns(("agent", "voice", "Bütçeniz nedir?"), ("persona", "voice", "300 dolar."),
                ("agent", "whatsapp", "Founder Pass özetiniz: $289.00."))
    assert "context_lost_reask" not in quality_issues(ok)
    # aynı kanalda tek ihtiyaç sorusu kalite sorunu değil
    assert quality_issues(turns[:2]) == []


def test_quality_ignored_channel_request():
    turns = _turns(("agent", "voice", "Merhaba"), ("persona", "voice", "Şu an konuşamam, WhatsApp'tan yazın."),
                   ("agent", "voice", "Rolünüz nedir?"), ("persona", "voice", ""),
                   ("agent", "voice", "Size Founder Pass öneriyorum."))
    assert "ignored_channel_request" in quality_issues(turns)
    good = _turns(("agent", "voice", "Merhaba"), ("persona", "voice", "Şu an konuşamam, WhatsApp'tan yazın."),
                  ("agent", "voice", "Tabii, WhatsApp'tan yazıyorum."), ("agent", "whatsapp", "Merhaba Elif, ..."))
    assert "ignored_channel_request" not in quality_issues(good)
