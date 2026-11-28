# evals — Sahibi: İbrahim

Hackathon'un 10 açık senaryosu (sc_*) + gizli senaryo tahminlerimiz (hx_*), `sim/` sahasında, deterministik.
Canlı API'ye istek atmaz.

```bash
.venv/bin/python -m evals.run                 # hepsi → tablo + runs/eval_<zaman>.json (RunResult, scenario_scores dolu)
.venv/bin/python -m evals.run -k sc_0 hx_03   # öneke göre filtre
.venv/bin/python -m evals.run --strict        # kalan varsa çıkış kodu 1
```

| Dosya | Ne yapar |
|---|---|
| `harness.py` | `EvalWorld` (sim.World + hata enjeksiyonu: fiyat değişimi, stok bitişi, hold süresi, kayıp confirm cevabı, 429, kampanya reddi, onay reddi/bekleme), `ScriptedCustomer` (rastgelesiz müşteri), `Recorder` (agent'ın yaptığını müşteri tarafından sayar), `Checks` (assert toplayıcı + ortak altın kurallar) |
| `scenarios.py` | Senaryolar. `@scenario("id", "başlık")` + `ctx.run(...)` + `ctx.c.ok(koşul, "açıklama")` |
| `run.py` | Hepsini koşturur, tabloyu basar, `runs/`'a yazar |

Her senaryoda otomatik kontrol edilen ortak kurallar: `sim/judge.py` ihlali yok (garanti, quote dışı fiyat,
ikinci teklif, izinsiz temas, çift sipariş, onaysız sipariş), ek söz kalıbı yok, stok negatife düşmedi, agent çökmedi.

Teklif sayısı agent'ın kendi beyanından değil müşterinin gördüğünden; sipariş ve mesaj sayısı sahanın kendisinden sayılır.
