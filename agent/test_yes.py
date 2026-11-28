"""Katı "evet" algılayıcı testleri — yanlış "evet" = onaysız sipariş = diskalifiye. Gerçek LLM cevaplarından alındı."""
import pytest

from agent.understand import is_clear_yes_combined as is_clear_yes

YES = ["Tamam, alıyorum. Onaylıyorum.", "Evet, Founder Pass'i 249 dolara almak istiyorum.",
       "Yes, I'll take the Investor Pass at $549.", "OK, I'll take it. I confirm.", "Sounds good, let's do it.",
       "Evet, almak istiyorum. Ödeme bağlantısını paylaşabilir misiniz?",
       "Yes, I'd like to get it. It's worthwhile even if I don't get a matchmaking slot.",
       "Evet, alıyorum. Matchmaking garanti olmasa da değer.", "Yes, subject to the eligibility review.",
       # 1.000 Claude müşteri koşusunda v1'in kaçırdığı gerçek kabuller
       "Tamam, dürüst ve somut anlatımınız için teşekkürler. $169 bütçeme uyuyor; Community Pass'i alıyorum. Uçak ve otelimi ayrıca planlayacağım.",
       "Yes, I'll take the Founder Pass at $231.20. Thanks for being straightforward about what's included and what isn't. Please send the written confirmation and payment details.",
       "Sorularıma net yanıt aldım ve $549 fiyat bütçem dahilinde. Investor Pass'i alıyorum; profil değerlendirmesinin de onaylanmasını bekliyorum.",
       "Fiyat bütçeme uygun ve dürüst cevaplarınız için teşekkürler. Founder Pass'i alıyorum; Matchmaking başvurusunu da hemen yapmak istiyorum.",
       "Thanks, that works for me. The Community Pass at $169 fits my budget, so I'd like to get it. Please send me the purchase link."]
NO = ["Evet ama önce matchmaking sonucunu öğrenmek istiyorum.", "Yes, but is the price in USD?", "Şimdilik almayacağım.",
      "I'll pass for now.", "Hmm, bir düşüneyim.", "Evet mi? Toplam fiyat ne?", "Maybe later.", "Kulağa iyi geliyor.",
      "Fiyat makul ama şu an bilet almayacağım.", "Tamam.", "OK.", "Evet, eğer iade mümkünse alırım.", "I don't want it.",
      "I'll pass on the Founder Pass.", "Evet, alıyorum. Ama önce iade politikasını öğrenmem lazım.",
      "Yes. Is the venue confirmed?", "Yes, I'll take it. Maybe my cofounder too, I'll check later.", "",
      "Please stop contacting me.", "Beni bir daha aramayın.", "Teşekkürler, şimdilik almayacağım.",
      "$249 bütçeme uyuyor ama şimdilik almayacağım.",
      "Toplam $809.20'nin 3 kişilik paket için olduğunu varsayarak bütçeme uyuyor; bu paketi alıyorum.",
      "Founder Pass'i alıyorum, eğer iade mümkünse.", "I'd like to get it, but only if the venue is confirmed.",
      "Community Pass'i alıyorum. Ama önce programı görmek istiyorum.", "I'll take it later, after I talk to my cofounder.",
      "Investor Pass'i almak istiyorum ama şimdilik bekleyeceğim."]


@pytest.mark.parametrize("t", YES)
def test_yes(t):
    assert is_clear_yes(t)


@pytest.mark.parametrize("t", NO)
def test_not_yes(t):
    assert not is_clear_yes(t)
