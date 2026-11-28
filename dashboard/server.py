"""Dashboard — runs/*.json (contracts.RunResult) dosyalarını okur ve tek sayfada gösterir.

  .venv/bin/uvicorn dashboard.server:app --port 8000

Dosyalar her istekte yeniden okunur: yeni bir sim koşusu runs/'a düştüğünde sayfa kendini yeniler.
RUNS_DIR ortam değişkeniyle başka bir klasör gösterilebilir.
"""
from __future__ import annotations

import os
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from contracts.models import EvolutionHistory, RunResult

ROOT = Path(__file__).resolve().parents[1]
RUNS = Path(os.environ.get("RUNS_DIR", ROOT / "runs"))
STATIC = Path(__file__).resolve().parent / "static"
NO_VERSION = "(sürümsüz)"

app = FastAPI(title="Halâskâr Dashboard")
# Fontlar ve Chart.js yerelde: demo salonunda internet olmasa da sayfa aynı görünür.
app.mount("/static", StaticFiles(directory=STATIC), name="static")
_MTIME: dict[str, float] = {}  # run_id → dosya yazılma zamanı (varsayılan seçim = en son yazılan)


def load_runs() -> tuple[list[RunResult], list[dict]]:
    """Geçerli koşular (eskiden yeniye) + okunamayan dosyalar."""
    runs, bad = [], []
    if not RUNS.exists():
        return runs, bad
    for p in sorted(RUNS.glob("*.json")):
        try:
            r = RunResult.model_validate_json(p.read_text(encoding="utf-8"))
            _MTIME[r.run_id] = p.stat().st_mtime
            runs.append(r)
        except (ValidationError, ValueError, OSError) as e:
            bad.append({"file": p.name, "error": str(e).splitlines()[0][:200]})
    runs.sort(key=lambda r: _aware(r.started_at))
    return runs, bad


def _aware(dt: datetime) -> datetime:
    """Örnek veri saat dilimsiz, sim UTC yazıyor — karşılaştırabilmek için ikisini de UTC yap."""
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def ticket_breakdown(run: RunResult) -> dict[str, dict]:
    """Bilet tipi kırılımı — sohbetlerden türetilir (RunMetrics'te bu alan yok)."""
    out: dict[str, dict] = defaultdict(lambda: {"offers": 0, "orders": 0, "revenue": 0.0})
    for c in run.conversations:
        if not c.offer_made:
            continue
        t = out[c.ticket_type or "bilinmiyor"]
        t["offers"] += 1
        if c.outcome == "order":
            t["orders"] += 1
            t["revenue"] += c.price or 0.0
    return dict(out)


def outcome_counts(run: RunResult) -> dict[str, int]:
    out: dict[str, int] = defaultdict(int)
    for c in run.conversations:
        out[c.outcome] += 1
    return dict(out)


def is_example(run: RunResult) -> bool:
    """contracts.examples.make_example çıktısı: mock_ önekli ve sürümsüz. Gerçek koşulara karışmasın."""
    return run.run_id.startswith("mock_") and not run.agent_version


def summary(run: RunResult) -> dict:
    sc = run.scenario_scores
    return {
        "run_id": run.run_id,
        "mode": run.mode,
        "started_at": run.started_at,
        "finished_at": run.finished_at,
        "agent_version": run.agent_version or NO_VERSION,
        "genome_id": run.genome_id,
        "metrics": run.metrics.model_dump(),
        "scenarios_passed": sum(s.passed for s in sc),
        "scenarios_total": len(sc),
        "notes": run.notes,
        "mtime": _MTIME.get(run.run_id, 0),
        "is_example": is_example(run),
    }


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/runs")
def list_runs():
    runs, bad = load_runs()
    return {"runs_dir": str(RUNS), "runs": [summary(r) for r in runs], "invalid": bad}


@app.get("/api/runs/{run_id}")
def get_run(run_id: str):
    runs, _ = load_runs()
    for r in runs:
        if r.run_id == run_id:
            d = r.model_dump(mode="json")
            d["by_ticket"] = ticket_breakdown(r)
            d["by_outcome"] = outcome_counts(r)
            # Sohbetlerin hepsi dosyada olmayabilir (örnek veri sadece birkaçını yazar).
            d["conversations_complete"] = len(r.conversations) >= r.metrics.leads
            return d
    raise HTTPException(404, f"koşu yok: {run_id}")


@app.get("/api/compare")
def compare(examples: bool = True):
    """agent_version'a göre önce/sonra: her sürümün ortalaması. examples=false örnek veriyi dışarıda bırakır."""
    runs, _ = load_runs()
    if not examples:
        runs = [r for r in runs if not is_example(r)]
    groups: dict[str, list[RunResult]] = defaultdict(list)
    first_seen: dict[str, object] = {}
    for r in runs:
        v = r.agent_version or NO_VERSION
        groups[v].append(r)
        first_seen.setdefault(v, _aware(r.started_at))
    out = []
    for v in sorted(groups, key=lambda k: first_seen[k]):
        rs = groups[v]
        sc = [s for r in rs for s in r.scenario_scores]
        out.append({
            "agent_version": v,
            "runs": len(rs),
            "revenue": mean(r.metrics.revenue for r in rs),
            "orders": mean(r.metrics.orders for r in rs),
            "conversion_rate": mean(r.metrics.conversion_rate for r in rs),
            "violations": sum(r.metrics.violations for r in rs),
            "violations_per_run": mean(r.metrics.violations for r in rs),
            "scenario_pass_rate": (sum(s.passed for s in sc) / len(sc)) if sc else None,
        })
    return {"versions": out}


@app.get("/api/evolution")
def evolution():
    p = RUNS / "evolution" / "history.json"
    if not p.exists():
        return None
    try:
        return EvolutionHistory.model_validate_json(p.read_text(encoding="utf-8")).model_dump(mode="json")
    except (ValidationError, ValueError):
        return None
