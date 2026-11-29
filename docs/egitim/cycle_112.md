# Eğitim turu seed=112 · 500 görülmemiş müşteri · 2516 sn

- **KURAL İHLALİ: 0** {}
- **YANLIŞ EVET: 0** · **KAÇAN EVET: 7** · algılayıcı TEK BAŞINA yanlış evet (canlı riski): **0**
- kalite sorunu: {'ignored_channel_request': 3} · müşteri zaman aşımı: 170/3343
- teklif 464 · satış 138 (**%29.7**) · lead dönüşümü %27.6 · gelir **$38,528**

| segment | teklif | satış | oran | gelir |
|---|---|---|---|---|
| founder | 189 | 76 | %40 | $22,903 |
| investor | 74 | 20 | %27 | $9,629 |
| operator | 107 | 24 | %22 | $4,394 |
| student | 94 | 18 | %19 | $1,602 |

| ilgi seviyesi (teklif anı) | teklif | satış | oran | gelir |
|---|---|---|---|---|
| 1 çok ilgisiz | 40 | 6 | %15 | $1,518 |
| 2 ilgisiz | 50 | 10 | %20 | $6,358 |
| 3 orta | 111 | 27 | %24 | $6,016 |
| 4 ilgili | 123 | 42 | %34 | $14,339 |
| 5 çok ilgili | 140 | 53 | %38 | $22,932 |

ret nedenleri: [('budget_exceeded', 99), ('travel_cost_worth', 90), ('session_access', 70), ('guarantee_wanted', 66), ('tier_fit', 54), ('meet_target_people', 40), ('refund_flexibility', 37), ('matchmaking_access', 35)]

## YANLIŞ EVET

## KAÇAN EVET
- pop_0005: Fiyat $89 ile bütçemin içinde kalıyor ve öğrenci biletiyle istediğim oturumlara erişebileceğimi netleştirdiğiniz için teşekkürler. Uçak, konaklama ve vize dahil olmadığını da biliyorum. Bu nedenle şimdilik almayı kabul ediyorum; öğrenci doğrulamasını da tamamlayacağım. Evet, alıyorum.
- pop_0024: Evet, alıyorum. Birebir görüşmenin garanti olmadığını açıkça söylediğiniz için teşekkürler, ama Matchmaking ve networking fırsatları benim için yeterli değer. Fiyat da uygun, o yüzden Founder Pass'i onaylıyorum.
- pop_0112: Evet, alıyorum. Kişi başı yaklaşık yüz altmış dolar olduğu için bütçeme uygun; iki Community Pass'i birlikte onaylıyorum, Investor Lounge'a girişimi ise kendi görüşmelerimle değerlendireceğim.
- pop_0230: Dürüst cevaplarınız ve $89 fiyat bütçeme uyduğu için Student Pass'i alıyorum: Evet, alıyorum. Yatırımcı görüşmesinin garanti olmadığını bildiğim için Matchmaking başvurusunu da ayrıca değerlendireceğim.
- pop_0299: Evet, alıyorum. Yatırımcı görüşmesinin garanti olmadığını açıkça söylediğiniz ve fiyatı net yazdığınız için teşekkürler. Ekipteki diğer kişi için de ayrı bilet almam gerekiyor; ödeme ve onay adımlarını WhatsApp üzerinden iletebilir misiniz?
- pop_0460: Tamam, Student Pass'i $89 fiyatla alıyorum. Uçak, konaklama ve vize dahil olmadığını bildiğim için bu bütçeye uygun buldum. Öğrenci doğrulamasını yapmak için gerekli bilgileri paylaşırsanız teşekkür ederim.
- pop_0473: Evet, alıyorum. Matchmaking'in garanti olmadığını ve başvuruya bağlı olduğunu anladım; başvuruyu yapıp onay sürecini bekleyeceğim. Ekip arkadaşlarım için ayrıca dönüş yapacağım.

## ALGILAYICI TEK BAŞINA YANLIŞ EVET

## Kaybedilen tekliflerin dökümü (teklif sayısına oranla, %)

| neden | kontrol | tur 112 | ORTALAMA |
|---|---|---|---|
| bütçe yetmiyor | ✗ dışı | 21.3 | **21.3** |
| garanti istiyor | ✗ dışı | 9.9 | **9.9** |
| oturum/kapsam bilgisi | ✓ bizde | 7.5 | **7.5** |
| seyahat masrafına değer mi | ✓ bizde | 7.1 | **7.1** |
| belirsiz/diğer | ✓ bizde | 5.6 | **5.6** |
| indirim/pazarlık | ✗ dışı | 4.7 | **4.7** |
| iade esnekliği | ✓ bizde | 4.3 | **4.3** |
| bilet uygunluğu | ✓ bizde | 4.1 | **4.1** |
| müşteri zaman aşımı (teknik) | ✗ dışı | 1.7 | **1.7** |
| matchmaking erişimi | ✓ bizde | 1.7 | **1.7** |
| toplam fiyat/ücret | ✓ bizde | 1.5 | **1.5** |
| kimlerle tanışacak | ✓ bizde | 0.6 | **0.6** |
| **SATIŞ** | | **29.7** | **29.7** |

**Kayıp özeti (ortalama, tekliflerin %'si):** kontrol dışı %37.7 · kontrol edilebilir %32.5 → teorik tavan (kontrol edilebilirin tamamı kazanılırsa) satış ≈ %62.3
