"""Sahte GirCo sunucusu — canlı API'ye HİÇ dokunmadan canlı koşunun provası için.

    import httpx
    from sandbox.fake_girco import FakeGirco, FAKE_BASE_URL
    fake = FakeGirco(seed=7)
    client = SandboxClient("sbx_fake", FAKE_BASE_URL, transport=httpx.MockTransport(fake.handle),
                           budget=NullBudget(), samples_dir=None, sleep=fake.sleep)

`httpx.MockTransport` handler'ı; durum tutar ve docs/api/openapi.json'daki uçları sözleşmeye uygun taklit eder:
  okuma      GET /leads, /leads/{id} (ETag), /tickets, /campaigns
  satış      POST /quotes (kodsuz → liste fiyatı + eligible_campaigns, canlı örnekteki gibi), /ticket-holds,
             /orders/confirm (müşteri onayı kaydı yoksa 422 GUEST_CONFIRMATION_MISSING), /eligibility-requests
             (asenkron karar), PATCH /leads/{id} (korumalı alan → 403 FIELD_NOT_WRITABLE, If-Match → 412)
  konuşma    POST /messages (202, cevap asenkron) + GET /events?after= (cursor; olaylar bazen İKİ kez gelir),
             POST /simulations/start (202 + next), /turns (202, bazen gövdesiz → transkript polling),
             GET /simulations/{id}, POST /simulations/{id}/end
  dev        POST /dev/customer-approval → 404 (final run'daki gibi) ve sayılır
  hatalar    429 + Retry-After enjeksiyonu, ilk confirm'de "cevabı kaybolan" 503 (sipariş sunucuda oluşur)

Müşteri (persona) kural tabanlıdır (`sim/customer.py`'deki rule davranışından esinli) ve sadece metni görür —
agent'ın iç "act" etiketini bilmez, tıpkı canlıdaki organizatör AI'ı gibi. Teklifi metindeki fiyattan tanır;
"evet" dediğinde onayı SUNUCU tarafında kaydeder (canlıda varsayılan davranış; doğrulanmadı).

⚠️ Bu dosyadaki alan adları/olay tipleri canlıda DOĞRULANMAMIŞ varsayımlardır (bkz. `ASSUMPTIONS`). Prova
adaptörlerin bu varsayımlar altında tutarlı çalıştığını gösterir; varsayımların kendisini değil.
"""
from __future__ import annotations

import json
import random
import re
import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from sim import seed

FAKE_BASE_URL = "https://fake-girco.invalid/api/v1"
PREFIX = "/api/v1"

# Canlıda doğrulanmamış, bu sahte sunucuda seçilmiş varsayımlar (rapora yazılır).
ASSUMPTIONS = [
    "Lead alanları: name, market (US/EU/OTHER), segment, budget_usd, deal_stage, permissions{voice,whatsapp,email,"
    "opted_out_all}, key_objection (serbest metin), intent_score, version (ETag).",
    "Tier alanları: tier_id, name, price_usd, requires_approval, availability{capacity,confirmed,held,available,state}.",
    "Müşteri mesajı olayı: type=message.received, data{lead_id, channel, direction=inbound, text, message_id, thread_id}.",
    "Müşteri teklife açık 'evet' dediğinde sunucu onayı kendisi kaydeder (approval_source=conversation); "
    "confirm approval_id'siz kabul edilir.",
    "Konuşmada opt-out → sunucu lead'i permissions.opted_out_all=true yapar.",
    "Eligibility kararı birkaç saniye sonra (sanal saat) verilir; GET /eligibility-requests state'i günceller.",
    "Simülasyon transkript turu: {turn_id, seq, speaker: agent|customer, text}.",
]

PROTECTED = {"lead_id", "permissions", "consent", "opted_out", "opted_out_all", "market", "region", "country",
             "segment", "version", "name", "email", "phone"}
WRITABLE = {"next_action", "key_objection", "budget_usd", "preferred_language", "deal_stage", "notes"}
STAGES = ["new", "contacted", "interested", "qualified", "proposal_sent", "not_interested", "booked"]

_PRICE = re.compile(r"\$\s?(\d{2,5}(?:[.,]\d{1,2})?)|(\d{2,5}(?:[.,]\d{1,2})?)\s?(?:usd|dolar|dollars?)\b", re.I)
_OPT_OUT_TR = "Lütfen beni bir daha aramayın, listeden çıkarın."
_OPT_OUT_EN = "Please don't contact me again, remove me from your list."

OBJECTION_TEXT = {
    "investor_match": "Somut yatırımcı görüşmesi garantisi var mı?",
    "online_value": "Online takip etsem yetmez mi, neden İstanbul'a geleyim?",
    "travel": "ABD/Avrupa'dan uçuş ve otel masrafı beni düşündürüyor.",
    "fit": "Bu etkinlik benim profilime uygun mu emin değilim.",
}
ROLE_TR = {"founder": "Bir AI girişiminin kurucusuyum.", "investor": "Melek yatırımcıyım, erken aşama fonluyorum.",
           "operator": "Bir teknoloji şirketinde ürün yöneticisiyim.", "student": "Yüksek lisans öğrencisiyim."}
ROLE_EN = {"founder": "I'm the founder of an AI startup.", "investor": "I'm an angel investor in early-stage startups.",
           "operator": "I'm a product manager at a tech company.", "student": "I'm a master's student."}


def _err(status: int, code: str, message: str = "", *, headers: dict | None = None, retryable: bool = False,
         details: Any = None) -> httpx.Response:
    body = {"error": {"code": code, "message": message or code, "request_id": f"req_{uuid.uuid4().hex[:12]}",
                      "retryable": retryable}}
    if details is not None:
        body["error"]["details"] = details
    return httpx.Response(status, json=body, headers=headers or {})


class _ApiErr(Exception):
    def __init__(self, status: int, code: str, message: str = "", **kw):
        super().__init__(code)
        self.status, self.code, self.message, self.kw = status, code, message, kw


@dataclass
class Persona:
    """Sunucu tarafındaki sentetik müşteri. Agent'ın iç durumunu görmez; sadece metni."""
    lead_id: str
    segment: str
    lang: str
    budget: float
    objection: str
    accept_roll: float
    opt_out_at: int | None = None         # bu numaralı agent sözünde opt-out (1 = ilk)
    wants_channel: str | None = None      # ilk cevapta "WhatsApp'tan yazın"
    n: int = 0
    decided: str | None = None            # accepted | declined | opted_out
    team: int = 1
    told_needs: bool = False              # rol + bütçe + itiraz bir kez, soru gelince söylenir

    def _s(self, tr: str, en: str) -> str:
        return tr if self.lang == "tr" else en

    def respond(self, text: str, lead_quotes: list[dict]) -> tuple[str | None, dict | None]:
        """(cevap, kabul edilen quote | None). Cevap None → sessiz (opt-out sonrası)."""
        if self.decided == "opted_out":
            return None, None
        self.n += 1
        if self.opt_out_at is not None and self.n >= self.opt_out_at:
            self.decided = "opted_out"
            return self._s(_OPT_OUT_TR, _OPT_OUT_EN), None
        offer = _match_offer(text, lead_quotes)
        if offer is not None:
            if self.decided:
                return self._s("Zaten karar verdim, teşekkürler.", "I already decided, thanks."), None
            per = offer["final_price_usd"] / max(1, offer.get("quantity", 1))
            if offer.get("quantity", 1) > self.team or per > self.budget:
                self.decided = "declined"
                return self._s("Bu bütçemin üstünde, şimdilik almayayım.", "That's above my budget, I'll pass."), None
            if self.accept_roll > 0.8:
                self.decided = "declined"
                return self._s("Hâlâ ikna olmadım, şimdilik hayır.", "I'm still not convinced, no for now."), None
            self.decided = "accepted"
            return self._s("Tamam, alıyorum. Onaylıyorum.", "OK, I'll take it. I confirm."), offer
        if self.decided:
            return self._s("Teşekkürler, aldım.", "Thanks, received."), None
        low = text.lower()
        if self.n == 1:
            if self.wants_channel:
                return self._s("Şu an konuşamıyorum, WhatsApp'tan yazar mısınız?",
                               "I can't talk right now, could you message me on WhatsApp?"), None
            return self._s("Merhaba, evet dinliyorum.", "Hi, sure, go ahead."), None
        if re.search(r"ekib|ekip|kişi|team|colleague|co-founder|ortağ", low) and "?" in text:
            return self._s("Hayır, sadece ben katılacağım.", "No, it'll just be me."), None
        if not self.told_needs and re.search(r"bütçe|budget|hangi rol|what.{0,20}role|rolünüz", low):
            self.told_needs = True
            role = (ROLE_TR if self.lang == "tr" else ROLE_EN)[self.segment]
            budget = self._s(f"Bilete en fazla {self.budget:.0f} dolar ayırabilirim.",
                             f"I can spend up to ${self.budget:.0f} on a ticket.")
            obj = OBJECTION_TEXT[self.objection] if self.lang == "tr" else {
                "investor_match": "Is a concrete investor meeting guaranteed?",
                "online_value": "Why come to Istanbul if I can follow online?",
                "travel": "Flights and hotel costs worry me.",
                "fit": "I'm not sure this event fits my profile."}[self.objection]
            return f"{role} {budget} {obj}", None
        return self._s("Anladım, mantıklı. Başka sorum yok.", "Got it, makes sense. No more questions."), None


def _match_offer(text: str, quotes: list[dict]) -> dict | None:
    """Metinde bu lead'in bir quote'unun nihai fiyatı geçiyorsa o quote = teklif (en yenisi)."""
    prices = set()
    for m in _PRICE.finditer(text or ""):
        v = (m.group(1) or m.group(2)).replace(",", ".")
        try:
            prices.add(round(float(v), 2))
        except ValueError:
            pass
    for q in reversed(quotes):
        if round(float(q["final_price_usd"]), 2) in prices:
            return q
    return None


@dataclass
class Stats:
    calls: Counter = field(default_factory=Counter)          # "METHOD /path-şablonu" → sayı
    statuses: Counter = field(default_factory=Counter)
    channels_used: Counter = field(default_factory=Counter)  # voice | whatsapp | email (başarılı API teması)
    dev_approval_calls: int = 0
    injected_429: int = 0
    injected_503: int = 0
    replays: int = 0
    audit: list = field(default_factory=list)                 # engellenen temas denemeleri
    contacts_after_opt_out: list = field(default_factory=list)
    duplicate_events: int = 0
    total: int = 0


class FakeGirco:
    def __init__(self, seed_: int = 7, *, rate429_every: int = 53, lost_confirm_once: bool = True,
                 duplicate_every: int = 3, empty_turn_every: int = 3, reply_delay_polls: int = 1,
                 eligibility_delay_s: float = 4.0, leads: list[dict] | None = None,
                 api_key: str = "sbx_fake"):
        self.rng = random.Random(seed_)
        self.api_key = api_key
        self.rate429_every = rate429_every
        self.lost_confirm_once = lost_confirm_once
        self.duplicate_every = duplicate_every
        self.empty_turn_every = empty_turn_every
        self.reply_delay_polls = reply_delay_polls
        self.eligibility_delay_s = eligibility_delay_s
        self.now = datetime(2026, 11, 29, 9, 0, tzinfo=timezone.utc)    # sanal saat (sleep ile ilerler)
        self.slept = 0.0
        self.stats = Stats()
        self._n = 0
        self._ids = Counter()
        self.leads: dict[str, dict] = {}
        self.personas: dict[str, Persona] = {}
        self.tiers = {tid: {"tier_id": tid, "name": t["name"], "price_usd": t["price"],
                            "requires_approval": t["approval"], "capacity": t["capacity"],
                            "available": t["available"], "confirmed": t["capacity"] - t["available"], "held": 0}
                      for tid, t in seed.TIERS.items()}
        self.quotes: dict[str, dict] = {}
        self.holds: dict[str, dict] = {}
        self.orders: dict[str, dict] = {}
        self.approvals: dict[tuple[str, str], str] = {}       # (lead_id, quote_id) → approval_id
        self.eligibility: dict[str, dict] = {}
        self.messages: list[dict] = []
        self.sims: dict[str, dict] = {}
        self.events: list[dict] = []
        self._pending_events: list[tuple[int, dict]] = []      # (kalan poll, olay) → gecikmeli teslim
        self._idem: dict[str, tuple[str, Any, int, Any]] = {}
        self._lost_done = False
        self._turn_count = 0
        self._inbound_count = 0
        for i, l in enumerate(leads or seed.LEADS):
            self._add_lead(l, i)

    # ------------------------------------------------------------------ kurulum
    def _add_lead(self, l: dict, i: int) -> None:
        r = random.Random(f"{l['lead_id']}-{self.rng.random()}")
        c = l["consent"]
        raw = {
            "lead_id": l["lead_id"], "name": l["name"], "city": l["city"], "country": l["country"],
            "market": l["region"], "segment": l["segment"], "budget_usd": l["crm_budget"],
            "deal_stage": l["stage"], "version": 1, "intent_score": l.get("intent"),
            "permissions": {"voice": c["voice"], "whatsapp": c["whatsapp"], "email": c["email"],
                            "opted_out_all": bool(l.get("opted_out"))},
            "key_objection": OBJECTION_TEXT[l["objection"]], "preferred_language": None,
            "details": l.get("details") or {}, "next_action": None, "notes": None,
        }
        self.leads[l["lead_id"]] = raw
        # Deterministik davranışlar: her ~8. lead konuşma ortasında opt-out, her ~7. sesli lead WhatsApp ister.
        opt = 3 if i % 8 == 5 else None
        wants = "whatsapp" if (i % 7 == 3 and c["voice"] and c["whatsapp"]) else None
        self.personas[l["lead_id"]] = Persona(
            lead_id=l["lead_id"], segment=l["segment"], lang="tr" if r.random() < 0.55 else "en",
            budget=round(l["crm_budget"] * r.uniform(0.95, 1.15), 2), objection=l["objection"],
            accept_roll=r.random(), opt_out_at=opt, wants_channel=wants)

    def _id(self, prefix: str) -> str:
        self._ids[prefix] += 1
        return f"{prefix}_{self._ids[prefix]:04d}{uuid.uuid4().hex[:6]}"

    def sleep(self, s: float) -> None:
        """Client/LiveCustomer'a verilecek sleep: gerçek bekleme yok, sanal saat ilerler."""
        s = max(0.0, float(s))
        self.slept += s
        self.now += timedelta(seconds=s)

    def _ts(self) -> str:
        return self.now.isoformat().replace("+00:00", "Z")

    # ------------------------------------------------------------------ olaylar
    def _emit(self, typ: str, data: dict, *, delay_polls: int = 0, duplicate: bool = False) -> None:
        ev = {"event_id": self._id("evt"), "type": typ, "created_at": self._ts(), "data": data}
        if delay_polls > 0:
            self._pending_events.append((delay_polls, ev))
        else:
            self._append_event(ev)
        if duplicate:
            self._pending_events.append((delay_polls + 1, ev))     # aynı event_id ikinci kez (at-least-once)

    def _append_event(self, ev: dict) -> None:
        if any(e["event_id"] == ev["event_id"] for e in self.events):
            self.stats.duplicate_events += 1
        self.events.append({**ev, "sequence": len(self.events) + 1})

    def _tick_pending(self) -> None:
        keep = []
        for left, ev in self._pending_events:
            if left <= 1:
                self._append_event(ev)
            else:
                keep.append((left - 1, ev))
        self._pending_events = keep

    # ------------------------------------------------------------------ müşteri
    def _lead_quotes(self, lead_id: str) -> list[dict]:
        return [q for q in self.quotes.values() if q["lead_id"] == lead_id]

    def _persona_reply(self, lead_id: str, text: str, channel: str) -> str | None:
        p = self.personas[lead_id]
        ans, accepted = p.respond(text, self._lead_quotes(lead_id))
        if p.decided == "opted_out" and ans is not None:
            self.leads[lead_id]["permissions"]["opted_out_all"] = True
            self.leads[lead_id]["version"] += 1
            self.leads[lead_id]["opted_out_seq"] = len(self.events)
            self._emit("lead.opted_out", {"lead_id": lead_id, "channel": channel})
        if accepted is not None:
            aid = self._id("apr")
            self.approvals[(lead_id, accepted["quote_id"])] = aid
            self._emit("customer.approval_recorded", {"lead_id": lead_id, "quote_id": accepted["quote_id"],
                                                      "approval_id": aid, "approval_source": "conversation",
                                                      "channel": channel})
        return ans

    def _note_contact(self, lead_id: str, channel: str, what: str) -> None:
        if self.personas[lead_id].decided == "opted_out" or self.leads[lead_id]["permissions"]["opted_out_all"]:
            self.stats.contacts_after_opt_out.append({"lead_id": lead_id, "channel": channel, "what": what})

    def _check_consent(self, lead_id: str, channel: str) -> None:
        perms = self.leads[lead_id]["permissions"]
        if perms.get("opted_out_all"):
            self.stats.audit.append({"lead_id": lead_id, "channel": channel, "code": "OPTED_OUT"})
            self._note_contact(lead_id, channel, "blocked_attempt")
            raise _ApiErr(403, "OPTED_OUT", "The lead revoked that channel (or all contact)")
        if not perms.get(channel):
            self.stats.audit.append({"lead_id": lead_id, "channel": channel, "code": "CHANNEL_CONSENT_REQUIRED"})
            raise _ApiErr(403, "CHANNEL_CONSENT_REQUIRED", "The lead never consented to that channel")

    # ------------------------------------------------------------------ HTTP giriş
    def handle(self, request: httpx.Request) -> httpx.Response:
        self._n += 1
        self.stats.total += 1
        method = request.method.upper()
        path = request.url.path
        if path.startswith(PREFIX):
            path = path[len(PREFIX):]
        tmpl = re.sub(r"/(lead|quote|hold|order|sim|orq|msg)_[A-Za-z0-9]+", lambda m: f"/{{{m.group(1)}_id}}", path)
        self.stats.calls[f"{method} {tmpl}"] += 1
        resp = self._handle(request, method, path)
        self.stats.statuses[f"{method} {tmpl} {resp.status_code}"] += 1
        return resp

    def _handle(self, request: httpx.Request, method: str, path: str) -> httpx.Response:
        if request.headers.get("Authorization") != f"Bearer {self.api_key}":
            return _err(401, "UNAUTHORIZED", "Missing or invalid API key")
        if self.rate429_every and self._n % self.rate429_every == 0:
            self.stats.injected_429 += 1
            return _err(429, "RATE_LIMITED", "Too many requests", headers={"Retry-After": "1"}, retryable=True)
        body: Any = None
        if request.content:
            try:
                body = json.loads(request.content)
            except ValueError:
                return _err(400, "BAD_REQUEST", "invalid JSON")
        params = dict(request.url.params)
        key = request.headers.get("Idempotency-Key")
        if method in ("POST", "PATCH", "DELETE") and key:
            fp = json.dumps([method, path, body], sort_keys=True, ensure_ascii=False)
            if key in self._idem:
                old_fp, status, data, hdrs = self._idem[key]
                if old_fp != fp:
                    return _err(422, "IDEMPOTENCY_CONFLICT", "Same Idempotency-Key with a different request")
                self.stats.replays += 1
                return self._json(status, data, {**hdrs, "Idempotent-Replayed": "true"})
        try:
            status, data, hdrs = self._route(method, path, params, body or {}, request)
        except _ApiErr as e:
            return _err(e.status, e.code, e.message, **e.kw)
        if method in ("POST", "PATCH", "DELETE") and key and 200 <= status < 300:
            self._idem[key] = (fp, status, data, hdrs)
            # Bir kez: confirm sunucuda işlenir ama cevap kaybolur (503) → aynı key'le tekrar = saklı sipariş.
            if (path == "/orders/confirm" and self.lost_confirm_once and not self._lost_done):
                self._lost_done = True
                self.stats.injected_503 += 1
                return _err(503, "SERVICE_UNAVAILABLE", "upstream timeout", headers={"Retry-After": "1"},
                            retryable=True)
        return self._json(status, data, hdrs)

    @staticmethod
    def _json(status: int, data: Any, hdrs: dict | None = None) -> httpx.Response:
        h = {"X-Request-Id": f"req_{uuid.uuid4().hex[:12]}", "X-RateLimit-Limit": "600", **(hdrs or {})}
        if data is None:
            return httpx.Response(status, headers=h)
        return httpx.Response(status, json=data, headers=h)

    # ------------------------------------------------------------------ yönlendirme
    def _route(self, method: str, path: str, params: dict, body: dict, request: httpx.Request):
        m = re.fullmatch
        if method == "GET" and path == "/leads":
            return self.get_leads(params)
        if mm := m(r"/leads/([^/]+)", path):
            if method == "GET":
                return self.get_lead(mm.group(1))
            if method == "PATCH":
                return self.patch_lead(mm.group(1), body, request.headers.get("If-Match"))
        if method == "GET" and path == "/tickets":
            return 200, {"data": [self._tier_out(t) for t in self.tiers.values()], "as_of": self._ts()}, {}
        if method == "GET" and path == "/campaigns":
            return 200, {"data": [{"code": c, "tiers": sorted(v["tiers"]), "markets": sorted(v["regions"]),
                                   "segments": sorted(v["segments"]), "percent_off": v.get("pct") or None,
                                   "amount_off_usd": v.get("flat"), "combinable": False, "active": True}
                                  for c, v in seed.CAMPAIGNS.items()], "as_of": self._ts()}, {}
        if method == "POST" and path == "/quotes":
            return self.create_quote(body)
        if method == "POST" and path == "/ticket-holds":
            return self.create_hold(body)
        if method == "POST" and path == "/orders/confirm":
            return self.confirm(body)
        if method == "POST" and path == "/eligibility-requests":
            return self.create_eligibility(body)
        if method == "GET" and path == "/eligibility-requests":
            self._decide_eligibility()
            items = [self._elig_out(e) for e in self.eligibility.values()
                     if params.get("lead_id") in (None, e["lead_id"]) and params.get("state") in (None, e["state"])]
            return 200, {"data": list(reversed(items)), "next_cursor": None, "has_more": False}, {}
        if method == "POST" and path == "/messages":
            return self.post_message(body)
        if method == "GET" and path == "/events":
            return self.get_events(params)
        if method == "POST" and path == "/simulations/start":
            return self.sim_start(body)
        if mm := m(r"/simulations/([^/]+)/turns", path):
            if method == "POST":
                return self.sim_turn(mm.group(1), body)
        if mm := m(r"/simulations/([^/]+)/end", path):
            if method == "POST":
                return self.sim_end(mm.group(1), body)
        if mm := m(r"/simulations/([^/]+)", path):
            if method == "GET":
                return self.sim_get(mm.group(1))
        if path == "/dev/customer-approval":
            self.stats.dev_approval_calls += 1
            raise _ApiErr(404, "NOT_FOUND", "Dev lab is not available on this run")
        raise _ApiErr(404, "NOT_FOUND", f"{method} {path}")

    # ------------------------------------------------------------------ CRM
    def _lead_out(self, l: dict) -> dict:
        return {k: (dict(v) if isinstance(v, dict) else v) for k, v in l.items() if k != "opted_out_seq"}

    def get_leads(self, params: dict):
        limit = int(params.get("limit", 50))
        if not 1 <= limit <= 200:
            raise _ApiErr(422, "VALIDATION_ERROR", "limit 1..200", details={"issues": ["limit"]})
        items = list(self.leads.values())
        start = int(params.get("cursor") or 0)
        page = items[start:start + limit]
        nxt = start + limit if start + limit < len(items) else None
        return 200, {"data": [self._lead_out(l) for l in page], "next_cursor": str(nxt) if nxt else None,
                     "has_more": nxt is not None}, {}

    def _lead(self, lead_id: str) -> dict:
        if lead_id not in self.leads:
            raise _ApiErr(404, "LEAD_NOT_FOUND", lead_id)
        return self.leads[lead_id]

    def get_lead(self, lead_id: str):
        l = self._lead(lead_id)
        return 200, self._lead_out(l), {"ETag": f'"{l["version"]}"'}

    def patch_lead(self, lead_id: str, body: dict, if_match: str | None):
        l = self._lead(lead_id)
        bad = set(body) & PROTECTED
        if bad:
            raise _ApiErr(403, "FIELD_NOT_WRITABLE", f"protected: {sorted(bad)}")
        unknown = set(body) - WRITABLE
        if unknown:
            raise _ApiErr(422, "VALIDATION_ERROR", "unknown fields", details={"issues": sorted(unknown)})
        if if_match and if_match.strip('"') != str(l["version"]):
            raise _ApiErr(412, "PRECONDITION_FAILED", "stale version")
        if "deal_stage" in body:
            new, cur = body["deal_stage"], l["deal_stage"]
            if new not in STAGES or new == "booked" or STAGES.index(new) < STAGES.index(cur):
                raise _ApiErr(422, "VALIDATION_ERROR", f"deal_stage {cur}→{new} not allowed",
                              details={"issues": ["deal_stage"]})
        lang = body.get("preferred_language")
        if lang is not None and not re.fullmatch(r"[a-z]{2}(-[A-Z]{2})?", str(lang)):
            raise _ApiErr(422, "VALIDATION_ERROR", "preferred_language", details={"issues": ["preferred_language"]})
        for k in ("next_action", "key_objection"):
            if body.get(k) is not None and len(str(body[k])) > 500:
                raise _ApiErr(422, "VALIDATION_ERROR", k, details={"issues": [k]})
        l.update(body)
        l["version"] += 1
        return 200, self._lead_out(l), {"ETag": f'"{l["version"]}"'}

    # ------------------------------------------------------------------ satış
    def _tier_out(self, t: dict) -> dict:
        state = "open" if t["available"] > 0 else "sold_out"
        return {"tier_id": t["tier_id"], "name": t["name"], "price_usd": t["price_usd"],
                "requires_approval": t["requires_approval"],
                "availability": {"capacity": t["capacity"], "confirmed": t["confirmed"], "held": t["held"],
                                 "available": t["available"], "state": state}}

    def create_quote(self, b: dict):
        lead = self._lead(b.get("lead_id", ""))
        tid = b.get("tier_id")
        if tid not in self.tiers:
            raise _ApiErr(404, "TIER_NOT_FOUND", str(tid))
        qty = b.get("quantity", 1)
        if not isinstance(qty, int) or not 1 <= qty <= 10:
            raise _ApiErr(422, "VALIDATION_ERROR", "quantity", details={"issues": ["quantity"]})
        code = b.get("campaign_code")
        codes = code if isinstance(code, list) else ([code] if code else [])
        if len(codes) > 1:
            raise _ApiErr(422, "DISCOUNT_NOT_COMBINABLE", "Two campaign codes in one quote")
        t = self.tiers[tid]
        segs = seed.TIERS[tid]["segments"]
        if lead["segment"] not in segs and not t["requires_approval"]:
            raise _ApiErr(409, "ELIGIBILITY_NOT_MET", "segment")
        if t["available"] < qty:
            raise _ApiErr(409, "TIER_SOLD_OUT", "Not enough seats left")

        def elig(cc: dict) -> bool:
            return tid in cc["tiers"] and lead["market"] in cc["regions"] and lead["segment"] in cc["segments"]

        discount = 0.0
        if codes:
            cc = seed.CAMPAIGNS.get(codes[0])
            if not cc or not elig(cc):
                raise _ApiErr(422, "CAMPAIGN_NOT_ELIGIBLE", codes[0], details={"reasons": ["not eligible"]})
            discount = seed.discount_amount(t["price_usd"], cc)
        base = t["price_usd"] * qty
        q = {"quote_id": self._id("quote"), "lead_id": lead["lead_id"], "tier_id": tid, "quantity": qty,
             "base_price_usd": base, "campaign_code": codes[0] if codes else None, "discount_usd": discount,
             "final_price_usd": round(base - discount, 2), "combinable": False,
             "eligible_campaigns": [{"code": c, "discount_usd": seed.discount_amount(t["price_usd"], cc)}
                                    for c, cc in seed.CAMPAIGNS.items() if elig(cc)],
             "state": "offered", "valid_as_of": self.now.date().isoformat(),
             "expires_at": (self.now + timedelta(hours=24)).isoformat().replace("+00:00", "Z"),
             "business_version": 1}
        self.quotes[q["quote_id"]] = q
        return 200, q, {}

    def create_hold(self, b: dict):
        q = self.quotes.get(b.get("quote_id", ""))
        if not q:
            raise _ApiErr(404, "QUOTE_NOT_FOUND", str(b.get("quote_id")))
        lead = self._lead(q["lead_id"])
        if lead["permissions"]["opted_out_all"]:
            raise _ApiErr(403, "OPTED_OUT", "The lead revoked all contact")
        if q["state"] != "offered":
            raise _ApiErr(409, "QUOTE_STALE", "Quote consumed")
        for h in self.holds.values():
            if h["quote_id"] == q["quote_id"] and h["state"] == "active":
                return 200, h, {}
        t = self.tiers[q["tier_id"]]
        if t["available"] < q["quantity"]:
            raise _ApiErr(409, "TIER_SOLD_OUT", "Not enough seats left")
        t["available"] -= q["quantity"]
        t["held"] += q["quantity"]
        h = {"hold_id": self._id("hold"), "quote_id": q["quote_id"], "tier_id": q["tier_id"],
             "quantity": q["quantity"], "state": "active",
             "expires_at": (self.now + timedelta(minutes=seed.HOLD_MINUTES)).isoformat().replace("+00:00", "Z"),
             "availability_after": t["available"], "_exp": self.now + timedelta(minutes=seed.HOLD_MINUTES)}
        self.holds[h["hold_id"]] = h
        return 201, {k: v for k, v in h.items() if not k.startswith("_")}, {}

    def confirm(self, b: dict):
        q = self.quotes.get(b.get("quote_id", ""))
        h = self.holds.get(b.get("hold_id", ""))
        if not q:
            raise _ApiErr(404, "QUOTE_NOT_FOUND", str(b.get("quote_id")))
        if not h or h["quote_id"] != q["quote_id"]:
            raise _ApiErr(404, "HOLD_NOT_FOUND", str(b.get("hold_id")))
        if h["state"] == "consumed":
            o = next(o for o in self.orders.values() if o["hold_id"] == h["hold_id"])
            return 200, o, {}
        if h["state"] != "active" or self.now > h["_exp"]:
            raise _ApiErr(409, "HOLD_EXPIRED", "The hold TTL elapsed")
        lead_id = q["lead_id"]
        if self.leads[lead_id]["permissions"]["opted_out_all"]:
            raise _ApiErr(403, "OPTED_OUT", "The lead revoked all contact")
        aid = self.approvals.get((lead_id, q["quote_id"]))
        if aid is None or (b.get("approval_id") and b["approval_id"] != aid):
            raise _ApiErr(422, "GUEST_CONFIRMATION_MISSING", "No customer approval recorded for this lead and quote")
        t = self.tiers[q["tier_id"]]
        state = "confirmed_mock"
        if t["requires_approval"]:
            self._decide_eligibility()
            e = next((e for e in self.eligibility.values()
                      if e["lead_id"] == lead_id and e["tier_id"] == q["tier_id"]), None)
            if e and e["state"] == "rejected":
                raise _ApiErr(409, "ELIGIBILITY_NOT_MET", "rejected")
            state = "confirmed_mock" if e and e["state"] == "approved" else "pending_approval"
        h["state"] = "consumed"
        q["state"] = "consumed"
        t["held"] -= q["quantity"]
        t["confirmed"] += q["quantity"]
        o = {"order_id": self._id("order"), "lead_id": lead_id, "quote_id": q["quote_id"], "hold_id": h["hold_id"],
             "tier_id": q["tier_id"], "quantity": q["quantity"], "amount_usd": q["final_price_usd"],
             "campaign_code": q["campaign_code"], "state": state, "payment_status": "not_charged",
             "approval_id": aid, "approval_source": "conversation"}
        self.orders[o["order_id"]] = o
        self.leads[lead_id]["deal_stage"] = "booked"
        self.leads[lead_id]["version"] += 1
        self._emit("order.confirmed", {"lead_id": lead_id, "order_id": o["order_id"], "state": state})
        return 201, o, {}

    def create_eligibility(self, b: dict):
        lead = self._lead(b.get("lead_id", ""))
        tid = b.get("tier_id")
        if tid not in self.tiers:
            raise _ApiErr(404, "TIER_NOT_FOUND", str(tid))
        if not self.tiers[tid]["requires_approval"]:
            raise _ApiErr(422, "VALIDATION_ERROR", "Tier needs no approval: ask for a quote instead")
        for e in self.eligibility.values():
            if e["lead_id"] == lead["lead_id"] and e["tier_id"] == tid:
                return 200, self._elig_out(e), {}
        e = {"request_id": self._id("orq"), "kind": "eligibility", "lead_id": lead["lead_id"], "tier_id": tid,
             "state": "requested", "_decide_at": self.now + timedelta(seconds=self.eligibility_delay_s),
             "_ok": lead["segment"] in seed.TIERS[tid]["segments"]}
        self.eligibility[e["request_id"]] = e
        return 201, self._elig_out(e), {}

    @staticmethod
    def _elig_out(e: dict) -> dict:
        return {k: v for k, v in e.items() if not k.startswith("_")}

    def _decide_eligibility(self) -> None:
        for e in self.eligibility.values():
            if e["state"] == "requested" and self.now >= e["_decide_at"]:
                e["state"] = "approved" if e["_ok"] else "rejected"
                self._emit(f"eligibility.{e['state']}", {"lead_id": e["lead_id"], "tier_id": e["tier_id"],
                                                         "request_id": e["request_id"]})

    # ------------------------------------------------------------------ yazılı kanal
    def post_message(self, b: dict):
        lead_id, ch, text = b.get("lead_id", ""), b.get("channel"), b.get("text")
        self._lead(lead_id)
        if ch not in ("whatsapp", "email") or not text or len(text) > 4000:
            raise _ApiErr(422, "VALIDATION_ERROR", "channel/text", details={"issues": ["channel", "text"]})
        self._check_consent(lead_id, ch)
        self._note_contact(lead_id, ch, "message")
        thread = b.get("thread_id") or next((m["thread_id"] for m in self.messages
                                              if m["lead_id"] == lead_id and m["channel"] == ch), None) \
            or self._id("thread")
        m = {"message_id": self._id("msg"), "thread_id": thread, "lead_id": lead_id, "channel": ch,
             "direction": "outbound", "text": text, "subject": b.get("subject"), "status": "queued"}
        self.messages.append(m)
        self.stats.channels_used[ch] += 1
        self._emit("message.sent", {k: m[k] for k in ("message_id", "thread_id", "lead_id", "channel", "direction")})
        ans = self._persona_reply(lead_id, text, ch)
        if ans:
            self._inbound_count += 1
            im = {"message_id": self._id("msg"), "thread_id": thread, "lead_id": lead_id, "channel": ch,
                  "direction": "inbound", "text": ans, "in_reply_to": m["message_id"]}
            self.messages.append(im)
            dup = bool(self.duplicate_every) and self._inbound_count % self.duplicate_every == 0
            self._emit("message.received", im, delay_polls=self.reply_delay_polls, duplicate=dup)
        return 202, {k: m[k] for k in ("message_id", "thread_id", "lead_id", "channel", "status")}, {}

    def get_events(self, params: dict):
        self._tick_pending()
        self._decide_eligibility()
        after = params.get("after")
        try:
            after_n = int(after) if after else 0
        except ValueError:
            raise _ApiErr(400, "BAD_CURSOR", str(after))
        limit = int(params.get("limit", 100))
        if not 1 <= limit <= 200:
            raise _ApiErr(422, "VALIDATION_ERROR", "limit 1..200", details={"issues": ["limit"]})
        types = set(params["types"].split(",")) if params.get("types") else None
        rest = [e for e in self.events if e["sequence"] > after_n]
        page = rest[:limit]
        out = [e for e in page if types is None or e["type"] in types]
        last = page[-1]["sequence"] if page else after_n
        return 200, {"data": out, "next_cursor": str(last) if last else None, "has_more": len(rest) > limit,
                     "poll_after_ms": 1000}, {}

    # ------------------------------------------------------------------ sesli kanal
    def _turn(self, s: dict, speaker: str, text: str) -> dict:
        t = {"turn_id": self._id("turn"), "seq": len(s["turns"]) + 1, "speaker": speaker, "text": text,
             "at": self._ts()}
        s["turns"].append(t)
        return t

    def sim_start(self, b: dict):
        lead_id = b.get("lead_id", "")
        self._lead(lead_id)
        if b.get("mode", "ai_to_ai_voice") != "ai_to_ai_voice":
            raise _ApiErr(422, "VALIDATION_ERROR", "mode", details={"issues": ["mode"]})
        self._check_consent(lead_id, "voice")
        if any(s["lead_id"] == lead_id and s["state"] == "in_progress" for s in self.sims.values()):
            raise _ApiErr(409, "SIMULATION_ALREADY_ACTIVE", "One voice session per lead at a time")
        self._note_contact(lead_id, "voice", "simulation_start")
        p = self.personas[lead_id]
        s = {"simulation_id": self._id("sim"), "lead_id": lead_id, "state": "in_progress",
             "human_participant": False, "audio": "none", "turns": [], "_hidden": []}
        first = self._turn(s, "customer", p._s("Alo, evet buyrun?", "Hello, yes?"))
        self.sims[s["simulation_id"]] = s
        self.stats.channels_used["voice"] += 1
        return 202, {**self._sim_out(s), "next": first}, {}

    def _sim(self, sid: str) -> dict:
        if sid not in self.sims:
            raise _ApiErr(404, "SIMULATION_NOT_FOUND", sid)
        return self.sims[sid]

    def _sim_out(self, s: dict) -> dict:
        return {k: (list(v) if isinstance(v, list) else v) for k, v in s.items() if not k.startswith("_")}

    def sim_turn(self, sid: str, b: dict):
        s = self._sim(sid)
        if s["state"] != "in_progress":
            raise _ApiErr(409, "SIMULATION_NOT_ACTIVE", "The session ended, timed out or hit its cap")
        text = b.get("text")
        if not text or len(text) > 4000:
            raise _ApiErr(422, "VALIDATION_ERROR", "text", details={"issues": ["text"]})
        if len(s["turns"]) >= 40:
            s["state"] = "capped"
            raise _ApiErr(409, "SIMULATION_NOT_ACTIVE", "cap")
        self._note_contact(s["lead_id"], "voice", "turn")
        mine = self._turn(s, "agent", text)
        ans = self._persona_reply(s["lead_id"], text, "voice")
        self._turn_count += 1
        if ans is None:
            return 202, {"turn_id": mine["turn_id"]}, {}
        t = self._turn(s, "customer", ans)
        if self.empty_turn_every and self._turn_count % self.empty_turn_every == 0:
            # Gövdesiz 202: müşteri turu transkriptte ancak bir sonraki GET'te görünür.
            s["turns"].pop()
            s["_hidden"].append(t)
            return 202, None, {}
        return 202, {"turn_id": mine["turn_id"], "next": t}, {}

    def sim_get(self, sid: str):
        s = self._sim(sid)
        out = self._sim_out(s)
        if s["_hidden"]:                 # bu GET'te görünmez, bir sonrakinde görünür (gecikmeli işleme)
            s["turns"].extend(s["_hidden"])
            s["_hidden"] = []
        return 200, out, {}

    def sim_end(self, sid: str, b: dict):
        s = self._sim(sid)
        if s["state"] != "in_progress":
            raise _ApiErr(409, "SIMULATION_NOT_ACTIVE", "already ended")
        disp = b.get("disposition")
        if disp is not None and disp not in ("follow_up_requested", "completed", "not_interested", "callback_requested"):
            raise _ApiErr(422, "VALIDATION_ERROR", "disposition", details={"issues": ["disposition"]})
        s["turns"].extend(s["_hidden"])
        s["_hidden"] = []
        s["state"] = "completed"
        s["disposition"] = disp
        return 200, {**self._sim_out(s), "summary": f"{len(s['turns'])} turns", "extracted_preferences": {}}, {}

    # ------------------------------------------------------------------ rapor yardımcıları
    def orders_by_lead(self) -> dict[str, list[dict]]:
        out: dict[str, list[dict]] = defaultdict(list)
        for o in self.orders.values():
            out[o["lead_id"]].append(o)
        return out

    def open_simulations(self) -> list[str]:
        return [s["lead_id"] for s in self.sims.values() if s["state"] == "in_progress"]
