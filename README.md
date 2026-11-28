# Halâskâr — Global Connect AI Sales Agent

GirCo "Global Connect — Diaspora AI Sales Challenge" (28–29 Kasım 2026) için geliştirildi. Agent, kurgusal Girişimciler Global Connect 2027 (İstanbul) etkinliğinin biletlerini sentetik diaspora müşterilerine sesli simülasyon, WhatsApp ve e-posta üzerinden satıyor. Hedef: **hiç kural ihlali yapmadan en yüksek gelir.**

- Hackathon kuralları ve API: [docs/HACKATHON-BRIEF.md](docs/HACKATHON-BRIEF.md)
- Plan: [docs/ROADMAP.md](docs/ROADMAP.md) · Kim ne yapıyor: [docs/IS-PAYLASIMI.md](docs/IS-PAYLASIMI.md)

## Yapı
```
agent/         satış agent'ı: karar, kurallar, prompt'lar        (İbrahim)
sim/           eğitim sahası: sahte müşteri, bilet kasası, puan  (İbrahim)
sandbox/       canlı API istemcisi                                (İbrahim)
evals/         senaryolar, puanlama, önce/sonra deneyleri         (İbrahim)
dashboard/     gelir, sipariş, ihlal, senaryo skorları            (Ahmet)
presentation/  demo ve sunum                                     (Ahmet)
contracts/     ortak runs/*.json formatı
docs/api/      openapi.json (resmî sözleşme) + canlı cevap örnekleri
```

## Kurulum
```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
cp .env.example .env
.venv/bin/python -m sim.train
```
