# CLAUDE.md — bu repoda çalışan her Claude için

Proje: GirCo "Global Connect" hackathonu — İstanbul startup etkinliği için 1.000 diaspora personasına bilet satan AI agent. Teslim Paz 29 Kas 16:00.
Ekip: İbrahim + Ahmet, ikisi de Claude Code ile çalışıyor. Plan: `docs/ROADMAP.md`, sahiplik: `docs/IS-PAYLASIMI.md`.

## Kurallar
- Türkçe yaz (kod içi isimler İngilizce olabilir).
- **Sadece kullanıcının sahip olduğu klasöre yaz** (bkz. IS-PAYLASIMI.md). Başka klasörde değişiklik gerekiyorsa yapma, kullanıcıya söyle.
- `contracts/models.py` iki tarafın sözleşmesi: alan silme/yeniden adlandırma yok; yeni alan sadece opsiyonel + default değerli.
- Modüller arası veri alışverişi yalnızca `contracts/` modelleri ve `runs/*.json` üzerinden.
- İşe başlamadan `git pull --rebase origin main`; branch `ibrahim/...` veya `ahmet/...`; küçük commit, sık PR.
- `.env` asla commit edilmez. API key'ler sadece `.env`'de.

## Agent'ın altın kuralları (deterministik kod, LLM'e bırakılmaz)
- Fiyat sadece `/quotes` cevabından gelir; agent fiyat uydurmaz.
- Chat başına **en fazla 1 teklif** ("almak ister misiniz?"). İkincisi = eleme.
- Opt-out → anında dur, bir daha yazma.
- Onaysız sipariş yok; `/orders/confirm` idempotency key ile.
- Canlı API: toplam 21 request, saatte 1 — canlı çağrı sadece `sandbox/live.py` içinden ve bilinçli tetikle.

## Komutlar
```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
cp .env.example .env
.venv/bin/python -m contracts.examples.make_example     # örnek runs/ verisi
```
