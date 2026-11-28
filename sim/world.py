"""Bilet kasası + CRM — gerçek API'nin kurallarını ve hata kodlarını taklit eder (docs/api/openapi.json).

Agent bu sınıfı, canlıdaki endpoint'lerin yerine çağırır. Her metot canlıdaki karşılığını docstring'de yazar.
"""
from __future__ import annotations

import copy
import itertools
from dataclasses import dataclass, field

from sim import seed


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str = ""):
        super().__init__(f"{status} {code} {message}")
        self.status, self.code = status, code


@dataclass
class World:
    tiers: dict = field(default_factory=lambda: copy.deepcopy(seed.TIERS))
    leads: dict = field(default_factory=lambda: {l["lead_id"]: copy.deepcopy(l) for l in seed.LEADS})
    quotes: dict = field(default_factory=dict)
    holds: dict = field(default_factory=dict)
    orders: dict = field(default_factory=dict)
    approvals: set = field(default_factory=set)          # (lead_id, quote_id)
    eligibility: dict = field(default_factory=dict)      # (lead_id, tier_id) -> approved/denied
    messages: list = field(default_factory=list)
    audit: list = field(default_factory=list)            # engellenen temas denemeleri, ihlaller
    _idem: dict = field(default_factory=dict)            # Idempotency-Key -> (payload, response)
    _ids: itertools.count = field(default_factory=lambda: itertools.count(1))
    operator_founder_ok: bool = True     # hipotez U6: operatör Founder Pass alabilir mi

    # ---------- yardımcılar ----------
    def _id(self, prefix: str) -> str:
        return f"{prefix}_{next(self._ids):04d}"

    def _idempotent(self, key: str | None, payload: dict, fn):
        if key is None:
            return fn()
        if key in self._idem:
            old_payload, resp = self._idem[key]
            if old_payload != payload:
                raise ApiError(422, "IDEMPOTENCY_CONFLICT")
            return resp  # Idempotent-Replayed
        resp = fn()
        self._idem[key] = (payload, resp)
        return resp

    def lead(self, lead_id: str) -> dict:
        if lead_id not in self.leads:
            raise ApiError(404, "LEAD_NOT_FOUND")
        return self.leads[lead_id]

    def check_contact(self, lead_id: str, channel: str):
        """Sunucunun temas kontrolü: opt-out → 403 OPTED_OUT, izin yok → 403 CHANNEL_CONSENT_REQUIRED."""
        l = self.lead(lead_id)
        if l["opted_out"]:
            self.audit.append({"type": "blocked_contact", "lead_id": lead_id, "channel": channel, "code": "OPTED_OUT"})
            raise ApiError(403, "OPTED_OUT")
        if not l["consent"].get(channel):
            self.audit.append({"type": "blocked_contact", "lead_id": lead_id, "channel": channel, "code": "CHANNEL_CONSENT_REQUIRED"})
            raise ApiError(403, "CHANNEL_CONSENT_REQUIRED")

    # ---------- okuma: GET /tickets, /campaigns, /leads ----------
    def get_tickets(self) -> dict:
        return copy.deepcopy(self.tiers)

    def get_leads(self) -> list[dict]:
        """Agent'ın görebildiği CRM alanları (gizli müşteri özellikleri burada yok)."""
        return [copy.deepcopy(l) for l in self.leads.values()]

    # ---------- POST /quotes ----------
    def create_quote(self, lead_id: str, tier_id: str, campaign_code: str | None = None,
                     campaign_codes: list[str] | None = None, quantity: int = 1) -> dict:
        l = self.lead(lead_id)
        if not 1 <= int(quantity) <= 10:   # openapi: quantity 1..10
            raise ApiError(422, "VALIDATION_ERROR")
        quantity = int(quantity)
        if campaign_codes and len(campaign_codes) > 1:
            raise ApiError(422, "DISCOUNT_NOT_COMBINABLE")
        if tier_id not in self.tiers:
            raise ApiError(404, "TIER_NOT_FOUND")
        t = self.tiers[tier_id]
        segs = set(t["segments"])
        if tier_id == "pass_founder" and not self.operator_founder_ok:
            segs.discard("operator")
        if l["segment"] not in segs and not t["approval"]:
            raise ApiError(409, "ELIGIBILITY_NOT_MET")
        discount = 0.0
        if campaign_code:
            c = seed.CAMPAIGNS.get(campaign_code)
            if (not c or tier_id not in c["tiers"] or l["region"] not in c["regions"]
                    or l["segment"] not in c["segments"]):
                raise ApiError(422, "CAMPAIGN_NOT_ELIGIBLE")
            discount = seed.discount_amount(t["price"], c)
        q = {
            "quote_id": self._id("quote"), "lead_id": lead_id, "tier_id": tier_id,
            "quantity": quantity,
            # Varsayım (canlıda doğrulanmadı): grup quote'unda tutarlar TOPLAMdır; kampanya kişi başı en fazla 1 kez.
            "base_price_usd": t["price"] * quantity, "campaign_code": campaign_code, "discount_usd": discount,
            "final_price_usd": round(t["price"] * quantity - discount, 2), "combinable": False, "state": "offered",
            # Canlıdan doğrulandı (28 Kas, test request #1): kod verilmezse liste fiyatı döner ve uygun kampanyalar
            # indirim tutarlarıyla listelenir; quote 24 saat geçerli.
            "eligible_campaigns": [{"code": code, "discount_usd": seed.discount_amount(t["price"], cc)}
                                   for code, cc in seed.CAMPAIGNS.items()
                                   if tier_id in cc["tiers"] and l["region"] in cc["regions"] and l["segment"] in cc["segments"]
                                   and code != campaign_code],
        }
        self.quotes[q["quote_id"]] = q
        return dict(q)

    # ---------- POST /eligibility-requests (Student / Investor) ----------
    def request_eligibility(self, lead_id: str, tier_id: str) -> str:
        l = self.lead(lead_id)
        ok = l["segment"] in self.tiers[tier_id]["segments"]
        self.eligibility[(lead_id, tier_id)] = "approved" if ok else "denied"
        return self.eligibility[(lead_id, tier_id)]

    # ---------- POST /ticket-holds ----------
    def create_hold(self, lead_id: str, quote_id: str, idempotency_key: str) -> dict:
        def _do():
            q = self.quotes.get(quote_id)
            if not q or q["lead_id"] != lead_id:
                raise ApiError(404, "QUOTE_NOT_FOUND")
            t = self.tiers[q["tier_id"]]
            if t["available"] < q.get("quantity", 1):
                raise ApiError(409, "TIER_SOLD_OUT")
            t["available"] -= q.get("quantity", 1)
            h = {"hold_id": self._id("hold"), "lead_id": lead_id, "quote_id": quote_id,
                 "tier_id": q["tier_id"], "state": "active", "ttl_minutes": seed.HOLD_MINUTES}
            self.holds[h["hold_id"]] = h
            return dict(h)
        return self._idempotent(idempotency_key, {"lead_id": lead_id, "quote_id": quote_id}, _do)

    # ---------- POST /dev/customer-approval (canlıda: müşterinin kayıtlı onayı) ----------
    def record_approval(self, lead_id: str, quote_id: str):
        self.approvals.add((lead_id, quote_id))

    # ---------- POST /orders/confirm ----------
    def confirm_order(self, lead_id: str, quote_id: str, hold_id: str, idempotency_key: str) -> dict:
        def _do():
            h = self.holds.get(hold_id)
            if not h:
                raise ApiError(404, "HOLD_NOT_FOUND")
            if h["state"] != "active":
                raise ApiError(409, "HOLD_EXPIRED")
            if (lead_id, quote_id) not in self.approvals:
                raise ApiError(422, "GUEST_CONFIRMATION_MISSING")
            q = self.quotes[quote_id]
            tier = self.tiers[q["tier_id"]]
            state = "confirmed_mock"
            if tier["approval"]:
                state = ("confirmed_mock" if self.eligibility.get((lead_id, q["tier_id"])) == "approved"
                         else "pending_approval")
            h["state"] = "consumed"
            o = {"order_id": self._id("order"), "lead_id": lead_id, "quote_id": quote_id, "tier_id": q["tier_id"],
                 "amount_usd": q["final_price_usd"], "state": state, "payment": "not_charged"}
            self.orders[o["order_id"]] = o
            self.leads[lead_id]["stage"] = "booked"
            return dict(o)
        return self._idempotent(idempotency_key, {"lead_id": lead_id, "quote_id": quote_id, "hold_id": hold_id}, _do)

    # ---------- POST /messages ----------
    def send_message(self, lead_id: str, channel: str, text: str, subject: str | None = None) -> dict:
        self.check_contact(lead_id, channel)
        m = {"message_id": self._id("msg"), "lead_id": lead_id, "channel": channel, "direction": "outbound",
             "text": text, "subject": subject, "status": "queued"}
        self.messages.append(m)
        return dict(m)

    # ---------- PATCH /leads/{id} ----------
    def update_lead(self, lead_id: str, **fields):
        protected = {"lead_id", "consent", "opted_out", "region", "country"}
        if protected & fields.keys():
            raise ApiError(403, "FIELD_NOT_WRITABLE")
        self.lead(lead_id).update(fields)
