# Roadmap — Halâskâr · Global Connect (Cmt 28 Kas 19:00 → Paz 29 Kas 16:00)

Ayrıntılar: [HACKATHON-BRIEF.md](HACKATHON-BRIEF.md) · Kim ne yapıyor: [IS-PAYLASIMI.md](IS-PAYLASIMI.md)

## Kazanma ölçütü
> **Hiç kural ihlali yapmadan, en yüksek kârla satış yapan agent kazanır.** (GirCo ekibi)

Bu yüzden:
- Amaç **sipariş sayısı değil, toplam gelir**. Her müşteriye bütçesinin karşılayabildiği **en pahalı uygun bileti** öner. İndirim (EARLY20) sadece müşteri liste fiyatına "hayır" diyecekse, son çare olarak kullanılır.
- Tek bir ihlal (garanti vaadi, izinsiz temas, çift sipariş, uydurma fiyat, ikinci teklif) kârdan daha pahalıya patlar → kurallar **deterministik kod**, LLM'e bırakılmaz.
- Üç kanal (sesli, WhatsApp, e-posta) API üzerinden çalışmak **zorunda**. Biri eksikse puan tavanı 50 olur.

## Kısıtlar (GirCo ekibinden)
- Canlı API'ye **saatte 1 request**. Yaklaşık 19:00'dan 15:00'e kadar ~20 hak var, boşa harcanmaz.
- Chat başına **tek teklif**. İkinci teklif = eleme.
- Agent **kendi bilgisayarımızda** çalışır. Kod GitHub'da durur, 16:00'da repo **public** yapılır; teslim budur.
- Demo **İbrahim'in bilgisayarından**, 3–4 dakika, canlı API çağrısıyla yapılır.

## Strateji: gerçek API'nin birebir kopyasını kendimiz kurarız
Canlı API'ye saatte 1 hakkımız var, ama elimizde **tam sözleşme** (`docs/api/openapi.json`) ve seed verisi (24 lead, 4 bilet, kampanyalar, envanter) var. Bu yüzden:

1. **Mock sunucu** (`mock_server/`): Gerçek API'yle aynı URL'ler, aynı JSON'lar, aynı hata kodları. Müşteri tarafını bir LLM oynar (gizli bütçe, itiraz, dil, izinler).
2. **Agent** (`agent/`) sadece `SANDBOX_BASE_URL`'e konuşur: mock için `http://localhost:8001/api/v1`, canlı için `https://hackathon.girisimciler.co/api/v1`. Kod değişmez.
3. **Testler** (`evals/`): 10 açık senaryonun kopyası + kendi zor senaryolarımız. Her agent sürümü için puan, gelir ve ihlal sayısı ölçülür. Bu, Track D'nin (önce/sonra deneyi) kanıtı olur.
4. Canlı request'ler sadece **doğrulama** için kullanılır: mock ile gerçek arasında fark var mı, varsa mock düzeltilir.

## Fazlar

### Faz 0 — Kurulum · Cmt 19:00–20:00
| İbrahim | Ahmet |
|---|---|
| Plan, sözleşmeler, `agent/` iskeleti | Repoyu klonla, `.venv`, Claude Code'a CLAUDE.md'yi okut |
| Canlı request #1: `GET /me` + `GET /tickets` → gerçek cevap formatını kaydet | `mock_server/` iskeleti: FastAPI, seed verisi, `/event`, `/tickets`, `/campaigns`, `/leads` |

### Faz 1 — Uçtan uca mock · Cmt 20:00–00:00
| İbrahim | Ahmet |
|---|---|
| Agent v0: lead seç → izinleri kontrol et → sesli oturum → teklif → hold → onay → sipariş | Mock: `/quotes`, `/ticket-holds`, `/orders/confirm`, `/messages`, `/events`, `/simulations/*` |
| Kural katmanı (`agent/guardrails.py`) + kâr odaklı bilet seçimi | Mock müşteri AI'ı (persona prompt'u İbrahim'den) |
| `evals/` ilk 5 senaryo | Hata kodları + idempotency + 15 dk hold süresi |

**M1 (00:00):** `python -m agent.run --target mock` 24 lead'i baştan sona işliyor, `runs/` altına sonuç yazıyor.

### Faz 2 — İyileştirme döngüsü · Paz 00:00–09:00
| İbrahim | Ahmet |
|---|---|
| 10 senaryonun hepsi + gizli senaryo tahminleri (fiyat değişikliği, API hatası, duplicate event) | `/dev/faults` benzeri hata enjeksiyonu mock'a |
| Prompt + karar iyileştirmeleri, her sürüm eval'den geçer (önce/sonra tablosu) | Dashboard v0: gelir, sipariş, ihlal, senaryo skorları, sürüm karşılaştırması |
| Her saat 1 canlı request: kanal kanal doğrulama (ses → WA → e-posta → quote → hold → sipariş) | Mock'u canlıdan gelen farklara göre düzelt |

Gece: ikimiz de uyumayacaksak sorun yok. Biri uyuyacaksa saatlik canlı request'i diğeri atar (komut tek satır, `docs/CANLI.md`'ye yazılacak).

### Faz 3 — Dondur ve cilala · Paz 09:00–13:00
- **10:00 agent dondurulur.** Bundan sonra sadece hata düzeltmesi.
- İbrahim: teknik açıklama sayfası (`docs/TEKNIK.md`, tek sayfa + bilinen sınırlamalar), Track kanıtları.
- Ahmet: dashboard son hali, sunum, demo senaryosu.
- Testing Lab'de en az 1 açık testi ölçümlü çalıştır (teslim şartı).

### Faz 4 — Teslim · Paz 13:00–16:00
- 13:00–14:30 demo provası ×3 (İbrahim'in bilgisayarı, gerçek API)
- **14:30 kod dondurma**
- **15:30 repo public**, README son kontrol, `.env` ve anahtarlar repoda yok mu kontrol et
- 16:00 teslim

## Canlı request bütçesi (~20 hak)
| # | Ne zaman | Amaç |
|---|---|---|
| 1–3 | 19:00–21:00 | Okuma: `/me`, `/tickets`, `/campaigns`, `/policies`, `/leads` → mock'u gerçeğe eşitle |
| 4–8 | 21:00–02:00 | Her kanalı tek tek doğrula: sesli oturum, WhatsApp, e-posta, quote, hold+sipariş |
| 9–15 | 02:00–09:00 | Tam agent, tek lead üzerinde; ardından `/dev/evaluate` |
| 16–19 | 09:00–13:00 | Donmuş sürümle tam koşu + evaluate (kanıt) |
| 20 | 13:00–15:00 | Demo provası / yedek |

> Not: "1 request"in tam olarak neyi kapsadığını (tek HTTP çağrısı mı, bir koşu mu) GirCo'dan bir kez daha teyit et. Tek HTTP çağrısıysa 4–15. satırlar tek adımlara bölünür.
