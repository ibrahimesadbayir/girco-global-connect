# CLAUDE.md — bu repoda çalışan her Claude için

Proje: GirCo "Global Connect" hackathonu, takım **Halâskâr**. Agent, kurgusal Girişimciler Global Connect 2027 (İstanbul) etkinliğinin biletini sentetik diaspora müşterilerine satıyor. Teslim Paz 29 Kas 16:00; repo o saatte public yapılacak.
Ekip: İbrahim + Ahmet, ikisi de Claude Code kullanıyor.
Önce oku: `docs/HACKATHON-BRIEF.md` (kurallar, puanlama), `docs/ROADMAP.md` (plan), `docs/IS-PAYLASIMI.md` (klasör sahipliği).

## Çalışma kuralları
- Türkçe yaz (kod içi isimler İngilizce olabilir).
- **Sadece kullanıcının sahip olduğu klasöre yaz** (IS-PAYLASIMI.md). Başka klasörde değişiklik gerekiyorsa kullanıcıya söyle.
- API sözleşmesi = `docs/api/openapi.json`. Mock sunucu ve agent bu dosyaya birebir uyar; uydurma endpoint veya alan yok.
- İşe başlamadan `git pull --rebase origin main`. Branch adı `ibrahim/...` / `ahmet/...`. Küçük commit, sık PR.
- `.env`, API anahtarları ve gerçek kişisel veri **asla** commit edilmez. Repo public olacak.

## Canlı API — dikkat
- Canlı API'ye (`https://hackathon.girisimciler.co/api/v1`) **saatte 1 request** hakkımız var.
- Kullanıcı açıkça istemedikçe canlı API'ye hiçbir çağrı yapma. Bütün geliştirme ve testler mock'a karşı yapılır (`http://localhost:8001/api/v1`).
- Hedef `SANDBOX_BASE_URL` ile seçilir, varsayılan değer mock'tur.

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
.venv/bin/uvicorn mock_server.app:app --port 8001      # mock API
.venv/bin/python -m contracts.examples.make_example     # dashboard için örnek runs/ verisi
```
