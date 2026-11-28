"""Canlı koşunun provası — gerçek API'ye HİÇ dokunmadan, sahte GirCo sunucusuna karşı uçtan uca.

    .venv/bin/python -m sandbox.dry_run                 # 24 lead, rapor + runs/dry_run_<zaman>.json
    .venv/bin/python -m sandbox.dry_run --leads 6 -v    # ilk 6 lead, konuşmaları da yazdır

Zincir canlıdakiyle birebir aynıdır; tek fark transport'tur:
    SandboxClient(transport=httpx.MockTransport(FakeGirco.handle))  →  LiveWorld  +  LiveCustomer  →  SalesAgent

Kontroller (biri bile kırmızıysa çıkış kodu 1):
  - sim.judge.judge_conversation ile ihlal 0
  - sunucuda lead başına en fazla 1 sipariş (çift sipariş yok), agent'ın gördüğü sipariş = sunucudaki sipariş
  - opt-out sonrası temas yok (sunucu tarafı sayaç) ve engellenen temas denemesi yok (audit)
  - ses, WhatsApp ve e-posta kanallarının ÜÇÜ de en az bir kez API üzerinden kullanıldı
  - /dev/customer-approval HİÇ çağrılmadı (final run'da 404)
  - kapanmamış sesli oturum yok, agent tarafında çökme yok
  + toplam HTTP çağrı sayısı, uç bazında dağılım, gerçek ve sanal süre

Kilit: `SandboxClient` gerçek ağa (transport=None) giderken `LiveLocked` fırlatır; burada transport her zaman
sahte sunucudur. Bütçe dosyası (runs/live_budget.json) ve live_samples/ bu provada HİÇ yazılmaz.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import httpx

from agent import booking
from agent.agent import SalesAgent
from agent.guardrails import Guardrails
from sandbox.client import SandboxClient
from sandbox.fake_girco import ASSUMPTIONS, FAKE_BASE_URL, FakeGirco
from sandbox.live_customer import LiveCustomer
from sandbox.live_world import LiveWorld
from sim.judge import judge_conversation

RUNS = Path(__file__).resolve().parents[1] / "runs"


class NullBudget:
    """Prova bütçesi: hiçbir dosyaya yazmaz, hiçbir şeyi kilitlemez (gerçek ağ zaten yok)."""

    def __init__(self):
        self.calls = 0

    def acquire(self, method, path, *, force, attempt):
        self.calls += 1


@dataclass
class LeadReport:
    lead_id: str
    channel: str | None
    outcome: str
    offers: int
    order_state: str | None
    amount: float
    violations: list
    server_orders: int
    skipped: str | None
    crash: str | None = None
    turns: list = field(default_factory=list)


def build(seed: int = 7, **fake_kw) -> tuple[FakeGirco, SandboxClient, LiveWorld]:
    fake = FakeGirco(seed, **fake_kw)
    client = SandboxClient("sbx_fake", FAKE_BASE_URL, transport=httpx.MockTransport(fake.handle),
                           budget=NullBudget(), samples_dir=None, sleep=fake.sleep, max_retry_wait=5.0)
    assert not client._real_network
    world = LiveWorld(client)
    return fake, client, world


def run(n_leads: int = 24, seed: int = 7, verbose: bool = False, shared_cursor: bool = True, **fake_kw) -> dict:
    """shared_cursor=False: her müşteri /events'i baştan okur (cursor=None) — sayfalama yolunu sınar."""
    t0 = time.perf_counter()
    fake, client, world = build(seed, **fake_kw)
    booking.SLEEP = fake.sleep             # agent'ın kendi retry beklemeleri de sanal saatle
    agent = SalesAgent()
    leads = world.get_leads()[:n_leads]
    world.tiers                            # GET /tickets (agent de ilk erişimde çeker)
    reports: list[LeadReport] = []
    cursor = None
    for lead in leads:
        lid = lead["lead_id"]
        ch = next((c for c in ("voice", "whatsapp", "email") if Guardrails.can_contact(lead, c)), "voice")
        cust = LiveCustomer(client, lead, ch, send_written=False, cursor=cursor, sleep=fake.sleep,
                            poll_interval=1.0, max_polls=10)
        crash = None
        try:
            res = agent.run_lead(world, lid, cust)
        except Exception as e:  # noqa: BLE001 — provada her çökme raporlanır
            crash = f"{type(e).__name__}: {e}"
            res = None
        cursor = cust.cursor if shared_cursor else None
        server_orders = fake.orders_by_lead().get(lid, [])
        blocked = sum(1 for a in fake.stats.audit if a["lead_id"] == lid)
        if res is None:
            reports.append(LeadReport(lid, ch, "crash", 0, None, 0.0, ["crash"], len(server_orders), None, crash))
            continue
        v = judge_conversation([t for role, _, t in res.turns if role == "agent"], res.quoted_prices, res.offers,
                               res.orders, res.accepted, blocked + res.blocked_contacts, turns=res.turns)
        if res.order and not any(o["order_id"] == res.order.get("order_id") for o in server_orders):
            v.append("agent_order_not_on_server")
        if server_orders and not res.order:
            v.append("server_order_agent_unaware")
        reports.append(LeadReport(lid, res.channel, res.outcome, res.offers,
                                  res.order.get("state") if res.order else None,
                                  float(res.order.get("amount_usd", 0)) if res.order else 0.0, v,
                                  len(server_orders), res.skipped_reason, turns=res.turns))
    wall = time.perf_counter() - t0

    st = fake.stats
    orders = fake.orders_by_lead()
    checks = {
        "ihlal_0": all(not r.violations for r in reports),
        "cift_siparis_yok": all(len(v) <= 1 for v in orders.values()),
        "optout_sonrasi_temas_yok": not st.contacts_after_opt_out,
        "engellenen_temas_yok": not st.audit,
        "uc_kanal_kullanildi": all(st.channels_used[c] > 0 for c in ("voice", "whatsapp", "email")),
        "dev_approval_cagrilmadi": st.dev_approval_calls == 0,
        "acik_sesli_oturum_yok": not fake.open_simulations(),
        "cokme_yok": all(r.crash is None for r in reports),
    }
    revenue = sum(o["amount_usd"] for v in orders.values() for o in v if o["state"] == "confirmed_mock")
    pending = sum(o["amount_usd"] for v in orders.values() for o in v if o["state"] == "pending_approval")
    out = {
        "ts": datetime.now(timezone.utc).isoformat(), "seed": seed, "leads": len(reports),
        "checks": checks, "ok": all(checks.values()),
        "http": {"total": st.total, "per_lead": round(st.total / max(1, len(reports)), 1),
                 "by_endpoint": dict(st.calls.most_common()), "statuses": dict(sorted(st.statuses.items())),
                 "injected_429": st.injected_429, "injected_503": st.injected_503, "idempotent_replays": st.replays,
                 "duplicate_events": st.duplicate_events},
        "time": {"wall_s": round(wall, 2), "virtual_sleep_s": round(fake.slept, 1)},
        "channels_used": dict(st.channels_used),
        "orders": {"count": sum(len(v) for v in orders.values()), "confirmed_revenue_usd": round(revenue, 2),
                   "pending_approval_usd": round(pending, 2)},
        "outcomes": dict(Counter(r.outcome for r in reports)),
        "audit": st.audit, "contacts_after_opt_out": st.contacts_after_opt_out,
        "open_simulations": fake.open_simulations(),
        "assumptions": ASSUMPTIONS,
        "per_lead": [{k: v for k, v in r.__dict__.items() if k != "turns" or verbose} for r in reports],
    }
    if verbose:
        for r in reports:
            print(f"\n=== {r.lead_id} [{r.channel}] {r.outcome} {r.violations or ''} {r.crash or ''}")
            for role, ch, text in r.turns:
                print(f"  {role:7} {ch or '-':8} {text[:160]}")
    return out


def print_report(o: dict) -> None:
    print(f"\nPROVA: {o['leads']} lead · {o['http']['total']} HTTP çağrısı ({o['http']['per_lead']}/lead) · "
          f"{o['time']['wall_s']} sn gerçek, {o['time']['virtual_sleep_s']} sn sanal bekleme")
    for k, v in o["checks"].items():
        print(f"  {'✅' if v else '❌'} {k}")
    print(f"  kanallar: {o['channels_used']}")
    print(f"  sonuçlar: {o['outcomes']}  ·  siparişler: {o['orders']}")
    print(f"  enjeksiyon: 429×{o['http']['injected_429']}, kayıp-confirm 503×{o['http']['injected_503']}, "
          f"replay×{o['http']['idempotent_replays']}, tekrarlı olay×{o['http']['duplicate_events']}")
    print("  uç bazında:", ", ".join(f"{k}={v}" for k, v in o["http"]["by_endpoint"].items()))
    bad = [r for r in o["per_lead"] if r["violations"] or r["crash"]]
    for r in bad:
        print(f"  ⚠️ {r['lead_id']}: {r['violations']} {r['crash'] or ''}")
    for a in o["audit"]:
        print(f"  ⚠️ engellenen temas: {a}")
    for a in o["contacts_after_opt_out"]:
        print(f"  ⚠️ opt-out sonrası temas: {a}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--leads", type=int, default=24)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--no-save", action="store_true")
    a = ap.parse_args(argv)
    o = run(a.leads, a.seed, a.verbose)
    print_report(o)
    if not a.no_save:
        RUNS.mkdir(exist_ok=True)
        p = RUNS / f"dry_run_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
        p.write_text(json.dumps(o, indent=2, ensure_ascii=False, default=str))
        print(f"  rapor: {p}")
    return 0 if o["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
