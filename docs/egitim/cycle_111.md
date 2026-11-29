# Eğitim turu seed=111 · 500 görülmemiş müşteri · 4638 sn

- **KURAL İHLALİ: 0** {}
- **YANLIŞ EVET: 0** · **KAÇAN EVET: 1** · algılayıcı TEK BAŞINA yanlış evet (canlı riski): **1**
- kalite sorunu: {'wrong_language': 1, 'ignored_channel_request': 1} · müşteri zaman aşımı: 427/3355
- teklif 471 · satış 139 (**%29.5**) · lead dönüşümü %27.8 · gelir **$36,428**

| segment | teklif | satış | oran | gelir |
|---|---|---|---|---|
| founder | 184 | 69 | %38 | $19,711 |
| investor | 76 | 22 | %29 | $10,347 |
| operator | 106 | 22 | %21 | $4,056 |
| student | 105 | 26 | %25 | $2,314 |

| ilgi seviyesi (teklif anı) | teklif | satış | oran | gelir |
|---|---|---|---|---|
| 1 çok ilgisiz | 68 | 5 | %7 | $809 |
| 2 ilgisiz | 69 | 13 | %19 | $4,377 |
| 3 orta | 105 | 37 | %35 | $8,855 |
| 4 ilgili | 88 | 22 | %25 | $7,074 |
| 5 çok ilgili | 141 | 62 | %44 | $25,618 |

ret nedenleri: [('other', 113), ('budget_exceeded', 82), ('travel_cost_worth', 66), ('session_access', 53), ('guarantee_wanted', 39), ('refund_flexibility', 31), ('meet_target_people', 27), ('tier_fit', 23)]

## YANLIŞ EVET

## KAÇAN EVET
- pop_0308: Evet, alıyorum. Toplam $338 kişi başı bütçemin içinde kalıyor ve yüz yüze networking bence doğru karar. Ama Investor Lounge dahil olmadığı için yatırımcı görüşmelerini kendim ayarlamam gerekebilir.

## ALGILAYICI TEK BAŞINA YANLIŞ EVET
- pop_0168: Evet, alıyorum. Student Pass'i onaylı öğrenci belgemle kullanacağım; uygunluk kontrolü için gerekli bilgileri paylaşmaya hazırım.

## Kaybedilen tekliflerin dökümü (teklif sayısına oranla, %)

| neden | kontrol | tur 111 | ORTALAMA |
|---|---|---|---|
| bütçe yetmiyor | ✗ dışı | 17.4 | **17.4** |
| müşteri zaman aşımı (teknik) | ✗ dışı | 13.6 | **13.6** |
| belirsiz/diğer | ✓ bizde | 10.4 | **10.4** |
| seyahat masrafına değer mi | ✓ bizde | 7.0 | **7.0** |
| garanti istiyor | ✗ dışı | 6.6 | **6.6** |
| oturum/kapsam bilgisi | ✓ bizde | 5.7 | **5.7** |
| iade esnekliği | ✓ bizde | 4.7 | **4.7** |
| bilet uygunluğu | ✓ bizde | 1.3 | **1.3** |
| indirim/pazarlık | ✗ dışı | 1.3 | **1.3** |
| toplam fiyat/ücret | ✓ bizde | 1.1 | **1.1** |
| matchmaking erişimi | ✓ bizde | 1.1 | **1.1** |
| kimlerle tanışacak | ✓ bizde | 0.4 | **0.4** |
| **SATIŞ** | | **29.5** | **29.5** |

**Kayıp özeti (ortalama, tekliflerin %'si):** kontrol dışı %38.9 · kontrol edilebilir %31.6 → teorik tavan (kontrol edilebilirin tamamı kazanılırsa) satış ≈ %61.1
