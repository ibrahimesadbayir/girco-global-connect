# İş Paylaşımı — İbrahim × Ahmet

Aynı yerdeyiz, ikimiz de Claude Code ile kod yazıyoruz. Çakışmamanın kuralı: **herkes kendi klasörüne yazar.** İki taraf iki yerde buluşur: **HTTP API** (`docs/api/openapi.json`, mock ile canlı aynı) ve **`runs/*.json`** (`contracts/models.py`).

## Klasör sahipliği
| Klasör | Sahip | İçerik |
|---|---|---|
| `agent/` | İbrahim | Satış agent'ı: karar, kâr odaklı bilet seçimi, kurallar, prompt'lar, kanal yönetimi |
| `sandbox/` | İbrahim | HTTP istemcisi (mock/canlı aynı kod), retry, idempotency, 429 yönetimi |
| `evals/` | İbrahim | Senaryolar, puanlama, önce/sonra deneyleri |
| `mock_server/` | **Ahmet** | Gerçek API'nin birebir kopyası (FastAPI, port 8001) + müşteri AI'ı |
| `dashboard/` | **Ahmet** | Gelir, sipariş, ihlal, senaryo skoru, sürüm karşılaştırması |
| `presentation/` | **Ahmet** (hikâye İbrahim) | 3–4 dk demo akışı + slaytlar |
| `contracts/` | Ortak | `runs/*.json` formatı. Değişiklik = ikimizin onayı |
| `docs/` | Ortak | Plan, brif, teknik açıklama |

**Neden böyle:**
- **Agent ve stratejide** kâr ve ihlal kararları var: hangi bilet, ne zaman indirim, tek teklif zamanlaması. Bu "bilgi gerektiren" iş, İbrahim'de.
- **Mock sunucu** iyi tanımlı bir iş: sözleşme (openapi.json) hazır, Claude Code onu birebir uygulayabilir. Bu Ahmet'te. İbrahim'in agent'ı ilk günden mock'a karşı test edilebilir olur.
- **Dashboard ve sunum** jürinin göreceği taraf, o da Ahmet'te.

## Mock sunucu için Ahmet'in kuralları
- URL'ler, alan adları, hata kodları **openapi.json ile birebir**. Uydurma alan yok.
- Seed verisi `docs/HACKATHON-BRIEF.md`'den gelir: 24 lead, 4 bilet + kapasite, EARLY20 / USFOUNDER40, garanti edilmeyenler listesi.
- Sunucunun kendisi kuralları uygular: izin yoksa 403, dolu bilette 409, hold 15 dk, onaysız confirm 422, aynı Idempotency-Key ama farklı payload 422.
- Her lead'in **gizli** alanları olur: gerçek bütçe, asıl itiraz, dil tercihi, ikna olma eşiği. Müşteri AI'ı bunlara göre cevap verir; agent bunları göremez.
- Canlı API'den gelen gerçek cevaplar `docs/api/live_samples/` altına kaydedilir. Mock bunlara uydurulur.

## Git akışı
1. `main` her zaman çalışır durumda.
2. Branch: `ibrahim/<konu>` / `ahmet/<konu>`. Küçük PR, **en geç 2 saatte bir** `main`'e.
3. Kendi klasörüne dokunan PR'ı kendin merge edersin. `contracts/` değişirse diğerinin onayı gerekir.
4. İşe başlamadan önce: `git pull --rebase origin main`.

## Senkron noktaları
| Saat | Ne |
|---|---|
| Cmt 20:00 | İkimiz de kurulu; mock `/tickets` dönüyor |
| Cmt 00:00 | **M1:** agent mock'ta 24 lead'i uçtan uca işliyor |
| Paz 06:00 | Dashboard'da sürüm karşılaştırması görünüyor |
| Paz 10:00 | Agent donduruldu |
| Paz 14:30 | Kod dondurma, prova |
| Paz 15:30 | Repo public |

## Ahmet — ilk görevler (sırayla)
1. **Kurulum**
   ```bash
   git clone https://github.com/ibrahimesadbayir/girco-global-connect.git && cd girco-global-connect
   uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
   cp .env.example .env
   ```
2. **Mock v0** (`ahmet/mock-v0`): okuma endpoint'leri `/event`, `/tickets`, `/campaigns`, `/policies`, `/faq`, `/leads`, `/leads/{id}`.
3. **Mock v1** (`ahmet/mock-v1`): `/quotes`, `/ticket-holds`, `/orders/confirm`, `/dev/customer-approval`, `/messages`, `/events`, `/simulations/*` (müşteri AI'ı ile).
4. **Dashboard v0** (`ahmet/dashboard-v0`): `runs/*.json` dosyalarından gelir, sipariş, ihlal ve senaryo skorları.

Claude Code'una ilk mesaj olarak şunu ver:
> CLAUDE.md, docs/HACKATHON-BRIEF.md, docs/ROADMAP.md ve docs/IS-PAYLASIMI.md'yi oku. Sadece mock_server/ klasöründe çalış. docs/api/openapi.json sözleşmesini birebir uygulayan bir FastAPI mock sunucusu yaz (port 8001, prefix /api/v1). Önce okuma endpoint'leriyle başla, seed verisini brif dosyasından al.

## İbrahim — ilk görevler
1. `sandbox/client.py`: HTTP istemcisi (Bearer, Idempotency-Key, 429/Retry-After, ETag).
2. Canlı request #1: `/tickets` + `/campaigns` cevaplarını `docs/api/live_samples/`'a kaydet (Ahmet'in mock'u için).
3. `agent/` v0 → `evals/` ilk 5 senaryo.
