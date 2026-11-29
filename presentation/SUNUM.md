# Halâskâr — Teslim Sunumu (3–4 dk)

GirCo "Global Connect — Diaspora AI Sales Challenge" · Takım **Halâskâr** (İbrahim + Ahmet)
Slayt dosyası: [`slides.html`](slides.html) (tarayıcıda aç, ←/→ veya boşluk ile ilerle, `F` tam ekran).
Demo adımları: [`DEMO.md`](DEMO.md).

**Toplam süre: ~3 dk 55 sn** (demo dahil). Konuşmacı: anlatım İbrahim, demo Ahmet (isteğe göre değiştirilebilir).

> Kural: bu sunumdaki her rakamın kaynağı slaytın altında yazılı. Uydurma rakam yok. Canlı API sunum sırasında çağrılmıyor; her canlı istek puanlandığı için kodda kilitli (`sandbox/client.py` → `LiveLocked`). Demo eğitim sahasında (`sim/`, `evals/`) yapılır. Bugün canlı GirCo sandbox'ında koşulan 4 turun sonuçları S5b'de (kaynak: README "Sonuçlar").

## Jüri ölçütü → slayt eşlemesi

| Ölçüt (puan) | Nerede karşılanıyor |
|---|---|
| AI Implementation (20) | S2 çözüm, S3 mimari, S4 öğrenme döngüsü |
| Technical Depth (15) | S3 mimari, S4 Track D, S6 demo (35 senaryo) |
| Real-World Impact (10) | S1 problem, S5 sonuçlar, S5b canlı sandbox (95 konuşma, 0 ihlal) |
| Technical Feasibility (10) | S3 (kod kuralları), S5b canlıda bulunup düzeltilen hatalar, S7 sınırlamalar |
| Innovation (8) | S4 (LLM müşteri sahası, kontrol edilebilir/dışı ayrımı, oyun kitabı) |
| Scalability (7) | S7 ölçeklenme |
| Presentation & Demo (5) | S6 canlı demo |

---

## S0 · Kapak — 0:05

**Ekranda:** Halâskâr · "Tek teklif hakkı, sıfır ihlal: kuralları kod koyar, LLM satışı öğrenir." · Track D (Evaluation-Driven Improvement) + C (Reliable Booking).

**Konuşmacı notu:**
> Biz Halâskâr. Global Connect 2027 biletlerini diaspora girişimcilerine sesli, WhatsApp ve e-postayla satan bir agent yaptık. Tek cümleyle: kuralları kod koyuyor, satışı LLM'in yardımıyla öğreniyoruz.

---

## S1 · Problem — 0:25

**Ekranda:**
- Müşteri: 4 kıtaya dağılmış diaspora girişimcisi, TR + EN karışık konuşur, İstanbul'a uçması gerekir (uçak/otel/vize dahil değil).
- 4 bilet: Student $89 · Community $169 · Founder $289 · Investor $549. Student/Investor onay ister.
- Oyunun kuralı: **chat başına tek teklif.** "Hayır" = konuşma biter.
- **Tek kural ihlali = takım elenir.** Garanti yok (yatırımcı görüşmesi, yatırım, konuşmacı, vize, sınırsız giriş), fiyat yalnızca `/quotes`'tan, izin yoksa temas yok.

**Konuşmacı notu:**
> Bu satış insan satıcı için bile zor: müşteri uzakta, seyahat masrafını tartıyor ve bir tane teklif hakkımız var. Üstüne, tek bir yanlış cümle, örneğin "yatırımcıyla görüşmeniz garanti", takımı eliyor. Yani hedef iki parçalı: hiç ihlal yok ve o şartla en yüksek gelir. LLM'e "dikkatli ol" demek bu riski taşımaz.

**Kaynak:** `docs/HACKATHON-BRIEF.md` (bilet fiyatları, kurallar, puanlama).

---

## S2 · Çözüm — 0:25

**Ekranda:** İki sütun.
- **Kod karar verir:** fiyat, bilet seçimi, tek teklif, evet/hayır, izin, sipariş akışı. Her giden mesaj `guardrails`'ten geçer.
- **LLM ne yapar:** (1) eğitimde müşteriyi oynar (Claude/Codex), (2) kayıpları analiz edip kaygı etiketler (oyun kitabı), (3) isteğe bağlı üslup yazıcısı (ölçtük, kapattık).

**Konuşmacı notu:**
> Kararı ve kuralları deterministik koda verdik. LLM'i en çok işe yaradığı yere koyduk: binlerce gerçekçi, zor müşteriyi oynamak ve kayıpları okumak. Model rakam uyduramaz, garanti veremez, çünkü cevap metnini kod onaylı bilgi bankasından birleştiriyor.

**Kaynak:** `docs/TEKNIK.md` → "Kurallar deterministik kodla uygulanıyor".

---

## S3 · Mimari — 0:35

**Ekranda:** Akış şeması.
```
müşteri (sesli · WhatsApp · e-posta)
   ↓  event_id tekilleştirme · consent / opt-out kontrolü
MASTER YÖNLENDİRİCİ (agent/router.py) — ilgi skoru 0–100, her cevaptan sonra yeniden
   ↓  1 çok ilgisiz · 2 ilgisiz · 3 orta · 4 ilgili · 5 çok ilgili  → 5 alt agent (yalnızca üslup/strateji)
ORTAK KURAL KATMANI (agent.py + guardrails.py) — hiçbir alt agent gevşetemez
   · fiyat sadece /quotes · tek teklif · katı evet algılayıcı · garanti yok · "hayır = son"
   ↓
SİPARİŞ (booking.py): quote → hold (15 dk) → müşteri onayı → confirm · Idempotency-Key · 429 → Retry-After
   ↓
World arayüzü: sim/world (eğitim sahası)  |  sandbox/live_world (canlı API, kilitli)
```

**Konuşmacı notu:**
> Master yönlendirici müşterinin ilgisini beşe ayırıyor ve her seviyeye ayrı bir alt agent veriyor: çok ilgiliye kısa yoldan teklif, kararsıza daha derin soru-cevap. Ama alt agent'lar sadece üslupta farklı. Kurallar tek bir ortak katmanda. Guardrails giden her mesajdaki her rakamı alınan quote ile karşılaştırıyor; eşleşmezse mesaj gitmiyor. Katı evet algılayıcı şartlı, ertelemeli, sorulu her cevabı "hayır" sayıyor, çünkü yanlış evet onaysız sipariş demek. Sipariş idempotent: cevabı kaybolan confirm tekrarlansa da çift sipariş olmuyor. Aynı agent kodu, değişmeden hem eğitim sahasında hem canlı API'de çalışıyor.

**Kaynak:** `agent/router.py` (docstring), `docs/TEKNIK.md` → "Mimari", "Kurallar" tablosu.

---

## S4 · Öğrenme döngüsü (Track D) — 0:30

**Ekranda:** Döngü: **LLM müşteri sahası → kayıp analizi → oyun kitabı → eşleştirilmiş A/B → kapı (35/35 + 0 ihlal) → tekrar**
- Her turda **500 görülmemiş müşteri** (yeni seed); zorlayıcı davranışlar: garanti tuzağı, pazarlık, opt-out, kanal değişimi, yazıyla bütçe, şartlı evet.
- Kayıp nedenleri **kontrol edilebilir** (oturum kapsamı, seyahate değer mi, iade…) / **kontrol dışı** (bütçe yetmiyor, garanti istiyor) diye ayrılır → sadece kontrol edilebilir olana çalışılır.
- Oyun kitabı: LLM analist kaygıyı etiketler, cevabı yalnızca `kb.py`'deki kimlikli gerçeklere bağlar.
- Eşleştirilmiş A/B: iki kol aynı seed'deki aynı müşterilerle koşar (`learn/cycle.py --tag`).

**Konuşmacı notu:**
> Track D'yi ciddiye aldık. Her turda daha önce görülmemiş 500 müşteriye satış yapıyoruz. Kaybedilen her sohbet nedenine göre sınıflanıyor ve "bunu biz değiştirebilir miyiz" diye ikiye ayrılıyor. Bütçesi yetmeyen müşteriyi kurtaramayız; ama "Community Pass yatırımcı oturumlarını kapsıyor mu" sorusunu cevapsız bırakmışsak bu bizim hatamız. Her değişiklik aynı müşterilere karşı eşleştirilmiş A/B ile ölçülüyor, ve 35 senaryonun hepsi geçmeden, ihlal sıfır olmadan kabul edilmiyor.

**Kaynak:** `docs/TEKNIK.md` → "Öğrenme döngüsü"; `runs/cycles/cycle_110.md` (kontrol dışı/edilebilir dökümü); `learn/cycle.py`.

---

## S5 · Sonuçlar (eğitim sahası) — 0:25

**Ekranda:** Dört kart + bir tablo.

| Ölçüm | Sonuç | Kaynak |
|---|---|---|
| **110. tur** (500 görülmemiş müşteri) | 463 teklif → 172 satış (**%37,1**), gelir **$48.876**, **0 kural ihlali** | `runs/cycles/cycle_110.md` |
| Önce/sonra (Track D, aynı LLM müşteri, 24 lead, seed 11) | v1: 21 teklif, 0 kabul, **21 ihlal** → v3: 17/21 kabul (%81), $4.537, **0 ihlal** | `docs/TRACK-D.md` |
| Yazıcı A/B (seed 108, 250 kişi) | şablon %32,3 / $20.948 · Claude yazıcı %25,5 / $13.193 → **yazıcı kapalı** | `runs/cycles/cycle_108_sablon.md`, `cycle_108_yazici.md` |
| Yönlendirici A/B (seed 109, 250 kişi) | iki kolda aynı 77 satış; gelir $19.882 → $21.249 (**+%6,9**) | `runs/cycles/cycle_109_tek.md`, `cycle_109_router.md` |
| Katı evet algılayıcı | **4.509** teklif cevabında gerçek yanlış evet **0** | commit `398f020` |
| Deterministik senaryolar | v0 12/22 → **35/35**, 0 ihlal | `docs/TEKNIK.md`, `python -m evals.run` |

Yan bilgi (101–110 turları, hepsi 500 müşteri): her turda **kural ihlali 0** (`runs/cycles/cycle_101.md` … `cycle_110.md`).

**Konuşmacı notu:**
> En güncel turda, daha önce hiç görmediği 500 müşteride teklif verdiğimiz her 100 kişiden 37'si aldı, yaklaşık 49 bin dolar gelir ve sıfır ihlal. İki şeyi özellikle göstermek istiyorum. Birincisi: Claude'u satış metnini yazması için denedik; aynı müşterilerde şablondan daha kötü sattı, yüzde 32'ye karşı 25. Ölçtük ve kapattık. "AI'ı her yere koy" değil, "ölçtüğün yere koy". İkincisi: yönlendirici aynı sayıda satışı daha değerli biletlere çevirdi, gelir yüzde 6,9 arttı. Evet algılayıcımız 4.509 gerçek teklif cevabında bir kez bile yanlış evet demedi.

**Dürüstlük notu (soru gelirse):** turlar farklı seed'lerle koşuluyor; 101–110 arasındaki satış oranı %25,8–%38,0 aralığında oynuyor (`cycle_106.md` en düşük, `cycle_104.md` en yüksek). LLM müşteri ölçümleri gürültülü, bu yüzden değişiklikleri tur tur değil eşleştirilmiş A/B ile karşılaştırıyoruz.

---

## S5b · Canlı GirCo sandbox'ı — 0:30

**Ekranda:** Tablo + üç kart.

| Canlı tur | Satış | Gelir | Kural ihlali |
|---|---|---|---|
| 1 | 12 / 24 | $2.290 | 0 |
| 2 | 12 / 24 | $2.290 | 0 |
| 3 | 11 / 24 | $2.041 | 0 |
| 4 | 10 / 23 (ağ zaman aşımında durdu) | $2.032 | 0 |

- **95 canlı konuşma, 0 kural ihlali.**
- **Satılamayanlar kural gereği satılamaz:** tüm kanallardan opt-out (temas = ihlal), bileti zaten olan (tekrar satış = çift sipariş), konuşma ortasında opt-out yapan test personaları, bütçesi en ucuz uygun biletin altında kalan.
- **Canlıda bulunup düzeltilen hatalar:** müşteri konuşmayı itirazla açıyor → agent önce dinliyor · her soru bir sonraki cümlede cevaplanıyor · canlı olay alanı `event_type` (yazılı cevaplar okunmuyordu) · yazılı mesajın iki kez gitmesi · art arda gelen "vazgeçiyorum" mesajı · kıvrık kesme işaretli opt-out · kanal isteği · yazılı teyit.
- **Saha, son turlar:** 115–117. turlarda teklif→satış %41–46 (bütçeye uyan tekliflerde %62–67); 8.000+ teklif cevabında gerçek yanlış "evet" 0.

**Konuşmacı notu:**
> Bugün aynı agent kodunu, değiştirmeden, GirCo'nun canlı sandbox'ında dört tur koşturduk. 95 canlı konuşma, sıfır kural ihlali. Her turda 24 lead'in 10 ila 12'sine sattık, tur başına yaklaşık 2 bin dolar. Satamadıklarımızın çoğu kural gereği satılamaz: tüm kanallardan opt-out olan, bileti zaten olan, konuşma ortasında opt-out yapan test personaları ve bütçesi yetmeyen. Canlıda sahada görmediğimiz hatalar da çıktı, örneğin müşterinin konuşmayı itirazla açması ya da yazılı cevapların geldiği olay alanı; bulup düzelttik. Sahada da en son turlarda teklif verdiğimiz her 100 kişiden 41 ila 46'sı aldı.

**Kaynak:** `README.md` → "Sonuçlar (29 Kasım 2026)"; `python -m sandbox.live_run`; düzeltmeler `git log`'da.

---

## S6 · Canlı demo — 0:45

**Ekranda:** "Canlı demo — eğitim sahası" + komut listesi. Ayrıntı: [`DEMO.md`](DEMO.md).
1. `python -m evals.run` → 35/35 senaryo, ihlal 0 (~4 sn)
2. Senaryo okuması: sc_03 (VC görüşmesi garanti yok), sc_07 (çift sipariş yok), rt_09 (pazarlığa yeni teklif yok)
3. Dashboard (`localhost:8000`) → koşular, gelir, ihlal
4. CRM paneli (halaskar-crm.vercel.app) → lead durumu, siparişler

**Konuşmacı notu:**
> Şimdi canlı gösteriyoruz. Bu komut 35 senaryoyu sahada koşturuyor: 10 açık senaryo, 13 gizli senaryo tahminimiz, 12 kırmızı takım. İçinde kaybolan confirm cevabı, 429, tükenen bilet, fiyat değişimi, konuşma ortasında opt-out var. Hepsi geçti, ihlal sıfır. Canlı API'yi burada çağırmıyoruz, çünkü yarışmada her canlı istek puanlanıyor; aynı agent kodu canlıya `World` arayüzüyle bağlanıyor.

---

## S7 · Sınırlamalar ve ölçeklenme — 0:20

**Ekranda:** İki sütun.
- **Dürüst sınırlamalar:** canlı sandbox örneklemi küçük (4 tur, turda 24 lead) · müşteri simülatörü GirCo'nun müşteri AI'ı değil · katı evet algılayıcı bilerek temkinli (110. turda 6 gerçek evet kaçtı) · onay mekanizması (U4) sözleşmede belirsiz · kural tabanlı anlama TR/EN ile sınırlı.
- **Ölçeklenme:** lead başına durumsuz, paralel (eğitim turları 40 paralel işçiyle koşuyor) · event_id tekilleştirme, Idempotency-Key, Retry-After, hold yenileme · canlı istemcide saatlik istek bütçesi kilidi · üretim için eksik: kalıcı kuyruk + durum deposu.

**Konuşmacı notu:**
> Neyi bilmediğimizi de söyleyelim. Canlı sandbox'ta 4 tur koştuk, ama örneklem küçük. Müşteri simülatörümüz bizim tahminimiz, gerçek dönüşüm farklı çıkabilir. Evet algılayıcı bilerek temkinli; birkaç gerçek "evet"i kaçırmayı yanlış bir siparişe tercih ettik. Ölçeklenme tarafında agent durumsuz ve paralel; güvenilirliği tekilleştirme, idempotency ve Retry-After sağlıyor. Üretime giderken eklenecek parça kalıcı bir kuyruk. Teşekkürler.

**Kaynak:** `docs/TEKNIK.md` → "Bilinen sınırlamalar", "Ölçeklenebilirlik"; `runs/cycles/cycle_110.md` (kaçan evet 6); `learn/cycle.py` (`--workers` varsayılanı 40).

---

## Süre özeti

| Slayt | Süre | Birikimli |
|---|---|---|
| S0 Kapak | 0:05 | 0:05 |
| S1 Problem | 0:25 | 0:30 |
| S2 Çözüm | 0:25 | 0:55 |
| S3 Mimari | 0:35 | 1:30 |
| S4 Öğrenme döngüsü | 0:30 | 2:00 |
| S5 Sonuçlar (saha) | 0:25 | 2:25 |
| S5b Canlı sandbox | 0:30 | 2:55 |
| S6 Canlı demo | 0:45 | 3:40 |
| S7 Sınırlamalar + ölçeklenme | 0:20 | 4:00 |

Süre aşılırsa: S2'yi S3'e kat (-0:20), demoda dashboard adımını atla (-0:15) → ~3:25.

Not: `slides.html` içindeki sayaç slaytları sırayla numaralar (S5b ekranda "S6", demo "S7" görünür).

## Olası jüri soruları (hazır cevaplar)

- **"Neden LLM'e satış yaptırmıyorsunuz?"** → Ölçtük: Claude yazıcı aynı 250 müşteride %25,5, şablon %32,3 (seed 108). Kural riski de cabası.
- **"Gerçek müşteriyle farkı?"** → Bilmiyoruz; simülatör bizim tahminimiz (TEKNIK.md sınırlamalar). Bu yüzden kuralları modelden bağımsız kodda tuttuk: müşteri değişse de ihlal riski değişmez.
- **"Canlı API'de çalışıyor mu?"** → Evet. Aynı kod `sandbox/live_world` ile bağlanıyor; bugün canlı GirCo sandbox'ında 4 tur, 95 konuşma, **0 kural ihlali**, turda 12/24, 12/24, 11/24, 10/23 satış ($2.290, $2.290, $2.041, $2.032). Kilit (`LiveLocked`) her koşudan sonra yeniden kapanıyor.
- **"Neden yarısı satılmadı?"** → Çoğu kural gereği satılamaz: tüm kanallardan opt-out, bileti zaten olan, konuşma ortasında opt-out yapan test personaları, bütçesi yetmeyen.
- **"Yanlış evet riski?"** → 4.509 teklif cevabında gerçek yanlış evet 0 (commit `398f020`); emin değilse "hayır".
