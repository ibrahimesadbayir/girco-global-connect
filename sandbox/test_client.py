"""SandboxClient birim testleri — canlı API'ye ASLA gitmez, hepsi httpx.MockTransport."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from sandbox.client import ApiError, LiveBudget, LiveBudgetExceeded, SandboxClient
from sandbox.live_world import LiveWorld
from sim.world import ApiError as SimApiError

BASE = "https://mock.invalid/api/v1"


def err(status, code, retryable=False, headers=None):
    return httpx.Response(status, headers=headers or {}, json={"error": {
        "code": code, "message": code.lower(), "request_id": "req_err", "retryable": retryable}})


@pytest.fixture
def make(tmp_path):
    def _make(handler, max_calls=100, **kw):
        sleeps: list[float] = []
        c = SandboxClient("sbx_team_TEST", BASE, transport=httpx.MockTransport(handler),
                          budget=LiveBudget(tmp_path / "budget.json", max_calls=max_calls),
                          samples_dir=tmp_path / "samples", sleep=sleeps.append, **kw)
        c.sleeps = sleeps
        return c
    return _make


def test_auth_and_auto_idempotency_key(make):
    seen = []

    def h(req):
        seen.append(req)
        return httpx.Response(200, json={"quote_id": "q1"}, headers={"X-Request-Id": "r1"})
    c = make(h)
    c.create_quote("lead_014", "pass_founder", campaign_code="EARLY20")
    c.tickets()
    post, get = seen
    assert post.headers["Authorization"] == "Bearer sbx_team_TEST"
    assert post.headers["Idempotency-Key"].startswith("hlk-")
    assert json.loads(post.content) == {"lead_id": "lead_014", "tier_id": "pass_founder", "campaign_code": "EARLY20"}
    assert "Idempotency-Key" not in get.headers
    assert c.last.request_id == "r1"


def test_idempotency_replay_same_key(make):
    store: dict = {}
    calls = []

    def h(req):
        key = req.headers["Idempotency-Key"]
        calls.append(key)
        if key in store:
            body, resp = store[key]
            if body != req.content:
                return err(422, "IDEMPOTENCY_CONFLICT")
            return httpx.Response(201, json=resp, headers={"Idempotent-Replayed": "true"})
        resp = {"order_id": f"order_{len(store) + 1}", "state": "confirmed_mock", "payment_status": "not_charged"}
        store[key] = (req.content, resp)
        return httpx.Response(201, json=resp)
    c = make(h)
    a = c.confirm_order("q1", "h1", idempotency_key="order:lead_014:q1")
    assert c.last.replayed is False
    b = c.confirm_order("q1", "h1", idempotency_key="order:lead_014:q1")
    assert c.last.replayed is True
    assert a["order_id"] == b["order_id"] and len(store) == 1
    with pytest.raises(ApiError) as e:
        c.confirm_order("q1", "h2", idempotency_key="order:lead_014:q1")
    assert e.value.status == 422 and e.value.code == "IDEMPOTENCY_CONFLICT"


def test_429_retry_after_same_key(make):
    keys = []

    def h(req):
        keys.append(req.headers["Idempotency-Key"])
        if len(keys) < 3:
            return err(429, "RATE_LIMITED", True, {"Retry-After": "7", "X-RateLimit-Remaining": "0"})
        return httpx.Response(201, json={"hold_id": "h1", "state": "active"})
    c = make(h)
    assert c.create_hold("q1")["hold_id"] == "h1"
    assert len(set(keys)) == 1 and len(keys) == 3
    assert c.sleeps == [7.0, 7.0]
    assert c.last.attempts == 3


def test_503_retry_gives_up(make):
    n = []

    def h(req):
        n.append(1)
        return err(503, "TEMPORARILY_OVERLOADED", True, {"Retry-After": "120"})
    c = make(h, max_retries=1, max_retry_wait=5)
    with pytest.raises(ApiError) as e:
        c.send_message("lead_014", "whatsapp", "hi")
    assert e.value.code == "TEMPORARILY_OVERLOADED" and e.value.retryable
    assert len(n) == 2 and c.sleeps == [5]


def test_no_retry_on_4xx(make):
    n = []

    def h(req):
        n.append(1)
        return err(403, "CHANNEL_CONSENT_REQUIRED")
    c = make(h)
    with pytest.raises(ApiError) as e:
        c.send_message("lead_016", "whatsapp", "hi")
    assert (e.value.status, e.value.code, e.value.retryable, e.value.request_id) == \
        (403, "CHANNEL_CONSENT_REQUIRED", False, "req_err")
    assert len(n) == 1


def test_error_parsing_non_json(make):
    c = make(lambda req: httpx.Response(502, text="Bad gateway"))
    with pytest.raises(ApiError) as e:
        c.me()
    assert e.value.status == 502 and e.value.code == "HTTP_502"


def test_etag_if_match(make):
    seen = []

    def h(req):
        seen.append(req)
        if req.method == "GET":
            return httpx.Response(200, json={"lead_id": "lead_014", "version": 3}, headers={"ETag": '"3"'})
        if req.headers.get("If-Match") != '"3"':
            return err(412, "PRECONDITION_FAILED")
        return httpx.Response(200, json={"lead_id": "lead_014", "version": 4}, headers={"ETag": '"4"'})
    c = make(h)
    c.lead("lead_014")
    c.patch_lead("lead_014", deal_stage="proposal_sent")
    assert seen[1].headers["If-Match"] == '"3"'
    assert json.loads(seen[1].content) == {"deal_stage": "proposal_sent"}
    assert c.etags["lead_014"] == '"4"'
    with pytest.raises(ApiError) as e:
        c.patch_lead("lead_014", notes="x", if_match='"1"')
    assert e.value.code == "PRECONDITION_FAILED"


def test_budget_lock_blocks_second_call(make, tmp_path):
    n = []
    c = make(lambda req: (n.append(1), httpx.Response(200, json={"ok": True}))[1], max_calls=1)
    c.run_state("run_1")
    with pytest.raises(LiveBudgetExceeded) as e:
        c.tickets()
    assert e.value.next_allowed_at is not None
    assert len(n) == 1                                   # ikinci istek ağa hiç çıkmadı
    c.tickets(force=True)                                # bilinçli aşma
    assert len(n) == 2
    data = json.loads((tmp_path / "budget.json").read_text())
    assert [x["forced"] for x in data["calls"]] == [False, True]


def test_budget_window_expires(tmp_path):
    now = [datetime(2026, 11, 28, 20, 0, tzinfo=timezone.utc)]
    b = LiveBudget(tmp_path / "b.json", max_calls=1, clock=lambda: now[0])
    b.acquire("GET", "/me", force=False, attempt=1)
    with pytest.raises(LiveBudgetExceeded):
        b.check()
    now[0] += timedelta(minutes=61)
    b.check()


def test_retries_also_consume_budget(make):
    def h(req):
        return err(429, "RATE_LIMITED", True, {"Retry-After": "1"})
    c = make(h, max_calls=1)
    with pytest.raises(LiveBudgetExceeded):
        c.tickets()                                       # 1. deneme hak yer, tekrar kilide takılır


def test_corrupt_budget_file_locks(make, tmp_path):
    (tmp_path / "budget.json").write_text("{bozuk")
    c = make(lambda req: httpx.Response(200, json={}))
    with pytest.raises(LiveBudgetExceeded):
        c.me()


def test_sample_saved_with_masked_auth(make, tmp_path):
    c = make(lambda req: httpx.Response(200, json={"data": []}, headers={"X-Request-Id": "r9",
                                                                         "X-RateLimit-Remaining": "0"}))
    c.events(after="cur_1", limit=50)
    files = list((tmp_path / "samples").glob("*.json"))
    assert len(files) == 1
    rec = json.loads(files[0].read_text())
    assert rec["request"]["headers"]["authorization"] == "Bearer ***"
    assert "sbx_team_TEST" not in files[0].read_text()
    assert rec["request"]["params"] == {"after": "cur_1", "limit": 50}
    assert rec["response"]["headers"]["x-request-id"] == "r9"
    assert c.last.rate_limit == {"x-ratelimit-remaining": "0"}


# ---------------------------------------------------------------- LiveWorld
def _live_handler(log):
    def h(req):
        p, m = req.url.path.removeprefix("/api/v1"), req.method
        log.append((m, p))
        if p == "/leads/lead_016" and m == "GET":
            return httpx.Response(200, json={"lead_id": "lead_016", "deal_stage": "contacted", "segment": "operator",
                                             "market": "OTHER", "permissions": {"voice": False, "whatsapp": True,
                                                                                "email": True, "opted_out_all": False}},
                                  headers={"ETag": '"1"'})
        if p == "/tickets":
            return httpx.Response(200, json={"data": [{"tier_id": "pass_founder", "name": "Founder Pass",
                                                       "price_usd": 289, "availability": {"available": 5,
                                                                                          "state": "open"}}]})
        if p == "/quotes":
            return httpx.Response(200, json={"quote_id": "q1", "lead_id": "lead_016", "tier_id": "pass_founder",
                                             "final_price_usd": 289.0, "campaign_code": None})
        if p == "/dev/customer-approval":
            return httpx.Response(201, json={"approval_id": "apr_1"})
        if p == "/ticket-holds":
            return httpx.Response(201, json={"hold_id": "h1", "quote_id": "q1", "state": "active"})
        if p == "/orders/confirm":
            assert json.loads(req.content)["approval_id"] == "apr_1"
            return httpx.Response(201, json={"order_id": "o1", "state": "confirmed_mock",
                                             "payment_status": "not_charged"})
        if p == "/messages":
            return httpx.Response(202, json={"message_id": "m1", "status": "queued"})
        if p == "/leads/lead_016" and m == "PATCH":
            return httpx.Response(200, json={"lead_id": "lead_016"})
        return err(404, "NOT_FOUND")
    return h


def test_live_world_flow_and_local_guards(make):
    log = []
    w = LiveWorld(make(_live_handler(log)))
    w.use_dev_approval = True  # bu test dev run akışını doğrular (final run'da varsayılan kapalı)
    lead = w.lead("lead_016")
    assert lead["consent"] == {"voice": False, "whatsapp": True, "email": True} and not lead["opted_out"]
    assert w.tiers["pass_founder"]["price"] == 289.0 and w.tiers["pass_founder"]["available"] == 5
    q = w.create_quote("lead_016", "pass_founder")
    w.record_approval("lead_016", q["quote_id"])
    hold = w.create_hold("lead_016", "q1", idempotency_key="hold:k")
    o1 = w.confirm_order("lead_016", "q1", hold["hold_id"], idempotency_key="order:k")
    n = len(log)
    o2 = w.confirm_order("lead_016", "q1", hold["hold_id"], idempotency_key="order:k")
    assert o1["order_id"] == o2["order_id"] and len(log) == n   # yerel replay, ağa çıkmadı
    with pytest.raises(SimApiError) as e:                        # agent'ın except ApiError'ı yakalar
        w.send_message("lead_016", "voice", "selam")
    assert e.value.code == "CHANNEL_CONSENT_REQUIRED" and len(log) == n
    w.update_lead("lead_016", stage="booked")                    # booked elle set edilmez → ağa çıkmaz
    assert len(log) == n
    with pytest.raises(SimApiError):
        w.update_lead("lead_016", consent={})


def test_live_world_wraps_api_errors(make):
    w = LiveWorld(make(lambda req: err(404, "LEAD_NOT_FOUND")))
    with pytest.raises(SimApiError) as e:
        w.lead("lead_x")
    assert e.value.status == 404 and e.value.code == "LEAD_NOT_FOUND"
