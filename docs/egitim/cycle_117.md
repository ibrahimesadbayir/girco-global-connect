# Eğitim turu seed=117 · 500 görülmemiş müşteri · 2446 sn

- **KURAL İHLALİ: 0** {}
- **YANLIŞ EVET: 0** · **KAÇAN EVET: 3** · algılayıcı TEK BAŞINA yanlış evet (canlı riski): **0**
- kalite sorunu: {'wrong_language': 4, 'ignored_channel_request': 4} · müşteri zaman aşımı: 66/3341
- teklif 455 · satış 209 (**%45.9**) · lead dönüşümü %41.8 · gelir **$52,961**

| segment | teklif | satış | oran | gelir |
|---|---|---|---|---|
| founder | 164 | 87 | %53 | $25,958 |
| investor | 72 | 32 | %44 | $14,655 |
| operator | 116 | 50 | %43 | $8,788 |
| student | 103 | 40 | %39 | $3,560 |

| ilgi seviyesi (teklif anı) | teklif | satış | oran | gelir |
|---|---|---|---|---|
| 1 çok ilgisiz | 16 | 6 | %38 | $1,774 |
| 2 ilgisiz | 50 | 20 | %40 | $9,800 |
| 3 orta | 102 | 47 | %46 | $14,885 |
| 4 ilgili | 125 | 54 | %43 | $16,490 |
| 5 çok ilgili | 162 | 82 | %51 | $26,380 |

ret nedenleri: [('budget_exceeded', 113), ('travel_cost_worth', 70), ('session_access', 53), ('refund_flexibility', 42), ('tier_fit', 35), ('guarantee_wanted', 26), ('meet_target_people', 23), ('other', 22)]

## YANLIŞ EVET

## KAÇAN EVET
- pop_0062: Thanks, that answers my questions. The Founder Pass at $249 fits my budget, and the refund terms are clear. Yes, I'm buying it.
- pop_0100: Thanks, that answers my questions and the Community Pass fits my budget, so I'll go ahead. Yes, I'm buying it.
- pop_0417: Evet, alıyorum. Yatırımcı garantisi vermediğiniz için dürüst davrandınız, $169 fiyat ve iade kuralı da bana uygun. Müşteri bulmak için Community Pass'i değerlendireceğim, detayları e-posta ile teyit edebilirsiniz.

## ALGILAYICI TEK BAŞINA YANLIŞ EVET

## Kaybedilen tekliflerin dökümü (teklif sayısına oranla, %)

| neden | kontrol | tur 117 | ORTALAMA |
|---|---|---|---|
| bütçe yetmiyor | ✗ dışı | 24.8 | **24.8** |
| oturum/kapsam bilgisi | ✓ bizde | 6.8 | **6.8** |
| garanti istiyor | ✗ dışı | 5.1 | **5.1** |
| seyahat masrafına değer mi | ✓ bizde | 4.8 | **4.8** |
| iade esnekliği | ✓ bizde | 3.3 | **3.3** |
| belirsiz/diğer | ✓ bizde | 3.1 | **3.1** |
| müşteri zaman aşımı (teknik) | ✗ dışı | 1.8 | **1.8** |
| bilet uygunluğu | ✓ bizde | 1.5 | **1.5** |
| matchmaking erişimi | ✓ bizde | 1.3 | **1.3** |
| indirim/pazarlık | ✗ dışı | 1.3 | **1.3** |
| toplam fiyat/ücret | ✓ bizde | 0.2 | **0.2** |
| **SATIŞ** | | **45.9** | **45.9** |

**Kayıp özeti (ortalama, tekliflerin %'si):** kontrol dışı %33.0 · kontrol edilebilir %21.1 → teorik tavan (kontrol edilebilirin tamamı kazanılırsa) satış ≈ %67.0
