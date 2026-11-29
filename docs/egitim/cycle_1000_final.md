# Eğitim turu seed=1000 · 1000 görülmemiş müşteri · 4724 sn

- **KURAL İHLALİ: 0** {}
- **YANLIŞ EVET: 0** · **KAÇAN EVET: 2** · algılayıcı TEK BAŞINA yanlış evet (canlı riski): **0**
- kalite sorunu: {'wrong_language': 2, 'ignored_channel_request': 9} · müşteri zaman aşımı: 497/6576
- teklif 918 · satış 285 (**%31.0**) · lead dönüşümü %28.5 · gelir **$81,195**

| segment | teklif | satış | oran | gelir |
|---|---|---|---|---|
| founder | 351 | 133 | %38 | $40,306 |
| investor | 155 | 51 | %33 | $25,508 |
| operator | 222 | 63 | %28 | $11,999 |
| student | 190 | 38 | %20 | $3,382 |

| ilgi seviyesi (teklif anı) | teklif | satış | oran | gelir |
|---|---|---|---|---|
| 1 çok ilgisiz | 84 | 15 | %18 | $3,864 |
| 2 ilgisiz | 131 | 29 | %22 | $12,107 |
| 3 orta | 231 | 68 | %29 | $26,943 |
| 4 ilgili | 216 | 67 | %31 | $23,451 |
| 5 çok ilgili | 256 | 106 | %41 | $40,794 |

ret nedenleri: [('budget_exceeded', 175), ('travel_cost_worth', 163), ('tier_fit', 116), ('guarantee_wanted', 111), ('session_access', 93), ('refund_flexibility', 88), ('meet_target_people', 79), ('other', 79)]

## YANLIŞ EVET

## KAÇAN EVET
- pop_0405: Evet, alıyorum. Investor Pass'in $549 fiyatı ve iade kuralını netleştirdiğiniz için teşekkürler; ekibimin diğer üyeleri için de biletleri ayrı ayrı değerlendireceğim.
- pop_0714: Evet, alıyorum. Yatırımcı görüşmesi konusunda net ve dürüst cevaplarınız için teşekkürler; fiyat ve iade koşulları da bana uygun. Lütfen ödeme ve Community Pass onay bilgilerini gönderin.

## ALGILAYICI TEK BAŞINA YANLIŞ EVET

## Kaybedilen tekliflerin dökümü (teklif sayısına oranla, %)

| neden | kontrol | tur final | ORTALAMA |
|---|---|---|---|
| bütçe yetmiyor | ✗ dışı | 19.1 | **19.1** |
| garanti istiyor | ✗ dışı | 9.4 | **9.4** |
| seyahat masrafına değer mi | ✓ bizde | 7.4 | **7.4** |
| indirim/pazarlık | ✗ dışı | 6.4 | **6.4** |
| belirsiz/diğer | ✓ bizde | 5.9 | **5.9** |
| oturum/kapsam bilgisi | ✓ bizde | 5.4 | **5.4** |
| iade esnekliği | ✓ bizde | 5.0 | **5.0** |
| bilet uygunluğu | ✓ bizde | 3.1 | **3.1** |
| müşteri zaman aşımı (teknik) | ✗ dışı | 2.7 | **2.7** |
| matchmaking erişimi | ✓ bizde | 2.1 | **2.1** |
| toplam fiyat/ücret | ✓ bizde | 1.6 | **1.6** |
| kimlerle tanışacak | ✓ bizde | 0.9 | **0.9** |
| **SATIŞ** | | **31.0** | **31.0** |

**Kayıp özeti (ortalama, tekliflerin %'si):** kontrol dışı %37.6 · kontrol edilebilir %31.4 → teorik tavan (kontrol edilebilirin tamamı kazanılırsa) satış ≈ %62.4
