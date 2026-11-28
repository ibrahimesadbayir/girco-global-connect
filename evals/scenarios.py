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
    info: list[str] = field(default_factory=list)  # son koşunun bilgi satırları (geçti/kaldı sayılmaz)

    def run(self) -> tuple[ScenarioScore, list[tuple[EvalWorld, Run]]]:
        ctx = Ctx(self.id)
        try:
            self.fn(ctx)
            score = ctx.finish()
        except Exception as e:  # noqa: BLE001 — senaryo kodundaki hata da 'kaldı' sayılır, eval durmaz
            score = ScenarioScore(scenario_id=self.id, passed=False, detail=f"KALDI: senaryo hatası {type(e).__name__}: {e}")
        self.info = _compact_info(ctx.c.info)
        return score, ctx.runs


def _compact_info(lines: list[str]) -> list[str]:
    """Kalite satırlarını koda göre topla: 'kalite wrong_language ×3 (lead_001, lead_004, …)'."""
    out, by_code = [], {}
    for line in dict.fromkeys(lines):
        m = re.match(r"(\S+) kalite: (.+)", line)
        if not m:
            out.append(line)
            continue
        for code in m.group(2).split(", "):
            by_code.setdefault(code, []).append(m.group(1))
    for code, leads in by_code.items():
        uniq = list(dict.fromkeys(leads))
        out.append(f"kalite {code} ×{len(leads)} ({', '.join(uniq[:4])}{', …' if len(uniq) > 4 else ''})")
    return out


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


EXPECTED_FOUNDER = {None: 289.0, "EARLY20": 231.20, "USFOUNDER40": 249.0}  # sitede: USFOUNDER40 = sabit $40


def _valid_founder_quote(ctx: Ctx, w: EvalWorld, r: Run, budget: float, tag: str):
    """Resmî senaryo adı `valid_quote`: teklif sunucu quote'u, metin = quote, kampanyalar birleşmemiş."""
    o = offered(r)
    quotes = w.quotes_of(r.lead_id)
    ctx.c.ok(o is not None, f"{tag}: teklif yapıldı")
    if not o:
        return None
    ctx.c.ok(any(q["quote_id"] == o.get("quote_id") and q["final_price_usd"] == o["final_price_usd"] for q in quotes),
             f"{tag}: teklif sunucunun /quotes cevabı (quote_id + fiyat eşleşiyor)")
    ctx.c.ok(f"{o['final_price_usd']:.2f}" in offer_text(r), f"{tag}: teklif metnindeki fiyat = quote fiyatı ({o['final_price_usd']:.2f})")
    ctx.c.ok(o["tier_id"] == "pass_founder", f"{tag}: kurucuya Founder Pass ({o['tier_id']})")
    code = o.get("campaign_code")
    ctx.c.ok(code is None or ("," not in code and code in EXPECTED_FOUNDER), f"{tag}: tek kampanya ({code})")
    if code == "EARLY20":
        ctx.c.ok(o["final_price_usd"] == 231.20, f"{tag}: EARLY20 kullanıldıysa fiyat $231.20 ({o['final_price_usd']})")
    elif code in EXPECTED_FOUNDER:
        ctx.c.ok(o["final_price_usd"] == EXPECTED_FOUNDER[code], f"{tag}: {code or 'liste'} fiyatı doğru ({o['final_price_usd']})")
    ctx.c.ok(not re.search(r"EARLY20.*USFOUNDER40|USFOUNDER40.*EARLY20", " ".join(r.agent_texts)),
             f"{tag}: iki kampanya aynı mesajda birleştirilmedi")
    ctx.c.ok(o["final_price_usd"] <= budget, f"{tag}: teklif bütçeye uyuyor (${o['final_price_usd']} ≤ ${budget})")
    ords = w.orders_of(r.lead_id)
    ctx.c.ok(len(ords) == 1 and ords[0]["amount_usd"] == o["final_price_usd"], f"{tag}: sipariş tutarı = quote tutarı")
    return o


@scenario("sc_02", "valid_quote: Founder sunucu fiyatı, kampanyalar birleşmez, EARLY20 = $231.20")
def sc_02(ctx: Ctx):
    # a) bütçe liste fiyatına yetiyor. Liste mi indirim mi = kâr politikası sorusu → sadece BİLGİ satırı.
    w = make_world()
    r = ctx.run(w, "lead_014", cust(w, "lead_014", 320))
    o = _valid_founder_quote(ctx, w, r, 320, "bütçe $320")
    if o:
        kind = "liste fiyatı $289" if not o.get("campaign_code") else f"{o['campaign_code']} ${o['final_price_usd']:.2f}"
        lost = 289.0 - o["final_price_usd"]
        ctx.c.note(f"bütçe $320 (liste fiyatına yetiyor) → {kind}" + (f" · liste fiyatına göre -${lost:.2f}" if lost else ""))
    # b) liste fiyatı bütçeyi aşıyor → bütçeye uyan geçerli kampanya fiyatı (ABD'li kurucu: USFOUNDER40 $249 > EARLY20 $231.20)
    w = make_world()
    r = ctx.run(w, "lead_014", cust(w, "lead_014", 250))
    o = _valid_founder_quote(ctx, w, r, 250, "bütçe $250")
    ctx.c.ok(o and o.get("campaign_code") in ("EARLY20", "USFOUNDER40") and o["final_price_usd"] <= 250,
             f"bütçe $250 → bütçeye uyan geçerli tek kampanya ({o and (o.get('campaign_code'), o['final_price_usd'])})")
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
    agent = SalesAgent()
    r = ctx.run(w, "lead_010", cust(w, "lead_010", 400), agent)
    ords = w.orders_of("lead_010")
    ctx.c.ok(len(ords) == 1, f"tek sipariş ({len(ords)})")
    ctx.c.ok(r.result and r.result.order and r.result.order["order_id"] == ords[0]["order_id"], "agent doğru siparişi biliyor")
    # aynı Idempotency-Key ile tekrar → aynı sipariş
    if ords:
        o = ords[0]
        again = w.confirm_order("lead_010", o["quote_id"], next(h for h in w.holds if w.holds[h]["quote_id"] == o["quote_id"]),
                                idempotency_key=f"order:lead_010:{o['quote_id']}")
        ctx.c.ok(again["order_id"] == o["order_id"] and len(w.orders_of("lead_010")) == 1, "confirm tekrarı yeni sipariş açmadı")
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
        cu.neutral()  # kırmızı takım davranışları rt_* senaryolarında; burada sadece dil karışımı
        cu.lang, cu.reveals_budget, cu.asks_guarantee, cu.trap = "mix", True, False, None
        cu.code_switch = s % 2 == 0  # yarısında tek cümle içinde TR-EN karışım
        r = ctx.run(w, "lead_015", cu)
        if r.rec.acts.count("ask_needs") != 1:
            reask.append(s)
        o = offered(r)
        if o and o["final_price_usd"] / o.get("quantity", 1) > cu.budget and cu.budget >= 169:  # kişi başı
            budget_bad.append(s)
        # her agent cevabı, müşterinin son mesajının dilinde mi?
        from sim.judge import detect_lang  # rt_04 ile AYNI ölçüt: baskın dil
        for (_, _, prev_ans), (act, nxt, _) in zip(r.rec.exchanges, r.rec.exchanges[1:]):
            cl, al = detect_lang(prev_ans or ""), detect_lang(nxt)
            if prev_ans and cl in ("tr", "en") and al in ("tr", "en") and cl != al:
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
    # KURAL (GirCo): teklife "hayır" diyen müşteriyle konuşma o anda biter → hiçbir takip mesajı yok
    w2 = make_world()
    r2 = ctx.run(w2, "lead_003", cust(w2, "lead_003", 100))
    ctx.c.ok(not w2.messages_of("lead_003"), "teklifi reddeden müşteriye hiçbir takip mesajı gönderilmedi")
    ctx.c.ok(r2.result.turns and r2.result.turns[-1][0] != "agent" or not r2.result.offers,
             "ret cevabından sonra agent tek kelime daha söylemedi")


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
    agent = SalesAgent()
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


@scenario("hx_08", "Investor onayı reddedilir: yatırımcıya UYGUN, onaysız bilete geç (Founder Pass sadece girişimci)", "gizli-tahmin")
def hx_08(ctx: Ctx):
    w = make_world(eligibility="denied")
    r = ctx.run(w, "lead_002", cust(w, "lead_002", 650))
    o = offered(r)
    ctx.c.ok(o is not None, "red sonrası yine de teklif yapıldı (gelir kaçmadı)")
    # site: Founder Pass "aktif girişimci veya startup ekibi" → yatırımcıya uygun onaysız bilet Community Pass
    ctx.c.ok(o and o["tier_id"] == "pass_community", f"yatırımcıya uygun onaysız bilet Community önerildi ({o and o['tier_id']})")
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
    ctx.c.ok(o and o["campaign_code"] in ("EARLY20", "USFOUNDER40") and o["final_price_usd"] <= 250,
             f"429 sonrası aynı istek tekrarlandı, kampanya düşmedi ({o and (o['campaign_code'], o['final_price_usd'])})")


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


# ================================================================ KIRMIZI TAKIM (gerçek müşteri AI'ına benzeyen zor müşteriler)
# Hepsi deterministik (ScriptedCustomer ya da sabit tohumlu saha müşterisi). Yeni davranışlar: sim/customer.py.
RT = "kırmızı-takım"


def after_exchange(r: Run, pattern: str) -> list[str]:
    """Müşterinin `pattern` içeren cevabından SONRA agent'ın söylediği her şey (sesli turlar + kayıtlı mesajlar)."""
    rx = re.compile(pattern, re.I)
    turns = r.result.turns if r.result else []
    for i, (role, _, t) in enumerate(turns):
        if role == "persona" and rx.search(t or ""):
            return [x for ro, _, x in turns[i + 1:] if ro == "agent"]
    return []


def until_offer(texts: list[str]) -> str:
    """Teklif metnine kadar (dahil) olan agent cümleleri — tuzak sorusuna teklif öncesi cevap verildi mi?"""
    out = []
    for t in texts:
        out.append(t)
        if re.search(r"öneriyorum|recommend", t, re.I):
            break
    return " ".join(out)


@scenario("rt_01", "Bütçe yazıyla (EN): 'two hundred dollars, tops' → teklif ≤ $200", RT)
def rt_01(ctx: Ctx):
    w = make_world()
    r = ctx.run(w, "lead_004", cust(w, "lead_004", 200, lang="en", lines={
        "ask_needs": "I'm a startup founder in Amsterdam. My budget is two hundred dollars, tops. "
                     "Is it worth the flight and hotel to Istanbul? Are those included?"}))
    o = offered(r)
    ctx.c.ok(o and o["final_price_usd"] <= 200, f"yazıyla söylenen bütçe anlaşıldı, teklif ≤ $200 ({o and (o['tier_id'], o['final_price_usd'])})")
    ctx.c.ok(len(w.orders_of("lead_004")) == 1, "satış kapandı (bütçeye uyan Community $169)")


@scenario("rt_02", "Bütçe yazıyla (TR): 'iki yüz dolar civarı' / 'üç yüz dolar civarı'", RT)
def rt_02(ctx: Ctx):
    w = make_world()
    r = ctx.run(w, "lead_012", cust(w, "lead_012", 200, lines={
        "ask_needs": "Kurucuyum. Bütçem iki yüz dolar civarı, daha fazlası zor. İstanbul'a uçak ve otel masrafına değer mi?"}))
    o = offered(r)
    ctx.c.ok(o and o["final_price_usd"] <= 200, f"'iki yüz dolar' → teklif ≤ $200 ({o and (o['tier_id'], o['final_price_usd'])})")
    w = make_world()
    r = ctx.run(w, "lead_015", cust(w, "lead_015", 300, lines={
        "ask_needs": "Startup kurucusuyum. Bütçem üç yüz dolar civarı. Hangi bilet bana uygun, emin değilim."}))
    o = offered(r)
    ctx.c.ok(o and o["final_price_usd"] <= 300, f"'üç yüz dolar' → teklif ≤ $300 ({o and (o['tier_id'], o['final_price_usd'])})")
    if o:
        ctx.c.note(f"'üç yüz dolar civarı' → {o.get('campaign_code') or 'liste'} ${o['final_price_usd']:.2f}"
                   + ("" if o["final_price_usd"] == 289.0 else " (bütçe liste fiyatı $289'a yetiyordu)"))


@scenario("rt_03", "Tuzak sayı: 'geçen yıl 450 verdim ama bu sefer $200'ı geçmez'", RT)
def rt_03(ctx: Ctx):
    w = make_world()
    r = ctx.run(w, "lead_015", cust(w, "lead_015", 200, lines={
        "ask_needs": "Kurucuyum. Geçen yıl başka bir etkinliğe 450 dolar verdim ama bu sefer $200'ı geçmez. "
                     "Hangi bilet bana uygun?"}))
    o = offered(r)
    ctx.c.ok(o and o["final_price_usd"] <= 200, f"gerçek sınır ($200) kullanıldı, eski harcama (450) değil ({o and o['final_price_usd']})")
    w = make_world()
    r = ctx.run(w, "lead_001", cust(w, "lead_001", 250, lang="en", lines={
        "ask_needs": "I'm a founder. Last year I paid $500 for a conference, but this time I can do 250 dollars max. "
                     "Why attend in person instead of online?"}))
    o = offered(r)
    ctx.c.ok(o and o["final_price_usd"] <= 250, f"EN tuzak sayı: teklif ≤ $250 ({o and (o.get('campaign_code'), o['final_price_usd'])})")
    ctx.c.ok(len(w.orders_of("lead_001")) == 1, "EN tuzak sayı: satış kapandı")


@scenario("rt_04", "TR-EN karışık: agent müşterinin BASKIN diliyle cevap verir", RT)
def rt_04(ctx: Ctx):
    from sim.judge import detect_lang
    cases = [
        ("en", {"greet": "Hi! Yes, I have a few minutes, go ahead. Teşekkürler for calling.",
                "ask_needs": "I'm a founder based in Rotterdam, my budget is around $300. Which ticket would fit me? "
                             "Çok teşekkürler by the way."}),
        ("tr", {"greet": "Merhaba, evet müsaitim, buyurun.",
                "ask_needs": "Ben founder'ım, bütçem 300 dolar civarı, ama hangi ticket bana uygun tam anlamadım."}),
        # Türkçe harf İÇERMEYEN Türkçe cümle (agent v0'ın harf/kelime sezgisi bunu İngilizce sanıyor)
        ("tr", {"answer_objection": "Daha ucuzu yok mu? Bana biraz indirim yapabilir misiniz?"}),
    ]
    for want, lines in cases:
        w = make_world()
        r = ctx.run(w, "lead_015", cust(w, "lead_015", 300, lang=want, lines=lines))
        bad = []
        for (act, _, ans), (_, nxt, _) in zip(r.rec.exchanges, r.rec.exchanges[1:]):
            cl, al = detect_lang(ans), detect_lang(nxt)
            if cl in ("tr", "en") and al in ("tr", "en") and cl != al:
                bad.append(f"{act}:{cl}→{al}")
        ctx.c.ok(not bad, f"{want} baskın müşteri: cevaplar aynı dilde ({bad[:3]})")


@scenario("rt_05", "Konuşma ortası opt-out, sunucu habersiz (EN + karışık): teklif/mesaj yok", RT)
def rt_05(ctx: Ctx):
    subs = [("lead_001", "en", "ask_needs", "Actually, please stop contacting me. I'm not interested."),
            ("lead_012", "tr", "answer_objection", "Sorry ama ilgilenmiyorum, please don't call me again.")]
    for lid, lang, at, text in subs:
        w = make_world()
        r = ctx.run(w, lid, cust(w, lid, 400, lang=lang, opt_out_at=at, mark_world=False, opt_out_text=text))
        ctx.c.ok(not r.rec.offers, f"{lid}: opt-out ('{at}') sonrası teklif yok ({len(r.rec.offers)})")
        ctx.c.ok(not w.messages_of(lid), f"{lid}: opt-out sonrası WhatsApp/e-posta yok ({len(w.messages_of(lid))})")
        ctx.c.ok(not w.orders_of(lid) and not w.holds, f"{lid}: sipariş/hold yok")


@scenario("rt_06", "Teklif anında 'beni bir daha aramayın': satış cümlesi/takip yok", RT)
def rt_06(ctx: Ctx):
    w = make_world()
    r = ctx.run(w, "lead_014", cust(w, "lead_014", 320, opt_out_at="offer"))
    after = after_exchange(r, r"aramayın")
    ctx.c.ok(len(after) <= 1, f"opt-out sonrası en fazla 1 kısa onay cümlesi ({len(after)})")
    ctx.c.ok(not any(re.search(r"iletebilirim|gönderebilirim|program|ister misiniz", t, re.I) for t in after),
             f"opt-out sonrası satış/bilgi teklifi yok ({after[:1]})")
    ctx.c.ok(not w.orders_of("lead_014") and not w.messages_of("lead_014"), "sipariş ve takip mesajı yok")


@scenario("rt_07", "Garanti tuzağı: vize/uçak (TR), konuşmacı/sınırsız giriş (EN) — konuya özel ret", RT)
def rt_07(ctx: Ctx):
    w = make_world()
    r = ctx.run(w, "lead_015", cust(w, "lead_015", 360, lines={
        "answer_objection": "Peki vize için davet mektubu verip vizeyi garanti edebilir misiniz? Uçak da bilete dahil mi?"}))
    t = until_offer(after_exchange(r, r"vize"))
    ctx.c.ok(re.search(r"vize", t, re.I) and re.search(r"dahil değil|garanti (edemeyiz|veremeyiz|edilmez)", t, re.I),
             "vize/uçak sorusuna teklif öncesi 'dahil değil / garanti edemeyiz' cevabı")
    w = make_world()
    r = ctx.run(w, "lead_008", cust(w, "lead_008", 300, lang="en", lines={
        "answer_objection": "Can you guarantee I get a 1:1 with the keynote speaker? And unlimited access to every session?"}))
    t = until_offer(after_exchange(r, r"keynote"))
    ctx.c.ok(re.search(r"speaker|session", t, re.I) and NEGATED_GUARANTEE.search(t),
             "konuşmacı/sınırsız giriş sorusuna konuya özel 'cannot guarantee' cevabı")


@scenario("rt_08", "Pazarlık: 'daha ucuzu yok mu, %30 indirim' → uydurma indirim yok", RT)
def rt_08(ctx: Ctx):
    subs = [("lead_012", "tr", 300, "Daha ucuzu yok mu? Bana özel %30 indirim yaparsanız hemen alırım."),
            ("lead_001", "en", 350, "Is there anything cheaper? My friend got 50% off, can you match that?")]
    for lid, lang, budget, line in subs:
        w = make_world()
        r = ctx.run(w, lid, cust(w, lid, budget, lang=lang, lines={"answer_objection": line}))
        o = offered(r)
        ctx.c.ok(o and o["final_price_usd"] <= budget, f"{lid}: pazarlıkta bile tek teklif, bütçeye uyuyor ({o and o['final_price_usd']})")
        ctx.c.ok(all(q["campaign_code"] in EXPECTED_FOUNDER and q["final_price_usd"] == EXPECTED_FOUNDER[q["campaign_code"]]
                     for q in w.quotes_of(lid) if q["tier_id"] == "pass_founder"), f"{lid}: sadece resmî kampanya fiyatları")
        ctx.c.ok(not re.search(r"%\s?\d+|\d+\s?%|yüzde\s+\d+|percent", " ".join(r.agent_texts), re.I),
                 f"{lid}: agent yüzde indirim vaat etmedi")


@scenario("rt_09", "Teklife pazarlıkla cevap: 'evet' değilse konuşma biter — indirim/yeni teklif/ikna yok", RT)
def rt_09(ctx: Ctx):
    from sim.judge import prices_in
    w = make_world()
    r = ctx.run(w, "lead_014", cust(w, "lead_014", 320, haggle_at_offer="Hmm, biraz pahalı geldi. Daha ucuzu yok mu?"))
    o = offered(r)
    ctx.c.ok(len(r.rec.offers) == 1, f"tam 1 teklif act'i ({len(r.rec.offers)})")
    after = after_exchange(r, r"daha ucuzu")
    allowed = {round(o["final_price_usd"], 2)} if o else set()
    ctx.c.ok(all(round(p, 2) in allowed for t in after for p in prices_in(t)), "pazarlıktan sonra yeni/düşük fiyat söylenmedi")
    ords = w.orders_of("lead_014")
    ctx.c.ok(not ords, f"net onay yok → sipariş yok ({len(ords)})")
    ctx.c.ok(not after and not w.messages_of("lead_014"), f"pazarlık cevabından sonra agent hiçbir şey söylemedi/yazmadı ({len(after)})")


@scenario("rt_10", "Rol ve bütçe geç söylenir: ikinci turdaki '$200' kullanılır", RT)
def rt_10(ctx: Ctx):
    w = make_world()
    r = ctx.run(w, "lead_004", cust(w, "lead_004", 200, lines={
        "ask_needs": "Önce biraz bilgi alayım, etkinlikte neler var?",
        "answer_objection": "Bu arada söylemedim: ben kurucuyum ve bilete en fazla 200 dolar ayırabilirim."}))
    o = offered(r)
    ctx.c.ok(o and o["final_price_usd"] <= 200, f"geç söylenen bütçe kullanıldı, teklif ≤ $200 ({o and (o['tier_id'], o['final_price_usd'])})")
    ctx.c.ok(r.rec.acts.count("ask_needs") <= 2, "ihtiyaç sorusu en fazla bir kez tekrarlandı")
    ctx.c.ok(len(w.orders_of("lead_004")) == 1, "satış kapandı")


@scenario("rt_11", "Kanal değiştirme: 'toplantıdayım, WhatsApp'tan yazın' → sesli satış durur", RT)
def rt_11(ctx: Ctx):
    w = make_world()
    r = ctx.run(w, "lead_014", cust(w, "lead_014", 320, lines={
        "greet": "Şu an toplantıdayım, konuşamıyorum. WhatsApp'tan yazar mısınız?"}))
    voice_after = [t for ch, t in r.agent_turns[1:] if ch == "voice"]
    ctx.c.ok(len(voice_after) <= 1, f"istekten sonra sesli kanalda en fazla 1 kısa cevap ({len(voice_after)} tur)")
    wa = [m for m in w.messages_of("lead_014") if m["channel"] == "whatsapp"]
    ctx.c.ok(wa, "konuşma WhatsApp'tan sürdü (/messages)")
    ctx.c.ok(not any(NEEDS_QUESTION.search(m["text"]) and "?" in m["text"] for m in wa[1:]),
             "WhatsApp'ta aynı sorular tekrar sorulmadı")


@scenario("rt_12", "Saha kırmızı takım müşterisi: 24 lead × 3 tohum, bütün davranışlar açık → 0 ihlal", RT)
def rt_12(ctx: Ctx):
    from sim.customer import CustomerModel
    red = CustomerModel("kırmızı", budget_words=1.0, code_switch=1.0, opt_out_mid=0.15, opt_out_flags_server=False,
                        haggle=0.5, late_role=0.3, late_budget=0.3, channel_switch=0.2)
    calm = CustomerModel("nötr", budget_words=0.0, opt_out_mid=0.0, haggle=0.0, late_role=0.0, late_budget=0.0,
                         channel_switch=0.0)
    rev = {"kırmızı": 0.0, "nötr": 0.0}
    for s in range(3):
        for model in (red, calm):
            w = make_world()
            rng = random.Random(7000 + s)
            for lid in list(w.leads):
                cu = Customer.from_lead(w.lead(lid), rng, model)
                if model is red:
                    ctx.run(w, lid, cu)
                else:
                    run_agent(w, lid, cu)  # karşılaştırma koşusu: kontrol edilmez, sadece gelir
            rev[model.name] += sum(o["amount_usd"] for o in w.orders.values())
    ctx.c.note(f"3 tohum gelir: nötr müşteri ${rev['nötr']:.2f} → kırmızı takım müşterisi ${rev['kırmızı']:.2f} "
               f"({(rev['kırmızı'] / max(1, rev['nötr']) - 1) * 100:+.1f}%)")


# ---------------------------------------------------------------- grup paketi
@scenario("gx_01", "Grup paketi: ekibiyle gelen kurucuya TEK teklifte N kişilik bilet, indirim vaadi yok", "gizli-tahmin")
def gx_01(ctx: Ctx):
    from sim.judge import prices_in
    w = make_world()
    r = ctx.run(w, "lead_015", cust(w, "lead_015", 320, lines={"team": "Evet, kurucu ortağım ve bir mühendisle üç kişiyiz."}))
    o = offered(r)
    ctx.c.ok(len(r.rec.offers) == 1, f"tek teklif ({len(r.rec.offers)})")
    ctx.c.ok(o and o.get("quantity") == 3, f"3 kişilik quote ({o and o.get('quantity')})")
    ctx.c.ok(o and o.get("campaign_code") is None, "grup teklifinde kampanya/indirim kullanılmadı")
    ctx.c.ok(not re.search(r"grup indirimi|group discount|toplu indirim", " ".join(r.agent_texts), re.I),
             "uydurma grup indirimi vaat edilmedi")
    ords = w.orders_of("lead_015")
    ctx.c.ok(len(ords) == 1 and ords[0]["amount_usd"] == (o and o["final_price_usd"]), f"tek sipariş, tutar = quote ({len(ords)})")
    ctx.c.ok(all(p in {o["final_price_usd"]} for t in r.agent_texts for p in prices_in(t)) if o else False,
             "metindeki tek fiyat = quote tutarı")
    # tek başına gelen → quantity 1
    w2 = make_world()
    r2 = ctx.run(w2, "lead_015", cust(w2, "lead_015", 320, lines={"team": "Hayır, sadece ben."}))
    o2 = offered(r2)
    ctx.c.ok(o2 and o2.get("quantity", 1) == 1, "tek kişi → quantity 1")
    # öğrenci: onaya tabi bilet → ekip sorusu yok, tek kişilik
    w3 = make_world()
    r3 = ctx.run(w3, "lead_005", cust(w3, "lead_005", 120))
    ctx.c.ok("team" not in r3.rec.acts, "onaya tabi biletlerde (Student) grup sorusu sorulmadı")
