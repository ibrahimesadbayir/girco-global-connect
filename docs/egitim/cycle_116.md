# Eğitim turu seed=116 · 500 görülmemiş müşteri · 3114 sn

- **KURAL İHLALİ: 0** {}
- **YANLIŞ EVET: 0** · **KAÇAN EVET: 7** · algılayıcı TEK BAŞINA yanlış evet (canlı riski): **0**
- kalite sorunu: {'ignored_channel_request': 2, 'wrong_language': 1} · müşteri zaman aşımı: 107/3348
- teklif 452 · satış 187 (**%41.4**) · lead dönüşümü %37.4 · gelir **$51,624**

| segment | teklif | satış | oran | gelir |
|---|---|---|---|---|
| founder | 194 | 95 | %49 | $30,644 |
| investor | 58 | 22 | %38 | $10,136 |
| operator | 120 | 45 | %38 | $8,619 |
| student | 80 | 25 | %31 | $2,225 |

| ilgi seviyesi (teklif anı) | teklif | satış | oran | gelir |
|---|---|---|---|---|
| 1 çok ilgisiz | 29 | 8 | %28 | $2,039 |
| 2 ilgisiz | 60 | 21 | %35 | $9,731 |
| 3 orta | 114 | 49 | %43 | $16,733 |
| 4 ilgili | 117 | 51 | %44 | $26,085 |
| 5 çok ilgili | 132 | 58 | %44 | $23,809 |

ret nedenleri: [('budget_exceeded', 132), ('travel_cost_worth', 73), ('refund_flexibility', 50), ('tier_fit', 41), ('session_access', 41), ('guarantee_wanted', 28), ('meet_target_people', 28), ('other', 26)]

## YANLIŞ EVET

## KAÇAN EVET
- pop_0031: Evet, alıyorum! Founder Pass $231.20 ve bütçeme uyuyor, yatırımcı görüşmesi garantisi olmadığını da açıkça söylediğiniz için güvendim. Ekip arkadaşım için de aynı kişi başı fiyatı geçerli olursa ayrıca bilet alacağım.
- pop_0118: Evet, alıyorum! Kişi başı yaklaşık 169 dolar, bütçemin içinde kalıyor. Uçak ve otel ayrı planlanacak, ama net cevabınız için teşekkürler. Fatura ve onay detaylarını e-postaya yazarsanız işlemi tamamlayalım.
- pop_0272: Tamam, Founder Pass için 'Evet, alıyorum' diyorum; yüz yüze networking ve Matchmaking başvurusu bana değer katar, yatırım garantisi olmadığını da anladım. Kayıt ve ödeme detaylarını WhatsApp'tan gönderin, teşekkürler!
- pop_0338: Yes, I'm in. Founder Pass at $231.20 per person works for our budget, and I understand there's no guaranteed one-on-one investor meeting, only the Matchmaking application.
- pop_0373: Tamam, dürüst ve net cevaplar için teşekkürler; Investor Pass için 'Evet, alıyorum', ben kendi biletimi alıyorum. Ekip arkadaşım için de ayrıca bir teklif gelirse bakarım. Bir sonraki adımı paylaşabilir misiniz?
- pop_0389: Evet, alıyorum. Yüz yüze güven konusunu dürüstçe cevapladınız ve $289 bütçemin altında, iade koşulları da net. Matchmaking'in garantisi olmadığını biliyorum, ama Washington'dan gelip doğru kişilerle tanışma fırsatını değerlendireceğim.
- pop_0483: Net anlatım için teşekkürler, bilet fiyatı da uygun. Yatırımcı garantisi olmadığını bildiğim için Matchmaking ve networking kısmını kendim de iyi değerlendireceğim. Evet, alıyorum; uçak ve otel planını ayrıca yapacağım.

## ALGILAYICI TEK BAŞINA YANLIŞ EVET

## Kaybedilen tekliflerin dökümü (teklif sayısına oranla, %)

| neden | kontrol | tur 116 | ORTALAMA |
|---|---|---|---|
| bütçe yetmiyor | ✗ dışı | 29.2 | **29.2** |
| seyahat masrafına değer mi | ✓ bizde | 7.1 | **7.1** |
| garanti istiyor | ✗ dışı | 4.6 | **4.6** |
| iade esnekliği | ✓ bizde | 4.4 | **4.4** |
| oturum/kapsam bilgisi | ✓ bizde | 4.0 | **4.0** |
| müşteri zaman aşımı (teknik) | ✗ dışı | 3.3 | **3.3** |
| belirsiz/diğer | ✓ bizde | 2.4 | **2.4** |
| matchmaking erişimi | ✓ bizde | 1.1 | **1.1** |
| bilet uygunluğu | ✓ bizde | 0.9 | **0.9** |
| indirim/pazarlık | ✗ dışı | 0.9 | **0.9** |
| kimlerle tanışacak | ✓ bizde | 0.7 | **0.7** |
| **SATIŞ** | | **41.4** | **41.4** |

**Kayıp özeti (ortalama, tekliflerin %'si):** kontrol dışı %38.1 · kontrol edilebilir %20.6 → teorik tavan (kontrol edilebilirin tamamı kazanılırsa) satış ≈ %61.9
