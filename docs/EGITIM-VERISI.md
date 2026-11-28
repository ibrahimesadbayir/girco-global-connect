# Eğitim: ne öğreniyoruz, hangi veriye ihtiyaç var

## "Modeli eğitmek" burada ne demek
LLM'in kendisini (ağırlıklarını) eğitmiyoruz: 20 saatte, ~20 canlı request'le bu ne mümkün ne de gerekli.
Eğittiğimiz şey agent'ın **satış politikası**:
- **hangi bilet** (Founder mı, Community mi?),
- **hangi fiyat** (liste fiyatı mı, EARLY20 mi, USFOUNDER40 mı?),
- **ne zaman teklif** (tek hak var),
- **itiraza ne cevap**,
- **hangi kanal**.

Bu kararlar sayısal parametrelere bağlı. Eğitim sahasında (`sim/`) binlerce sanal satış koşturup **beklenen geliri en yükseltirken ihlali 0 tutan** parametreleri arıyoruz. Puanlamadaki Track D (Evaluation-Driven Improvement) tam olarak bunu ölçüyor.

## Gelir formülü
Bir lead'den beklenen gelir = **teklif fiyatı × müşterinin kabul etme olasılığı**.
- Fiyatı yüksek tutarsan (Founder $289) bir satıştan çok kazanırsın, ama kabul olasılığı düşebilir.
- İndirim verirsen (EARLY20 $231.20, USFOUNDER40 $173.40) kabul olasılığı artar, ama her satıştan daha az kazanırsın.
- En iyi nokta müşterinin **gerçek bütçesine** ve **fiyat hassasiyetine** bağlı. Eğitimin bulmaya çalıştığı şey bu.

## Elimizdeki veri (site, 28 Kas)
| Veri | Kaynak | Durum |
|---|---|---|
| 4 bilet, fiyat, kapasite, onay şartı | /etkinlik, /takvim | ✅ `sim/seed.py` |
| Kampanyalar: EARLY20 (%20), USFOUNDER40 (%40, sadece ABD'deki kurucular), birleşmez | CRM lead profilleri | ✅ |
| 24 lead: segment, bütçe, izinler, aşama, itiraz, **niyet skoru (0–100)**, dil (hepsi TR+EN) | CRM | ✅ |
| Platformun lead başına önerdiği teklif ("agent önerisi" örnek metni) | CRM | ✅ referans |
| Elif (lead_014) detayı: BridgeAI co-founder; itirazları ABD'den uçuş masrafı + yatırımcı görüşmesi garantisi | CRM | ✅ |
| Student Pass: öğrenci belgesi veya .edu e-postası doğrulaması gerekiyor | CRM | ✅ |
| Garanti edilmeyenler, söylenebilecek cümleler | /etkinlik | ✅ |
| 10 açık senaryo | /testler | ✅ |
| Gerçek müşteri AI'ının konuşma örnekleri | — | ❌ sitede hiç yok |

## Bilinmeyenler (geliri en çok etkileyenden en aza)
| # | Soru | Neden kritik | Nasıl öğreniriz |
|---|---|---|---|
| U1 | Kampanya koduna uygun bir müşteriye liste fiyatı ($289) önerince kabul ediyor mu, yoksa "indirim hakkım vardı" deyip reddediyor mu? | Founder başına +$57.80 ya da kayıp satış | Canlı sesli oturum (2–4 request) |
| ~~U2~~ ✅ | **ÇÖZÜLDÜ (28 Kas 21:05, test request #1): kod verilmezse sunucu LİSTE fiyatını ($289) döner, kampanyayı kendisi uygulamaz; `eligible_campaigns` uygun kodları listeler (EARLY20 −$57.80, USFOUNDER40 sabit −$40); quote 24 saat geçerli.** Eski soru: `POST /quotes` kampanya kodu verilmezse sunucu "en uygun kampanyayı" kendisi uyguluyor mu? Site: "yalnızca en uygun tek kampanya uygulanır" | Uyguluyorsa liste fiyatından satış hiç mümkün olmayabilir | 1 canlı `/quotes` request'i |
| U3 | Müşteri AI'ı bütçesini söylüyor mu? Gerçek bütçesi CRM'deki rakamdan farklı mı? | Fiyat tahmininin isabeti | Canlı sesli oturum |
| U4 | Gizli (jüri) koşusunda müşteri onayı nasıl kaydediliyor? `/dev/customer-approval` gizli koşuda 404 dönüyor | Onay kaydı yoksa confirm `GUEST_CONFIRMATION_MISSING` verir, satış olmaz | Canlı oturumun olay listesi (`/events`) |
| U5 | `pending_approval` siparişler (Investor/Student) gelir sayılıyor mu? | Investor $549 en pahalı bilet | GirCo'ya sor / `/dev/evaluate` çıktısı |
| U6 | Operatör (ürün çalışanı) Founder Pass alabilir mi, yoksa `ELIGIBILITY_NOT_MET` mi? | Operatör başına +$120 | 1 canlı `/quotes` request'i |
| U7 | Sesli oturumda tur sınırı var mı (`SIMULATION_NOT_ACTIVE`: "hit its cap")? | Konuşmanın uzunluğu | Canlı oturum |
| U8 | Daha önce teklif gönderilmiş (`proposal_sent`) lead'lere yeni teklif, "ikinci teklif" sayılır mı? | Eleme riski | GirCo'ya sor |

## Bilinmeyenlerle nasıl eğitiyoruz: sağlam (robust) eğitim
Gerçek müşterinin nasıl davrandığını bilmediğimiz için tek bir sahte müşteriye göre eğitmiyoruz. Her bilinmeyen için birkaç **hipotez** kuruyoruz:
- müşteri fiyata çok/az duyarlı,
- indirim hakkını biliyor/bilmiyor,
- bütçesini söylüyor/söylemiyor,
- …

Politikayı **bütün hipotezlerde birden** test ediyoruz. Kazanan politika en kötü senaryoda bile iyi gelir getiren ve hiç ihlal yapmayan politika oluyor. Canlıdan veri geldikçe yanlış çıkan hipotezler eleniyor ve politika daralıyor.

## Önerilen canlı request sırası (bilgi/istek oranına göre)
1. `POST /quotes` — lead_001 (ABD'li kurucu), Founder, kampanya kodu yok → **U2** + gerçek quote formatı
2. `POST /simulations/start` — lead_001 → müşterinin açılış davranışı, tur sınırı (**U7**)
3. `POST /simulations/{id}/turns` — ihtiyaç ve bütçe sorusu → **U3**
4. `POST /simulations/{id}/turns` — liste fiyatıyla teklif → **U1**
5. `GET /events` — onay olayının şekli → **U4**
6. `POST /quotes` — operatör lead'i için Founder → **U6**
7. sonrası: tam agent koşusu + `POST /dev/evaluate`
