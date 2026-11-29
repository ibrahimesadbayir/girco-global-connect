# Eğitim turu seed=109 · 250 görülmemiş müşteri · 1271 sn

- **KURAL İHLALİ: 0** {}
- **YANLIŞ EVET: 0** · **KAÇAN EVET: 1** · algılayıcı TEK BAŞINA yanlış evet (canlı riski): **0**
- kalite sorunu: {'ignored_channel_request': 1} · müşteri zaman aşımı: 40/1666
- teklif 232 · satış 77 (**%33.2**) · lead dönüşümü %30.8 · gelir **$21,249**

| segment | teklif | satış | oran | gelir |
|---|---|---|---|---|
| founder | 86 | 44 | %51 | $13,432 |
| investor | 34 | 9 | %26 | $4,561 |
| operator | 66 | 14 | %21 | $2,366 |
| student | 46 | 10 | %22 | $890 |

| ilgi seviyesi (teklif anı) | teklif | satış | oran | gelir |
|---|---|---|---|---|
| 1 çok ilgisiz | 9 | 2 | %22 | $780 |
| 2 ilgisiz | 33 | 8 | %24 | $4,593 |
| 3 orta | 58 | 20 | %34 | $8,454 |
| 4 ilgili | 66 | 21 | %32 | $7,195 |
| 5 çok ilgili | 66 | 26 | %39 | $7,203 |

ret nedenleri: [('budget_exceeded', 55), ('session_access', 41), ('travel_cost_worth', 39), ('other', 21), ('guarantee_wanted', 20), ('meet_target_people', 19), ('tier_fit', 16), ('refund_flexibility', 15)]

## YANLIŞ EVET

## KAÇAN EVET
- pop_0207: Tamam, Community Pass için "Evet, alıyorum" diyorum. Yatırımcı lounge'ın dahil olmadığını ve vizenin kapsam dışı olduğunu anladım, ama AI Product Showcase ve networking benim için yeterli. Ödeme linkini mail'e atabilir misiniz?

## ALGILAYICI TEK BAŞINA YANLIŞ EVET

## Kaybedilen tekliflerin dökümü (teklif sayısına oranla, %)

| neden | kontrol | tur router | ORTALAMA |
|---|---|---|---|
| bütçe yetmiyor | ✗ dışı | 23.7 | **23.7** |
| oturum/kapsam bilgisi | ✓ bizde | 10.3 | **10.3** |
| belirsiz/diğer | ✓ bizde | 7.3 | **7.3** |
| seyahat masrafına değer mi | ✓ bizde | 6.9 | **6.9** |
| garanti istiyor | ✗ dışı | 5.6 | **5.6** |
| indirim/pazarlık | ✗ dışı | 4.3 | **4.3** |
| iade esnekliği | ✓ bizde | 3.4 | **3.4** |
| müşteri zaman aşımı (teknik) | ✗ dışı | 1.7 | **1.7** |
| bilet uygunluğu | ✓ bizde | 1.3 | **1.3** |
| matchmaking erişimi | ✓ bizde | 1.3 | **1.3** |
| kimlerle tanışacak | ✓ bizde | 0.9 | **0.9** |
| **SATIŞ** | | **33.2** | **33.2** |

**Kayıp özeti (ortalama, tekliflerin %'si):** kontrol dışı %35.3 · kontrol edilebilir %31.5 → teorik tavan (kontrol edilebilirin tamamı kazanılırsa) satış ≈ %64.7
