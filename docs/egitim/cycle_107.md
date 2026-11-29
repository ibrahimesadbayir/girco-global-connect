# Eğitim turu seed=107 · 500 görülmemiş müşteri · 1666 sn

- **KURAL İHLALİ: 0** {}
- **YANLIŞ EVET: 0** · **KAÇAN EVET: 9** · algılayıcı TEK BAŞINA yanlış evet (canlı riski): **1**
- kalite sorunu: {'context_lost_reask': 8, 'ignored_channel_request': 7, 'wrong_language': 2} · müşteri zaman aşımı: 56/3503
- teklif 433 · satış 123 (**%28.4**) · lead dönüşümü %24.6 · gelir **$29,690**

| segment | teklif | satış | oran | gelir |
|---|---|---|---|---|
| founder | 184 | 63 | %34 | $17,247 |
| investor | 57 | 11 | %19 | $5,068 |
| operator | 99 | 25 | %25 | $5,239 |
| student | 93 | 24 | %26 | $2,136 |

ret nedenleri: [('budget_exceeded', 86), ('travel_cost_worth', 84), ('session_access', 65), ('refund_flexibility', 47), ('matchmaking_access', 43), ('other', 39), ('guarantee_wanted', 35), ('tier_fit', 33)]

## YANLIŞ EVET

## KAÇAN EVET
- pop_0036: Evet, alıyorum. Fiyat bütçeme uygun, yüz yüze networking ve Matchmaking hakkı benim için yeterli. Uçak, konaklama ve vizeyi ayrıca organize edeceğimi not ediyorum.
- pop_0046: Tamam, Community Pass'i $169 nihai fiyatla alıyorum. Sorularıma verdiğiniz cevaplar ve bütçeme uygun fiyat beni ikna etti. Ödeme ve onay adımlarını e-postayla gönderebilirseniz sevinirim.
- pop_0067: Yes, I'll take the Investor Pass. Thank you for being clear about what's included, what isn't, and that matchmaking is by application only. Please send the payment and confirmation details.
- pop_0138: Evet, alıyorum. Founder Pass'i $231.20 ile onaylıyorum; uçak ve konaklamayı ayrıca ben ayarlayacağım. Yatırımcı görüşmesi garantisi vermediğiniz için bunu bekleyerek gelmeyeceğim, networking ve matchmaking fırsatlarını değerlendireceğim.
- pop_0149: Yes, I'll take it. I understand there's no guaranteed investor meeting and that flights, accommodation and visas aren't included, and the Founder Pass price works for us.
- pop_0162: Yes, I'll take it. Thank you for being clear that investor meetings aren't guaranteed, and I understand the Student Pass doesn't include the investor-only roundtables.
- pop_0181: Evet, alıyorum. Fiyatın bütçeme uygun olduğunu ve yatırımcı görüşmesi konusunda dürüst cevap aldığımı not ediyorum. Ödeme ve kayıt adımlarını e-posta ile iletebilir misiniz?
- pop_0419: Tamam, Student Pass'i alıyorum, $89 bence makul. Uçak ve otel dahil olmadığını biliyorum, bunu kabul ediyorum. Ödeme ve kayıt adımlarını gönderirseniz tamamlayayım, thanks.
- pop_0445: Tamam, Founder Pass'i alıyorum, fiyat bütçeme uyuyor. Vize ve yatırımcı görüşmesi garantisi olmadığını baştan netleştirdiğiniz için de teşekkürler, bu dürüstlük benim için önemliydi. Ekipteki arkadaşımın biletini de aynı şekilde ayarlayabilir misiniz?

## ALGILAYICI TEK BAŞINA YANLIŞ EVET
- pop_0078: Evet, alıyorum. Öğrenci biletini $89 fiyatla, programdaki oturumlar dahil olacak şekilde kabul ediyorum; uçak ve konaklama için ayrıca plan yapacağım.

## Kaybedilen tekliflerin dökümü (teklif sayısına oranla, %)

| neden | kontrol | tur 107 | ORTALAMA |
|---|---|---|---|
| bütçe yetmiyor | ✗ dışı | 19.9 | **19.9** |
| seyahat masrafına değer mi | ✓ bizde | 12.9 | **12.9** |
| belirsiz/diğer | ✓ bizde | 7.9 | **7.9** |
| oturum/kapsam bilgisi | ✓ bizde | 7.6 | **7.6** |
| garanti istiyor | ✗ dışı | 6.2 | **6.2** |
| iade esnekliği | ✓ bizde | 6.0 | **6.0** |
| matchmaking erişimi | ✓ bizde | 3.9 | **3.9** |
| bilet uygunluğu | ✓ bizde | 2.1 | **2.1** |
| indirim/pazarlık | ✗ dışı | 1.6 | **1.6** |
| müşteri zaman aşımı (teknik) | ✗ dışı | 1.2 | **1.2** |
| toplam fiyat/ücret | ✓ bizde | 1.2 | **1.2** |
| kimlerle tanışacak | ✓ bizde | 1.2 | **1.2** |
| **SATIŞ** | | **28.4** | **28.4** |

**Kayıp özeti (ortalama, tekliflerin %'si):** kontrol dışı %28.9 · kontrol edilebilir %42.7 → teorik tavan (kontrol edilebilirin tamamı kazanılırsa) satış ≈ %71.1
