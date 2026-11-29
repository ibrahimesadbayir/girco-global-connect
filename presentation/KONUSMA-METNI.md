# Halâskâr — sunum konuşma metni

Toplam süre: yaklaşık 4 dakika. Sayfa başına 15–20 saniye.

---

**Sayfa 1 — Kapak**

Merhaba, biz Halâskâr. Ben İbrahim, bu Ahmet. Global Connect biletlerini satan bir yapay zekâ satış temsilcisi geliştirdik. WhatsApp'tan, e-postadan ve sesli görüşmeden, Türkçe ve İngilizce konuşuyor. En önemli özelliği şu: satış kurallarının dışına hiç çıkmıyor.

---

**Sayfa 2 — Sorun**

Uluslararası bir etkinliğin bilet satışında üç sorun var. Birincisi iletişim dağınık: müşteri WhatsApp'tan yazıyor, e-postayla soru soruyor, telefonda karar veriyor; konuşmanın geçmişi kanallar arasında kayboluyor. İkincisi güven: uydurulmuş tek bir fiyat ya da "yatırımcı görüşmesi garantisi" sözü hem satışı hem markayı bitiriyor. Üçüncüsü kural ihlali. Bizim ilk sürümümüz 21 teklif yaptı ve 21 ihlal yaptı. Teklifi reddeden her müşteriye takip mesajı attı. Buradan çok şey öğrendik.

---

**Sayfa 3 — Çözüm**

Çözümümüz şu: kararları ve kuralları kod veriyor, dil modeli kurallara dokunamıyor. Fiyat her zaman sunucudan geliyor; mesajdaki her rakam o fiyatla karşılaştırılıyor. Müşterinin bütün soruları tekliften önce cevaplanıyor, sonra bütçesine uyan en değerli bilet tek bir teklif olarak sunuluyor. Sipariş yalnızca müşteri açıkça "evet" dediğinde açılıyor ve aynı işlem tekrarlansa da ikinci sipariş oluşmuyor.

---

**Sayfa 4 — Sistem mimarisi**

Sistem üç katmandan oluşuyor. Solda iletişim kanalları: sesli görüşme, WhatsApp ve e-posta. Ortada karar katmanı: müşteriyi anlayan modül, onu ilgi düzeyine göre yönlendiren modül, doğrulanmış bilgi bankası ve bileti seçen politika. Her mesaj gönderilmeden önce son bir kural denetiminden geçiyor. Sağda işlem katmanı: fiyat, 15 dakikalık rezervasyon, onay ve sipariş. Canlı API'ye bağlantı kodda kilitli; kilit açılmadan tek bir istek bile gitmiyor.

---

**Sayfa 5 — Beş ilgi düzeyi**

Her müşteri aynı değil. Bir yönlendirici, müşterinin ilgisini beş düzeyde ölçüyor ve her cevaptan sonra güncelliyor. Çok ilgili müşteriyle kısa konuşup hızla teklife geçiyoruz. İlgisi düşük müşterinin kaygılarını ise o sormadan, somut bilgilerle gideriyoruz. Önemli nokta: düzeyler sadece üslupta ve konuşmanın uzunluğunda ayrışıyor. Satış kuralları her düzeyde aynı.

---

**Sayfa 6 — Kural katmanı**

Satış kurallarını yazılım denetliyor. Fiyat sunucudakiyle eşleşmezse mesaj gitmiyor. Tek teklif hakkı kayıtta tutuluyor. Net "evet" dışındaki her cevap ret sayılıyor ve ret sonrası tek mesaj bile atılmıyor. Yatırımcı görüşmesi, yatırım, konuşmacı ya da vize garantisi Türkçe ve İngilizce kalıplarla engelleniyor. İzin olmayan kanaldan yazılmıyor; müşteri "beni aramayın" dediği anda görüşme kesiliyor.

---

**Sayfa 7 — Müşteri niyeti ve onay**

Siparişin tek kapısı müşterinin açık onayı. "Evet, alıyorum" geçerli bir onay. Ama "fiyat uygun ama önce iade şartlarını görmek istiyorum" bir onay değil, ret sayılıyor. Bu algılayıcıyı binlerce gerçek cevapla sınadık. Sekiz binden fazla teklif cevabında gerçek bir yanlış "evet" çıkmadı.

---

**Sayfa 8 — Öğrenme döngüsü**

Sistem kendi kayıplarından öğreniyor. Kaybedilen her görüşmeyi sınıflandırıyoruz: satış neden kaçtı, müşterinin asıl kaygısı neydi? Cevap yalnızca doğrulanmış bilgilerden kuruluyor. Her değişikliği en az 250 yeni müşteriyle A/B testinden geçiriyoruz; kabul şartı 35 senaryonun hepsinin geçmesi ve sıfır ihlal. Eğitimde müşterileri Claude ve Gemini gibi dil modelleri canlandırıyor; garanti tuzağı kuran, pazarlık eden, konuşmanın ortasında vazgeçen müşteriler.

---

**Sayfa 9 — Güvenilirlik**

Teknik aksaklıklara karşı da önlem aldık. Her işlem aynı anahtarla tekrarlandığı için çift sipariş oluşmuyor. Tekrar gelen olaylar ayıklanıyor, aynı mesaja iki kez cevap verilmiyor. Sunucu "yavaşla" dediğinde bekleyip tekrar deniyoruz. Dil modeli hata yaparsa sistem güvenli şablon metne dönüyor.

---

**Sayfa 10 — Canlı demo**

Şimdi kısa bir demo. Test ortamını sıfırlıyoruz; isterseniz siz bir itiraz ekleyebilirsiniz. Müşteri görüşmeyi başlatıyor, temsilci sorularını cevaplıyor, garanti vermiyor ve sunucudan gelen fiyatla tek teklif yapıyor. Müşteri onaylayınca rezervasyon, onay ve sipariş oluşuyor. Sonuç CRM panelinde görünüyor: lead durumu, sipariş ve ihlal sayısı.

---

**Sayfa 11 — Metrikler 1: karar doğruluğu**

Karar mekanizmasının doğruluğu. Bin müşterilik etiketli bir koşuda onay tespitinde hiç hatalı onay yok: kesinlik yüzde yüz. Gerçek onayların yüzde 94'ünü yakaladık; kaçırdıklarımızı da bilerek temkinli tarafta bıraktık, çünkü yanlış bir "evet" onaysız sipariş demek. 35 test senaryosunun hepsi geçiyor, 644 kontrolde sıfır ihlal.

---

**Sayfa 12 — Metrikler 2: ilk sürüm ve son sürüm**

Aynı 24 müşteriyle ilk sürümü ve geliştirilmiş sürümü karşılaştırdık. İlk sürüm 21 teklif yaptı, hiç satış yapamadı ve 21 ihlal yaptı. Geliştirilmiş sürüm 21 teklifin 17'sini satışa çevirdi, kabul oranı yüzde 81, gelir 4.537 dolar ve sıfır ihlal.

---

**Sayfa 13 — Metrikler 3: canlı sonuçlar**

Ve en önemlisi canlı sonuçlar. GirCo'nun gerçek sandbox'ında, organizatörün kendi müşteri yapay zekâsına karşı dört tur koştuk. Toplam 95 canlı konuşma. Kendi hakemimiz ihlal saymadı; ama organizatörün denetçisi bir turda dört cümlemizi garanti ihlali olarak işaretledi. Bunlar aslında garantiyi reddeden cümlelerdi: 'yatırımcı toplantısı garantisi yoktur' gibi. Bundan ders çıkardık: agent artık 'garanti' kelimesini hiç kullanmıyor, 'bilete dahil değil' diyor ve kural katmanı bu kelimeyi içeren her cümleyi gönderilmeden siliyor. Her turda 24 müşteriden 10 ila 12'sine satış yaptık; tur başına gelir 2 bin ile 2 bin 290 dolar arası. Satılmayanların çoğu kural gereği satılamaz: iletişimi tamamen reddetmiş, bileti zaten olan ya da bütçesi en ucuz bilete yetmeyen müşteriler. Eğitim tarafında 7 bin simüle müşteri ve 14 eğitim turu, hepsinde sıfır ihlal. Canlı ortamda bulduğumuz on hatayı da aynı gün düzelttik.

---

**Sayfa 14 — Pazar ve iş modeli**

Bu çözüm sadece Global Connect için değil. Liste fiyatlarıyla bu etkinliğin bilet potansiyeli yaklaşık 280 bin dolar. Hedefimiz uluslararası konferans, fuar ve etkinlik organizatörleri. İş modelimiz başarılı her satıştan komisyon artı organizatör başına tek seferlik kurulum ücreti. Bir sonraki adımımız gerçek bir etkinlikte pilot.

---

**Sayfa 15 — Ekip**

Biz Halâskâr: iki geliştirici, iki gün. Ben satış temsilcisini, karar mekanizmasını ve simülasyon altyapısını geliştirdim; Ahmet yönetim panelini, CRM'i, teknik dokümantasyonu ve sunumu hazırladı. Kodun tamamı GitHub'da açık. Teşekkür ederiz.
