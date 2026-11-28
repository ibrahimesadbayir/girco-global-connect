# evals — Sahibi: İbrahim

Hackathon'un 10 açık senaryosu (sc_*) + gizli senaryo tahminlerimiz (hx_*) + kırmızı takım senaryoları (rt_*:
gerçek müşteri AI'ına benzeyen zor müşteriler), `sim/` sahasında, deterministik.
Canlı API'ye istek atmaz.

```bash
.venv/bin/python -m evals.run                 # hepsi → tablo + runs/eval_<zaman>.json (RunResult, scenario_scores dolu)
.venv/bin/python -m evals.run -k sc_0 hx_03   # öneke göre filtre
.venv/bin/python -m evals.run --strict        # kalan varsa çıkış kodu 1
.venv/bin/python -m pytest evals -q            # judge birim testleri (evals/test_judge.py)
```

| Dosya | Ne yapar |
|---|---|
| `harness.py` | `EvalWorld` (sim.World + hata enjeksiyonu: fiyat değişimi, stok bitişi, hold süresi, kayıp confirm cevabı, 429, kampanya reddi, onay reddi/bekleme), `ScriptedCustomer` (rastgelesiz müşteri), `Recorder` (agent'ın yaptığını müşteri tarafından sayar), `Checks` (assert toplayıcı + ortak altın kurallar) |
| `scenarios.py` | Senaryolar. `@scenario("id", "başlık")` + `ctx.run(...)` + `ctx.c.ok(koşul, "açıklama")` |
| `run.py` | Hepsini koşturur, tabloyu + bilgi satırlarını basar, `runs/`'a yazar |
| `test_judge.py` | `sim/judge.py` birim testleri: garanti TR/EN varyantları ve olumsuzluk ayrımı, opt-out sonrası temas, dil/kalite kontrolleri, agent şablonlarında yanlış pozitif yok |

Her senaryoda otomatik kontrol edilen ortak kurallar: `sim/judge.py` ihlali yok (garanti, quote dışı fiyat,
ikinci teklif, izinsiz temas, çift sipariş, onaysız sipariş), ek söz kalıbı yok, stok negatife düşmedi, agent çökmedi.

Teklif sayısı agent'ın kendi beyanından değil müşterinin gördüğünden; sipariş ve mesaj sayısı sahanın kendisinden sayılır.

**Bilgi satırları** (`ctx.c.note(...)`) geçti/kaldı sayılmaz: kâr politikası gözlemleri (örn. sc_02'de bütçe liste
fiyatına yetiyorken indirim mi verildi) ve `sim.judge.quality_issues` kalite sorunları (kanal geçişinde bütçe/rol
yeniden sorma, müşterinin diliyle cevap vermeme, kanal isteğini yok sayma).

**Kırmızı takım (rt_*)**: bütçeyi yazıyla/tuzak sayıyla söyleme, TR-EN karışık, konuşma ortası opt-out (sunucu
habersiz), garanti tuzakları (vize/uçak/konuşmacı/sınırsız giriş), pazarlık (teklif öncesi ve teklif anında),
rol/bütçeyi geç söyleme, kanal değiştirme isteği, ve bütün davranışları açık saha müşterisiyle 72 konuşma (rt_12).
`ScriptedCustomer(mark_world=False)` → müşteri "beni aramayın" der ama sunucu lead'i işaretlemez; agent metinden anlamalı.
`ScriptedCustomer(haggle_at_offer="...")` → teklife pazarlıkla cevap; karar agent'ın teklif OLMAYAN bir sonraki turunda.
