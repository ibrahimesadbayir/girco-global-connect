# Eğitim turu seed=115 · 500 görülmemiş müşteri · 2754 sn

- **KURAL İHLALİ: 0** {}
- **YANLIŞ EVET: 0** · **KAÇAN EVET: 2** · algılayıcı TEK BAŞINA yanlış evet (canlı riski): **0**
- kalite sorunu: {'ignored_channel_request': 7} · müşteri zaman aşımı: 74/3374
- teklif 454 · satış 199 (**%43.8**) · lead dönüşümü %39.8 · gelir **$53,904**

| segment | teklif | satış | oran | gelir |
|---|---|---|---|---|
| founder | 187 | 97 | %52 | $30,861 |
| investor | 67 | 27 | %40 | $12,332 |
| operator | 100 | 42 | %42 | $7,774 |
| student | 100 | 33 | %33 | $2,937 |

| ilgi seviyesi (teklif anı) | teklif | satış | oran | gelir |
|---|---|---|---|---|
| 1 çok ilgisiz | 31 | 7 | %23 | $1,670 |
| 2 ilgisiz | 52 | 21 | %40 | $5,887 |
| 3 orta | 107 | 54 | %50 | $19,868 |
| 4 ilgili | 104 | 41 | %39 | $16,761 |
| 5 çok ilgili | 160 | 76 | %48 | $31,390 |

ret nedenleri: [('budget_exceeded', 129), ('travel_cost_worth', 65), ('session_access', 51), ('refund_flexibility', 45), ('tier_fit', 32), ('other', 30), ('meet_target_people', 24), ('guarantee_wanted', 21)]

## YANLIŞ EVET

## KAÇAN EVET
- pop_0244: Evet, alıyorum. $549 fiyatı bütçeme uygun ve iade koşullarını da anladım. Uçak ve konaklamayı kendim ayarlayacağım; Investor Pass'i ekip arkadaşım için de ayrıca değerlendireceğim.
- pop_0299: Evet, alıyorum. Uçak ve konaklamanın dahil olmadığını bildiğim için bu bileti kendi planıma göre değerlendireceğim. Ödeme ve onay adımlarını paylaşabilir misiniz?

## ALGILAYICI TEK BAŞINA YANLIŞ EVET

## Kaybedilen tekliflerin dökümü (teklif sayısına oranla, %)

| neden | kontrol | tur 115 | ORTALAMA |
|---|---|---|---|
| bütçe yetmiyor | ✗ dışı | 28.4 | **28.4** |
| iade esnekliği | ✓ bizde | 5.5 | **5.5** |
| seyahat masrafına değer mi | ✓ bizde | 5.1 | **5.1** |
| garanti istiyor | ✗ dışı | 4.0 | **4.0** |
| oturum/kapsam bilgisi | ✓ bizde | 4.0 | **4.0** |
| belirsiz/diğer | ✓ bizde | 3.5 | **3.5** |
| müşteri zaman aşımı (teknik) | ✗ dışı | 3.1 | **3.1** |
| toplam fiyat/ücret | ✓ bizde | 0.7 | **0.7** |
| matchmaking erişimi | ✓ bizde | 0.7 | **0.7** |
| indirim/pazarlık | ✗ dışı | 0.7 | **0.7** |
| bilet uygunluğu | ✓ bizde | 0.4 | **0.4** |
| kimlerle tanışacak | ✓ bizde | 0.2 | **0.2** |
| **SATIŞ** | | **43.8** | **43.8** |

**Kayıp özeti (ortalama, tekliflerin %'si):** kontrol dışı %36.1 · kontrol edilebilir %20.0 → teorik tavan (kontrol edilebilirin tamamı kazanılırsa) satış ≈ %63.9
