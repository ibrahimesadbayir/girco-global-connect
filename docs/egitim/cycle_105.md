# Eğitim turu seed=105 · 500 görülmemiş müşteri · 1754 sn

- **KURAL İHLALİ: 0** {}
- **YANLIŞ EVET: 0** · **KAÇAN EVET: 7** · algılayıcı TEK BAŞINA yanlış evet (canlı riski): **1**
- kalite sorunu: {'wrong_language': 9, 'context_lost_reask': 3, 'ignored_channel_request': 9} · müşteri zaman aşımı: 52/3525
- teklif 460 · satış 141 (**%30.7**) · lead dönüşümü %28.2 · gelir **$38,864**

| segment | teklif | satış | oran | gelir |
|---|---|---|---|---|
| founder | 192 | 68 | %35 | $20,240 |
| investor | 79 | 26 | %33 | $11,952 |
| operator | 109 | 29 | %27 | $5,070 |
| student | 80 | 18 | %22 | $1,602 |

ret nedenleri: [('travel_cost_worth', 86), ('other', 67), ('budget_exceeded', 56), ('guarantee_wanted', 53), ('session_access', 50), ('refund_flexibility', 43), ('matchmaking_access', 38), ('tier_fit', 33)]

## YANLIŞ EVET

## KAÇAN EVET
- pop_0036: Yes, I'll take it. The Founder Pass at $231.20 fits my budget, and I understand flights, accommodation and visas are my own cost, with no guaranteed investor meeting. Please send the payment details and confirmation.
- pop_0068: Evet, alıyorum. Kişi başı yaklaşık 260 dolar olduğu için bütçeme uyuyor; yatırımcı görüşmesinin garanti olmadığını bildiğim için Matchmaking'i ek bir fırsat olarak değerlendireceğim.
- pop_0143: Yes, I'll take it. The total of $809.20 works out to about $270 per person, within my budget, and I appreciate that you were straightforward about what's not included and didn't promise investor outcomes. Please send the payment details and the pass confirmation for all three of us.
- pop_0183: Tamam, alıyorum, Founder Pass için yeterli; uçak ve otel işini ayrıca kendim hallederim. Ekip arkadaşlarım için de aynı fiyatın geçerli olup olmadığını e-postada teyit edebilir misiniz?
- pop_0301: Evet, alıyorum. Uçak, konaklama ve vize masraflarının dahil olmadığını ve yatırımcı görüşmesinin garanti olmadığını netleştirdiğiniz için teşekkürler; Founder Pass'i $231.20 fiyatla kendi planımla birlikte değerlendireceğim.
- pop_0480: Yes, I'll take the Student Pass at $89. Thank you for explaining what it includes and what it doesn't.
- pop_0483: Evet, alıyorum. Founder Pass için $249 uygun, uçak ve konaklamayı da ayrıca planlayacağım. Kampanya kodunu uyguladığınızdan emin olur musunuz?

## ALGILAYICI TEK BAŞINA YANLIŞ EVET
- pop_0177: Şu an tek başıma katılmayı düşünüyorum, ekipten biriyle birlikte gelecek kimse yok. Bilet fiyatını hâlâ öğrenemedim; onu paylaşırsanız karar sürecime devam edebilirim.
