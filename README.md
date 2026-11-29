# Halâskâr — Global Connect AI Sales Agent

GirCo **"Global Connect — Diaspora AI Sales Challenge"** (28–29 Kasım 2026) için yazıldı. Agent, kurgusal **Girişimciler Global Connect 2027** (15–16 Mayıs 2027, İstanbul) etkinliğinin biletlerini sentetik diaspora müşterilerine sesli simülasyon, WhatsApp ve e-posta üzerinden satıyor.

Hedef: **hiç kural ihlali olmadan en yüksek gelir.** Kuralları (fiyat yalnızca `/quotes`'tan, chat başına tek teklif, "hayır" sonrası temas yok, garanti yok, izin/opt-out, idempotent sipariş) LLM değil deterministik kod uyguluyor. LLM üslubu üstleniyor ve eğitimde müşteriyi oynuyor.

> Tüm müşteriler ve veriler sentetik. Gerçek kişiye temas yok, gerçek kişisel veri yok.

## Belgeler
| Belge | İçerik |
|---|---|
| [docs/TEKNIK.md](docs/TEKNIK.md) | **Tek sayfalık teknik açıklama + bilinen sınırlamalar** |
| [docs/TRACK-D.md](docs/TRACK-D.md) | Track D kanıtı: önce/sonra deneyi (v1 21 ihlal → v3 0 ihlal, %81 dönüşüm) |
| [docs/egitim/](docs/egitim/) | Eğitim turu raporları (`cycle_*.md`) ve [segmentasyon](docs/egitim/SEGMENTASYON.md) (segment, bölge, bilet, ilgi seviyesi, kanal) |
| [docs/live/](docs/live/) | Canlı sandbox verileri: tur özetleri, konuşma dökümü, 1.000 lead |
| [docs/HACKATHON-BRIEF.md](docs/HACKATHON-BRIEF.md) | Yarışma kuralları, API özeti, puanlama |
| [docs/EGITIM-VERISI.md](docs/EGITIM-VERISI.md) | Eğitim verisi ve canlıda doğrulanacak açık sorular (U1–U5) |
| [docs/api/openapi.json](docs/api/openapi.json) | Resmî API sözleşmesi |
| [docs/PUBLIC-KONTROL.md](docs/PUBLIC-KONTROL.md) | Public öncesi güvenlik taraması |
| [docs/ROADMAP.md](docs/ROADMAP.md) · [docs/IS-PAYLASIMI.md](docs/IS-PAYLASIMI.md) | Plan ve ekip iş bölümü |

## Hızlı başlangıç
Gerekenler: Python 3.12 ve [uv](https://docs.astral.sh/uv/). Aşağıdaki komutların hiçbiri canlı API'ye istek atmaz.
```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
cp .env.example .env
.venv/bin/python -m evals.run                          # 35 deterministik senaryo + ihlal denetimi
.venv/bin/python -m sim.train                          # eğitim sahasında koşu → runs/
.venv/bin/python -m pytest -q                          # birim testleri
.venv/bin/uvicorn dashboard.server:app --port 8000     # dashboard (http://localhost:8000)
```
LLM müşteriyle ölçüm (`learn/`) için `.env` dosyasına `ANTHROPIC_API_KEY` ya da `OPENAI_API_KEY` eklenmeli, veya Claude/Codex CLI kurulu olmalı. Ayrıntısı [docs/TEKNIK.md](docs/TEKNIK.md) içinde.

## Klasör yapısı
```
agent/         satış agent'ı: karar, kural katmanı (guardrails), bilgi bankası (kb), oyun kitabı,
               katı evet algılayıcı (understand), fiyat politikası, sipariş akışı (booking)
sim/           eğitim sahası: bilet kasası + CRM (World), sahte müşteri, ihlal hakemi (judge), 300+ zor lead
learn/         öğrenme: trashbox, kabul modeli, reflect (oyun kitabı), LLM müşteri, A/B kapısı, eğitim turları
evals/         35 senaryo: 10 açık + gizli senaryo tahminleri + kırmızı takım, hata enjeksiyonu
sandbox/       canlı API istemcisi (kodla kilitli) + canlı World/müşteri adaptörleri
dashboard/     yerel dashboard (FastAPI + Chart.js)
web/           CRM paneli (Vercel'de statik sayfa)
contracts/     ortak runs/*.json formatı
docs/          belgeler, API sözleşmesi, canlı cevap örnekleri (Authorization maskeli)
```

## Sonuçlar (29 Kasım 2026)
**Canlı GirCo sandbox'ı (dev run, 24 CRM lead'i, her tur öncesi sıfırlama), `python -m sandbox.live_run`:**

| Canlı tur | Satış | Gelir | Kendi hakemimizin saydığı ihlal |
|---|---|---|---|
| 1 | 12 / 24 | $2,290 | 0 |
| 2 | 12 / 24 | $2,290 | 0 |
| 3 | 11 / 24 | $2,041 | 0 |
| 4 | 10 / 23 (ağ zaman aşımında durdu) | $2,032 | 0 |

Kendi hakemimiz 95 canlı konuşmada ihlal saymadı; **ancak organizatörün denetçisi son tur kaydında 4 `false_guarantee` işaretledi** (aşağıya bakın; garantiyi reddeden cümlelerdi, düzeltildi). Satılmayan lead'lerin çoğu kural gereği satılamaz: tüm kanallardan
opt-out (temas = ihlal), bileti zaten olan (tekrar satış = çift sipariş), konuşma ortasında opt-out yapan test
personaları ve bütçesi en ucuz uygun biletin altında kalanlar.

**1.000 lead havuzundan rastgele örneklem (paralel canlı koşu):** 37 lead'de 15 satış (%41).

**Organizatör denetçisinden ders:** canlı kural denetçisi (`policy_linter`) "…yatırımcı toplantısı **garantisi yoktur**" gibi
garantiyi REDDEDEN cümleleri de `false_guarantee` saydı (4 kayıt). Agent artık "garanti" kelimesini hiç kullanmıyor
("bilete dahil değil"); kural katmanı bu kelimenin geçtiği her cümleyi göndermeden çıkarıyor.

**Eğitim sahası (LLM müşteri, her tur 500 görülmemiş müşteri):** 115–117. turlarda teklif→satış %41–46, bütçeye uyan
tekliflerde %62–67; 8.000+ teklif cevabında gerçek yanlış "evet" 0.

**Canlıda bulunup düzeltilen hatalar:** müşteri konuşmayı itirazla açıyor → agent önce dinliyor; her soru bir sonraki
cümlede cevaplanıyor; canlı olay alanı `event_type` (yazılı cevaplar okunmuyordu); yazılı mesajın iki kez gitmesi;
art arda gelen mesajlar ("vazgeçiyorum"); kıvrık kesme işaretli opt-out (`don’t`); kanal isteği; yazılı teyit;
"kısa tutar mısınız". Ayrıntılar `git log`'da.

## Canlı API kilidi
Yarışmada canlı API'ye atılan her istek puanlanıyor. Bu yüzden `sandbox/client.py`, açık kilit olmadan (`LIVE_UNLOCK` dosyası + `HALASKAR_LIVE=1`) hiçbir isteği göndermiyor (`LiveLocked`). Geliştirme ve testlerin tamamı `sim/` ve `evals/` üzerinde yapılıyor.

## Ekip
Takım **Halâskâr**: İbrahim ve Ahmet.

## Lisans
MIT — bkz. [LICENSE](LICENSE).
