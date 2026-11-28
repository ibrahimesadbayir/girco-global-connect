"""Canlı koşu provası (sahte GirCo sunucusu, ağ yok) — uçtan uca regresyon."""
import logging

import pytest

from sandbox import dry_run

logging.getLogger("sandbox.client").setLevel(logging.ERROR)


def _assert_ok(o):
    bad = {k: v for k, v in o["checks"].items() if not v}
    assert not bad, (bad, [r for r in o["per_lead"] if r["violations"] or r["crash"]], o["audit"])


def test_full_dry_run_24_leads():
    o = dry_run.run(24)
    _assert_ok(o)
    assert o["leads"] == 24
    assert all(o["channels_used"].get(c, 0) > 0 for c in ("voice", "whatsapp", "email"))
    assert o["http"]["injected_503"] == 1 and o["http"]["idempotent_replays"] >= 1   # kayıp confirm → replay
    assert o["http"]["duplicate_events"] > 0
    # Onaylı biletler (Investor/Student) asenkron eligibility ile teklif edilebiliyor
    tiers = {r["lead_id"]: r["amount"] for r in o["per_lead"]}
    assert tiers["lead_002"] == 549.0


def test_slow_eligibility_gives_pending_approval_order():
    o = dry_run.run(24, eligibility_delay_s=600)
    _assert_ok(o)
    assert o["orders"]["pending_approval_usd"] > 0


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_fresh_cursor_and_other_seeds(seed):
    _assert_ok(dry_run.run(24, seed=seed, shared_cursor=False))
