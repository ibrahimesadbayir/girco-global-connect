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
- **Canlı yol yalnızca sahte sunucuya karşı denendi.** Her canlı istek puanlandığı için API kodda kilitli (`LiveLocked`). Bu belge yazılırken yalnızca 1 canlı istek atılmıştı (`POST /quotes`, örneği `docs/api/live_samples/` içinde). `LiveWorld` ve `LiveCustomer`, httpx MockTransport testleriyle doğrulandı; gerçek olay ve transkript şekillerinde `TODO(live)` varsayımları var.
- **Müşteri simülatörü, GirCo'nun gerçek müşteri AI'ı değil.** LLM müşteri (Claude/Codex) ve kural tabanlı müşteri bizim tahminimiz. Gerçek dönüşüm farklı çıkabilir.
- **Onay mekanizması (U4) sözleşmede belirsiz.** `/dev/customer-approval` gizli koşuda 404 dönüyor. Final koşuda onayın müşterinin "evet"inden sunucuca kaydedildiğini varsayıyoruz. Bu varsayım yanlışsa confirm `GUEST_CONFIRMATION_MISSING` verir; agent tekrar teklif yapmaz, satış kaybedilir.
- **LLM müşteri ölçümleri gürültülü.** Aynı tohumla bile cevaplar değişiyor. A/B farkları (örn. +2.6 puan kabul) 250 kişide istatistiksel olarak kesin değil. Bu yüzden kural 250+, model onaylanınca 1.000+ kişi.
- **Katı evet algılayıcı bilerek temkinli.** Bazı gerçek evetleri kaçırıyor (kaçan gelir); karşılığında yanlış evet riskini sıfıra yaklaştırıyor.
- **Bilgi bankası statik.** Siteden 28 Kasım'da alındı; fiyat dışı değişiklikler elle güncellenmeli.
- **Kural tabanlı anlama TR/EN ile sınırlı.** Başka dillerde ya da çok dolaylı cümlelerde bütçe/dil tahmini "bilmiyorum"a düşer.
- **Investor/Student `pending_approval` siparişlerinin gelire sayılıp sayılmadığı (U5) belirsiz.**
- **Gerçek bir kuyruk/işçi altyapısı yok.** Paralellik süreç içi; çok kiracılı üretim için kalıcı kuyruk ve durum deposu gerekir.
