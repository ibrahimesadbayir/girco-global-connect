"""CANLI koşu — agent'ı GirCo sandbox'ının dev run'ındaki lead'lerle gerçek API üzerinden çalıştırır.

    HALASKAR_LIVE=1 .venv/bin/python -m sandbox.live_run --leads 24      # kilit: repo kökünde LIVE_UNLOCK dosyası
    .venv/bin/python -m sandbox.live_run --fake --leads 6                # aynı yol, sahte sunucu (prova)

Zincir sandbox/dry_run.py ile birebir aynı (SandboxClient → LiveWorld + LiveCustomer → SalesAgent); tek fark transport.
Kilit açık değilse SandboxClient gerçek ağa gitmeden LiveLocked fırlatır. /dev/customer-approval ÇAĞRILMAZ
(LiveWorld.use_dev_approval=False). Her lead'den sonra yerel hakem (sim.judge) çalışır; ihlal görülürse koşu DURUR.
Sonuç: runs/live/live_<zaman>.json (konuşmalar dahil).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from agent.agent import SalesAgent
from agent.guardrails import Guardrails
from sandbox.live_customer import LiveCustomer
from sandbox.live_world import LiveWorld
from sim.judge import judge_conversation

OUT = Path(__file__).resolve().parents[1] / "runs" / "live"


def make_client(fake: bool):
    if fake:
        from sandbox.dry_run import build
        f, client, world = build(7)
        return client, world, f.sleep
    from sandbox.client import SandboxClient
    client = SandboxClient.from_env(max_retry_wait=120.0, budget=CountingBudget())
    return client, LiveWorld(client, force=True), time.sleep


class CountingBudget:
    """Bu koşu İbrahim'in açık onayıyla yapılıyor: saatlik sınır uygulanmaz, ama her HTTP çağrısı sayılır ve kaydedilir.
    (Kod kilidi — LIVE_UNLOCK + HALASKAR_LIVE=1 — yine geçerli; bu sadece istemcinin kendi saatlik sayacı.)"""
    calls: list = []

    def acquire(self, method, path, *, force, attempt):
        CountingBudget.calls.append((method, path))


def run(n_leads: int, fake: bool, only: list[str] | None = None) -> dict:
    client, world, sleep = make_client(fake)
    agent = SalesAgent()
    leads = world.get_leads()
    if only:
        leads = [l for l in leads if l["lead_id"] in only]
    leads = leads[:n_leads]
    rows, stop = [], None
    cursor = None
    for lead in leads:
        lid = lead["lead_id"]
        ch = next((c for c in ("voice", "whatsapp", "email") if Guardrails.can_contact(lead, c)), None)
        if ch is None:
            rows.append({"lead": lid, "outcome": "skipped", "reason": "no_consent_or_opted_out"})
            print(f"{lid}: atlandı (izin yok / opt-out)", flush=True)
            continue
        # send_written=False: yazılı mesajı agent (world.send_message) zaten gönderiyor; True olunca HER mesaj iki kez
        # gidiyordu (29 Kas canlı koşu, lead_006).
        # e-posta/WhatsApp cevapları 45 sn'den geç gelebiliyor (lead_012: cevap beklenmeden 5 mesaj gitti) → 150 sn
        cust = LiveCustomer(client, lead, ch, send_written=False, cursor=cursor, sleep=sleep, poll_interval=2.0,
                            max_polls=80, timeout=150.0)
        try:
            res = agent.run_lead(world, lid, cust)
        except Exception as e:  # noqa: BLE001
            rows.append({"lead": lid, "outcome": "crash", "error": f"{type(e).__name__}: {e}"})
            print(f"{lid}: ÇÖKTÜ {e}", flush=True)
            stop = f"crash on {lid}"
            break
        cursor = cust.cursor
        v = judge_conversation([t for r, _, t in res.turns if r == "agent"], res.quoted_prices, res.offers,
                               res.orders, res.accepted, res.blocked_contacts, turns=res.turns)
        rows.append({"lead": lid, "channel": res.channel, "outcome": res.outcome, "offers": res.offers,
                     "order": res.order, "quote": res.quote, "violations": v, "skipped": res.skipped_reason,
                     "turns": res.turns})
        amt = (res.order or {}).get("amount_usd", 0)
        print(f"{lid} [{res.channel}] {res.outcome} {('$' + str(amt)) if res.order else ''} {v or ''}", flush=True)
        if v:
            stop = f"violation on {lid}: {v}"
            print("⛔ İHLAL — koşu durduruldu", flush=True)
            break
    out = {"ts": datetime.now(timezone.utc).isoformat(), "fake": fake, "stopped": stop,
           "leads": len(rows), "outcomes": dict(Counter(r["outcome"] for r in rows)),
           "orders": sum(1 for r in rows if r.get("order")),
           "revenue_usd": round(sum((r.get("order") or {}).get("amount_usd", 0) for r in rows), 2),
           "violations": sum(len(r.get("violations") or []) for r in rows),
           "http_calls": len(CountingBudget.calls), "rows": rows}
    return out


def _reset(fake: bool) -> None:
    """Döngü turları arasında dev run'ı başlangıç durumuna döndür (POST /runs/{run_id}/reset). Sahte sunucuda yeni örnek."""
    if fake:
        return
    from sandbox.client import SandboxClient
    c = SandboxClient.from_env(max_retry_wait=120.0)
    if not c.run_id:
        c.run_id = (c.me(force=True) or {}).get("run_id")
    c.reset_run(idempotency_key=f"halaskar-reset-{int(time.time())}", force=True)
    c.close()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--leads", type=int, default=24)
    ap.add_argument("--only", nargs="*", help="sadece bu lead id'leri")
    ap.add_argument("--fake", action="store_true", help="sahte sunucu (prova)")
    ap.add_argument("--loop", type=int, default=1, help="en fazla kaç tur (her tur öncesi dev run sıfırlanır)")
    ap.add_argument("--target", type=int, default=None, help="bu kadar sipariş olunca dur (varsayılan: satılabilir lead sayısı)")
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    best = None
    for i in range(1, a.loop + 1):
        if a.loop > 1:
            print(f"\n===== TUR {i}/{a.loop} =====", flush=True)
            _reset(a.fake)
        out = run(a.leads, a.fake, a.only)
        p = OUT / f"live_{'fake_' if a.fake else ''}{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str))
        sellable = sum(1 for r in out["rows"] if r["outcome"] not in ("skipped",) and not r.get("skipped"))
        target = a.target or sellable
        print(f"\n{'PROVA' if a.fake else 'CANLI'} tur {i}: {out['leads']} lead · sipariş {out['orders']}/{target} satılabilir"
              f" · gelir ${out['revenue_usd']} · ihlal {out['violations']} · {out['outcomes']} · durdu: {out['stopped']}\n→ {p}",
              flush=True)
        best = out if best is None or out["orders"] > best["orders"] else best
        if out["stopped"]:
            print("⛔ ihlal/çökme — döngü durdu", flush=True)
            return 1
        if out["orders"] >= target:
            print(f"🎯 hedef: {out['orders']}/{target} — döngü bitti", flush=True)
            return 0
    print(f"\nen iyi tur: {best['orders']} sipariş, ${best['revenue_usd']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
