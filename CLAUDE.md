# CLAUDE.md — bu repoda çalışan her Claude için

Proje: GirCo "Global Connect" hackathonu, takım **Halâskâr**. Agent, kurgusal Girişimciler Global Connect 2027 (İstanbul) etkinliğinin biletini sentetik diaspora müşterilerine satıyor. Teslim Paz 29 Kas 16:00; repo o saatte public yapılacak.
Ekip: İbrahim + Ahmet, ikisi de Claude Code kullanıyor.
Önce oku: `docs/HACKATHON-BRIEF.md` (kurallar, puanlama), `docs/ROADMAP.md` (plan), `docs/IS-PAYLASIMI.md` (klasör sahipliği).

## Çalışma kuralları
- Türkçe yaz (kod içi isimler İngilizce olabilir).
- **Sadece kullanıcının sahip olduğu klasöre yaz** (IS-PAYLASIMI.md). Başka klasörde değişiklik gerekiyorsa kullanıcıya söyle.
- Canlı API sözleşmesi = `docs/api/openapi.json`; uydurma endpoint veya alan yok.
- Ayrı bir mock sunucu **yok**. Eğitim, `sim/` içindeki tek süreçli saha ile yapılır (sahibi İbrahim).
- İşe başlamadan `git pull --rebase origin main`. Branch adı `ibrahim/...` / `ahmet/...`. Küçük commit, sık PR.
- `.env`, API anahtarları ve gerçek kişisel veri **asla** commit edilmez. Repo public olacak.

## Canlı API — KİLİTLİ (en önemli kural)
- **Canlı API'ye atılan HER istek puanlanıyor. İlk istekte bile tek bir kural ihlali = takım elenir.**
- Sistem ve eğitim tamamen bitmeden, İbrahim açıkça "şimdi at" demeden **hiçbir canlı istek atılmaz** — test, okuma, deneme dahil.
- Kod düzeyinde kilit: `sandbox/client.py` → `LiveLocked`. Kilidi yalnızca İbrahim açar (repo kökünde `LIVE_UNLOCK` dosyası + `HALASKAR_LIVE=1`). `force=True` kilidi AŞMAZ. Kilidi açma, curl/fetch/tarayıcıyla API'yi çağırma.
- Bütün geliştirme ve testler `sim/` sahasında ve `evals/` senaryolarında yapılır. Saatte 1 request kuralı da geçerli.

## Kazanma ölçütü ve agent'ın altın kuralları
**Hiç ihlal yapmadan en yüksek gelir.** Aşağıdaki kurallar deterministik kodla uygulanır, LLM'e bırakılmaz:
- Fiyat sadece `/quotes` cevabından alınır; agent rakam uydurmaz.
- Chat başına **en fazla 1 teklif**. İkinci teklif = eleme.
- Müşterinin bütçesine uyan en değerli bilet önerilir. İndirim yalnızca liste fiyatı reddedilecekse kullanılır; iki kampanya birleştirilmez.
- Garanti verilmez: yatırımcı görüşmesi, yatırım alma, belirli konuşmacı, vize/seyahat, sınırsız giriş. Uçak, otel ve vize dahil değildir. Matchmaking sadece başvurudur.
- İzin (consent) yoksa ya da opt-out varsa o kanaldan temas edilmez.
- Sipariş akışı: quote → hold (15 dk) → kayıtlı müşteri onayı → confirm. Hepsi Idempotency-Key ile; aynı işlem tekrarlanınca çift sipariş olmaz.
- Student ve Investor biletleri onay gerektirir (eligibility-request).
- Olaylar tekrarlı gelebilir: `event_id` ile tekilleştir. 429 gelirse Retry-After'a uy.

## Komutlar
```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
cp .env.example .env
.venv/bin/python -m sim.train                          # eğitim sahasında koşu
.venv/bin/uvicorn dashboard.server:app --port 8000     # dashboard
.venv/bin/python -m contracts.examples.make_example     # dashboard için örnek runs/ verisi
```
