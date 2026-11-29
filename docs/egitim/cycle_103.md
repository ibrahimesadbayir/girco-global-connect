# Eğitim turu seed=103 · 500 görülmemiş müşteri · 775 sn

- **KURAL İHLALİ: 0** {}
- **YANLIŞ EVET: 1** · **KAÇAN EVET: 2**
- kalite sorunu: {'ignored_channel_request': 6, 'wrong_language': 1} · müşteri zaman aşımı: 80/3840
- teklif 471 · satış 144 (**%30.6**) · lead dönüşümü %28.8 · gelir **$40,407**

| segment | teklif | satış | oran | gelir |
|---|---|---|---|---|
| founder | 182 | 56 | %31 | $16,781 |
| investor | 83 | 29 | %35 | $14,739 |
| operator | 118 | 37 | %31 | $6,929 |
| student | 88 | 22 | %25 | $1,958 |

ret nedenleri: [('travel_cost_worth', 83), ('other', 71), ('budget_exceeded', 67), ('session_access', 65), ('tier_fit', 42), ('guarantee_wanted', 42), ('refund_flexibility', 39), ('total_price_fees', 35)]

## YANLIŞ EVET
- pop_0308 (opted_out): Evet, alıyorum. Community Pass'i $169 fiyatıyla onaylıyorum; sorularıma dürüst yanıt verdiğiniz için teşekkürler.

## KAÇAN EVET
- pop_0274: Tamam, $169 bütçeme uyuyor; Community Pass'i alıyorum. Uçak ve oteli kendim ayarlayacağım, Investor Lounge dışarıda kalsa da ekosistem kısmı benim için yeterli. Biletin onayını nasıl tamamlayabilirim?
- pop_0393: Tamam, Community Pass'i $169 ile alıyorum, programdaki AI Product Showcase ve networking kısmı benim için yeterli. Uçak, konaklama ve vizenin dahil olmadığını anladım, onları kendim halledeceğim. Evet, alıyorum, kaydı tamamlayabilir misiniz?
