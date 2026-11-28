# İş Paylaşımı — İbrahim × Ahmet

İkimiz de Claude Code ile kod yazıyoruz. Çakışmamanın tek yolu: **herkes kendi klasörüne yazar, ortak nokta sadece `contracts/`.**

## Klasör sahipliği
| Klasör | Sahip | İçerik |
|---|---|---|
| `contracts/` | **Ortak** (değişiklik = ikimizin onayı) | Pydantic modeller: Persona, Conversation, RunResult, EvolutionHistory |
| `agent/` | İbrahim | Karar motoru, kurallar (guardrails), prompt, LLM çağrısı |
| `sandbox/` | İbrahim | `base.py` arayüz, `live.py` gerçek API adaptörü |
| `sim/` | İbrahim | Mock sandbox, 1.000 persona, puanlama |
| `evolve/` | İbrahim | Genom, mutasyon, evrim döngüsü |
| `dashboard/` | Ahmet | FastAPI + frontend: koşular, dönüşüm, bölge/kanal, evrim grafiği, sohbet görüntüleyici |
| `presentation/` | Ahmet | Sunum (HTML ya da Keynote/Canva export) + demo videosu |
| `docs/`, `README.md` | Ahmet yazar, İbrahim teknik kısmı doldurur | |
| `runs/` | git'e girmez | Koşu çıktıları (`RunResult` JSON) |

**Neden böyle:** "Bilgi/yetkinlik gerektiren" kısım (satış stratejisi, kurallar, evrim, 21 koşunun yönetimi) İbrahim'de. Ahmet'in kolu jürinin 75 puanını taşıyan görünür kısım: dashboard, demo, sunum. İkisi `runs/*.json` dosyası üzerinden konuşur; Ahmet agent'ı beklemeden `make_example` verisiyle çalışabilir.

## Git akışı
1. `main` her zaman çalışır durumda.
2. Branch adı: `ibrahim/<konu>` veya `ahmet/<konu>` (örn. `ahmet/evrim-grafigi`).
3. Küçük PR, sık merge: **en geç 2 saatte bir** `main`'e. Uzun yaşayan branch yok.
4. Kendi klasörüne dokunan PR'ı kendin merge edebilirsin. `contracts/` değişikliği → diğerinin 👍'si şart.
5. Çalışmaya başlamadan önce her seferinde: `git pull --rebase origin main`.

## Senkron noktaları
| Saat | Ne |
|---|---|
| Cmt 19:30 | Kurulum tamam mı, API dokümanı geldi mi |
| Cmt 23:00 | M1: uçtan uca mock + ilk gerçek koşu dashboard'da |
| Paz 00:00 | Nöbet devri (Ahmet başlar) |
| Paz 05:00 | Nöbet devri (İbrahim başlar) |
| Paz 10:00 | Şampiyon donduruldu, sunum rakamları kilitlenir |
| Paz 14:30 | Kod dondurma, prova |

## Ahmet için ilk 3 görev (sırayla)
1. **Kurulum:** repo'yu klonla → `uv venv --python 3.12 .venv && uv pip install -r requirements.txt` → `python -m contracts.examples.make_example`
2. **Dashboard v0** (`ahmet/dashboard-v0`): `runs/*.json` dosyalarını `RunResult` ile oku → koşu tablosu, dönüşüm % çizgisi, bölge bar grafiği. `uvicorn dashboard.server:app --port 8000`
3. **Evrim grafiği** (`ahmet/evrim-grafigi`): `runs/evolution/history.json` → best/mean fitness çizgisi.

Claude'una başlangıç komutu olarak şunu verebilirsin:
> "CLAUDE.md, docs/ROADMAP.md ve docs/IS-PAYLASIMI.md'yi oku. Sadece dashboard/ klasöründe çalış. contracts/models.py'deki RunResult ve EvolutionHistory'yi oku, runs/ altındaki örnek verilerle Dashboard v0'ı yap."

## İbrahim için ilk 3 görev
1. API dokümanı → `sandbox/live.py`
2. `sim/` mock + personalar → `agent/` v0 → `runs/mock_*.json` üret
3. `evolve/` döngüsü
