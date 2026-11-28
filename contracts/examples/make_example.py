"""Sahte koşu verisi üretir → Ahmet dashboard'u agent hazır olmadan geliştirebilir.

python -m contracts.examples.make_example   →  runs/ altına 5 koşu + evolution/history.json
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta
from pathlib import Path

from contracts.models import (
    Conversation, EvolutionHistory, GenerationStat, RegionStats, RunMetrics, RunResult, Turn,
)

RUNS = Path(__file__).resolve().parents[2] / "runs"
REGIONS = [("US", "United States", 550), ("EU", "Germany", 350), ("OTHER", "UAE", 100)]


def fake_run(i: int, rate: float) -> RunResult:
    convs, by_region = [], {}
    for region, country, n in REGIONS:
        st = RegionStats(leads=n)
        for k in range(n):
            offered = random.random() < 0.6
            ordered = offered and random.random() < rate / 0.6
            st.offers += offered
            st.orders += ordered
            if k < 3:  # birkaç örnek sohbet yeter
                convs.append(Conversation(
                    persona_id=f"{region}-{k}", region=region, country=country,
                    turns=[Turn(role="agent", channel="voice", text="Merhaba, İstanbul'daki etkinlik hakkında..."),
                           Turn(role="persona", channel="voice", text="Tell me more.")],
                    offer_made=offered, outcome="order" if ordered else "declined",
                    price=149.0 if offered else None))
        by_region[region] = st
    leads = sum(s.leads for s in by_region.values())
    orders = sum(s.orders for s in by_region.values())
    start = datetime(2026, 11, 28, 18) + timedelta(hours=i)
    return RunResult(
        run_id=f"mock_{i:02d}", mode="mock", started_at=start, finished_at=start + timedelta(minutes=20),
        genome_id=f"g{i}", by_region=by_region, conversations=convs,
        metrics=RunMetrics(leads=leads, conversations=leads, offers=sum(s.offers for s in by_region.values()),
                           orders=orders, conversion_rate=orders / leads, revenue=orders * 149.0))


if __name__ == "__main__":
    RUNS.mkdir(exist_ok=True)
    for i in range(1, 6):
        r = fake_run(i, 0.05 + i * 0.02)
        (RUNS / f"{r.run_id}.json").write_text(r.model_dump_json(indent=2))
    hist = EvolutionHistory(experiment="example", generations=[
        GenerationStat(gen=g, best_fitness=0.1 + g * 0.01, mean_fitness=0.05 + g * 0.008, champion_id=f"g{g}")
        for g in range(30)])
    (RUNS / "evolution").mkdir(exist_ok=True)
    (RUNS / "evolution" / "history.json").write_text(hist.model_dump_json(indent=2))
    print("örnek veri runs/ altına yazıldı")
