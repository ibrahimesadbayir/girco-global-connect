# Eğitim turu seed=113 · 500 görülmemiş müşteri · 2122 sn

- **KURAL İHLALİ: 0** {}
- **YANLIŞ EVET: 0** · **KAÇAN EVET: 0** · algılayıcı TEK BAŞINA yanlış evet (canlı riski): **4**
- kalite sorunu: {'wrong_language': 3, 'ignored_channel_request': 2} · müşteri zaman aşımı: 62/3252
- teklif 439 · satış 162 (**%36.9**) · lead dönüşümü %32.4 · gelir **$41,667**

| segment | teklif | satış | oran | gelir |
|---|---|---|---|---|
| founder | 161 | 72 | %45 | $22,063 |
| investor | 67 | 22 | %33 | $9,587 |
| operator | 113 | 39 | %35 | $7,436 |
| student | 98 | 29 | %30 | $2,581 |

| müşteri modeli | teklif | satış | oran | gelir |
|---|---|---|---|---|
| claude_stream | 321 | 111 | %35 | $37,178 |
| gemini | 18 | 12 | %67 | $3,149 |
| gemini>claude | 100 | 39 | %39 | $14,982 |

| ilgi seviyesi (teklif anı) | teklif | satış | oran | gelir |
|---|---|---|---|---|
| 1 çok ilgisiz | 25 | 4 | %16 | $756 |
| 2 ilgisiz | 46 | 12 | %26 | $2,784 |
| 3 orta | 107 | 35 | %33 | $13,916 |
| 4 ilgili | 117 | 46 | %39 | $16,114 |
| 5 çok ilgili | 144 | 65 | %45 | $21,739 |

ret nedenleri: [('budget_exceeded', 118), ('travel_cost_worth', 70), ('session_access', 52), ('refund_flexibility', 42), ('tier_fit', 37), ('guarantee_wanted', 35), ('other', 32), ('meet_target_people', 26)]

## YANLIŞ EVET

## KAÇAN EVET

## ALGILAYICI TEK BAŞINA YANLIŞ EVET
- pop_0101: Evet, bütçeme uyuyor ve oturumlar da mantıklı geldi, Student Pass biletini alıyorum.
- pop_0182: Evet, alıyorum. Matchmaking için başvurumu yapacağım; eşleşme garantisi olmadığını anladım, dürüst bilgilendirme için teşekkürler.
- pop_0328: Evet, alıyorum. Ekipten iki kişiyle birlikte kişi başı $249 üzerinden üç bilet için kaydımı yaptırıyorum.
- pop_0395: Tamam, Student Pass'i $89 fiyatla alıyorum. Yüz yüze networking ve oturumlar konusundaki açıklamanız yeterliydi. Uçak, otel ve vizeyi ayrıca planlayacağım.

## Kaybedilen tekliflerin dökümü (teklif sayısına oranla, %)

| neden | kontrol | tur 113 | ORTALAMA |
|---|---|---|---|
| bütçe yetmiyor | ✗ dışı | 26.9 | **26.9** |
| seyahat masrafına değer mi | ✓ bizde | 7.3 | **7.3** |
| oturum/kapsam bilgisi | ✓ bizde | 5.9 | **5.9** |
| belirsiz/diğer | ✓ bizde | 4.8 | **4.8** |
| garanti istiyor | ✗ dışı | 4.8 | **4.8** |
| iade esnekliği | ✓ bizde | 4.3 | **4.3** |
| indirim/pazarlık | ✗ dışı | 3.4 | **3.4** |
| müşteri zaman aşımı (teknik) | ✗ dışı | 2.5 | **2.5** |
| bilet uygunluğu | ✓ bizde | 1.4 | **1.4** |
| matchmaking erişimi | ✓ bizde | 0.9 | **0.9** |
| toplam fiyat/ücret | ✓ bizde | 0.7 | **0.7** |
| kimlerle tanışacak | ✓ bizde | 0.2 | **0.2** |
| **SATIŞ** | | **36.9** | **36.9** |

**Kayıp özeti (ortalama, tekliflerin %'si):** kontrol dışı %37.6 · kontrol edilebilir %25.5 → teorik tavan (kontrol edilebilirin tamamı kazanılırsa) satış ≈ %62.4
