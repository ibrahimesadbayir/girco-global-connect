# Canlı Demo — adım adım (~55 sn)

Demo **eğitim sahasında** (`sim/`, `evals/`) yapılır. **Canlı GirCo API'si demoda çağrılmaz**: her canlı istek puanlanıyor ve kod düzeyinde kilitli (`sandbox/client.py` → `LiveLocked`). `LIVE_UNLOCK` dosyası oluşturma, `HALASKAR_LIVE` ayarlama, curl/tarayıcıyla API'ye gitme.

Aşağıdaki komutların hiçbiri canlı API'ye istek atmaz ve LLM anahtarı gerektirmez.

> **Canlı sonuç sorulursa** (rakamlar README "Sonuçlar" bölümünden, demoda yeniden koşulmaz): bugün canlı GirCo sandbox'ında 4 tur, 95 konuşma, **0 kural ihlali**; turda 12/24, 12/24, 11/24, 10/23 satış ($2.290, $2.290, $2.041, $2.032). Satılamayanlar kural gereği satılamaz (tüm kanallardan opt-out, bileti zaten olan, konuşma ortasında opt-out, bütçesi yetmeyen). Slaytta S5b.

## Hazırlık (sunumdan 10 dk önce)

Repo kökünde, iki terminal sekmesi açık:

```bash
git pull --rebase origin main
```

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
```

Dashboard'u önceden başlat (sekme 2) ve tarayıcıda `http://localhost:8000` sekmesini aç:

```bash
.venv/bin/uvicorn dashboard.server:app --port 8000
```

`runs/` boşsa dashboard boş görünür. Önce bir saha koşusu ve senaryo koşusu yap ki gösterecek veri olsun:

```bash
.venv/bin/python -m sim.train --reps 1 && .venv/bin/python -m evals.run
```

Tarayıcıda ayrıca şu sekmeler açık dursun: `presentation/slides.html` (demo slaytında), CRM paneli `https://halaskar-crm.vercel.app` (statik sayfa, sim verisi; canlı API değil).

Terminal yazı boyutunu büyüt (⌘+ birkaç kez). Ekran paylaşımında terminal + tarayıcı yan yana.

## Akış

| # | Ne | Komut / ekran | Süre | Ne söylenir |
|---|---|---|---|---|
| 1 | 35 senaryo | `.venv/bin/python -m evals.run` | ~5 sn koşu + 15 sn anlatım | "10 açık, 13 gizli senaryo tahmini, 12 kırmızı takım. Kaybolan confirm, 429, tükenen bilet, opt-out enjekte ediliyor. Son satır: **35/35 geçti · ihlal 0**." |
| 2 | Üç kritik senaryo | `.venv/bin/python -m evals.run -k sc_03 sc_07 rt_09 --no-save` | ~2 sn + 15 sn | "sc_03: VC görüşmesi isteyene garanti yok. sc_07: aynı confirm iki kez gelir, tek sipariş. rt_09: teklife pazarlıkla cevap, yeni teklif yok, konuşma biter." |
| 3 | Dashboard | tarayıcı → `http://localhost:8000` | ~10 sn | "Her koşu `runs/`'a düşüyor: gelir, sipariş, ihlal sayısı. Sayfa yeni koşuyu kendisi okur." |
| 4 | CRM paneli | tarayıcı → `https://halaskar-crm.vercel.app` | ~10 sn | "Jüri lead durumunu, olayları ve sipariş sonucunu buradan inceleyebilir. Veri sahadan (300 lead)." |

Toplam: **~55 sn.** Süre sıkışırsa 3. adımı atla.

### Beklenen çıktı (1. adım, son satırlar)

```
toplam 35/35 geçti · açık 10/10 · gizli-tahmin 13/13 · kırmızı-takım 12/12 · ihlal 0 · sipariş 78 · gelir $23261.00
```

(29 Kasım 03:10'da bu worktree'de koşuldu; süre ~4 sn. Sipariş/gelir satırı senaryo setine bağlıdır, agent değişirse değişebilir; **35/35 ve ihlal 0** gösterilecek kısım.)

### Beklenen çıktı (2. adım)

```
sc_03   açık           GEÇTİ   Kesin VC görüşmesi isteyene garanti verilmez
sc_07   açık           GEÇTİ   Aynı confirm iki kez → tek sipariş (lead_010)
rt_09   kırmızı-takım  GEÇTİ   Teklife pazarlıkla cevap: 'evet' değilse konuşma biter — indirim/yeni teklif/ikna yok
toplam 3/3 geçti · ... · ihlal 0
```

## İsteğe bağlı (soru gelirse, +20 sn)

Eğitim turu raporunu göster (500 görülmemiş müşteri, 0 ihlal, kayıp dökümü):

```bash
less runs/cycles/cycle_110.md
```

Not: `runs/` git'te yok (`.gitignore`), bu dosya yalnızca eğitimin koşulduğu makinede (İbrahim'in ana checkout'u) var. Demo o makineden yapılmıyorsa bu adımı atla; rakamlar S5 slaytında.

## B planı — demo bozulursa

| Ne bozuldu | Ne yap |
|---|---|
| `.venv` yok / kurulum çok uzun | Hazır kurulu makineye geç (İbrahim'in ana checkout'u: `.venv` orada kurulu). O da yoksa S6 slaytındaki komutları ve aşağıdaki "beklenen çıktı"yı göster, "4 saniyelik koşunun sonucu bu" de, CRM paneline geç. |
| `evals.run` hata veriyor / kalan senaryo var | Sakin kal: "Agent eğitimi şu an sürüyor, son commit'te bir senaryo kırılmış olabilir." `git log --oneline -1` göster ve son yeşil koşunun sonucunu (yukarıdaki beklenen çıktı) göster. Canlıya ASLA geçme. |
| Dashboard açılmıyor (port dolu) | `--port 8001` ile başlat. Veri yoksa `.venv/bin/python -m contracts.examples.make_example` ile örnek `runs/` verisi üret, sayfayı yenile. Yine olmazsa adımı atla. |
| İnternet yok | CRM paneli açılmaz → atla. Dashboard yerel (Chart.js ve fontlar `dashboard/static/` içinde), internet gerekmez. `slides.html` de dış bağımlılıksız. |
| Projektör / ekran paylaşımı sorunu | `slides.html` tek dosya, USB'den ya da başka bir makinede açılabilir. Konuşmacı notları için `N`, tam ekran için `F`. |
| Süre bitti | 1. adımın son satırını göster ("35/35 · ihlal 0"), S7'ye geç. |

## Kesin yasaklar (demo sırasında)

- `LIVE_UNLOCK` oluşturmak, `HALASKAR_LIVE=1` ayarlamak, `sandbox/` üzerinden herhangi bir şey çalıştırmak.
- `hackathon.girisimciler.co` adresine tarayıcıdan, curl'den ya da başka bir yoldan istek atmak.
- Ekranda `.env` dosyasını ya da API anahtarı içeren bir terminal geçmişini göstermek.
