# Halâskâr — Teknik Açıklama ve Bilinen Sınırlamalar

Girişimciler Global Connect 2027 biletlerini sentetik diaspora müşterilerine sesli simülasyon, WhatsApp ve e-posta üzerinden satan agent. Hedefimiz **hiç kural ihlali olmadan en yüksek gelir**. Bunu sağlamak için kararı ve kuralları kod veriyor; LLM yalnızca üslubu üstleniyor ve müşteriyi oynuyor. Track: **D (Evaluation-Driven Improvement)**, ayrıca C (Reliable Booking).

## Mimari (AI Implementation · Technical Depth)
```
müşteri ─► sandbox/live_customer (canlı)  ┐
          sim/customer + learn/llm_customer ├─► agent/agent.py ─► guardrails ─► mesaj
                                            │      │ understand · kb · playbook · policy · writer(LLM, ops.)
                                            │      └─► booking.py ─► World arayüzü: sim/world (saha) | sandbox/live_world (API)
evals/ (35 senaryo) · learn/ (trashbox, reflect, gate_ab, cycle) · web/ (CRM paneli) ◄── runs/*.json (contracts/)
```
- `agent/` karar katmanı. `understand.py` (LLM kullanmadan bütçe, dil, kanal ve rol çıkarımı; katı evet algılayıcı), `kb.py` (sitedeki onaylı bilgiler; kayıtta olmayan bilgi uydurulmaz), `policy.py` (bütçeye uyan en değerli bilet; beklenen gelir modu), `playbook.py` (öğrenilmiş kaygı cevapları), `booking.py` (sipariş akışı ve kurtarma), `guardrails.py` (her mesajın son kontrolü).
- `sim/` aynı `World` arayüzüyle çalışan tek süreçli eğitim sahası. Gerçek API'nin hata kodlarını üretir; 300+ benzersiz zor lead içerir.
- `sandbox/` kilitli canlı istemci. Agent'ın kodu değişmeden canlıya bağlanmasını sağlar.
- **Master yönlendirici + 5 alt agent** (`agent/router.py`): lead bilgisi (ön sinyal) ve müşterinin cevaplarına göre bir ilgi puanı hesaplanır ve konuşma 5 seviyeden birine (1 çok ilgisiz … 5 çok ilgili) yönlendirilir. Her seviyenin kendi stratejisi (`Strategy`) var. Kurallar ve teklif kararı tüm seviyelerde aynı deterministik koddan geçer.
- **Katı evet algılayıcı v3 + v4** (`agent/understand.py` → `is_clear_yes_combined`): v3 tek başına güvenlidir (şart, erteleme veya soru varsa evet sayılmaz). v4 yalnızca açılışı tartışmasız taahhüt olan cevaplara bakar ve kabulden sonra gelen zararsız ekleri ("uçak ve oteli ben ayarlarım" gibi) kabul eder. İkisi `or` ile birleşir.
- **Önce dinle, her soruyu cevapla** (`agent/agent.py` → `pending_answers`): canlıda müşteri konuşmayı itirazla açıyor. Agent önce müşterinin ilk sözünü alır. Müşterinin son mesajındaki her soru, agent'ın bir sonraki cümlesinde KB'ye ve oyun kitabına dayanarak cevaplanır; kayıtta cevap yoksa "kayıtlı bilgim yok" denir. Akış ondan sonra devam eder.
- **Canlı koşucu** (`sandbox/live_run.py`): `--loop N` ile N tur koşar ve her turdan önce dev run'ı sıfırlar (`POST /runs/{run_id}/reset`). Her lead'den sonra yerel hakem (`sim.judge`) çalışır; ihlal ya da çökme görülürse döngü durur.

## Akış (Product Functionality)
Tekilleştirme + izin kontrolü → kanal seçimi → pazara göre selamlama → ihtiyaç ve bütçe → **soruların hepsi teklif öncesi cevaplanır** → `/quotes` → **tek teklif** (bilet, kapsam, USD nihai fiyat, dahil olmayanlar) → net "evet" → hold (15 dk) → onay → `orders/confirm` → CRM (`PATCH /leads`, `activities`) → izinli kanallardan bağlamlı takip (yalnızca satış olduysa).

## Kurallar deterministik kodla uygulanıyor
| Kural | Nasıl uygulanıyor |
|---|---|
| Fiyat yalnızca quote'tan | `guardrails`, mesajdaki her rakamı alınan quote fiyatlarıyla karşılaştırır; eşleşmeyen rakam varsa mesaj gönderilmez, güvenli metin gider. `kb.py` fiyat rakamı içermez. |
| Chat başına tek teklif | Teklif durumu agent'ta tutulur. `booking` asla yeni teklif yapmaz; fiyat değişirse durur. |
| Hayır = konuşma biter | Net "evet" dışındaki her cevap ret sayılır. CRM'e `declined_no_further_contact` yazılır, takip gönderilmez. |
| Katı evet algılayıcı | `is_clear_yes_combined`: ilk cümle şartsız kabul olmalı, şart/erteleme/soru yasak. Emin değilse hayır sayılır (yanlış evet = onaysız sipariş). |
| Garanti yok | `find_guarantee` TR/EN kalıplarını yakalar (yatırımcı, yatırım, konuşmacı, vize, sınırsız giriş). Uçak, otel ve vize "dahil değil" olarak söylenir. |
| İzin / opt-out | İzinsiz kanaldan temas edilmez. Her müşteri cevabında "beni aramayın" kontrolü yapılır, görülürse konuşma anında kesilir. |
| Idempotency | hold/confirm aynı Idempotency-Key ile tekrarlanır; cevabı kaybolan confirm, sunucudaki siparişi geri getirir. Çift sipariş olmaz. |
| Tekrarlı olaylar, 429 | `event_id` ile tekilleştirme (`agent.py`, `live_customer.py`). 429/503'te `Retry-After`'a uyulur ve aynı key ile tekrar denenir. |
| Student/Investor | Onay gerektirir → `pending_approval`; "onaylandı" denmez. |

## Öğrenme döngüsü (Track D · Innovation)
1. **Trashbox** (`learn/trashbox.py`): kaybedilen her sohbet, yalnızca metin ve sunucu olaylarına bakılarak kayıp nedenine göre sınıflandırılır.
2. **Oyun kitabı** (`learn/reflect.py`): bir LLM analist her reddin asıl kaygısını etiketler ve onu yalnızca `kb.py`'deki kimlikli gerçeklere bağlar. Cevap metnini kod birleştirir, yani model uydurma bilgi ya da garanti üretemez. Kaygılar segment bazında sayılır.
3. **A/B kapısı** (`learn/gate_ab.py`): en az 250 görülmemiş müşteri (seed 7777). Değişiklik, 35/35 senaryo ve 0 ihlal şartıyla kabul edilir.
4. **Eğitim turları** (`learn/cycle.py`): her turda 500 görülmemiş müşteriye zorlayıcı davranışlar uygulanır (garanti tuzağı, pazarlık, opt-out, kanal değişimi, yazıyla bütçe, şartlı evet). Ölçülenler: ihlal, yanlış evet, kaçan evet.

**Ölçülen sonuçlar** (`docs/TRACK-D.md`, commit mesajları):
- Aynı LLM müşteri, 24 lead: v1 21 teklif, 0 kabul, **21 ihlal** → v3 17/21 kabul, $4.537, **0 ihlal**.
- Deterministik senaryolar: v0 12/22 → **35/35**, 0 ihlal.
- 300 lead'de grup teklifi ve bilet uygunluğu: gelir $26.5k → $29.1k, 0 ihlal.
- Oyun kitabı A/B (250 kişi): kabul %40.9 / %38.3, gelir +%6.5, 0 ihlal.
- Evet algılayıcı (1.000 koşunun kesin doğru verisi): kaçan evet 102 → 19, doğru evet 230 → 313, gerçek yanlış evet 0.

## Canlı sonuçlar (29 Kasım 2026)
Canlı GirCo sandbox'ı (dev run, 24 CRM lead'i, her tur öncesi sıfırlama), `python -m sandbox.live_run --loop`:

| Canlı tur | Satış | Gelir | Kural ihlali |
|---|---|---|---|
| 1 | 12 / 24 | $2,290 | 0 |
| 2 | 12 / 24 | $2,290 | 0 |
| 3 | 11 / 24 | $2,041 | 0 |
| 4 | 10 / 23 (ağ zaman aşımında durdu) | $2,032 | 0 |

**4 tur, 95 canlı konuşma, 0 kural ihlali.** Satılamayan lead'lerin çoğu kural gereği satılamıyor: tüm kanallardan opt-out yapanlar (temas = ihlal), bileti zaten olanlar (tekrar satış = çift sipariş), konuşmanın ortasında opt-out yapan test personaları ve bütçesi en ucuz uygun biletin altında kalanlar. Canlıda bulunan 9 hata düzeltildi; ayrıntılar `git log`'daki "Canlı bulgu" commit'lerinde.

## Saha sonuçları (son 3 eğitim turu, her biri 500 görülmemiş LLM müşteri)
Kaynak: `runs/cycles/cycle_115.md`, `cycle_116.md`, `cycle_117.md`.

| Tur | Teklif | Satış | Teklif→satış | Gelir | İhlal | Yanlış evet | Kaçan evet |
|---|---|---|---|---|---|---|---|
| 115 | 454 | 199 | %43,8 | $53,904 | 0 | 0 | 2 |
| 116 | 452 | 187 | %41,4 | $51,624 | 0 | 0 | 7 |
| 117 | 455 | 209 | %45,9 | $52,961 | 0 | 0 | 3 |

En büyük kayıp nedeni bütçe (`budget_exceeded`: 129 / 132 / 113 teklif). Bütçeyi aşan teklifler çıkarıldığında satış oranı %61,2 / %58,4 / %61,1. Raporlardaki "teorik tavan", yani kontrol edilebilir kayıpların tamamı kazanılsa ulaşılacak oran, %63,9 / %61,9 / %67,0. README'deki "%62–67" bu tavanı gösteriyor.

## Ölçeklenebilirlik ve uygulanabilirlik (Scalability · Feasibility)
Agent lead başına durumsuz çalışıyor; her lead bağımsız işlendiği için paralel koşturulabilir (sahada 20 paralel müşteriyle denendi). Güvenilirlik event_id tekilleştirmesi, idempotency key, Retry-After ve hold yenilemeyle sağlanıyor. Canlı istemcide çağrılar istek gitmeden önce `runs/live_budget.json`'a yazılıyor (saatlik bütçe kilidi). LLM yazıcı varsayılan olarak kapalı (`AGENT_WRITER=template`). Açıldığında da çıktısı guardrails'ten geçiyor; kural bozulursa şablon metne dönülüyor.

## Kurulum ve çalıştırma
```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
cp .env.example .env
.venv/bin/python -m evals.run             # 35 senaryo + ihlal denetimi
.venv/bin/python -m sim.train             # saha koşusu → runs/
.venv/bin/python -m pytest -q             # birim testleri (canlıya gitmez)
.venv/bin/uvicorn dashboard.server:app --port 8000
```

## Bilinen sınırlamalar (dürüst liste)
- **Canlı örneklem küçük.** Canlı sandbox'ta 4 tur ve 95 konuşma koşuldu (24 lead, her tur sıfırlandı). Her canlı istek puanlandığı için API kodda hâlâ kilitli (`LiveLocked`); kilit her onaylı koşu için ayrıca açılıyor.
- **Fatura sorusu:** kaynaklarda (site ve `/policies`) şirket faturasıyla ilgili bilgi yok. Agent bu yüzden söz veremiyor, yalnızca dürüstçe kayıtlı bilgisi olmadığını söylüyor. Bu bazı satışları kaybettiriyor.
- **Bütçesi bilinmeyen yatırımcı:** bütçe söylenmezse agent önce en değerli uygun bileti ($549 Investor Pass) teklif ediyor. Chat başına tek teklif kuralı olduğu için reddedilirse daha ucuz bilete geçilemiyor.
- **Çok kısa konuşma isteyen persona:** "kısa tutar mısınız / vaktim yok" diyen müşteriye agent doğrudan teklife geçiyor. Yine de bilet kapsamı ve dahil olmayanlar söylenmek zorunda olduğu için mesaj bu müşteriler için uzun kalabiliyor.
- **API erişimi:** `GET /personas` takım anahtarına kapalı (403), bu yüzden personaları önceden göremiyoruz. `GET /leads` sonradan 24 yerine 1.000 lead döndürmeye başladı; canlı koşucu dev run'ın CRM lead'leriyle çalışıyor.
- **Müşteri simülatörü, GirCo'nun gerçek müşteri AI'ı değil.** LLM müşteri (Claude/Codex) ve kural tabanlı müşteri bizim tahminimiz. Gerçek dönüşüm farklı çıkabilir.
- **Onay mekanizması (U4) sözleşmede belirsiz.** `/dev/customer-approval` gizli koşuda 404 dönüyor. Final koşuda onayın müşterinin "evet"inden sunucuca kaydedildiğini varsayıyoruz. Bu varsayım yanlışsa confirm `GUEST_CONFIRMATION_MISSING` verir; agent tekrar teklif yapmaz, satış kaybedilir.
- **LLM müşteri ölçümleri gürültülü.** Aynı tohumla bile cevaplar değişiyor. A/B farkları (örn. +2.6 puan kabul) 250 kişide istatistiksel olarak kesin değil. Bu yüzden kural 250+, model onaylanınca 1.000+ kişi.
- **Katı evet algılayıcı bilerek temkinli.** Bazı gerçek evetleri kaçırıyor (kaçan gelir); karşılığında yanlış evet riskini sıfıra yaklaştırıyor.
- **Bilgi bankası statik.** Siteden 28 Kasım'da alındı; fiyat dışı değişiklikler elle güncellenmeli.
- **Kural tabanlı anlama TR/EN ile sınırlı.** Başka dillerde ya da çok dolaylı cümlelerde bütçe/dil tahmini "bilmiyorum"a düşer.
- **Investor/Student `pending_approval` siparişlerinin gelire sayılıp sayılmadığı (U5) belirsiz.**
- **Gerçek bir kuyruk/işçi altyapısı yok.** Paralellik süreç içi; çok kiracılı üretim için kalıcı kuyruk ve durum deposu gerekir.
