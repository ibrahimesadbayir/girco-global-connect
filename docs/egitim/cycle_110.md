# Eğitim turu seed=110 · 500 görülmemiş müşteri · 1528 sn

- **KURAL İHLALİ: 0** {}
- **YANLIŞ EVET: 0** · **KAÇAN EVET: 6** · algılayıcı TEK BAŞINA yanlış evet (canlı riski): **1**
- kalite sorunu: {'ignored_channel_request': 2} · müşteri zaman aşımı: 48/3325
- teklif 463 · satış 172 (**%37.1**) · lead dönüşümü %34.4 · gelir **$48,876**

| segment | teklif | satış | oran | gelir |
|---|---|---|---|---|
| founder | 172 | 75 | %44 | $25,664 |
| investor | 62 | 20 | %32 | $10,980 |
| operator | 132 | 44 | %33 | $9,295 |
| student | 97 | 33 | %34 | $2,937 |

| ilgi seviyesi (teklif anı) | teklif | satış | oran | gelir |
|---|---|---|---|---|
| 1 çok ilgisiz | 34 | 9 | %26 | $1,723 |
| 2 ilgisiz | 50 | 19 | %38 | $5,525 |
| 3 orta | 117 | 44 | %38 | $18,457 |
| 4 ilgili | 113 | 42 | %37 | $17,314 |
| 5 çok ilgili | 149 | 58 | %39 | $35,489 |

ret nedenleri: [('budget_exceeded', 99), ('session_access', 76), ('travel_cost_worth', 67), ('tier_fit', 45), ('meet_target_people', 36), ('guarantee_wanted', 34), ('other', 30), ('refund_flexibility', 29)]

## YANLIŞ EVET

## KAÇAN EVET
- pop_0051: Evet, alıyorum. Community Pass, $169 ile bütçemin altında kaldı, ve ağ kurma tarafı için uygun görünüyor. Uçak, konaklama ve vizeyi kendim halledeceğim, bunu netleştirdiğiniz için teşekkürler. Biletimi nasıl onaylayacağımı bana iletebilir misiniz?
- pop_0148: Evet, alıyorum. Fiyat bütçeme uyuyor, uçak ve konaklamanın dahil olmadığını da net anladım, yani beklentimi ona göre ayarlıyorum. Founder Pass'i Novaio için kurucu ortak arayışımda değerlendireceğim.
- pop_0168: Tamam, öneriniz ve fiyat uygun geldi; 3 kişilik Founder Pass için 'Evet, alıyorum' diyorum. Ödeme ve onay adımlarını bana yazılı gönderebilir misiniz, thanks!
- pop_0346: Evet, alıyorum. Community Pass $169 olduğuna göre bütçeme uyuyor; uçak, konaklama ve vizenin dahil olmadığını da biliyorum, onları ayrıca ayarlarım. Biletimi nasıl teyit edeceğimi bana yazabilir misiniz?
- pop_0379: Evet, alıyorum. Değer konusundaki dürüst cevabınız ve program detayları yeterli; kişi başı $231.20 bütçeme uygun. Ekip arkadaşım için de aynı Founder Pass'i ayarlarsanız, biletleri birlikte kesinleştirelim.
- pop_0399: Yes, I'll take it. Thanks for being straightforward that matchmaking isn't guaranteed. I understand the $549 price covers the Investor Pass only, and I'll arrange flights, accommodation and visas myself.

## ALGILAYICI TEK BAŞINA YANLIŞ EVET
- pop_0455: Şu an ekipte kimse yok, kurucu ortak arıyorum; bu yüzden tek kişilik bir bilet konusunda ilerleyeceğim. Ücret bilgisini de paylaşmadan karar veremeyeceğimi tekrar belirtmek isterim.

## Kaybedilen tekliflerin dökümü (teklif sayısına oranla, %)

| neden | kontrol | tur 110 | ORTALAMA |
|---|---|---|---|
| bütçe yetmiyor | ✗ dışı | 21.4 | **21.4** |
| oturum/kapsam bilgisi | ✓ bizde | 8.9 | **8.9** |
| seyahat masrafına değer mi | ✓ bizde | 8.2 | **8.2** |
| garanti istiyor | ✗ dışı | 6.5 | **6.5** |
| belirsiz/diğer | ✓ bizde | 5.0 | **5.0** |
| iade esnekliği | ✓ bizde | 4.3 | **4.3** |
| bilet uygunluğu | ✓ bizde | 2.2 | **2.2** |
| matchmaking erişimi | ✓ bizde | 1.9 | **1.9** |
| indirim/pazarlık | ✗ dışı | 1.9 | **1.9** |
| müşteri zaman aşımı (teknik) | ✗ dışı | 1.5 | **1.5** |
| toplam fiyat/ücret | ✓ bizde | 0.6 | **0.6** |
| kimlerle tanışacak | ✓ bizde | 0.4 | **0.4** |
| **SATIŞ** | | **37.1** | **37.1** |

**Kayıp özeti (ortalama, tekliflerin %'si):** kontrol dışı %31.3 · kontrol edilebilir %31.5 → teorik tavan (kontrol edilebilirin tamamı kazanılırsa) satış ≈ %68.7
