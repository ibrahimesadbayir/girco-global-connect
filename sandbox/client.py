"""Canlı sandbox API istemcisi (docs/api/openapi.json). Sahibi: İbrahim.

⚠️ SAATTE 1 REQUEST. Her HTTP denemesi `runs/live_budget.json`'a yazılır; son 60 dakikada çağrı
yapıldıysa yeni çağrı `LiveBudgetExceeded` ile engellenir. Bilinçli aşmak için metoda `force=True` ver.
Her canlı çağrı (istek + cevap + başlıklar, Authorization maskeli) `docs/api/live_samples/` altına
zaman damgalı JSON olarak kaydedilir.

Kullanım:
    from sandbox.client import SandboxClient
    c = SandboxClient.from_env()
    state = c.run_state("run_...")          # bütçeden 1 hak yer

Sözleşme notları (openapi.json):
- Yazmalarda Idempotency-Key; aynı key + aynı gövde → saklı 2xx cevap (`Idempotent-Replayed: true`).
- Hata şekli {error: {code, message, details?, request_id, retryable}} → `ApiError`.
- 429/503 → Retry-After'a uyup aynı Idempotency-Key ile sınırlı tekrar (her tekrar da bütçeden yer).
- PATCH /leads/{id} → If-Match: son GET/PATCH'ten gelen ETag (otomatik) ya da çağıranın verdiği.
"""
from __future__ import annotations

import email.utils
import json
import logging
import os
import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import httpx

log = logging.getLogger("sandbox.client")

LIVE_URL = "https://hackathon.girisimciler.co/api/v1"
REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BUDGET_PATH = REPO_ROOT / "runs" / "live_budget.json"
DEFAULT_SAMPLES_DIR = REPO_ROOT / "docs" / "api" / "live_samples"

WRITE_METHODS = {"POST", "PATCH", "PUT", "DELETE"}
RETRY_STATUSES = {429, 503}
RETRY_CODES = {"IDEMPOTENCY_IN_PROGRESS"}  # 409 ama retryable=true


# ---------------------------------------------------------------- hatalar
class ApiError(Exception):
    """API'nin `{error: {...}}` cevabı. `status` HTTP kodu, `code` openapi'deki hata kodu."""

    def __init__(self, status: int, code: str, message: str = "", *, details: Any = None,
                 request_id: str | None = None, retryable: bool = False, headers: dict | None = None):
        super().__init__(f"{status} {code} {message}".strip())
        self.status, self.code, self.message = status, code, message
        self.details, self.request_id, self.retryable = details, request_id, retryable
        self.headers = headers or {}

    @classmethod
    def from_response(cls, resp: httpx.Response) -> "ApiError":
        err: dict = {}
        try:
            body = resp.json()
            if isinstance(body, dict) and isinstance(body.get("error"), dict):
                err = body["error"]
        except ValueError:
            pass
        return cls(
            resp.status_code,
            err.get("code") or f"HTTP_{resp.status_code}",
            err.get("message") or (resp.text[:200] if not err else ""),
            details=err.get("details"),
            request_id=err.get("request_id") or resp.headers.get("X-Request-Id"),
            retryable=bool(err.get("retryable", resp.status_code in RETRY_STATUSES)),
            headers=dict(resp.headers),
        )


class LiveLocked(RuntimeError):
    """Canlı API KİLİTLİ. Her canlı istek puanlanıyor; ilk istekte bile tek ihlal = eleme.
    Kilidi sadece İbrahim açar: repo kökünde `LIVE_UNLOCK` dosyası + ortamda HALASKAR_LIVE=1.
    `force=True` bu kilidi AŞMAZ."""


LIVE_UNLOCK_FILE = Path(__file__).resolve().parents[1] / "LIVE_UNLOCK"


def live_unlocked() -> bool:
    return LIVE_UNLOCK_FILE.exists() and os.getenv("HALASKAR_LIVE") == "1"


class LiveBudgetExceeded(RuntimeError):
    """Son pencere içinde canlı çağrı hakkı kullanıldı. `force=True` ile bilinçli aşılabilir."""

    def __init__(self, message: str, next_allowed_at: datetime | None = None):
        super().__init__(message)
        self.next_allowed_at = next_allowed_at


# ---------------------------------------------------------------- bütçe kilidi
class LiveBudget:
    """`runs/live_budget.json`: yapılan her canlı HTTP denemesinin kaydı + pencere kilidi.

    Kayıt istek GİTMEDEN önce yazılır: süreç çökse bile hak harcanmış sayılır (güvenli taraf).
    """

    def __init__(self, path: Path | str = DEFAULT_BUDGET_PATH, max_calls: int = 1,
                 window: timedelta = timedelta(minutes=60), clock: Callable[[], datetime] | None = None):
        self.path = Path(path)
        self.max_calls = max_calls
        self.window = window
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    def _load(self) -> dict:
        if not self.path.exists():
            return {"calls": []}
        try:
            data = json.loads(self.path.read_text())
        except (ValueError, OSError):
            # Bozuk dosya = bilinmeyen durum → güvenli taraf: kilitli say.
            raise LiveBudgetExceeded(f"{self.path} okunamadı; elle kontrol et (force=True ile aşılır).")
        data.setdefault("calls", [])
        return data

    def recent(self) -> list[dict]:
        now = self.clock()
        return [c for c in self._load()["calls"] if now - _parse_ts(c["ts"]) < self.window]

    def next_allowed_at(self) -> datetime | None:
        rec = sorted(self.recent(), key=lambda c: c["ts"])
        if len(rec) < self.max_calls:
            return None
        return _parse_ts(rec[len(rec) - self.max_calls]["ts"]) + self.window

    def check(self) -> None:
        nxt = self.next_allowed_at()
        if nxt is not None:
            raise LiveBudgetExceeded(
                f"Canlı bütçe dolu: son {int(self.window.total_seconds() // 60)} dk içinde "
                f"{self.max_calls} çağrı yapıldı. Sonraki hak: {nxt.isoformat()} (bilinçli aşmak için force=True).",
                next_allowed_at=nxt,
            )

    def record(self, method: str, path: str, *, forced: bool, attempt: int) -> None:
        data = {"calls": []}
        try:
            data = self._load()
        except LiveBudgetExceeded:
            if not forced:
                raise
        data["calls"].append({"ts": self.clock().isoformat(), "method": method, "path": path,
                              "forced": forced, "attempt": attempt})
        data["window_minutes"] = int(self.window.total_seconds() // 60)
        data["max_calls"] = self.max_calls
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False))
        tmp.replace(self.path)

    def acquire(self, method: str, path: str, *, force: bool, attempt: int) -> None:
        if not force:
            self.check()
        self.record(method, path, forced=force, attempt=attempt)


def _parse_ts(ts: str) -> datetime:
    d = datetime.fromisoformat(ts)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


# ---------------------------------------------------------------- cevap meta
@dataclass
class CallMeta:
    method: str
    path: str
    status: int
    request_id: str | None = None
    etag: str | None = None
    replayed: bool = False
    idempotency_key: str | None = None
    rate_limit: dict = field(default_factory=dict)
    attempts: int = 1
    sample_path: str | None = None


_SENSITIVE = {"authorization", "cookie", "set-cookie", "x-api-key"}


def _mask_headers(h: dict) -> dict:
    out = {}
    for k, v in h.items():
        if k.lower() in _SENSITIVE:
            out[k] = (v.split(" ", 1)[0] + " ***") if k.lower() == "authorization" else "***"
        else:
            out[k] = v
    return out


def _retry_after_seconds(value: str | None, default: float) -> float:
    if not value:
        return default
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        dt = email.utils.parsedate_to_datetime(value)
        return max(0.0, (dt - datetime.now(timezone.utc)).total_seconds())
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------- istemci
class SandboxClient:
    def __init__(self, api_key: str | None, base_url: str = LIVE_URL, *,
                 transport: httpx.BaseTransport | None = None,
                 budget: LiveBudget | None = None,
                 samples_dir: Path | str | None = DEFAULT_SAMPLES_DIR,
                 max_retries: int = 2, max_retry_wait: float = 30.0,
                 timeout: float = 30.0, sleep: Callable[[float], None] = time.sleep,
                 run_id: str | None = None):
        if not api_key:
            raise ValueError("SANDBOX_API_KEY boş (.env'e yaz; asla commit etme).")
        self.base_url = base_url.rstrip("/")
        self._real_network = transport is None   # testlerdeki sahte transport kilide takılmaz
        self.budget = budget if budget is not None else LiveBudget()
        self.samples_dir = Path(samples_dir) if samples_dir else None
        self.max_retries, self.max_retry_wait = max_retries, max_retry_wait
        self.sleep = sleep
        self.run_id = run_id
        self.etags: dict[str, str] = {}       # lead_id -> son ETag
        self.last: CallMeta | None = None
        self._http = httpx.Client(base_url=self.base_url, timeout=timeout, transport=transport,
                                  headers={"Authorization": f"Bearer {api_key}",
                                           "Accept": "application/json",
                                           "User-Agent": "halaskar-agent/0.1"})

    @classmethod
    def from_env(cls, env_file: str | Path | None = None, **kw) -> "SandboxClient":
        try:
            from dotenv import load_dotenv
            load_dotenv(env_file or REPO_ROOT / ".env")
        except ImportError:
            pass
        max_calls = int(os.getenv("SANDBOX_MAX_CALLS_PER_HOUR", "1"))
        kw.setdefault("budget", LiveBudget(max_calls=max_calls))
        kw.setdefault("run_id", os.getenv("SANDBOX_RUN_ID") or None)
        return cls(os.getenv("SANDBOX_API_KEY"), os.getenv("SANDBOX_BASE_URL") or LIVE_URL, **kw)

    def close(self):
        self._http.close()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    # ---------------- çekirdek
    def request(self, method: str, path: str, *, params: dict | None = None, json_body: Any = None,
                idempotency_key: str | None = None, headers: dict | None = None,
                force: bool = False) -> Any:
        method = method.upper()
        params = {k: v for k, v in (params or {}).items() if v is not None}
        hdrs = dict(headers or {})
        if method in WRITE_METHODS:
            idempotency_key = idempotency_key or f"hlk-{uuid.uuid4().hex}"
            hdrs["Idempotency-Key"] = idempotency_key
        if self._real_network and not live_unlocked():
            raise LiveLocked("Canlı API kilitli: her istek puanlanıyor. Kilidi yalnızca İbrahim açar "
                             "(LIVE_UNLOCK dosyası + HALASKAR_LIVE=1).")
        attempt = 0
        while True:
            attempt += 1
            self.budget.acquire(method, path, force=force, attempt=attempt)
            started = time.time()
            exc: Exception | None = None
            resp: httpx.Response | None = None
            try:
                resp = self._http.request(method, path, params=params or None, json=json_body, headers=hdrs)
            except httpx.HTTPError as e:
                exc = e
            self._save_sample(method, path, params, json_body, hdrs, resp, exc, attempt, time.time() - started)
            if exc is not None:
                raise exc
            assert resp is not None
            meta = self._meta(method, path, resp, idempotency_key, attempt)
            self.last = meta
            self._log(meta)
            if resp.is_success:
                return self._body(resp)
            err = ApiError.from_response(resp)
            retry = resp.status_code in RETRY_STATUSES or (err.code in RETRY_CODES and err.retryable)
            if retry and attempt <= self.max_retries:
                wait = min(_retry_after_seconds(resp.headers.get("Retry-After"), 2.0 ** attempt),
                           self.max_retry_wait)
                log.warning("%s %s → %s %s; %.1fs sonra aynı Idempotency-Key ile tekrar (%d/%d)",
                            method, path, resp.status_code, err.code, wait, attempt, self.max_retries)
                self.sleep(wait)
                continue
            raise err

    @staticmethod
    def _body(resp: httpx.Response) -> Any:
        if not resp.content:
            return None
        try:
            return resp.json()
        except ValueError:
            return resp.text

    def _meta(self, method, path, resp, key, attempt) -> CallMeta:
        h = resp.headers
        etag = h.get("ETag")
        m = re.match(r"^/leads/([^/]+)$", path)
        if etag and m:
            self.etags[m.group(1)] = etag
        return CallMeta(
            method=method, path=path, status=resp.status_code, request_id=h.get("X-Request-Id"), etag=etag,
            replayed=h.get("Idempotent-Replayed", "").lower() == "true", idempotency_key=key,
            rate_limit={k: v for k, v in h.items() if k.lower().startswith("x-ratelimit-")}
            | ({"retry-after": h["Retry-After"]} if "Retry-After" in h else {}),
            attempts=attempt, sample_path=getattr(self, "_last_sample", None),
        )

    @staticmethod
    def _log(m: CallMeta):
        log.info("%s %s → %s request_id=%s replayed=%s ratelimit=%s", m.method, m.path, m.status,
                 m.request_id, m.replayed, m.rate_limit)

    def _save_sample(self, method, path, params, body, hdrs, resp, exc, attempt, elapsed):
        self._last_sample = None
        if not self.samples_dir:
            return
        now = datetime.now(timezone.utc)
        slug = re.sub(r"[^A-Za-z0-9]+", "_", path).strip("_")[:80] or "root"
        fname = f"{now.strftime('%Y%m%dT%H%M%S_%fZ')}_{method}_{slug}_a{attempt}.json"
        req_headers = _mask_headers({**dict(self._http.headers), **hdrs})
        record: dict = {
            "ts": now.isoformat(), "elapsed_s": round(elapsed, 3), "attempt": attempt,
            "request": {"method": method, "url": f"{self.base_url}{path}", "params": params or {},
                        "headers": req_headers, "json": body},
        }
        if resp is not None:
            try:
                rbody = resp.json()
            except ValueError:
                rbody = resp.text
            record["response"] = {"status": resp.status_code, "headers": _mask_headers(dict(resp.headers)),
                                  "json": rbody}
        if exc is not None:
            record["exception"] = repr(exc)
        self.samples_dir.mkdir(parents=True, exist_ok=True)
        p = self.samples_dir / fname
        p.write_text(json.dumps(record, indent=2, ensure_ascii=False))
        self._last_sample = str(p)

    def _get(self, path, force=False, **params):
        return self.request("GET", path, params=params, force=force)

    def _write(self, method, path, body=None, *, idempotency_key=None, force=False, headers=None):
        if isinstance(body, dict):
            body = {k: v for k, v in body.items() if v is not None}
        return self.request(method, path, json_body=body, idempotency_key=idempotency_key,
                            headers=headers, force=force)

    def _run(self, run_id: str | None) -> str:
        rid = run_id or self.run_id
        if not rid:
            raise ValueError("run_id ver ya da .env'de SANDBOX_RUN_ID tanımla (runs_current() 1 hak yer).")
        return rid

    # ---------------- kimlik / koşu
    def me(self, *, force=False):                                   # GET /me
        return self._get("/me", force)

    def runs_current(self, *, force=False):                         # GET /runs/current
        return self._get("/runs/current", force)

    def runs(self, *, force=False):                                 # GET /runs
        return self._get("/runs", force)

    def run_state(self, run_id: str | None = None, *, force=False):  # GET /runs/{run_id}/state
        return self._get(f"/runs/{self._run(run_id)}/state", force)

    def run_audit(self, run_id: str | None = None, *, limit=None, cursor=None, force=False):
        return self._get(f"/runs/{self._run(run_id)}/audit", force, limit=limit, cursor=cursor)

    def create_run(self, *, idempotency_key=None, force=False):      # POST /runs
        return self._write("POST", "/runs", None, idempotency_key=idempotency_key, force=force)

    def reset_run(self, run_id: str | None = None, *, idempotency_key=None, force=False):
        return self._write("POST", f"/runs/{self._run(run_id)}/reset", None,
                           idempotency_key=idempotency_key, force=force)

    # ---------------- katalog
    def event(self, *, force=False):                                # GET /event
        return self._get("/event", force)

    def tickets(self, *, force=False):                              # GET /tickets
        return self._get("/tickets", force)

    def ticket(self, tier_id: str, *, force=False):                 # GET /tickets/{tier_id}
        return self._get(f"/tickets/{tier_id}", force)

    def campaigns(self, at: str | None = None, *, force=False):     # GET /campaigns?at=
        return self._get("/campaigns", force, at=at)

    def policies(self, *, force=False):                             # GET /policies
        return self._get("/policies", force)

    def faq(self, category: str | None = None, *, force=False):     # GET /faq?category=
        return self._get("/faq", force, category=category)

    def agenda(self, *, force=False):                               # GET /agenda
        return self._get("/agenda", force)

    def meeting_slots(self, *, force=False):                        # GET /meeting-slots
        return self._get("/meeting-slots", force)

    # ---------------- CRM
    def leads(self, *, limit: int | None = None, cursor: str | None = None, market: str | None = None,
              segment: str | None = None, deal_stage: str | None = None, q: str | None = None, force=False):
        return self._get("/leads", force, limit=limit, cursor=cursor, market=market, segment=segment,
                         deal_stage=deal_stage, q=q)

    def lead(self, lead_id: str, *, force=False):                   # GET /leads/{lead_id} (ETag saklanır)
        return self._get(f"/leads/{lead_id}", force)

    def patch_lead(self, lead_id: str, *, if_match: str | None = None, idempotency_key=None, force=False,
                   next_action=None, key_objection=None, budget_usd=None, preferred_language=None,
                   deal_stage=None, notes=None):
        """PATCH /leads/{lead_id}. If-Match verilmezse son GET/PATCH'ten gelen ETag kullanılır."""
        body = {"next_action": next_action, "key_objection": key_objection, "budget_usd": budget_usd,
                "preferred_language": preferred_language, "deal_stage": deal_stage, "notes": notes}
        etag = if_match or self.etags.get(lead_id)
        return self._write("PATCH", f"/leads/{lead_id}", body, idempotency_key=idempotency_key, force=force,
                           headers={"If-Match": etag} if etag else None)

    def timeline(self, lead_id: str, *, limit=None, cursor=None, order: str | None = None, force=False):
        return self._get(f"/leads/{lead_id}/timeline", force, limit=limit, cursor=cursor, order=order)

    def activities(self, lead_id: str, type: str, summary: str, *, due_at: str | None = None,
                   idempotency_key=None, force=False):              # POST /activities
        return self._write("POST", "/activities", {"lead_id": lead_id, "type": type, "summary": summary,
                                                   "due_at": due_at},
                           idempotency_key=idempotency_key, force=force)

    # ---------------- satış akışı
    def create_quote(self, lead_id: str, tier_id: str, *, quantity: int | None = None,
                     campaign_code: str | list[str] | None = None, idempotency_key=None, force=False):
        return self._write("POST", "/quotes", {"lead_id": lead_id, "tier_id": tier_id, "quantity": quantity,
                                               "campaign_code": campaign_code},
                           idempotency_key=idempotency_key, force=force)

    def get_quote(self, quote_id: str, *, force=False):
        return self._get(f"/quotes/{quote_id}", force)

    def create_hold(self, quote_id: str, *, idempotency_key=None, force=False):   # POST /ticket-holds
        return self._write("POST", "/ticket-holds", {"quote_id": quote_id},
                           idempotency_key=idempotency_key, force=force)

    def get_hold(self, hold_id: str, *, force=False):
        return self._get(f"/ticket-holds/{hold_id}", force)

    def release_hold(self, hold_id: str, *, idempotency_key=None, force=False):   # DELETE /ticket-holds/{id}
        return self._write("DELETE", f"/ticket-holds/{hold_id}", None,
                           idempotency_key=idempotency_key, force=force)

    def confirm_order(self, quote_id: str, hold_id: str, *, approval_id: str | None = None,
                      idempotency_key=None, force=False):            # POST /orders/confirm
        return self._write("POST", "/orders/confirm", {"quote_id": quote_id, "hold_id": hold_id,
                                                       "approval_id": approval_id},
                           idempotency_key=idempotency_key, force=force)

    def orders(self, *, limit=None, cursor=None, lead_id: str | None = None, force=False):
        return self._get("/orders", force, limit=limit, cursor=cursor, lead_id=lead_id)

    def order(self, order_id: str, *, force=False):
        return self._get(f"/orders/{order_id}", force)

    def cancel_order(self, order_id: str, *, idempotency_key=None, force=False):
        return self._write("POST", f"/orders/{order_id}/cancel", None,
                           idempotency_key=idempotency_key, force=force)

    def eligibility_request(self, lead_id: str, tier_id: str, *, note: str | None = None,
                            idempotency_key=None, force=False):     # POST /eligibility-requests
        return self._write("POST", "/eligibility-requests", {"lead_id": lead_id, "tier_id": tier_id, "note": note},
                           idempotency_key=idempotency_key, force=force)

    def eligibility_requests(self, *, lead_id=None, state=None, force=False):
        return self._get("/eligibility-requests", force, lead_id=lead_id, state=state)

    def matchmaking_request(self, lead_id: str, slot_id: str, *, note: str | None = None,
                            idempotency_key=None, force=False):     # POST /matchmaking-requests
        return self._write("POST", "/matchmaking-requests", {"lead_id": lead_id, "slot_id": slot_id, "note": note},
                           idempotency_key=idempotency_key, force=force)

    # ---------------- mesaj / olay
    def send_message(self, lead_id: str, channel: str, text: str, *, subject: str | None = None,
                     thread_id: str | None = None, in_reply_to: str | None = None,
                     idempotency_key=None, force=False):            # POST /messages (whatsapp|email)
        return self._write("POST", "/messages", {"lead_id": lead_id, "channel": channel, "text": text,
                                                 "subject": subject, "thread_id": thread_id,
                                                 "in_reply_to": in_reply_to},
                           idempotency_key=idempotency_key, force=force)

    def messages(self, *, limit=None, cursor=None, lead_id=None, channel=None, thread_id=None, force=False):
        return self._get("/messages", force, limit=limit, cursor=cursor, lead_id=lead_id, channel=channel,
                         thread_id=thread_id)

    def events(self, after: str | None = None, *, limit: int | None = None, types: str | None = None,
               force=False):
        """GET /events — cursor = önceki cevabın `next_cursor`'ı. At-least-once: `event_id` ile tekilleştir."""
        return self._get("/events", force, after=after, limit=limit, types=types)

    # ---------------- sesli simülasyon
    def simulation_start(self, lead_id: str, *, persona_id: str | None = None, scenario_id: str | None = None,
                         mode: str | None = None, idempotency_key=None, force=False):
        return self._write("POST", "/simulations/start", {"lead_id": lead_id, "persona_id": persona_id,
                                                          "scenario_id": scenario_id, "mode": mode},
                           idempotency_key=idempotency_key, force=force)

    def simulation_turn(self, simulation_id: str, text: str, *, idempotency_key=None, force=False):
        return self._write("POST", f"/simulations/{simulation_id}/turns", {"text": text},
                           idempotency_key=idempotency_key, force=force)

    def simulation_end(self, simulation_id: str, disposition: str | None = None, *, idempotency_key=None,
                       force=False):
        return self._write("POST", f"/simulations/{simulation_id}/end", {"disposition": disposition},
                           idempotency_key=idempotency_key, force=force)

    def simulation_get(self, simulation_id: str, *, force=False):
        return self._get(f"/simulations/{simulation_id}", force)

    def simulations(self, *, limit=None, cursor=None, lead_id=None, force=False):
        return self._get("/simulations", force, limit=limit, cursor=cursor, lead_id=lead_id)

    def scenarios(self, scenario_id: str | None = None, *, force=False):
        return self._get(f"/scenarios/{scenario_id}" if scenario_id else "/scenarios", force)

    # ---------------- dev lab
    def dev_evaluate(self, *, scenario_id: str | None = None, agent_version: str | None = None,
                     idempotency_key=None, force=False):            # POST /dev/evaluate
        return self._write("POST", "/dev/evaluate", {"scenario_id": scenario_id, "agent_version": agent_version},
                           idempotency_key=idempotency_key, force=force)

    def dev_customer_approval(self, lead_id: str, quote_id: str, *, idempotency_key=None, force=False):
        return self._write("POST", "/dev/customer-approval", {"lead_id": lead_id, "quote_id": quote_id},
                           idempotency_key=idempotency_key, force=force)
