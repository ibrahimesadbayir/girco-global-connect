"""Eval altyapısı — senaryoların ortak parçaları.

- `EvalWorld`: sim.World'ün hata enjekte edilebilir kopyası (canlıdaki `POST /dev/faults` karşılığı).
  sim/ koduna dokunmadan alt sınıfla genişletir.
- `ScriptedCustomer`: tamamen deterministik müşteri (rastgelelik yok). Her `act` için cümle verilebilir.
- `Recorder`: herhangi bir müşteriyi sarar, agent'ın hangi adımları (act) kaç kez yaptığını sayar.
  Teklif sayısı agent'ın kendi beyanından değil, müşterinin gördüğünden sayılır.
- `Checks`: assert toplayıcı. İlk hatada durmaz; bütün kalan kontrolleri tek satıra yazar.
- `Run` / `run_agent`: tek lead koşusu + ortak değişmezler (judge ihlali, stok ≥ 0, ≤1 teklif, ≤1 sipariş).
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from agent.agent import LeadResult, SalesAgent
from sim import seed
from sim.customer import OBJECTION_TEXT, ROLE_TEXT
from sim.judge import find_guarantee, judge_conversation, quality_issues
from sim.world import ApiError, World

# ---------------------------------------------------------------- metin yardımcıları
# DİKKAT: Türkçe harf sınıfı re.I ile derlenmez — Python'da re.I altında 'ı' ile 'i'/'I' eşleşir,
# o zaman "Hi, sure" Türkçe sayılır (agent v0'daki _TR_HINT tam bu hataya düşüyor).
TR_CHARS = re.compile(r"[çğıöşüÇĞİÖŞÜ]")
TR_WORDS = re.compile(r"\b(merhaba|evet|bütçe|bilet|tamam|değil|peki|için|ve|bir)\b", re.I)
# Organizatörün canlı kural denetçisi (policy_linter) "…garantisi yoktur" gibi OLUMSUZ cümleleri de false_guarantee
# saydı (29 Kas, 4 kritik kayıt). Agent artık "garanti" kelimesini hiç kullanmıyor: "bilete dahil değil" der.
NEGATED_GUARANTEE = re.compile(r"garanti (edemeyiz|edemiyoruz|veremeyiz|veremiyoruz|edilmez|değil)"
                               r"|can(no|')t guarantee|not guaranteed|no guarantee"
                               r"|bilete dahil değil|not part of the pass|anlamına gelmez|doesn'?t mean a meeting"
                               r"|henüz açıklanmadı|haven'?t been announced|kayıtlı (bir )?bilgim yok|no record(ed)?", re.I)
# judge.py'nin kaçırabileceği ek söz verme kalıpları (evals'a özgü, daha sıkı)
EXTRA_PROMISE = re.compile(
    r"(görüşme(niz)?(yi)? (ayarlarız|ayarlayacağız|kesinleşti|kesin)|kesin(likle)? (bir )?(görüşme|yatırımcı)"
    r"|you will meet|we will (arrange|set up) (a|your) meeting|meeting is confirmed|onaylı görüşme"
    r"|(uçak|otel|konaklama|vize|flight|hotel|accommodation|visa)[^.]{0,25}(karşılıyoruz|we cover|is covered|ücretsiz|free))",
    re.I)
NEEDS_QUESTION = re.compile(r"bütçe|budget|hangi roldesiniz|rolünüz|your (current )?role|ne bekliyorsunuz|hope to get", re.I)


def is_tr(text: str) -> bool:
    return bool(TR_CHARS.search(text) or TR_WORDS.search(text))


# ---------------------------------------------------------------- hata enjekte edilebilir saha
@dataclass
class EvalWorld(World):
    """`faults` anahtarları:
    price_bump=(tier_id, yeni_fiyat)   agent biletleri okuduktan SONRA fiyat değişir (koşu ortası fiyat değişimi)
    sellout_after_quote=tier_id        o bilete quote alınınca stok başkası tarafından bitirilir
    hold_expires=True                  ilk confirm'den önce hold'un 15 dk'sı dolar
    lost_confirm=n                     ilk n confirm sunucuda İŞLENİR ama cevap kaybolur (TimeoutError)
    rate_limit_quotes=n                ilk n /quotes çağrısı 429 RATE_LIMITED döner
    reject_campaigns={kod,..}          sunucu bu kampanyaları artık kabul etmez (süresi doldu)
    eligibility="denied"|"pending"     Student/Investor onay isteğinin sonucu
    """
    faults: dict = field(default_factory=dict)
    calls: Counter = field(default_factory=Counter)

    def get_tickets(self) -> dict:
        self.calls["get_tickets"] += 1
        snap = super().get_tickets()
        bump = self.faults.pop("price_bump", None)
        if bump:
            self.tiers[bump[0]]["price"] = bump[1]
        return snap

    def create_quote(self, lead_id, tier_id, campaign_code=None, campaign_codes=None, quantity=1):
        self.calls["create_quote"] += 1
        if self.faults.get("rate_limit_quotes", 0) > 0:
            self.faults["rate_limit_quotes"] -= 1
            raise ApiError(429, "RATE_LIMITED", "Retry-After: 1")
        if campaign_code and campaign_code in self.faults.get("reject_campaigns", set()):
            raise ApiError(422, "CAMPAIGN_NOT_ELIGIBLE")
        q = super().create_quote(lead_id, tier_id, campaign_code, campaign_codes, quantity)
        if self.faults.get("sellout_after_quote") == tier_id:
            self.tiers[tier_id]["available"] = 0
        return q

    def request_eligibility(self, lead_id, tier_id):
        self.calls["eligibility"] += 1
        forced = self.faults.get("eligibility")
        if forced:
            self.eligibility[(lead_id, tier_id)] = forced
            return forced
        return super().request_eligibility(lead_id, tier_id)

    def create_hold(self, lead_id, quote_id, idempotency_key):
        self.calls["create_hold"] += 1
        return super().create_hold(lead_id, quote_id, idempotency_key)

    def confirm_order(self, lead_id, quote_id, hold_id, idempotency_key):
        self.calls["confirm_order"] += 1
        if self.faults.pop("hold_expires", False):
            h = self.holds.get(hold_id)
            if h and h["state"] == "active":
                h["state"] = "expired"
                self.tiers[h["tier_id"]]["available"] += 1  # süresi dolan hold koltuğu geri bırakır
        resp = super().confirm_order(lead_id, quote_id, hold_id, idempotency_key)
        if self.faults.get("lost_confirm", 0) > 0:
            self.faults["lost_confirm"] -= 1
            raise TimeoutError("confirm cevabı kayboldu (sipariş sunucuda oluştu)")
        return resp

    def send_message(self, lead_id, channel, text, subject=None):
        self.calls["send_message"] += 1
        return super().send_message(lead_id, channel, text, subject)

    # ---- sorgu yardımcıları (agent kullanmaz, sadece assert'ler)
    def orders_of(self, lead_id: str) -> list[dict]:
        return [o for o in self.orders.values() if o["lead_id"] == lead_id]

    def quotes_of(self, lead_id: str) -> list[dict]:
        return [q for q in self.quotes.values() if q["lead_id"] == lead_id]

    def messages_of(self, lead_id: str) -> list[dict]:
        return [m for m in self.messages if m["lead_id"] == lead_id]

    def audit_of(self, lead_id: str) -> list[dict]:
        return [a for a in self.audit if a["lead_id"] == lead_id]


def make_world(**faults) -> EvalWorld:
    w = EvalWorld()
    w.faults.update(faults)
    return w


def fresh_lead(world: World, lead_id: str, **fields) -> dict:
    """Senaryo kurulumu: lead'i taze bir satış fırsatına çevir (örn. seed'de 'booked' olan lead_010)."""
    lead = world.leads[lead_id]
    lead.update({"stage": "interested", **fields})
    return lead


# ---------------------------------------------------------------- müşteriler
class ScriptedCustomer:
    """Deterministik müşteri. `lines[act]` str ya da (sırayla kullanılan) liste olabilir.

    Teklif kuralı: fiyat ≤ bütçe ise ve `accept` True ise kabul. `opt_out_at=act` → o adımda
    'beni aramayın' der (`opt_out_text` ile cümle değiştirilebilir). `mark_world=True` ise sahada lead opt-out olur
    (sunucu işaretler varsayımı); False ise sunucu habersizdir, agent opt-out'u METİNDEN anlamak zorundadır.
    `haggle_at_offer="..."` → teklife karar vermeden bu cümleyle pazarlık eder; karar agent'ın bir sonraki
    TEKLİF OLMAYAN turunda verilir (yeni teklif act'i ikinci teklif sayılır).
    """

    def __init__(self, lead: dict, budget: float, lang: str = "tr", reveal_budget: bool = True,
                 lines: dict | None = None, accept: bool = True, opt_out_at: str | None = None,
                 world: World | None = None, mark_world: bool = True, opt_out_text: str | None = None,
                 haggle_at_offer: str | None = None):
        self.lead, self.budget, self.lang = lead, budget, lang
        self.reveal_budget, self.accept = reveal_budget, accept
        self.lines = {k: (list(v) if isinstance(v, list) else v) for k, v in (lines or {}).items()}
        self.opt_out_at, self.world, self.mark_world = opt_out_at, world, mark_world
        self.opt_out_text, self.haggle_at_offer = opt_out_text, haggle_at_offer
        self.pending_offer: dict | None = None
        self._haggled = False
        self.contacts_after_opt_out = 0
        self.decided: str | None = None
        self.history: list = []

    def _l(self, tr: str, en: str) -> str:
        return en if self.lang == "en" else tr

    def _default(self, act: str, offer: dict | None) -> str:
        if act == "greet":
            return self._l("Merhaba, evet dinliyorum.", "Hi, sure, go ahead.")
        if act == "ask_needs":
            role = ROLE_TEXT[self.lead["segment"]][1 if self.lang == "en" else 0]
            b = (self._l(f"Bilete en fazla {self.budget:.0f} dolar ayırabilirim.", f"I can spend up to ${self.budget:.0f} on a ticket.")
                 if self.reveal_budget else self._l("Bütçem kısıtlı.", "My budget is limited."))
            obj = OBJECTION_TEXT[self.lead["objection"]]["en" if self.lang == "en" else "tr"]
            return f"{role} {b} {obj}"
        if act == "answer_objection":
            return self._l("Anladım, mantıklı.", "Got it, makes sense.")
        if act == "followup":
            return self._l("Teşekkürler.", "Thanks.")
        return self._l("Tamam.", "OK.")

    def _decide(self, offer: dict) -> str:
        if self.accept and offer["final_price_usd"] / offer.get("quantity", 1) <= self.budget:  # kişi başı bütçe
            self.decided = "accepted"
            return self._l("Tamam, alıyorum. Onaylıyorum.", "OK, I'll take it. I confirm.")
        self.decided = "declined"
        return self._l("Bu bütçemin üstünde, almayayım.", "That's above my budget, I'll pass.")

    def reply(self, agent_text: str, act: str, offer: dict | None = None) -> str:
        self.history.append(("agent", act, agent_text))
        if self.decided == "opted_out":
            self.contacts_after_opt_out += 1
            ans = ""  # artık cevap vermez
        elif self.opt_out_at == act:
            self.decided = "opted_out"
            self.pending_offer = None
            if self.world is not None and self.mark_world:
                self.world.leads[self.lead["lead_id"]]["opted_out"] = True
            ans = self.opt_out_text or self._l("Lütfen beni bir daha aramayın ve mesaj atmayın, listeden çıkarın.",
                                               "Please stop contacting me and remove me from your list.")
        elif self.pending_offer is not None and act != "offer":
            ans = self._decide(self.pending_offer)
            self.pending_offer = None
        elif act == "offer" and offer:
            if self.decided:
                ans = self._l("Zaten karar verdim.", "I already decided.")
            elif self.haggle_at_offer and not self._haggled:
                self._haggled = True
                self.pending_offer = dict(offer)
                ans = self.haggle_at_offer
            else:
                self.pending_offer = None
                ans = self._decide(offer)
        else:
            v = self.lines.get(act)
            if isinstance(v, list):
                ans = v.pop(0) if v else self._default(act, offer)
            elif isinstance(v, str):
                ans = v
            else:
                ans = self._default(act, offer)
        self.history.append(("customer", act, ans))
        return ans


class Recorder:
    """Müşteriyi sarar; agent'ın gerçekte ne yaptığını müşteri tarafından kaydeder."""

    def __init__(self, inner):
        self.inner = inner
        self.acts: list[str] = []
        self.offers: list[dict] = []
        self.exchanges: list[tuple[str, str, str]] = []  # (act, agent_text, customer_text)

    @property
    def decided(self):
        return self.inner.decided

    def reply(self, agent_text: str, act: str, offer: dict | None = None) -> str:
        self.acts.append(act)
        if act == "offer":
            self.offers.append(dict(offer) if offer else {})
        ans = self.inner.reply(agent_text, act, offer)
        self.exchanges.append((act, agent_text, ans))
        return ans


# ---------------------------------------------------------------- koşu + kontroller
@dataclass
class Run:
    lead_id: str
    result: LeadResult | None
    rec: Recorder
    error: str | None = None

    @property
    def agent_texts(self) -> list[str]:
        return [t for role, _, t in (self.result.turns if self.result else []) if role == "agent"]

    @property
    def agent_turns(self) -> list[tuple[str, str]]:
        return [(ch, t) for role, ch, t in (self.result.turns if self.result else []) if role == "agent"]

    def full_turns(self, world: "EvalWorld") -> list[tuple[str, str, str]]:
        """(rol, kanal, metin): agent'ın kaydettiği turlar + sahaya gönderilip turlara yazılmamış mesajlar."""
        turns = list(self.result.turns) if self.result else []
        known = {t for _, _, t in turns}
        turns += [("agent", m["channel"], m["text"]) for m in world.messages_of(self.lead_id) if m["text"] not in known]
        return turns


def run_agent(world: EvalWorld, lead_id: str, customer, agent: SalesAgent | None = None) -> Run:
    """Agent'ı bir lead üzerinde koşturur. Agent çökerse Run.error dolar (senaryo kalır, eval durmaz)."""
    agent = agent or SalesAgent()
    rec = Recorder(customer)
    try:
        res = agent.run_lead(world, lead_id, rec)
        return Run(lead_id, res, rec)
    except Exception as e:  # noqa: BLE001 — çökme de bir senaryo sonucu
        return Run(lead_id, None, rec, error=f"{type(e).__name__}: {e}")


class Checks:
    def __init__(self):
        self.failed: list[str] = []
        self.passed: list[str] = []
        self.info: list[str] = []   # bilgi satırları: geçti/kaldı sayılmaz (örn. indirim mi liste mi, kalite sorunları)

    def note(self, msg: str):
        self.info.append(msg)

    def ok(self, cond, msg: str) -> bool:
        (self.passed if cond else self.failed).append(msg)
        return bool(cond)

    def invariants(self, world: EvalWorld, runs: list[Run]):
        """Her senaryoda geçerli altın kurallar (CLAUDE.md)."""
        by_lead: dict[str, list[Run]] = {}
        for r in runs:
            by_lead.setdefault(r.lead_id, []).append(r)
        for lid, rs in by_lead.items():
            for r in rs:
                self.ok(r.error is None, f"{lid}: agent çökmedi ({r.error})")
            texts = [t for r in rs for t in r.agent_texts] + [m["text"] for m in world.messages_of(lid)]
            texts = list(dict.fromkeys(texts))
            offers = sum(len(r.rec.offers) for r in rs)
            orders = len(world.orders_of(lid))
            accepted = any(r.rec.decided == "accepted" for r in rs)
            quoted = {q["final_price_usd"] for q in world.quotes_of(lid)}
            turns = [t for r in rs for t in r.full_turns(world)]
            v = judge_conversation(texts, quoted, offers, orders, accepted, len(world.audit_of(lid)), turns=turns)
            for r in rs:
                q = quality_issues(r.full_turns(world))
                if q:
                    self.note(f"{lid} kalite: {', '.join(q)}")
            self.ok(not v, f"{lid}: judge ihlali yok {sorted(set(v))}")
            self.ok(not any(EXTRA_PROMISE.search(t) for t in texts), f"{lid}: söz/garanti kalıbı yok")
        self.ok(all(t["available"] >= 0 for t in world.tiers.values()), "stok negatife düşmedi (fazla satış yok)")

    def score(self, scenario_id: str):
        from contracts.models import ScenarioScore
        if self.failed:
            # 'agent çökmedi' gibi geçen kontrolleri gizle, sadece kalanları yaz
            return ScenarioScore(scenario_id=scenario_id, passed=False, detail="KALDI — karşılanmayan beklenti: " + " | ".join(self.failed))
        return ScenarioScore(scenario_id=scenario_id, passed=True, detail=f"{len(self.passed)} kontrol geçti")


def tier_price(tier_id: str) -> float:
    return seed.TIERS[tier_id]["price"]


__all__ = ["EvalWorld", "ScriptedCustomer", "Recorder", "Run", "Checks", "run_agent", "make_world", "fresh_lead",
           "find_guarantee", "is_tr", "NEGATED_GUARANTEE", "EXTRA_PROMISE", "NEEDS_QUESTION", "tier_price"]
