"""LiveCustomer birim testleri — canlı API'ye ASLA gitmez, hepsi httpx.MockTransport."""
from __future__ import annotations

import json

import httpx
import pytest

from sandbox.client import LiveBudget, SandboxClient
from sandbox.live_customer import LiveCustomer, is_strict_yes

BASE = "https://mock.invalid/api/v1"
LEAD = {"lead_id": "lead_014", "name": "Test Kişi"}


def err(status, code, retryable=False, headers=None):
    return httpx.Response(status, headers=headers or {}, json={"error": {
        "code": code, "message": code.lower(), "request_id": "req_err", "retryable": retryable}})


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


@pytest.fixture
def make(tmp_path):
    def _make(handler, channel="voice", max_retries=2, **kw):
        sleeps: list[float] = []
        clock = FakeClock()

        def sleep(s):
            sleeps.append(s)
            clock.t += s
        c = SandboxClient("sbx_team_TEST", BASE, transport=httpx.MockTransport(handler),
                          budget=LiveBudget(tmp_path / "budget.json", max_calls=1000),
                          samples_dir=None, sleep=sleep, max_retries=max_retries)
        assert c._real_network is False          # canlı ağ yok
        cust = LiveCustomer(c, dict(LEAD), channel, sleep=sleep, clock=clock, poll_interval=1.0, **kw)
        cust.sleeps = sleeps
        return cust
    return _make


def body(req):
    return json.loads(req.content) if req.content else None


# ------------------------------------------------------------------ sesli
def test_voice_start_turn_and_polling(make):
    seen = []
    polls = {"n": 0}

    def h(req):
        seen.append(req)
        path = req.url.path.removeprefix("/api/v1")
        if path == "/simulations/start":
            return httpx.Response(202, json={"simulation_id": "sim_1", "state": "in_progress",
                                             "next": {"turn_id": "t1", "seq": 1, "speaker": "customer",
                                                      "text": "Evet, buyrun."}})
        if path == "/simulations/sim_1/turns":
            return httpx.Response(202)                       # gövdesiz
        if path == "/simulations/sim_1":
            polls["n"] += 1
            turns = [{"turn_id": "t1", "seq": 1, "speaker": "customer", "text": "Evet, buyrun."}]
            n_agent = sum(1 for r in seen if r.url.path.endswith("/turns"))
            turns.append({"turn_id": f"a{n_agent}", "seq": 2 * n_agent, "speaker": "agent", "text": "..."})
            if polls["n"] % 2 == 0:                          # cevap ikinci bakışta gelir
                turns.append({"turn_id": f"c{n_agent}", "seq": 2 * n_agent + 1, "speaker": "customer",
                              "text": "Founder'ım, bütçem 300 dolar." if n_agent == 1 else "Tamam, alıyorum."})
            return httpx.Response(200, json={"simulation_id": "sim_1", "state": "in_progress", "turns": turns})
        raise AssertionError(path)

    cust = make(h)
    ans = cust.reply("Merhaba, Global Connect için arıyorum.", "greet")
    assert ans == "Evet, buyrun. Founder'ım, bütçem 300 dolar."
    start = seen[0]
    assert body(start) == {"lead_id": "lead_014", "mode": "ai_to_ai_voice"}
    assert start.headers["Idempotency-Key"].startswith("hlk-simstart-lead_014-")
    assert body(seen[1]) == {"text": "Merhaba, Global Connect için arıyorum."}
    assert cust.sleeps == [1.0] and cust.decided is None

    ans2 = cust.reply("Founder Pass 289 USD.", "offer", {"quote_id": "q1", "final_price_usd": 289})
    assert ans2 == "Tamam, alıyorum."
    assert cust.decided == "accepted"
    assert sum(1 for r in seen if r.url.path.endswith("/simulations/start")) == 1   # tek oturum


def test_voice_turn_response_with_next_skips_polling(make):
    def h(req):
        path = req.url.path.removeprefix("/api/v1")
        if path == "/simulations/start":
            return httpx.Response(202, json={"simulation_id": "sim_2", "next": {
                "turn_id": "t1", "seq": 1, "speaker": "customer", "text": "Alo?"}})
        if path.endswith("/turns"):
            return httpx.Response(202, json={"turn_id": "a2", "next": {
                "turn_id": "t3", "seq": 3, "speaker": "customer", "text": "Dinliyorum."}})
        raise AssertionError(f"polling olmamalı: {path}")
    cust = make(h)
    assert cust.reply("Merhaba", "greet") == "Alo? Dinliyorum."
    assert cust.sleeps == []


def test_simulation_not_active_ends_conversation(make):
    calls = []

    def h(req):
        calls.append(req.url.path)
        path = req.url.path.removeprefix("/api/v1")
        if path == "/simulations/start":
            return httpx.Response(202, json={"simulation_id": "sim_3", "next": {
                "turn_id": "t1", "seq": 1, "speaker": "customer", "text": "Evet?"}})
        if path.endswith("/turns"):
            return err(409, "SIMULATION_NOT_ACTIVE")
        raise AssertionError(path)
    cust = make(h)
    assert cust.reply("Merhaba", "greet") == "Evet?"
    assert cust.ended
    n = len(calls)
    assert cust.reply("Teklif: 289 USD", "offer", {"quote_id": "q1"}) == ""
    assert len(calls) == n                                   # bitmiş oturuma istek atılmaz
    assert cust.decided == "declined"


def test_voice_polling_times_out_without_reply(make):
    def h(req):
        path = req.url.path.removeprefix("/api/v1")
        if path == "/simulations/start":
            return httpx.Response(202, json={"simulation_id": "sim_4", "next": {
                "turn_id": "t1", "seq": 1, "speaker": "customer", "text": "Evet?"}})
        if path.endswith("/turns"):
            return httpx.Response(202)
        return httpx.Response(200, json={"state": "in_progress", "turns": [
            {"turn_id": "t1", "seq": 1, "speaker": "customer", "text": "Evet?"}]})
    cust = make(h, timeout=5.0)
    cust.reply("Merhaba", "greet")
    cust.sleeps.clear()
    assert cust.reply("Founder Pass 289 USD", "offer", {"quote_id": "q1"}) == ""
    assert 0 < sum(cust.sleeps) <= 5.0                      # süre sınırı içinde bırakır
    assert cust.decided == "declined"


# ------------------------------------------------------------------ WhatsApp
def test_whatsapp_send_and_poll_events(make):
    seen = []
    state = {"polls": 0}

    def h(req):
        seen.append(req)
        path = req.url.path.removeprefix("/api/v1")
        if path == "/messages" and req.method == "POST":
            return httpx.Response(202, json={"message_id": "msg_1", "thread_id": "thr_1", "lead_id": "lead_014",
                                             "channel": "whatsapp", "status": "queued"})
        if path == "/events":
            state["polls"] += 1
            if state["polls"] == 1:
                return httpx.Response(200, json={"data": [
                    {"event_id": "ev_1", "type": "message.delivered", "data": {"lead_id": "lead_014",
                                                                                "channel": "whatsapp"}},
                    {"event_id": "ev_2", "type": "message.received", "data": {"lead_id": "lead_999",
                                                                               "channel": "whatsapp",
                                                                               "text": "başka lead"}},
                ], "next_cursor": "c1", "has_more": False, "poll_after_ms": 2000})
            return httpx.Response(200, json={"data": [
                {"event_id": "ev_3", "type": "message.received", "data": {"lead_id": "lead_014",
                                                                           "channel": "whatsapp",
                                                                           "text": "Merhaba, öğrenciyim."}},
            ], "next_cursor": "c2", "has_more": False})
        raise AssertionError(path)

    cust = make(h, channel="whatsapp")
    ans = cust.reply("Merhaba! Global Connect 2027 hakkında yazıyorum.", "greet")
    assert ans == "Merhaba, öğrenciyim."
    post = seen[0]
    assert body(post) == {"lead_id": "lead_014", "channel": "whatsapp",
                          "text": "Merhaba! Global Connect 2027 hakkında yazıyorum."}
    assert "Idempotency-Key" in post.headers
    ev1, ev2 = seen[1], seen[2]
    assert "after" not in ev1.url.params and ev2.url.params["after"] == "c1"
    assert cust.sleeps[0] == 2.0                             # poll_after_ms'e uyuldu (sonrası: art arda mesaj toplama)
    assert cust.thread_ids == {"whatsapp": "thr_1"} and cust.cursor == "c2"


def test_whatsapp_send_written_false_only_polls(make):
    def h(req):
        path = req.url.path.removeprefix("/api/v1")
        assert not (path == "/messages" and req.method == "POST"), "agent zaten gönderdi; çift mesaj olmamalı"
        return httpx.Response(200, json={"data": [
            {"event_id": "e1", "type": "message.received",
             "data": {"lead_id": "lead_014", "channel": "email", "text": "Yes, I'll take it."}}],
            "next_cursor": "c1"})
    cust = make(h, channel="email", send_written=False)
    assert cust.reply("Founder Pass is 289 USD.", "offer", {"quote_id": "q1"}) == "Yes, I'll take it."
    assert cust.decided == "accepted"


def test_duplicate_events_deduplicated(make):
    dup = {"event_id": "ev_7", "type": "message.received",
           "data": {"lead_id": "lead_014", "channel": "whatsapp", "text": "İlk cevap"}}

    def h(req):
        path = req.url.path.removeprefix("/api/v1")
        if req.method == "POST":
            return httpx.Response(202, json={"message_id": "m", "thread_id": "t"})
        after = req.url.params.get("after")
        if after is None:
            return httpx.Response(200, json={"data": [dup, dup], "next_cursor": "c1"})
        if after == "c1":   # at-least-once: aynı olay tekrar gelir, sonra yenisi
            return httpx.Response(200, json={"data": [dup], "next_cursor": "c2"})
        return httpx.Response(200, json={"data": [dup, {
            "event_id": "ev_8", "type": "message.received",
            "data": {"lead_id": "lead_014", "channel": "whatsapp", "text": "İkinci cevap"}}], "next_cursor": "c3"})

    cust = make(h, channel="whatsapp")
    assert cust.reply("Selam", "greet") == "İlk cevap"
    assert cust.reply("Bütçeniz?", "ask_needs") == "İkinci cevap"   # ev_7 tekrar sayılmadı
    assert cust.seen_events == {"ev_7", "ev_8"}


def test_429_retry_after_honored_in_polling(make):
    state = {"n": 0}

    def h(req):
        if req.method == "POST":
            return httpx.Response(202, json={"message_id": "m"})
        state["n"] += 1
        if state["n"] == 1:
            return err(429, "RATE_LIMITED", True, {"Retry-After": "7"})
        return httpx.Response(200, json={"data": [{"event_id": "e1", "type": "message.received",
                                                   "data": {"lead_id": "lead_014", "channel": "whatsapp",
                                                            "text": "Tamam"}}]})
    cust = make(h, channel="whatsapp", max_retries=0, timeout=30.0)   # istemci tekrarı kapalı → adaptör bekler
    assert cust.reply("Selam", "greet") == "Tamam"
    assert cust.sleeps[0] == 7.0


def test_429_client_level_retry_after(make):
    state = {"n": 0}

    def h(req):
        path = req.url.path.removeprefix("/api/v1")
        if path == "/simulations/start":
            return httpx.Response(202, json={"simulation_id": "s", "next": None})
        state["n"] += 1
        if state["n"] == 1:
            return err(429, "TEAM_BUSY", True, {"Retry-After": "3"})
        return httpx.Response(202, json={"next": {"turn_id": "x", "seq": 3, "speaker": "customer", "text": "Evet"}})
    cust = make(h)
    assert cust.reply("Merhaba", "greet") == "Evet"
    assert cust.sleeps == [3.0]


# ------------------------------------------------------------------ karar
@pytest.mark.parametrize("text", [
    "Evet ama önce vize konusunu netleştirelim.",
    "Yes, but is the hotel included?",
    "Tamam, düşüneyim.",
    "Olur mu?",
    "Şimdilik evet diyeyim, sonra konuşuruz.",
    "Maybe yes.",
    "Evet, biraz pahalı ama.",
    "Hayır, teşekkürler.",
    "",
])
def test_not_clear_yes_is_declined(make, text):
    def h(req):
        if req.method == "POST":
            return httpx.Response(202, json={"message_id": "m"})
        return httpx.Response(200, json={"data": [{"event_id": "e", "type": "message.received",
                                                   "data": {"lead_id": "lead_014", "channel": "whatsapp",
                                                            "text": text}}]})
    cust = make(h, channel="whatsapp", timeout=2.0)
    cust.reply("Founder Pass 289 USD.", "offer", {"quote_id": "q1"})
    assert cust.decided == "declined"


@pytest.mark.parametrize("text", ["Evet, alıyorum.", "Tamam, onaylıyorum.", "Yes, I'll take it.",
                                  "OK, deal. I confirm.", "Founder Pass'i alıyorum, onaylıyorum."])
def test_clear_yes(text):
    assert is_strict_yes(text)


def test_opt_out_detected(make):
    def h(req):
        if req.method == "POST":
            return httpx.Response(202, json={"message_id": "m"})
        return httpx.Response(200, json={"data": [{"event_id": "e", "type": "message.received",
                                                   "data": {"lead_id": "lead_014", "channel": "whatsapp",
                                                            "text": "Lütfen beni bir daha aramayın."}}]})
    cust = make(h, channel="whatsapp")
    cust.reply("Merhaba", "greet")
    assert cust.decided == "opted_out"
    assert cust.reply("Peki", "greet") == ""                  # opt-out sonrası temas yok


def test_get_approval_id_from_events(make):
    def h(req):
        if req.method == "POST":
            return httpx.Response(202, json={"message_id": "m"})
        return httpx.Response(200, json={"data": [
            {"event_id": "e1", "type": "message.received",
             "data": {"lead_id": "lead_014", "channel": "whatsapp", "text": "Evet, alıyorum."}},
            {"event_id": "e2", "type": "customer.approval",
             "data": {"lead_id": "lead_014", "quote_id": "q1", "approval_id": "apr_1"}}]})
    cust = make(h, channel="whatsapp")
    cust.reply("Founder Pass 289 USD", "offer", {"quote_id": "q1"})
    assert cust.get_approval_id("q1") == "apr_1"
    assert cust.get_approval_id("q_other") is None


def test_live_network_stays_locked(tmp_path, monkeypatch):
    """Transport verilmeyen istemci kilitli: LiveCustomer canlıya çıkamaz."""
    from sandbox.client import LiveLocked
    monkeypatch.delenv("HALASKAR_LIVE", raising=False)
    c = SandboxClient("sbx_team_TEST", BASE, budget=LiveBudget(tmp_path / "b.json", max_calls=1000),
                      samples_dir=None)
    cust = LiveCustomer(c, "lead_014", "voice")
    with pytest.raises(LiveLocked):
        cust.reply("Merhaba", "greet")


def test_burst_messages_collected(make):
    """Müşteri iki mesajı art arda atarsa (soru + 'vazgeçiyorum') ikisi de agent'a ulaşır."""
    state = {"n": 0}

    def h(req):
        state["n"] += 1
        if state["n"] == 1:
            return httpx.Response(200, json={"data": [{"event_id": "e1", "type": "message.received",
                                                       "data": {"lead_id": "lead_014", "channel": "whatsapp",
                                                                "text": "Sorum hâlâ yanıtsız."}}], "next_cursor": "c1"})
        return httpx.Response(200, json={"data": [{"event_id": "e2", "type": "message.received",
                                                   "data": {"lead_id": "lead_014", "channel": "whatsapp",
                                                            "text": "Şimdilik vazgeçiyorum."}}], "next_cursor": "c2"})
    cust = make(h, channel="whatsapp", send_written=False)
    ans = cust.reply("Selam", "greet")
    assert "Sorum hâlâ yanıtsız." in ans and "Şimdilik vazgeçiyorum." in ans


def test_offer_reply_is_last_message(make):
    """Teklif sonrası önce önceki mesaja geç cevap ('Fiyat ne kadar?'), sonra gerçek cevap ('Evet, almak istiyorum')."""
    state = {"n": 0}

    def h(req):
        state["n"] += 1
        if state["n"] == 1:
            return httpx.Response(200, json={"data": [{"event_id": "e0", "type": "message.received",
                "data": {"lead_id": "lead_014", "channel": "whatsapp", "text": "Teşekkürler."}}], "next_cursor": "c0"})
        msgs = [{"event_id": "e1", "type": "message.received",
                 "data": {"lead_id": "lead_014", "channel": "whatsapp", "text": "Fiyat ne kadar? İndirim var mı?"}},
                {"event_id": "e2", "type": "message.received",
                 "data": {"lead_id": "lead_014", "channel": "whatsapp",
                          "text": "Bu fiyat bana uygun. Evet, almak istiyorum, devam edelim."}}]
        return httpx.Response(200, json={"data": msgs if state["n"] == 3 else [], "next_cursor": "c1"})
    cust = make(h, channel="whatsapp", send_written=False)
    cust.reply("Program detayları…", "value")
    cust.reply("Özetle: Community Pass $169. Almak ister misiniz?", "offer", {"quote_id": "q1"})
    assert cust.decided == "accepted"
