# Global Connect — Diaspora AI Sales Agent

GirCo "Global Connect — Diaspora AI Sales Challenge" (28–29 Kasım 2026) için İstanbul startup etkinliği bileti satan AI agent.

- **Plan:** [docs/ROADMAP.md](docs/ROADMAP.md)
- **Kim ne yapıyor:** [docs/IS-PAYLASIMI.md](docs/IS-PAYLASIMI.md)
- **Claude kuralları:** [CLAUDE.md](CLAUDE.md)

## Yapı
```
contracts/     ortak veri modelleri (Persona, Conversation, RunResult, EvolutionHistory)
sandbox/       Sandbox arayüzü + gerçek API adaptörü        (İbrahim)
sim/           mock sandbox + 1.000 persona                  (İbrahim)
agent/         satış agent'ı: kurallar + karar + LLM         (İbrahim)
evolve/        offline evrim                                 (İbrahim)
dashboard/     koşular, dönüşüm, evrim grafiği               (Ahmet)
presentation/  sunum + demo                                  (Ahmet)
runs/          koşu çıktıları (git dışı)
```

## Kurulum
```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
cp .env.example .env
.venv/bin/python -m contracts.examples.make_example
```
