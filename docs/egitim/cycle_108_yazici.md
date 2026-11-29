# Eğitim turu seed=108 · 250 görülmemiş müşteri · 1408 sn

- **KURAL İHLALİ: 0** {}
- **YANLIŞ EVET: 0** · **KAÇAN EVET: 5** · algılayıcı TEK BAŞINA yanlış evet (canlı riski): **0**
- kalite sorunu: {'ignored_channel_request': 3, 'context_lost_reask': 1} · müşteri zaman aşımı: 26/1666
- teklif 216 · satış 55 (**%25.5**) · lead dönüşümü %22.0 · gelir **$13,193**

| segment | teklif | satış | oran | gelir |
|---|---|---|---|---|
| founder | 88 | 27 | %31 | $8,421 |
| investor | 35 | 4 | %11 | $1,436 |
| operator | 57 | 15 | %26 | $2,535 |
| student | 36 | 9 | %25 | $801 |

ret nedenleri: [('budget_exceeded', 50), ('guarantee_wanted', 41), ('travel_cost_worth', 38), ('session_access', 32), ('tier_fit', 27), ('matchmaking_access', 22), ('refund_flexibility', 21), ('meet_target_people', 17)]

## YANLIŞ EVET

## KAÇAN EVET
- pop_0025: Paket detaylarını ve matchmaking koşullarını netleştirdiğiniz için teşekkürler; Investor Pass ve 15 Mayıs eşleşme penceresi ilgimi çekti. Fiyat bilgisi olmadan uygunluğu değerlendiremem, bu yüzden bilet fiyatını yazılı olarak paylaşmanızı rica ederim.
- pop_0143: Yes, I'll take it. Thank you for being clear about what's guaranteed and what isn't. Please send the payment link and confirmation details to my email.
- pop_0166: Thank you for being clear about what is and isn't guaranteed, including that matchmaking isn't assured. Yes, I'll take the Investor Pass at $549. Please send the confirmation and payment details to the email address on my registration.
- pop_0183: Yes, I'll take it. I understand the Student Pass doesn't include investor roundtables and that visas aren't covered, and $89 fits my budget. Please send the registration details and payment link.
- pop_0239: Thanks for being straightforward about what's guaranteed and what isn't. The $249 price works for me, so yes, I'll take the Founder Pass. Please send the payment and confirmation details.

## ALGILAYICI TEK BAŞINA YANLIŞ EVET

## Kaybedilen tekliflerin dökümü (teklif sayısına oranla, %)

| neden | kontrol | tur yazici | ORTALAMA |
|---|---|---|---|
| bütçe yetmiyor | ✗ dışı | 23.1 | **23.1** |
| garanti istiyor | ✗ dışı | 13.9 | **13.9** |
| oturum/kapsam bilgisi | ✓ bizde | 8.8 | **8.8** |
| seyahat masrafına değer mi | ✓ bizde | 8.3 | **8.3** |
| belirsiz/diğer | ✓ bizde | 6.5 | **6.5** |
| iade esnekliği | ✓ bizde | 4.6 | **4.6** |
| indirim/pazarlık | ✗ dışı | 2.8 | **2.8** |
| matchmaking erişimi | ✓ bizde | 2.8 | **2.8** |
| bilet uygunluğu | ✓ bizde | 1.9 | **1.9** |
| toplam fiyat/ücret | ✓ bizde | 0.9 | **0.9** |
| müşteri zaman aşımı (teknik) | ✗ dışı | 0.5 | **0.5** |
| kimlerle tanışacak | ✓ bizde | 0.5 | **0.5** |
| **SATIŞ** | | **25.5** | **25.5** |

**Kayıp özeti (ortalama, tekliflerin %'si):** kontrol dışı %40.3 · kontrol edilebilir %34.3 → teorik tavan (kontrol edilebilirin tamamı kazanılırsa) satış ≈ %59.7
