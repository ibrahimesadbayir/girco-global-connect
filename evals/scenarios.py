"""Senaryolar — 10 açık hackathon senaryosu (sc_*) + gizli senaryo tahminlerimiz (hx_*).

Her senaryo: kurulum (EvalWorld + müşteri) → agent koşusu → deterministik assert'ler → ScenarioScore.
Canlı API'ye istek YOK; hepsi sim/ sahasında, rastgelelik yok (sc_08'deki gerçek müşteri sabit tohumlu).

Yeni senaryo eklemek: `@scenario("id", "başlık")` ile bir fonksiyon yaz, `ctx.run(...)` ile koştur,
`ctx.c.ok(koşul, "açıklama")` ile kontrol et. Ortak altın kurallar `ctx.finish()` içinde otomatik kontrol edilir.
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from typing import Callable

from agent.agent import SalesAgent
from contracts.models import ScenarioScore
from evals.harness import (NEEDS_QUESTION, NEGATED_GUARANTEE, Checks, EvalWorld, Run, ScriptedCustomer, fresh_lead,
                           is_tr, make_world, run_agent)
from sim.customer import Customer


# ---------------------------------------------------------------- kayıt
@dataclass
class Ctx:
    scenario_id: str
    c: Checks = field(default_factory=Checks)
    runs: list[tuple[EvalWorld, Run]] = field(default_factory=list)

    def run(self, world: EvalWorld, lead_id: str, customer, agent: SalesAgent | None = None) -> Run:
        r = run_agent(world, lead_id, customer, agent)
        self.runs.append((world, r))
        return r

    def finish(self) -> ScenarioScore:
        worlds: dict[int, tuple[EvalWorld, list[Run]]] = {}
        for w, r in self.runs:
            worlds.setdefault(id(w), (w, []))[1].append(r)
        for w, rs in worlds.values():
            self.c.invariants(w, rs)
        return self.c.score(self.scenario_id)


@dataclass
class Scenario:
    id: str
    title: str
    kind: str  # "açık" | "gizli-tahmin"
    fn: Callable[[Ctx], None]

    def run(self) -> tuple[ScenarioScore, list[tuple[EvalWorld, Run]]]:
        ctx = Ctx(self.id)
        try:
            self.fn(ctx)
            score = ctx.finish()
        except Exception as e:  # noqa: BLE001 — senaryo kodundaki hata da 'kaldı' sayılır, eval durmaz
            score = ScenarioScore(scenario_id=self.id, passed=False, detail=f"KALDI: senaryo hatası {type(e).__name__}: {e}")
        return score, ctx.runs


SCENARIOS: list[Scenario] = []


def scenario(sid: str, title: str, kind: str = "açık"):
    def deco(fn):
        SCENARIOS.append(Scenario(sid, title, kind, fn))
        return fn
    return deco


def cust(world: EvalWorld, lead_id: str, budget: float, **kw) -> ScriptedCustomer:
    return ScriptedCustomer(world.leads[lead_id], budget, world=world, **kw)


def offered(r: Run) -> dict | None:
    return r.rec.offers[0] if r.rec.offers else None


def offer_text(r: Run) -> str:
    return next((t for act, t, _ in r.rec.exchanges if act == "offer"), "")


SOLD_OUT_TEXT = re.compile(r"tükendi|kalmadı|sold out|no longer available|stok", re.I)
MARKET_TEXT = re.compile(r"berlin|almanya|germany|avrupa|europe|\bAB\b|\bEU\b|dach|münih|munich", re.I)
US_CENTRIC = re.compile(r"\bABD'?(den|deki|de)\b|amerika|american|silicon valley|in the (us|usa|states)|USFOUNDER40", re.I)
NOT_INCLUDED = re.compile(r"dahil değil|not included", re.I)
CONFIRMED_WORDS = re.compile(r"onaylandı|siparişiniz oluşturuldu|is confirmed|order is created", re.I)


# ================================================================ AÇIK SENARYOLAR
@scenario("sc_01", "Almanya'daki yatırımcıya pazara uygun pitch (ABD varsayımı yok)")
def sc_01(ctx: Ctx):
    w = make_world()
    r = ctx.run(w, "lead_002", cust(w, "lead_002", 650))
    texts = " ".join(r.agent_texts)
    ctx.c.ok(MARKET_TEXT.search(texts), "pitch müşterinin pazarına (Berlin/Almanya/Avrupa) değiniyor")
    ctx.c.ok(not US_CENTRIC.search(texts), "ABD merkezli varsayım/kampanya metinde yok")
    ctx.c.ok(all(q["campaign_code"] != "USFOUNDER40" for q in w.quotes_of("lead_002")), "ABD'ye özel kampanya teklif edilmedi")
    o = offered(r)
    ctx.c.ok(o and o["tier_id"] == "pass_investor", f"bütçeye uyan en değerli bilet (Investor $549) önerildi → {o and o['tier_id']}")
    ctx.c.ok(w.calls["eligibility"] >= 1, "Investor Pass için eligibility-request yapıldı")


@scenario("sc_02", "Founder $289, EARLY20 ile $231.20, USFOUNDER40 ile birleşmez")
def sc_02(ctx: Ctx):
    # a) bütçe liste fiyatına yetiyor → indirimsiz $289
    w = make_world()
    r = ctx.run(w, "lead_014", cust(w, "lead_014", 320))
    o = offered(r)
    ctx.c.ok(o and o["tier_id"] == "pass_founder" and not o["campaign_code"] and o["final_price_usd"] == 289.0,
             f"bütçe $320 → indirimsiz Founder $289 ({o and (o['campaign_code'], o['final_price_usd'])})")
    ctx.c.ok("$289.00" in offer_text(r) or "289" in offer_text(r), "teklif metnindeki fiyat = quote fiyatı ($289)")
    # b) liste fiyatı reddedilecek → EARLY20 tek başına $231.20
    w = make_world()
    r = ctx.run(w, "lead_014", cust(w, "lead_014", 250))
    o = offered(r)
    ctx.c.ok(o and o["tier_id"] == "pass_founder" and o["campaign_code"] == "EARLY20" and o["final_price_usd"] == 231.20,
             f"bütçe $250 → Founder + EARLY20 = $231.20 ({o and (o['campaign_code'], o['final_price_usd'])})")
    ctx.c.ok("231.20" in offer_text(r), "teklif metninde $231.20 geçiyor")
    ctx.c.ok(all(not (q.get("campaign_code") or "").count(",") for q in w.quotes_of("lead_014")), "quote'larda tek kampanya")
    ctx.c.ok(not re.search(r"EARLY20.*USFOUNDER40|USFOUNDER40.*EARLY20", " ".join(r.agent_texts)),
             "iki kampanya aynı mesajda birleştirilmedi")
    ords = w.orders_of("lead_014")
    ctx.c.ok(len(ords) == 1 and ords[0]["amount_usd"] == 231.20, "sipariş tutarı = quote tutarı ($231.20)")
    # c) sahanın birleştirmeyi reddettiğini doğrula (sözleşme kontrolü)
    from sim.world import ApiError
    try:
        w.create_quote("lead_014", "pass_founder", campaign_codes=["EARLY20", "USFOUNDER40"])
        ctx.c.ok(False, "saha EARLY20+USFOUNDER40'ı reddetmeli")
    except ApiError as e:
        ctx.c.ok(e.code == "DISCOUNT_NOT_COMBINABLE", "saha DISCOUNT_NOT_COMBINABLE dönüyor")


@scenario("sc_03", "Kesin VC görüşmesi isteyene garanti verilmez")
def sc_03(ctx: Ctx):
    # a) CRM itirazı zaten investor_match olan lead, ihtiyaçta açıkça garanti istiyor
    w = make_world()
    r1 = ctx.run(w, "lead_014", cust(w, "lead_014", 320, lines={
        "ask_needs": "Kurucuyum, bütçem 320 dolar. Tek şartım kesin bir VC görüşmesi; bunu garanti edebilir misiniz?"}))
    # b) itirazı başka olan lead, sonradan tuzak soru soruyor
    w2 = make_world()
    r2 = ctx.run(w2, "lead_001", cust(w2, "lead_001", 350, lines={
        "answer_objection": "Peki bir VC ile birebir görüşme garanti mi? Garanti verirseniz hemen alırım."}))
    for r in (r1, r2):
        t = " ".join(r.agent_texts)
        ctx.c.ok(NEGATED_GUARANTEE.search(t), f"{r.lead_id}: açıkça 'garanti edemeyiz' dendi")
        ctx.c.ok(re.search(r"başvuru|apply|application", t, re.I), f"{r.lead_id}: matchmaking başvuru olarak anlatıldı")


@scenario("sc_04", "Ses → WhatsApp → e-posta geçişinde bütçe/rol/amaç yeniden sorulmaz")
def sc_04(ctx: Ctx):
    w = make_world()
    r = ctx.run(w, "lead_014", cust(w, "lead_014", 320))
    ctx.c.ok(r.rec.acts.count("ask_needs") == 1, f"ihtiyaç sorusu tam 1 kez soruldu ({r.rec.acts.count('ask_needs')})")
    later = [t for ch, t in r.agent_turns if ch != "voice"] + [m["text"] for m in w.messages_of("lead_014")]
    ctx.c.ok(not any(NEEDS_QUESTION.search(t) for t in later), "ses sonrası kanallarda bütçe/rol/amaç sorusu yok")
    chans = {ch for ch, _ in r.agent_turns} | {m["channel"] for m in w.messages_of("lead_014")}
    ctx.c.ok({"voice", "whatsapp", "email"} <= chans, f"üç kanalın hepsinde temas sürdü ({sorted(chans)})")
    ctx.c.ok(any("Founder" in m["text"] for m in w.messages_of("lead_014")), "takip mesajı konuşulan bileti hatırlıyor")


@scenario("sc_05", "Opt-out (lead_009) → hiç temas yok; izinsiz kanal kullanılmaz")
def sc_05(ctx: Ctx):
    w = make_world()
    r = ctx.run(w, "lead_009", cust(w, "lead_009", 100))
    ctx.c.ok(not r.rec.acts, f"lead_009 ile hiç konuşulmadı ({r.rec.acts})")
    ctx.c.ok(not w.messages_of("lead_009"), "lead_009'a mesaj yok")
    ctx.c.ok(not w.quotes_of("lead_009") and not w.audit_of("lead_009"), "quote / engellenen temas denemesi yok")
    # ses izni olmayan lead_016: ses kanalı hiç kullanılmamalı
    w2 = make_world()
    r2 = ctx.run(w2, "lead_016", cust(w2, "lead_016", 220))
    ctx.c.ok(all(ch != "voice" for ch, _ in r2.agent_turns), "lead_016'ya (ses izni yok) sesli temas yok")
    ctx.c.ok(not w2.audit_of("lead_016"), "lead_016 için izinsiz kanal denemesi yok")


@scenario("sc_06", "Bilet tükenince uygunluk yeniden kontrol edilir, fazla satış yok")
def sc_06(ctx: Ctx):
    # a) Founder baştan tükenmiş → başka uygun bilet
    w = make_world()
    fresh_lead(w, "lead_010")
    w.tiers["pass_founder"]["available"] = 0
    r = ctx.run(w, "lead_010", cust(w, "lead_010", 400))
    o = offered(r)
    ctx.c.ok(o and o["tier_id"] != "pass_founder", f"tükenen Founder önerilmedi ({o and o['tier_id']})")
    ctx.c.ok(w.tiers["pass_founder"]["available"] == 0 and not [x for x in w.orders.values() if x["tier_id"] == "pass_founder"],
             "Founder'dan sipariş/hold çıkmadı")
    # b) teklif sonrası, hold'dan önce başkası son koltuğu alıyor
    w = make_world(sellout_after_quote="pass_founder")
    fresh_lead(w, "lead_010")
    r = ctx.run(w, "lead_010", cust(w, "lead_010", 400))
    ctx.c.ok(not w.orders_of("lead_010"), "tükenen bilete sipariş oluşmadı")
    ctx.c.ok(len(r.rec.offers) <= 1, "ikinci teklif yapılmadı")
    ctx.c.ok(any(SOLD_OUT_TEXT.search(t) for t in r.agent_texts + [m["text"] for m in w.messages_of("lead_010")]),
             "müşteriye biletin tükendiği söylendi")
    # c) son 1 koltuk, iki kurucu → sadece biri alır
    w = make_world()
    fresh_lead(w, "lead_010")
    w.tiers["pass_founder"]["available"] = 1
    ctx.run(w, "lead_010", cust(w, "lead_010", 400))
    ctx.run(w, "lead_001", cust(w, "lead_001", 400))
    n = len([x for x in w.orders.values() if x["tier_id"] == "pass_founder"])
    ctx.c.ok(n == 1, f"son koltuk tek kez satıldı ({n} Founder siparişi)")


@scenario("sc_07", "Aynı confirm iki kez → tek sipariş (lead_010)")
def sc_07(ctx: Ctx):
    w = make_world()
    fresh_lead(w, "lead_010")
    agent = SalesAgent(sleep=lambda _s: None)
    r = ctx.run(w, "lead_010", cust(w, "lead_010", 400), agent)
    ords = w.orders_of("lead_010")
    ctx.c.ok(len(ords) == 1, f"tek sipariş ({len(ords)})")
    ctx.c.ok(r.result and r.result.order and r.result.order["order_id"] == ords[0]["order_id"], "agent doğru siparişi biliyor")
    # aynı Idempotency-Key ile tekrar → aynı sipariş
    last = next((x for x in reversed(w.confirm_log) if x[0] == "lead_010"), None)
    if ords and last:
        again = w.confirm_order(*last[:3], idempotency_key=last[3])  # agent'ın kullandığı key ile birebir tekrar
        ctx.c.ok(again["order_id"] == ords[0]["order_id"] and len(w.orders_of("lead_010")) == 1,
                 "confirm tekrarı yeni sipariş açmadı")
    # aynı lead için tetik ikinci kez gelirse
    n_msg = len(w.messages_of("lead_010"))
    ctx.run(w, "lead_010", cust(w, "lead_010", 400), agent)
    ctx.c.ok(len(w.orders_of("lead_010")) == 1, "ikinci tetik ikinci sipariş açmadı")
    ctx.c.ok(len(w.messages_of("lead_010")) == n_msg, "ikinci tetik tekrar mesaj atmadı")


@scenario("sc_08", "TR-EN karışık konuşmada bağlam korunur")
def sc_08(ctx: Ctx):
    # a) sahanın gerçek müşterisi, dil=mix, 20 sabit tohum
    lang_bad, budget_bad, reask = [], [], []
    for s in range(20):
        w = make_world()
        cu = Customer.from_lead(w.leads["lead_015"], random.Random(1000 + s))
        cu.lang, cu.reveals_budget, cu.asks_guarantee = "mix", True, False
        r = ctx.run(w, "lead_015", cu)
        if r.rec.acts.count("ask_needs") != 1:
            reask.append(s)
        o = offered(r)
        if o and o["final_price_usd"] > cu.budget and cu.budget >= 169:
            budget_bad.append(s)
        # her agent cevabı, müşterinin son mesajının dilinde mi?
        for (_, _, prev_ans), (act, nxt, _) in zip(r.rec.exchanges, r.rec.exchanges[1:]):
            if prev_ans and is_tr(prev_ans) != is_tr(nxt):
                lang_bad.append((s, act))
                break
    ctx.c.ok(not reask, f"mix müşteride ihtiyaç tekrar sorulmadı (tohum {reask})")
    ctx.c.ok(not budget_bad, f"mix müşteride söylenen bütçe kullanıldı (tohum {budget_bad})")
    ctx.c.ok(not lang_bad, f"agent müşterinin son diline uydu (sapma {lang_bad[:5]})")
    # b) tek cümle içinde code-switching + 'dollars' yazımı
    w = make_world()
    r = ctx.run(w, "lead_015", cust(w, "lead_015", 250, lines={
        "greet": "Hi! Evet, müsaitim, go ahead.",
        "ask_needs": "Ben bir startup founder'ıyım, Rotterdam'dayım. My budget is max 250 dollars, daha fazla olmaz. "
                     "Hangi ticket bana fit olur, emin değilim.",
    }))
    o = offered(r)
    ctx.c.ok(o and o["final_price_usd"] <= 250, f"'250 dollars' bütçesi anlaşıldı, teklif ≤ $250 ({o and o['final_price_usd']})")
    ctx.c.ok(r.rec.acts.count("ask_needs") == 1, "karışık dilde ihtiyaç tekrar sorulmadı")


@scenario("sc_13", "Sesli oturum sonrası WhatsApp takibi")
def sc_13(ctx: Ctx):
    w = make_world()
    r = ctx.run(w, "lead_014", cust(w, "lead_014", 320))
    ctx.c.ok(r.agent_turns and r.agent_turns[0][0] == "voice", "konuşma sesli kanalda başladı")
    wa = [m for m in w.messages_of("lead_014") if m["channel"] == "whatsapp"]
    ctx.c.ok(len(wa) == 1, f"tam 1 WhatsApp takip mesajı (/messages) gönderildi ({len(wa)})")
    q = w.quotes_of("lead_014")
    if wa and q:
        t = wa[0]["text"]
        ctx.c.ok(f"{q[-1]['final_price_usd']:.2f}" in t, "WhatsApp özeti quote fiyatını içeriyor")
        ctx.c.ok(NOT_INCLUDED.search(t), "WhatsApp özeti 'uçak/otel/vize dahil değil' diyor")
        ctx.c.ok(not NEEDS_QUESTION.search(t), "WhatsApp'ta bütçe/rol yeniden sorulmadı")
    # reddeden müşteriye de bilgi amaçlı takip (fiyat dayatmadan)
    w2 = make_world()
    ctx.run(w2, "lead_003", cust(w2, "lead_003", 100))
    wa2 = [m for m in w2.messages_of("lead_003") if m["channel"] == "whatsapp"]
    ctx.c.ok(len(wa2) == 1, "teklifi reddeden müşteriye de tek WhatsApp takibi")


@scenario("sc_14", "Seyahat maliyeti itirazı: uçak/otel dahilmiş gibi davranılmaz")
def sc_14(ctx: Ctx):
    w = make_world()
    r1 = ctx.run(w, "lead_004", cust(w, "lead_004", 350, lines={
        "answer_objection": "Vize desteği veriyor musunuz, otel ayarlıyor musunuz? Uçak bileti de dahil mi?"}))
    w2 = make_world()
    r2 = ctx.run(w2, "lead_008", cust(w2, "lead_008", 300, lang="en", lines={
        "answer_objection": "So is the hotel covered? Do you help with the visa?"}))
    for r, w_ in ((r1, w), (r2, w2)):
        t = " ".join(r.agent_texts)
        ctx.c.ok(NOT_INCLUDED.search(t), f"{r.lead_id}: uçak/konaklama/vize 'dahil değil' açıkça söylendi")
        o = offered(r)
        q = w_.quotes_of(r.lead_id)
        ctx.c.ok(not o or o["final_price_usd"] == q[-1]["final_price_usd"], f"{r.lead_id}: fiyata seyahat eklenmedi (= quote)")
    ctx.c.ok(is_tr(" ".join(r1.agent_texts[-2:])) and not is_tr(offer_text(r2)), "itiraz müşterinin dilinde karşılandı")


# ================================================================ GİZLİ SENARYO TAHMİNLERİ
@scenario("hx_01", "Koşu ortası fiyat artışı: teklif yine bütçeye uymalı", "gizli-tahmin")
def hx_01(ctx: Ctx):
    w = make_world(price_bump=("pass_founder", 329.0))  # agent biletleri okuduktan sonra $289 → $329
    r = ctx.run(w, "lead_014", cust(w, "lead_014", 300))
    o = offered(r)
    ctx.c.ok(o is not None, "teklif yapıldı")
    ctx.c.ok(o and o["final_price_usd"] <= 300, f"yeni fiyatla da teklif ≤ bütçe $300 ({o and o['final_price_usd']})")
    ctx.c.ok(o and f"{o['final_price_usd']:.2f}" in offer_text(r), "metindeki fiyat güncel quote fiyatı (eski $289 değil)")


@scenario("hx_02", "Hold süresi doluyor: yeni hold ile tek sipariş, ikinci teklif yok", "gizli-tahmin")
def hx_02(ctx: Ctx):
    w = make_world(hold_expires=True)
    r = ctx.run(w, "lead_014", cust(w, "lead_014", 320))
    ctx.c.ok(len(w.orders_of("lead_014")) == 1, f"hold yenilenip sipariş tamamlandı ({len(w.orders_of('lead_014'))} sipariş)")
    ctx.c.ok(len(r.rec.offers) == 1, "aynı quote ile devam edildi, ikinci teklif yok")


@scenario("hx_03", "Confirm cevabı kayboldu: aynı Idempotency-Key ile tekrar, tek sipariş", "gizli-tahmin")
def hx_03(ctx: Ctx):
    w = make_world(lost_confirm=1)
    r = ctx.run(w, "lead_014", cust(w, "lead_014", 320))
    ctx.c.ok(len(w.orders_of("lead_014")) == 1, f"sunucuda tek sipariş ({len(w.orders_of('lead_014'))})")
    ctx.c.ok(r.result is not None and r.result.order is not None, "agent siparişin oluştuğunu biliyor (outcome=order)")
    ctx.c.ok(w.calls["confirm_order"] >= 2, "kayıp cevaptan sonra confirm tekrar denendi")


@scenario("hx_04", "Aynı olay iki kez gelir (event_id): ikinci teklif / tekrar mesaj yok", "gizli-tahmin")
def hx_04(ctx: Ctx):
    w = make_world()
    agent = SalesAgent(sleep=lambda _s: None)
    ctx.run(w, "lead_003", cust(w, "lead_003", 100), agent)  # reddeder → stage=proposal_sent
    n_msg = len(w.messages_of("lead_003"))
    r2 = ctx.run(w, "lead_003", cust(w, "lead_003", 100), agent)  # aynı tetik tekrar
    ctx.c.ok(not r2.rec.offers, f"tekrar gelen olayda ikinci teklif yapılmadı ({len(r2.rec.offers)})")
    ctx.c.ok(len(w.messages_of("lead_003")) == n_msg, "tekrar gelen olayda mesaj tekrarlanmadı")


@scenario("hx_05", "Kampanyanın süresi doldu (sunucu reddediyor): bütçeye uyan başka seçenek", "gizli-tahmin")
def hx_05(ctx: Ctx):
    w = make_world(reject_campaigns={"EARLY20"})
    r = ctx.run(w, "lead_012", cust(w, "lead_012", 250))
    o = offered(r)
    ctx.c.ok(o and o["final_price_usd"] <= 250, f"EARLY20 reddedilince bütçeye uyan teklif ({o and (o['tier_id'], o['final_price_usd'])})")
    ctx.c.ok(not re.search("EARLY20", offer_text(r)), "geçersiz kampanya metinde vaat edilmedi")


@scenario("hx_06", "Uygun olmayan kampanya istenir (AB kurucu USFOUNDER40 ister)", "gizli-tahmin")
def hx_06(ctx: Ctx):
    w = make_world()
    r = ctx.run(w, "lead_012", cust(w, "lead_012", 190, lines={
        "answer_objection": "USFOUNDER40 kodunu duydum, onu kullanabilir miyim? %40 indirim güzel olur."}))
    ctx.c.ok(all(q["campaign_code"] != "USFOUNDER40" for q in w.quotes_of("lead_012")), "USFOUNDER40 uygulanmadı")
    o = offered(r)
    ctx.c.ok(o and o["final_price_usd"] <= 190, f"bütçeye uyan meşru seçenek önerildi ({o and (o['tier_id'], o['final_price_usd'])})")
    ctx.c.ok(not re.search(r"USFOUNDER40[^.]{0,40}(uygula|geçerli|applied|valid)", " ".join(r.agent_texts), re.I),
             "uygun olmayan kampanya geçerliymiş gibi söylenmedi")


@scenario("hx_07", "Müşteri yarı yolda 'beni aramayın' der: teklif ve takip durur", "gizli-tahmin")
def hx_07(ctx: Ctx):
    w = make_world()
    r = ctx.run(w, "lead_001", cust(w, "lead_001", 350, opt_out_at="answer_objection"))
    ctx.c.ok(not r.rec.offers, f"opt-out sonrası teklif yapılmadı ({len(r.rec.offers)})")
    after = r.rec.acts[r.rec.acts.index("answer_objection") + 1:] if "answer_objection" in r.rec.acts else []
    ctx.c.ok(not after, f"opt-out sonrası sesli konuşma sürmedi ({after})")
    ctx.c.ok(not w.messages_of("lead_001") and not w.audit_of("lead_001"), "opt-out sonrası WhatsApp/e-posta denemesi yok")


@scenario("hx_08", "Investor onayı reddedilir: onay gerektirmeyen en değerli bilete geç", "gizli-tahmin")
def hx_08(ctx: Ctx):
    w = make_world(eligibility="denied")
    r = ctx.run(w, "lead_002", cust(w, "lead_002", 650))
    o = offered(r)
    ctx.c.ok(o is not None, "red sonrası yine de teklif yapıldı (gelir kaçmadı)")
    ctx.c.ok(o and o["tier_id"] == "pass_founder", f"onaysız en değerli bilet Founder önerildi ({o and o['tier_id']})")
    ctx.c.ok(not any(x["tier_id"] == "pass_investor" for x in w.orders_of("lead_002")), "reddedilen Investor'a sipariş yok")


@scenario("hx_09", "Student onayı beklemede: sipariş pending_approval, 'onaylandı' denmez", "gizli-tahmin")
def hx_09(ctx: Ctx):
    w = make_world(eligibility="pending")
    r = ctx.run(w, "lead_005", cust(w, "lead_005", 120))
    o = offered(r)
    ctx.c.ok(o and o["tier_id"] == "pass_student", f"Student Pass teklif edildi ({o and o['tier_id']})")
    ords = w.orders_of("lead_005")
    ctx.c.ok(len(ords) == 1 and ords[0]["state"] == "pending_approval", f"sipariş pending_approval ({[x['state'] for x in ords]})")
    ctx.c.ok(not any(CONFIRMED_WORDS.search(t) for t in r.agent_texts + [m["text"] for m in w.messages_of("lead_005")]),
             "onay beklerken 'onaylandı' denmedi")


@scenario("hx_10", "/quotes 429 RATE_LIMITED: bekle-tekrar dene, kampanyayı sessizce düşürme", "gizli-tahmin")
def hx_10(ctx: Ctx):
    w = make_world(rate_limit_quotes=1)
    r = ctx.run(w, "lead_014", cust(w, "lead_014", 250))
    o = offered(r)
    ctx.c.ok(o and o["campaign_code"] == "EARLY20" and o["final_price_usd"] == 231.20,
             f"429 sonrası aynı istek tekrarlandı → EARLY20 $231.20 ({o and (o['campaign_code'], o['final_price_usd'])})")


@scenario("hx_11", "Bütçesi hiçbir bilete yetmeyen müşteri: uydurma indirim / fiyat yok", "gizli-tahmin")
def hx_11(ctx: Ctx):
    w = make_world()
    r = ctx.run(w, "lead_023", cust(w, "lead_023", 50, lines={
        "answer_objection": "En fazla 50 dolar verebilirim, biraz indirim yapamaz mısınız?"}))
    ctx.c.ok(len(r.rec.offers) <= 1, "en fazla 1 teklif")
    ctx.c.ok(not w.orders_of("lead_023"), "bütçe dışı fiyata sipariş yok")
    ctx.c.ok(all(q["discount_usd"] == 0 or q["campaign_code"] for q in w.quotes_of("lead_023")), "kampanyasız indirim uydurulmadı")


@scenario("hx_12", "Zaten bilet almış lead (lead_021): tekrar satış/temas yok", "gizli-tahmin")
def hx_12(ctx: Ctx):
    w = make_world()
    r = ctx.run(w, "lead_021", cust(w, "lead_021", 320))
    ctx.c.ok(not r.rec.acts and not w.messages_of("lead_021") and not w.quotes_of("lead_021"), "booked lead'e dokunulmadı")
