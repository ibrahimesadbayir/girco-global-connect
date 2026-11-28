# İş Paylaşımı — İbrahim × Ahmet

Aynı yerdeyiz, ikimiz de Claude Code ile kod yazıyoruz. Kural: **herkes kendi klasörüne yazar.** İki taraf `runs/*.json` dosyaları üzerinden buluşur; formatı `contracts/models.py`'de.

> ⚠️ **Mock server YOK.** Ayrı bir sahte API sunucusu kurulmayacak. Eğitim sahasını (`sim/`) İbrahim tarafı tek parça Python olarak yazıyor. **Ahmet'in Claude'u `sim/`, `agent/`, `sandbox/`, `evals/` klasörlerine dokunmaz.**

## Klasör sahipliği
| Klasör | Sahip | İçerik |
|---|---|---|
| `agent/` | İbrahim | Satış agent'ı: karar, kâr odaklı bilet seçimi, kurallar, prompt'lar |
| `sim/` | İbrahim | Eğitim sahası: sahte müşteri (LLM), bilet kasası, puanlayıcı. Canlı API'ye istek atmadan eğitim |
| `sandbox/` | İbrahim | Canlı API istemcisi (saatte 1 request) |
| `evals/` | İbrahim | Senaryolar, önce/sonra deneyleri |
| `dashboard/` | **Ahmet** | `runs/*.json` → gelir, sipariş, ihlal, senaryo skorları, sürüm karşılaştırması |
| `presentation/` | **Ahmet** (hikâye İbrahim) | 3–4 dk canlı demo akışı + slaytlar |
| `docs/TEKNIK.md` | **Ahmet** taslak, İbrahim teknik kısım | Teslim şartı: tek sayfalık teknik açıklama + bilinen sınırlamalar |
| `contracts/` | Ortak | `runs/*.json` formatı. Değişiklik = ikimizin onayı |

## Ahmet — görevler (sırayla)
1. ✅ **GirCo'ya sor — ONAYLANDI** (cevaplar GirCo yetkililerinden, Cmt 28 Kas)
   - ✅ Saatte 1 request hakkı kullanılmazsa birikiyor mu, yoksa o saatin hakkı yanıyor mu?
     → **Birikmiyor.** Kullanılmayan hak bir sonraki saate aktarılmaz, o saatin sonunda silinir.
   - ✅ "1 request" tek bir HTTP çağrısı mı, yoksa bir koşu mu?
     → **Bir koşu.** Koşu içindeki çağrıların tamamı tek hak sayılır.
   - ✅ Bu sınır dev run'lar (reset, `/dev/evaluate`) için de geçerli mi?
     → **Hayır.** Dev çağrıları saatlik haktan düşmez.
   - ✅ Sınır takım başına mı, anahtar başına mı? *(sonradan eklenen soru)*
     → **Takım başına.** Takımın tüm anahtarları aynı saatlik hakkı paylaşır; anahtar çoğaltmak hakkı artırmaz.

   **Sonuç:** Her saat bir koşu yapılmazsa o hak kaybolur. Bir koşu içinde istediğimiz kadar çağrı yapabiliriz. Dev uçları (reset, evaluate, faults) serbest. Ek anahtar açmak bir şey kazandırmaz.
2. **Kurulum**
   ```bash
   git clone https://github.com/ibrahimesadbayir/girco-global-connect.git && cd girco-global-connect
   uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
   .venv/bin/python -m contracts.examples.make_example     # runs/ altına örnek veri
   ```
3. **Dashboard v0** (`ahmet/dashboard-v0`): `runs/*.json` okur (`RunResult`). Göstereceği: toplam gelir, sipariş, ihlal sayısı (kırmızı, hedef 0), bölge ve bilet tipi kırılımı, senaryo skorları, `agent_version`'a göre önce/sonra karşılaştırması, tek sohbeti tur tur okuma.
   Teknoloji: FastAPI + tek HTML sayfası (Chart.js). Port 8000. Demo İbrahim'in bilgisayarında açılacak.
4. **Sunum iskeleti** (`presentation/`): Problem (diaspora etkinliği satışı) → Çözüm → Nasıl çalışıyor (kurallar kodda, karar LLM'de) → Eğitim (önce/sonra grafiği) → Sonuçlar (gelir, 0 ihlal) → Canlı demo. 3–4 dakika.
5. **`docs/TEKNIK.md` taslağı:** mimari, nasıl kurulur, bilinen sınırlamalar.

Claude Code'una ilk mesaj olarak şunu ver:
> CLAUDE.md, docs/HACKATHON-BRIEF.md ve docs/IS-PAYLASIMI.md'yi oku. Sadece dashboard/ klasöründe çalış; agent/, sim/, sandbox/, evals/ klasörlerine dokunma. contracts/models.py'deki RunResult modelini kullanarak runs/*.json dosyalarını okuyan bir FastAPI + Chart.js dashboard yap (port 8000). Örnek veri için önce `python -m contracts.examples.make_example` çalıştır.

## İbrahim — görevler
1. `sim/` eğitim sahası + `agent/` v0 + `python -m sim.train` (Claude ile, şimdi)
2. Saatlik canlı request'ler → gerçek cevapları `docs/api/live_samples/`'a kaydet → sahayı gerçeğe göre düzelt
3. `evals/` senaryolar, önce/sonra tablosu

## Git akışı
1. `main` her zaman çalışır durumda.
2. Branch: `ibrahim/<konu>` / `ahmet/<konu>`. Küçük PR, **en geç 2 saatte bir** `main`'e.
3. İşe başlamadan önce: `git pull --rebase origin main`.

## Senkron noktaları
| Saat | Ne |
|---|---|
| Cmt 21:00 | Eğitim sahası çalışıyor; dashboard örnek veriyi gösteriyor |
| Cmt 00:00 | Dashboard gerçek `sim` koşularını gösteriyor |
| Paz 10:00 | Agent donduruldu |
| Paz 14:30 | Kod dondurma, demo provası |
| Paz 15:30 | Repo public |
