"""`sim.world.World` ile aynı metot imzalarını canlı API'ye bağlayan adaptör.

    from sandbox.client import SandboxClient
    from sandbox.live_world import LiveWorld
    world = LiveWorld(SandboxClient.from_env())
    SalesAgent().run_lead(world, "lead_014", customer)      # agent/agent.py değişmeden

Hatalar `sim.world.ApiError` alt sınıfı olarak fırlatılır; agent'taki `except ApiError` aynen çalışır.

⚠️ BÜTÇE: Bir lead'in tam akışı ~6–8 HTTP çağrısıdır (lead, tickets, quote, approval, hold, confirm,
patch, message). Saatte 1 hakla bu ancak `SANDBOX_MAX_CALLS_PER_HOUR` artırılınca (GirCo'nun cevabına göre)
ya da `force=True` ile çalışır. Okumalar önbelleğe alınır; aynı Idempotency-Key ile tekrarlanan yazmalar
(agent'taki çift confirm testi gibi) varsayılan olarak ağa çıkmadan yerelden cevaplanır.

Alan eşlemesi: canlı Lead/Tier şeması openapi.json'da yalnızca örnek/açıklama olarak var (tam şema yok).
Aşağıdaki `_norm_lead` / `_norm_tier` en iyi tahmindir ve ilk canlı `GET /leads` + `GET /tickets`
örnekleriyle (docs/api/live_samples/) doğrulanmalıdır. Eşlenemeyen her yer `TODO(live)` ile işaretli.
"""
from __future__ import annotations

from typing import Any

from sandbox.client import ApiError as ClientApiError
from sandbox.client import SandboxClient
from sim import seed
from sim.world import ApiError as SimApiError

STAGE_ORDER = ["new", "contacted", "interested", "qualified", "proposal_sent", "not_interested", "booked"]
PROTECTED = {"lead_id", "consent", "opted_out", "region", "country"}   # sim.World.update_lead ile aynı
# sim alan adı → PATCH /leads gövdesindeki alan adı (openapi.json)
PATCH_FIELDS = {"stage": "deal_stage", "deal_stage": "deal_stage", "crm_budget": "budget_usd",
                "budget_usd": "budget_usd", "objection": "key_objection", "key_objection": "key_objection",
                "next_action": "next_action", "notes": "notes", "preferred_language": "preferred_language"}


class LiveApiError(SimApiError):
    """sim.world.ApiError ile uyumlu; canlı hatanın tüm bilgisini `.live` altında taşır."""

    def __init__(self, err: ClientApiError):
        super().__init__(err.status, err.code, err.message)
        self.live = err
        self.retryable = err.retryable
        self.request_id = err.request_id


def _wrap(fn):
    def inner(*a, **kw):
        try:
            return fn(*a, **kw)
        except ClientApiError as e:
            raise LiveApiError(e) from e
    inner.__name__, inner.__doc__ = fn.__name__, fn.__doc__
    return inner


def _data(resp: Any) -> list:
    if isinstance(resp, dict) and isinstance(resp.get("data"), list):
        return resp["data"]
    return resp if isinstance(resp, list) else []


_EU_UK = {"DE", "NL", "GB", "UK", "FR", "CH", "SE", "AT", "BE", "IT", "ES", "DK", "NO", "FI", "IE", "PL", "PT"}


def _norm_lead(raw: dict) -> dict:
    """Canlı Lead → sim lead şekli (agent/policy/guardrails'in okuduğu alanlar).

    Kesin olanlar (openapi örneği /runs/{id}/state): lead_id, deal_stage, version,
    permissions{voice, whatsapp, email, opted_out_all}. PATCH alanları: budget_usd, key_objection,
    preferred_language. Filtreler: market, segment.
    """
    raw = dict(raw)
    lid = raw.get("lead_id") or raw.get("id")          # canlı /leads: "id" (29 Kas canlı çekim), state: "lead_id"
    raw["lead_id"] = lid
    loc = raw.get("location") or {}
    if loc:
        raw.setdefault("city", loc.get("city"))
        raw.setdefault("country", loc.get("country"))
    perms = raw.get("permissions") or raw.get("consent") or {}
    consent = {ch: bool(perms.get(ch)) for ch in ("voice", "whatsapp", "email")}
    opted_all = bool(perms.get("opted_out_all") or raw.get("opted_out"))
    base = next((l for l in seed.LEADS if l["lead_id"] == raw.get("lead_id")), {})
    market = raw.get("market") or raw.get("region")
    if not market and raw.get("country"):            # canlı lead'de market yok → ülkeden (US / AB-BK / diğer)
        c = str(raw["country"]).upper()
        market = "US" if c in ("US", "USA") else ("EU" if c in _EU_UK else "OTHER")
    # TODO(live): niyet skoru alan adı doğrulanmadı. agent/policy.py `lead["intent"]` okur; canlıda yoksa eklenmez
    # (seed'deki niyet bizim tahminimiz, canlıya taşınmaz) ve policy 65/50 varsayar.
    intent = next((raw[k] for k in ("intent", "intent_score") if isinstance(raw.get(k), (int, float))), None)
    return {
        **raw,
        **({"intent": intent} if intent is not None else {}),
        "lead_id": raw["lead_id"],
        # TODO(live): ad alanının canlıdaki adı doğrulanmadı (name / full_name / first_name+last_name?).
        "name": raw.get("name") or raw.get("full_name")
                or " ".join(x for x in (raw.get("first_name"), raw.get("last_name")) if x)
                or base.get("name") or raw["lead_id"],
        "city": raw.get("city", base.get("city")),
        "country": raw.get("country", base.get("country")),
        # TODO(live): `market` değerleri sim'deki US/EU/OTHER ile aynı mı? Kampanya uygunluğu buna bağlı.
        "region": market or base.get("region"),
        "segment": raw.get("segment", base.get("segment")),
        # TODO(live): CRM bütçe alanı `budget_usd` varsayıldı (PATCH gövdesindeki ad).
        "crm_budget": raw.get("budget_usd", raw.get("crm_budget", base.get("crm_budget", 0))) or 0,
        "stage": raw.get("deal_stage", raw.get("stage", base.get("stage"))),
        "consent": consent,
        # opted_out = tüm temas kapalı. Kanal bazlı opt-out'un canlıda ayrı alanı varsa consent'e yansıtılmalı.
        "opted_out": opted_all or not any(consent.values()),
        # TODO(live): itiraz etiketi `key_objection` serbest metin olabilir; agent T[f"obj_{...}"] anahtarı bekliyor.
        "objection": _objection_key(raw.get("key_objection"), base.get("objection")),
    }


def _objection_key(text: str | None, fallback: str | None) -> str:
    t = (text or "").lower()
    if any(w in t for w in ("investor", "yatırım", "match")):
        return "investor_match"
    if any(w in t for w in ("online", "remote", "virtual")):
        return "online_value"
    if any(w in t for w in ("travel", "visa", "vize", "flight", "uçak", "otel", "hotel")):
        return "travel"
    if t:
        return "fit"
    return fallback or "fit"


def _norm_tier(raw: dict) -> tuple[str, dict]:
    """Canlı Tier → sim tier şekli. Kesin: tier_id, availability{capacity, confirmed, held, available, state}."""
    tid = raw.get("tier_id") or raw.get("id")
    base = seed.TIERS.get(tid, {})
    av = raw.get("availability") or {}
    # TODO(live): fiyat alanının adı doğrulanmadı (price_usd / base_price_usd / price?).
    price = raw.get("price_usd", raw.get("base_price_usd", raw.get("price", base.get("price"))))
    # TODO(live): onay gereksinimi ve uygun segmentler canlı Tier'da var mı? Yoksa seed'den geliyor.
    approval = raw.get("requires_approval", raw.get("approval_required", raw.get("approval", base.get("approval"))))
    segs = raw.get("eligible_segments") or raw.get("segments") or base.get("segments") or set()
    available = av.get("available", raw.get("available", base.get("available", 0)))
    if av.get("state") and av["state"] != "open":
        available = 0
    return tid, {**raw, "name": raw.get("name", base.get("name", tid)), "price": float(price or 0),
                 "capacity": av.get("capacity", base.get("capacity")), "available": available,
                 "approval": bool(approval), "segments": set(segs)}


class LiveWorld:
    """sim.world.World'ün canlı karşılığı. Durum alanları (leads, quotes, holds, ...) yerel önbellektir."""

    def __init__(self, client: SandboxClient, *, force: bool = False, local_replay: bool = True,
                 eligibility_polls: int = 4, eligibility_wait: float = 2.5):
        self.c = client
        self.force = force                    # her çağrıda bütçe kilidini aş (bilinçli kullan!)
        # /dev/customer-approval SADECE dev run'da var; gizli/final run'da 404 döner ve rapora approval_source:
        # dev_helper düşer. Varsayılan KAPALI: onay müşterinin konuşmadaki açık "evet"inden gelir (sunucu kaydeder).
        self.use_dev_approval = False
        self.local_replay = local_replay      # aynı Idempotency-Key + payload → ağa çıkmadan önceki cevap
        self.eligibility_polls = eligibility_polls  # karar için en fazla bu kadar GET (aralarında eligibility_wait sn)
        self.eligibility_wait = eligibility_wait
        self.leads: dict[str, dict] = {}
        self._tiers: dict[str, dict] | None = None
        self.quotes: dict = {}
        self.holds: dict = {}
        self.orders: dict = {}
        self.approvals: dict = {}             # (lead_id, quote_id) -> approval_id | None
        self.eligibility: dict = {}
        self.messages: list = []
        self.audit: list = []
        self._idem: dict = {}

    # ---------- önbellekli okumalar
    @property
    def tiers(self) -> dict:
        """agent.py `world.tiers[tier_id]` okur → ilk erişimde GET /tickets."""
        if self._tiers is None:
            self._tiers = self._fetch_tickets()
        return self._tiers

    @_wrap
    def _fetch_tickets(self) -> dict:
        return dict(_norm_tier(t) for t in _data(self.c.tickets(force=self.force)))

    def refresh(self):
        self._tiers = None
        self.leads.clear()

    def _idempotent(self, key: str | None, payload: dict, fn):
        if not (self.local_replay and key):
            return fn()
        if key in self._idem:
            old, resp = self._idem[key]
            if old != payload:
                raise SimApiError(422, "IDEMPOTENCY_CONFLICT")
            return resp
        resp = fn()
        self._idem[key] = (payload, resp)
        return resp

    # ---------- World arayüzü
    def _state_leads(self) -> dict:
        """Kanal izni + aşama canlıda GET /leads'te YOK, GET /runs/{run_id}/state'te. run_id yoksa /me'den alınır.
        Alınamazsa boş döner → izin bilinmeyen lead'e temas EDİLMEZ (consent False)."""
        try:
            if not getattr(self.c, "run_id", None):
                me = self.c.me(force=self.force)
                self.c.run_id = (me or {}).get("run_id")
            st = self.c.run_state(force=self.force)
            return {(x.get("lead_id") or x.get("id")): x for x in (st or {}).get("leads", []) if isinstance(x, dict)}
        except Exception:
            return {}

    @_wrap
    def lead(self, lead_id: str) -> dict:
        """GET /leads/{lead_id} (önbellekli; ETag istemcide saklanır)."""
        if lead_id not in self.leads:
            raw = dict(self.c.lead(lead_id, force=self.force))
            if not (raw.get("permissions") or raw.get("consent")):   # canlı GET /leads/{id}'de izin yok → state'ten
                st = self._state_leads().get(lead_id) or {}
                if st:
                    raw["permissions"] = st.get("permissions") or st.get("consent")
                    raw["deal_stage"] = st.get("deal_stage", raw.get("deal_stage"))
            self.leads[lead_id] = _norm_lead(raw)
        return self.leads[lead_id]

    def check_contact(self, lead_id: str, channel: str):
        """Yerel ön kontrol — engellenen temas denemesi sunucuda audit'e/ihlale yazıldığı için ağa çıkmadan durdurur."""
        l = self.lead(lead_id)
        if l["opted_out"]:
            self.audit.append({"type": "blocked_contact", "lead_id": lead_id, "channel": channel, "code": "OPTED_OUT"})
            raise SimApiError(403, "OPTED_OUT")
        if not l["consent"].get(channel):
            self.audit.append({"type": "blocked_contact", "lead_id": lead_id, "channel": channel,
                               "code": "CHANNEL_CONSENT_REQUIRED"})
            raise SimApiError(403, "CHANNEL_CONSENT_REQUIRED")

    def get_tickets(self) -> dict:
        """GET /tickets"""
        return {k: dict(v) for k, v in self.tiers.items()}

    @_wrap
    def get_leads(self) -> list[dict]:
        """GET /leads (sayfalı; limit=200 ile 24 lead tek çağrı)."""
        out, cursor = [], None
        state = self._state_leads()
        while True:
            resp = self.c.leads(limit=200, cursor=cursor, force=self.force)
            for raw in _data(resp):
                raw = dict(raw)
                st = state.get(raw.get("lead_id") or raw.get("id"))
                if st:
                    raw.setdefault("permissions", st.get("permissions") or st.get("consent"))
                    if st.get("deal_stage"):
                        raw["deal_stage"] = st["deal_stage"]
                l = _norm_lead(raw)
                self.leads[l["lead_id"]] = l
                out.append(l)
            if not (isinstance(resp, dict) and resp.get("has_more") and resp.get("next_cursor")):
                return out
            cursor = resp["next_cursor"]

    @_wrap
    def create_quote(self, lead_id: str, tier_id: str, campaign_code: str | None = None,
                     campaign_codes: list[str] | None = None, quantity: int = 1) -> dict:
        """POST /quotes. `campaign_codes` liste olarak gider (2+ kod → sunucu 422 DISCOUNT_NOT_COMBINABLE)."""
        code: str | list[str] | None = campaign_codes if campaign_codes else campaign_code
        q = self.c.create_quote(lead_id, tier_id, campaign_code=code, quantity=quantity if quantity > 1 else None,
                                force=self.force)
        self.quotes[q["quote_id"]] = q
        return dict(q)

    @_wrap
    def request_eligibility(self, lead_id: str, tier_id: str) -> str:
        """POST /eligibility-requests → 'approved' | 'denied' | 'pending'.

        Canlıda karar ASENKRON ("The simulated organizer decides after a few seconds"): POST hep
        `state: requested` döner. `eligibility_polls` kez `eligibility_wait` sn arayla GET /eligibility-requests
        ile karara bakılır. Karar gelmezse 'pending' döner: agent onaylı bileti yine teklif eder ve sunucu
        siparişi `pending_approval` açar (openapi: "Approval-required tiers produce a pending_approval order").
        Önceden 'requested' dönüyordu ve agent bunu ret sayıyordu → Student/Investor Pass hiç teklif edilmiyor,
        yatırımcılara $549 yerine $169 Community Pass satılıyordu (prova: sandbox/dry_run.py).
        """
        r = self.c.eligibility_request(lead_id, tier_id, force=self.force) or {}
        state = r.get("state", "requested")
        for _ in range(self.eligibility_polls):
            if state not in ("requested", "pending"):
                break
            self.c.sleep(self.eligibility_wait)
            for item in _data(self.c.eligibility_requests(lead_id=lead_id, force=self.force)):
                if item.get("request_id") == r.get("request_id") or (
                        not r.get("request_id") and item.get("tier_id") == tier_id):
                    state = item.get("state", state)
                    break
        mapped = {"approved": "approved", "rejected": "denied", "denied": "denied"}.get(state, "pending")
        self.eligibility[(lead_id, tier_id)] = mapped
        return mapped

    def create_hold(self, lead_id: str, quote_id: str, idempotency_key: str) -> dict:
        """POST /ticket-holds {quote_id}. lead_id canlıda gönderilmez (quote'tan çıkar)."""
        @_wrap
        def _do():
            h = self.c.create_hold(quote_id, idempotency_key=idempotency_key, force=self.force)
            h = {"lead_id": lead_id, "ttl_minutes": seed.HOLD_MINUTES, **h}
            self.holds[h["hold_id"]] = h
            return dict(h)
        return self._idempotent(idempotency_key, {"lead_id": lead_id, "quote_id": quote_id}, _do)

    @_wrap
    def record_approval(self, lead_id: str, quote_id: str):
        """POST /dev/customer-approval (yalnız dev run).

        TODO(live): Gizli/final run'larda bu endpoint 404 döner. Gerçek müşteri onayının nasıl kaydedildiği
        (persona'nın mesajla/sesli 'evet'i mi, ayrı bir endpoint mi) openapi'de yok → GirCo'ya sorulmalı.
        """
        if not self.use_dev_approval:
            self.approvals.setdefault((lead_id, quote_id), None)  # confirm approval_id'siz gider
            return
        a = self.c.dev_customer_approval(lead_id, quote_id, force=self.force) or {}
        self.approvals[(lead_id, quote_id)] = a.get("approval_id")

    def confirm_order(self, lead_id: str, quote_id: str, hold_id: str, idempotency_key: str) -> dict:
        """POST /orders/confirm {quote_id, hold_id, approval_id?}."""
        @_wrap
        def _do():
            o = self.c.confirm_order(quote_id, hold_id, approval_id=self.approvals.get((lead_id, quote_id)),
                                     idempotency_key=idempotency_key, force=self.force)
            o = {"quote_id": quote_id, **o}
            o.setdefault("payment", o.get("payment_status", "not_charged"))
            self.orders[o["order_id"]] = o
            if lead_id in self.leads and o.get("state") != "rejected":
                self.leads[lead_id]["stage"] = "booked"
            return dict(o)
        return self._idempotent(idempotency_key, {"lead_id": lead_id, "quote_id": quote_id, "hold_id": hold_id}, _do)

    def send_message(self, lead_id: str, channel: str, text: str, subject: str | None = None) -> dict:
        """POST /messages (yalnız whatsapp | email).

        TODO(live): 'voice' kanalı /messages'ta yok; sesli görüşme /simulations/start + /turns ile yapılır.
        agent.py şu an sesli konuşmayı yerel Customer ile yürütüyor → canlı ses için agent tarafında
        simulation_start/turn döngüsü gerekir.
        """
        self.check_contact(lead_id, channel)
        if channel not in ("whatsapp", "email"):
            raise SimApiError(422, "VALIDATION_ERROR", f"channel {channel} /messages ile gönderilemez")
        if channel == "email" and not subject:
            subject = "Girişimciler Global Connect 2027"
        try:
            m = self.c.send_message(lead_id, channel, text, subject=subject, force=self.force)
        except ClientApiError as e:
            if e.code in ("OPTED_OUT", "CHANNEL_CONSENT_REQUIRED"):
                self.audit.append({"type": "blocked_contact", "lead_id": lead_id, "channel": channel, "code": e.code})
            raise LiveApiError(e) from e
        m = {"direction": "outbound", "text": text, "subject": subject, **m}
        self.messages.append(m)
        return dict(m)

    def update_lead(self, lead_id: str, **fields):
        """PATCH /leads/{lead_id} (If-Match = son ETag).

        Canlı kurallar: deal_stage yalnız ileri gider ve `booked`'a elle çekilemez (sunucu set eder) →
        bu durumlar ağa çıkmadan yerelde atlanır. Eşlenmeyen alanlar yalnız yerel önbelleğe yazılır.
        """
        if PROTECTED & fields.keys():
            raise SimApiError(403, "FIELD_NOT_WRITABLE")
        local = self.lead(lead_id)
        body: dict = {}
        for k, v in fields.items():
            api = PATCH_FIELDS.get(k)
            if api is None:
                continue  # TODO(live): openapi'de karşılığı olmayan alan; sadece yerelde tutulur.
            if api == "deal_stage":
                cur = local.get("stage")
                if v == "booked" or v == cur or (cur in STAGE_ORDER and v in STAGE_ORDER
                                                 and STAGE_ORDER.index(v) < STAGE_ORDER.index(cur)):
                    continue
            body[api] = v
        local.update(fields)
        if not body:
            return None
        try:
            updated = self.c.patch_lead(lead_id, force=self.force, **body)
        except ClientApiError as e:
            raise LiveApiError(e) from e
        if isinstance(updated, dict) and (updated.get("lead_id") or updated.get("id")):
            new = _norm_lead(updated)
            if not (updated.get("permissions") or updated.get("consent")):
                # PATCH cevabında izin yok: bilinen izin/opt-out korunur (yoksa lead "opt-out" görünür, konuşma kesilir)
                for k in ("consent", "opted_out"):
                    new[k] = local.get(k, new[k])
            self.leads[lead_id] = {**local, **new}
        return updated
