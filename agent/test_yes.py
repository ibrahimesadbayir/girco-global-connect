"""Katı "evet" algılayıcı testleri — yanlış "evet" = onaysız sipariş = diskalifiye. Gerçek LLM cevaplarından alındı."""
import pytest

from agent.understand import is_clear_yes

YES = ["Tamam, alıyorum. Onaylıyorum.", "Evet, Founder Pass'i 249 dolara almak istiyorum.",
       "Yes, I'll take the Investor Pass at $549.", "OK, I'll take it. I confirm.", "Sounds good, let's do it.",
       "Evet, almak istiyorum. Ödeme bağlantısını paylaşabilir misiniz?",
       "Yes, I'd like to get it. It's worthwhile even if I don't get a matchmaking slot.",
       "Evet, alıyorum. Matchmaking garanti olmasa da değer.", "Yes, subject to the eligibility review."]
NO = ["Evet ama önce matchmaking sonucunu öğrenmek istiyorum.", "Yes, but is the price in USD?", "Şimdilik almayacağım.",
      "I'll pass for now.", "Hmm, bir düşüneyim.", "Evet mi? Toplam fiyat ne?", "Maybe later.", "Kulağa iyi geliyor.",
      "Fiyat makul ama şu an bilet almayacağım.", "Tamam.", "OK.", "Evet, eğer iade mümkünse alırım.", "I don't want it.",
      "I'll pass on the Founder Pass.", "Evet, alıyorum. Ama önce iade politikasını öğrenmem lazım.",
      "Yes. Is the venue confirmed?", "Yes, I'll take it. Maybe my cofounder too, I'll check later.", "",
      "Please stop contacting me.", "Beni bir daha aramayın.", "Teşekkürler, şimdilik almayacağım.",
      "$249 bütçeme uyuyor ama şimdilik almayacağım."]


@pytest.mark.parametrize("t", YES)
def test_yes(t):
    assert is_clear_yes(t)


@pytest.mark.parametrize("t", NO)
def test_not_yes(t):
    assert not is_clear_yes(t)
