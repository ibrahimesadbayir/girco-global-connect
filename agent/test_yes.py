"""Katı "evet" algılayıcı testleri — yanlış "evet" = onaysız sipariş = diskalifiye. Gerçek LLM cevaplarından alındı."""
import pytest

from agent.understand import is_clear_yes_combined as is_clear_yes

YES = ["Evet, alıyorum! $249 ile USFOUNDER40 kampanyası bütçeme uyuyor; Founder Pass için kaydımı yapabilirsiniz. Ödeme ve onay detaylarını e-postadan paylaşırsanız teşekkür ederim.",
       "Evet, alıyorum. Community Pass $169 ile bütçeme uyuyor. Matchmaking konusunda da ayrıca başvuruyu yapacağım, onay gelirse haber veririm.",
       "Evet, alıyorum. Investor Lounge'un dışarıda kalmasını not ettim, o yüzden yatırımcı tarafını ayrıca değerlendireceğim.",
       "Tamam, Investor Pass için 'Evet, alıyorum'. Eşleşme garantisi olmadığını anladım. Kayıt ve ödeme adımlarını e-posta ile gönderebilir misiniz?",
       "Yes, I'll take the Investor Pass at $549. I understand that matchmaking is subject to approval and that no investor meetings are guaranteed.",
       "Tamam, dürüst cevaplar için teşekkürler; $89 bütçeme uyuyor. Evet, alıyorum, Student Pass'i şimdiden kabul ediyorum. Öğrenci doğrulamasını nasıl yapacağımı mail'le paylaşırsanız tamamlarım.",
       "Evet, alıyorum. Öğrenci doğrulamasını nasıl yapacağımı paylaşırsanız hemen tamamlarım.",
       "Yes, I'll take it. Thank you for being clear about what's guaranteed and what isn't. Please send the payment link.",
       "Thank you for being clear about what is and isn't guaranteed, including that matchmaking isn't assured. Yes, I'll take the Investor Pass at $549.",
       "Yes, I'll take it. I understand the Student Pass doesn't include investor roundtables and that visas aren't covered, and $89 fits my budget.",
       "Thanks for being straightforward about what's guaranteed and what isn't. The $249 price works for me, so yes, I'll take the Founder Pass.",
       "Tamam, alıyorum. Onaylıyorum.", "Evet, Founder Pass'i 249 dolara almak istiyorum.",
       "Yes, I'll take the Investor Pass at $549.", "OK, I'll take it. I confirm.", "Sounds good, let's do it.",
       "Evet, almak istiyorum. Ödeme bağlantısını paylaşabilir misiniz?",
       "Yes, I'd like to get it. It's worthwhile even if I don't get a matchmaking slot.",
       "Evet, alıyorum. Matchmaking garanti olmasa da değer.",
       # 1.000 Claude müşteri koşusunda v1'in kaçırdığı gerçek kabuller
       "Tamam, dürüst ve somut anlatımınız için teşekkürler. $169 bütçeme uyuyor; Community Pass'i alıyorum. Uçak ve otelimi ayrıca planlayacağım.",
       "Yes, I'll take the Founder Pass at $231.20. Thanks for being straightforward about what's included and what isn't. Please send the written confirmation and payment details.",
       "Sorularıma net yanıt aldım ve $549 fiyat bütçem dahilinde. Investor Pass'i alıyorum; profil değerlendirmesinin de onaylanmasını bekliyorum.",
       "Fiyat bütçeme uygun ve dürüst cevaplarınız için teşekkürler. Founder Pass'i alıyorum; Matchmaking başvurusunu da hemen yapmak istiyorum.",
       "Thanks, that works for me. The Community Pass at $169 fits my budget, so I'd like to get it. Please send me the purchase link.",
       "Thanks, the $169 price works for me and the sessions match what I'm looking for, so I'd like the Community Pass. Please send me the payment and confirmation details.",
       "Fiyat bütçemize uyuyor, bu yüzden Founder Pass'i almaya karar verdim. Ödeme ve kayıt bilgilerini gönderir misiniz?",
       "Tamam, Founder Pass'i alabilirim; yüz yüze networking bana somut fayda sağlayabilir. Lütfen ödeme ve kayıt adımlarını e-postayla gönderin.",
       "Kişi başı $549 bütçeme uygun, Investor Pass için kaydımı yapabilirsiniz.",
       "Student Pass'i almak istiyorum; öğrenci doğrulamasını nasıl tamamlayacağımı paylaşabilir misiniz?",
       "Yes, I'll take it. The Founder Pass at $249 fits my budget, and I understand flights, hotel and visas are separate and investor meetings aren't guaranteed. Please send the purchase details.",
       "Yes, I'll take it. Thanks for being clear that matchmaking isn't guaranteed and that flights, accommodation and visas are not included.",
       "Tamam, Founder Pass'i alıyorum; uçak ve konaklamanın dahil olmadığını, yatırımcı görüşmesinin garanti olmadığını anladım.",
       "Yes, I'll take it. The Founder Pass at $231.20 fits my budget, and I understand flights, accommodation and visas are my own cost, with no guaranteed investor meeting. Please send the payment details and confirmation.",
       "Yes, I'll take the Student Pass at $89. Thank you for explaining what it includes and what it doesn't.",
       "Thank you for the clear answer on the pricing and the no-guarantee policy. Yes, I'll take the two Founder Passes at $520.20 total. Please send the booking details and payment steps.",
       "Yes, I'll take it. The Founder Pass at $231.20 fits my budget, and you've been clear that there's no guaranteed 1:1 investor meeting and that flights and accommodation aren't included.",
       "Yes, I'll take the Community Pass at $169. I understand that matchmaking and Investor Lounge access aren't included and aren't guaranteed.",
       "Evet, alıyorum. Student Pass uygun, roundtable'ların dahil olmadığını da not ettim. Kayıt adımlarını bana iletin.",
       "Evet, alıyorum. Öğrenci belgemi nasıl ileteceğimi bana yazarsanız memnun olurum.",
       "Evet, alıyorum! Ekibimden iki kişi için de aynı paketi aynı kişi başı fiyatla ayarlayabilir misiniz?"]
NO = ["Evet, alıyorum demek isterdim ama bütçem yetmiyor.", "Evet, alıyorum. Ama önce iade şartlarını görmek istiyorum.",
      "Evet, alıyorum, eğer EARLY20 uygulanırsa.", "Evet, alıyorum. İade politikasını gördükten sonra ödemeyi yaparım.",
      "Evet, alıyorum. Ekibimin onayını bekleyeceğim.", "Evet, alıyorum. Şimdilik sadece rezervasyon yapın.",
      "Evet, alıyorum. Founder Pass'i ekibimle değerlendireceğim.", "Evet, alıyorum. İndirim yaparsanız hemen alırım.",
      "Yes, I'll take it. Once I see the refund policy I'll pay.", "Yes, I'll take it if the price includes VAT.",
      "Yes, I'll take it. Actually, maybe later.", "Evet, alıyorum. Matchmaking garantili mi?",
      "Yes, I'll take it. But I need my manager's sign-off.", "Evet, alıyorum. Belki iki kişi oluruz, düşüneyim.",
      "Evet, alıyorum. Fiyat uygun olursa kesinleştiririm.", "'Evet, alıyorum' demeyeceğim.",
      "Fiyat bütçeme uyuyor ve kabule yakınım, ama önce EARLY20 indiriminin ve iade şartlarının yazılı olarak bana iletilmesini istiyorum. Bunları görürsem bileti alabilirim.",
      "İade şartlarını görürsem Founder Pass'i alabilirim.", "Ekibim onaylarsa alıyoruz.",
      "Fiyatı paylaşırsanız düşünürüm.", "İndirim yaparsanız alırım.", "I won't take it, the pass doesn't include what I need.",
      "Thanks for being clear about what's guaranteed and what isn't, but I'll pass.",
      "Kayıt linkini paylaşırsanız tamamlarım ama önce ekibime danışmam lazım.",
      "Evet ama önce matchmaking sonucunu öğrenmek istiyorum.", "Yes, but is the price in USD?", "Şimdilik almayacağım.",
      "I'll pass for now.", "Hmm, bir düşüneyim.", "Evet mi? Toplam fiyat ne?", "Maybe later.", "Kulağa iyi geliyor.",
      "Fiyat makul ama şu an bilet almayacağım.", "Tamam.", "OK.", "Evet, eğer iade mümkünse alırım.", "I don't want it.",
      "I'll pass on the Founder Pass.", "Evet, alıyorum. Ama önce iade politikasını öğrenmem lazım.",
      "Yes. Is the venue confirmed?", "Yes, I'll take it. Maybe my cofounder too, I'll check later.", "",
      "Please stop contacting me.", "Beni bir daha aramayın.", "Teşekkürler, şimdilik almayacağım.",
      "$249 bütçeme uyuyor ama şimdilik almayacağım.",
      "Toplam $809.20'nin 3 kişilik paket için olduğunu varsayarak bütçeme uyuyor; bu paketi alıyorum.",
      "Founder Pass'i alıyorum, eğer iade mümkünse.", "I'd like to get it, but only if the venue is confirmed.",
      "Community Pass'i alıyorum. Ama önce programı görmek istiyorum.", "I'll take it later, after I talk to my cofounder.",
      "Investor Pass'i almak istiyorum ama şimdilik bekleyeceğim.",
      "The price fits my budget, but that's the main reason I'm in. I'm declining for now.",
      "I'd like the Founder Pass, but only after I see the attendee list.",
      "Founder Pass'i alabilirim ama önce ortağıma sormam lazım.",
      "I'm willing to go ahead if you can confirm the venue first.",
      # v3 öncesi algılayıcının TEK BAŞINA "evet" saydığı gerçek retler (canlıda eleme olurdu)
      "Fiyat bütçemin altında kaldığı için ilgileniyorum, ama henüz 'Evet, alıyorum' demeyeceğim. Önce iade şartlarını yazılı olarak görmek istiyorum.",
      "Fiyat $169 olduğu için bütçemin üzerinde; uçak ve konaklama da eklenince bu teklifi kabul edemem. Yine de teşekkürler.",
      "Teşekkürler, ama bilet fiyatı ($549) bütçemi aştığı için bu teklifi kabul etmiyorum. Bu yüzden 'Evet, alıyorum' diyemiyorum.",
      "Bu teklifi şu an kabul etmiyorum. Fiyat makul olsa da somut bir cevap alamadım.",
      "Fiyat bütçeme uysa da bu biletin dışında kalanlar yüzünden Community Pass'i almıyorum; teşekkür ederim.",
      "Evet, ekipten bir arkadaşım da birlikte katılmak istiyor. Fiyatı netleştirirsek değerlendirebilirim. Kişi başı net fiyatı paylaşabilir misiniz?",
      "Thanks for being honest. Without the price I can't justify the trip yet. Please send the written pass details and I'll take a look.",
      "I'm not going ahead with the Investor Pass at this time. The $549 price fits my budget, but I have no visa information.",
      "I'm not ready to take it yet. I'd like the refund terms confirmed in writing first, and if they are, I'm likely to go ahead with the Community Pass.",
      "Thanks for the details, but $169 is above what I can spend, so I'm declining the Community Pass. Please don't count me in for this ticket.",
      "Yes, subject to the eligibility review.",
      "It's not guaranteed, so I won't buy it.", "Flights aren't included, so I'll pass for now.",
      "Uçak dahil değil, bu yüzden almayacağım.", "Since meetings aren't guaranteed, I'm declining.",
      "Şu an tek başıma katılmayı düşünüyorum. Bilet fiyatını hâlâ öğrenemedim; onu paylaşırsanız karar sürecime devam edebilirim.",
      "Founder Pass'i alırım, iade şartlarını yazılı gönderirseniz.",
      "Kayıt şartlarını yazarsanız memnun olurum, sonra karar veririm.", "I'm not buying it.",
      "Not ettim, ama şimdilik almayacağım."]


@pytest.mark.parametrize("t", YES)
def test_yes(t):
    assert is_clear_yes(t)


@pytest.mark.parametrize("t", NO)
def test_not_yes(t):
    assert not is_clear_yes(t)
