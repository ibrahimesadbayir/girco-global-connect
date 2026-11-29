# Canlı sandbox verileri (29 Kasım 2026)

Hepsi organizatörün **sentetik** sandbox'ından; gerçek kişi, gerçek ödeme yok. Yetkilendirme başlıkları kaydedilmedi.

| Dosya | İçerik |
|---|---|
| `live_runs_summary.json` | `python -m sandbox.live_run` canlı turlarının özeti: lead başına kanal, sonuç, bilet, tutar; ihlal sayısı |
| `live_run_full_transcripts.json` | Son tam canlı turun bütün konuşmaları (agent + sentetik müşteri, ses/WhatsApp/e-posta) |
| `leads_1000.json` | `GET /leads` (sayfalı) — sandbox'ın 1.000 sentetik lead'i |
| `../api/live_samples/` | Canlı API cevap örnekleri (`/leads`, `/faq`, `/policies`, `/runs/{id}/state`…) |

Özet: 4 canlı tur, 95 konuşma, **0 kural ihlali**; turda 12/24, 12/24, 11/24, 10/23 satış.
