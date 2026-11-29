# Eğitim turu seed=114 · 500 görülmemiş müşteri · 2129 sn

- **KURAL İHLALİ: 0** {}
- **YANLIŞ EVET: 0** · **KAÇAN EVET: 2** · algılayıcı TEK BAŞINA yanlış evet (canlı riski): **2**
- kalite sorunu: {'ignored_channel_request': 2, 'wrong_language': 2} · müşteri zaman aşımı: 114/3360
- teklif 463 · satış 162 (**%35.0**) · lead dönüşümü %32.4 · gelir **$41,802**

| segment | teklif | satış | oran | gelir |
|---|---|---|---|---|
| founder | 168 | 75 | %45 | $22,596 |
| investor | 82 | 22 | %27 | $9,714 |
| operator | 117 | 40 | %34 | $7,267 |
| student | 96 | 25 | %26 | $2,225 |

| müşteri modeli | teklif | satış | oran | gelir |
|---|---|---|---|---|
| claude_stream | 388 | 134 | %35 | $47,694 |
| gemini>claude | 75 | 28 | %37 | $7,426 |

| ilgi seviyesi (teklif anı) | teklif | satış | oran | gelir |
|---|---|---|---|---|
| 1 çok ilgisiz | 35 | 5 | %14 | $1,269 |
| 2 ilgisiz | 50 | 14 | %28 | $2,906 |
| 3 orta | 116 | 35 | %30 | $13,299 |
| 4 ilgili | 111 | 32 | %29 | $12,360 |
| 5 çok ilgili | 151 | 76 | %50 | $25,285 |

ret nedenleri: [('budget_exceeded', 113), ('session_access', 76), ('travel_cost_worth', 75), ('tier_fit', 56), ('guarantee_wanted', 50), ('refund_flexibility', 36), ('meet_target_people', 33), ('discount_wanted', 28)]

## YANLIŞ EVET

## KAÇAN EVET
- pop_0227: Tamam, Community Pass için 'Evet, alıyorum', fiyat bütçeme uygun. Uçak ve otelimi ayrıca ayarlarım; ama Investor Lounge dışarıda kalacağı için bu bilette yatırımcı tarafını kaçırmayacağımdan emin olamıyorum, bunu unutmayın.
- pop_0411: Tamam, Founder Pass'i $249 ile alıyorum, Evet, alıyorum. Matchmaking'in kontenjana bağlı olduğunu bilerek, networking ve showcase kısmını da değerlendireceğim. Bilgi ve açıklık için teşekkürler.

## ALGILAYICI TEK BAŞINA YANLIŞ EVET
- pop_0220: Evet, alıyorum. Student Pass'i $89 fiyat ve belirtilen iade koşullarıyla kabul ediyorum; öğrenci doğrulamasını da tamamlayacağım.
- pop_0428: Yes, I'll take it. $169 is within my budget, and I understand the investor meetings aren't guaranteed, so I'm going in with realistic expectations. Please send me the purchase details.

## Kaybedilen tekliflerin dökümü (teklif sayısına oranla, %)

| neden | kontrol | tur 114 | ORTALAMA |
|---|---|---|---|
| bütçe yetmiyor | ✗ dışı | 24.4 | **24.4** |
| oturum/kapsam bilgisi | ✓ bizde | 8.9 | **8.9** |
| garanti istiyor | ✗ dışı | 7.8 | **7.8** |
| seyahat masrafına değer mi | ✓ bizde | 5.6 | **5.6** |
| belirsiz/diğer | ✓ bizde | 4.3 | **4.3** |
| indirim/pazarlık | ✗ dışı | 4.3 | **4.3** |
| iade esnekliği | ✓ bizde | 3.2 | **3.2** |
| kimlerle tanışacak | ✓ bizde | 1.5 | **1.5** |
| müşteri zaman aşımı (teknik) | ✗ dışı | 1.5 | **1.5** |
| matchmaking erişimi | ✓ bizde | 1.3 | **1.3** |
| toplam fiyat/ücret | ✓ bizde | 1.1 | **1.1** |
| bilet uygunluğu | ✓ bizde | 1.1 | **1.1** |
| **SATIŞ** | | **35.0** | **35.0** |

**Kayıp özeti (ortalama, tekliflerin %'si):** kontrol dışı %38.0 · kontrol edilebilir %27.0 → teorik tavan (kontrol edilebilirin tamamı kazanılırsa) satış ≈ %62.0
