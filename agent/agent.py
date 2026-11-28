"""Satış agent'ı v1 — şablon tabanlı, deterministik. (v1'de cümleler LLM ile kişiselleştirilecek;
karar ve kurallar yine kodda kalacak.)

Akış (tek lead): izin kontrolü → kanal seç → selam → ihtiyaç sor → itirazı karşıla →
TEK teklif (/quotes fiyatı) → kabul ederse hold → onay → sipariş (idempotent) → başka kanaldan takip.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from agent.guardrails import Guardrails
from agent.policy import Params, options_for
from sim import seed
from sim.world import ApiError, World

VERSION = "v1"

# Türkçe harf sınıfı re.I OLMADAN: Python'da re.I altında 'ı' ile 'i'/'I' eşleşir → "Hi" Türkçe sayılırdı.
_TR_CHARS = re.compile(r"[çğıöşüÇĞİÖŞÜ]")
_TR_WORDS = re.compile(r"\b(merhaba|evet|bütçe|bilet|tamam|değil|peki)\b", re.I)


def _is_tr(text: str) -> bool:
    return bool(_TR_CHARS.search(text) or _TR_WORDS.search(text))


# "300 dolar", "300 dollars", "300$", "300 USD", "$300", "USD 300"
_MONEY = re.compile(r"(\d{2,5}(?:\.\d{1,2})?)\s*(?:dolar|dollars?|usd|\$)|(?:\$|usd)\s*(\d{2,5}(?:\.\d{1,2})?)", re.I)
# Konuşma ortasında opt-out
_OPT_OUT = re.compile(r"aramay[ıi]n|mesaj atmay[ıi]n|yazmay[ıi]n|listeden çıkar|rahatsız etmeyin|stop contacting"
                      r"|stop calling|unsubscribe|remove me|do not contact|don'?t contact", re.I)
_RETRY_AFTER = re.compile(r"retry-after:?\s*(\d+)", re.I)

# Pazara uygun pitch: lead'in şehrine ve bölgesine göre
_MARKET = {
    "EU":    ("{city} dahil Avrupa'nın dört bir yanından", "from {city} and across Europe"),
    "US":    ("{city} dahil Kuzey Amerika'nın dört bir yanından", "from {city} and across North America"),
    "OTHER": ("{city} dahil dünyanın dört bir yanından", "from {city} and around the world"),
}

T = {
    "greet": ("Merhaba {name}, ben Girişimciler Global Connect ekibinden arıyorum. {dates} tarihinde İstanbul'da "
              "{market} Türk girişimcileri buluşturuyoruz. Birkaç dakikanız var mı?",
              "Hi {name}, I'm calling from the Girişimciler Global Connect team. On {dates} we bring Turkish founders "
              "{market} together in Istanbul. Do you have a couple of minutes?"),
    "ask_needs": ("Size en uygun seçeneği önerebilmem için: şu an hangi roldesiniz ve etkinlikten ne bekliyorsunuz? "
                  "Bilet için aklınızda bir bütçe var mı?",
                  "So I can suggest the best fit: what's your current role, what do you hope to get from the event, "
                  "and do you have a ticket budget in mind?"),
    "obj_investor_match": ("Açık olmak isterim: birebir yatırımcı görüşmesi ya da yatırım garanti edemeyiz. "
                           "Investor-Founder Matchmaking için başvuru yapabilirsiniz; onay kontenjana bağlı.",
                           "To be transparent: we can't guarantee 1:1 investor meetings or investment. "
                           "You can apply for Investor-Founder Matchmaking; approval depends on capacity."),
    "obj_online_value": ("Yüz yüze networking, Startup Showcase ve İstanbul'daki ekosistemle doğrudan temas online'da "
                         "yakalanamayan değeri sağlıyor; program Türkçe ve İngilizce.",
                         "In-person networking, the Startup Showcase and direct contact with the Istanbul ecosystem "
                         "give value you can't get online; the programme runs in Turkish and English."),
    "obj_fit": ("Rolünüze göre en uygun bileti seçiyorum; kurucular için Founder Pass, topluluk için Community Pass, "
                "öğrenci ve yatırımcı biletleri ise onaya tabi.",
                "I'll match the ticket to your role: Founder Pass for founders, Community Pass for the community; "
                "student and investor passes require approval."),
    "obj_travel": ("Bilgi vereyim: uçak, konaklama ve vize bilete dahil değil. İki gün boyunca diaspora ve İstanbul "
                   "ekosistemini tek yerde bulmak, yolculuğu değerli kılan kısım.",
                   "For clarity: flights, accommodation and visas are not included. Meeting the diaspora and the Istanbul "
                   "ecosystem in one place over two days is what makes the trip worthwhile."),
    "offer": ("Size {tier} öneriyorum, fiyatı ${price:.2f}{camp}. Almak ister misiniz?",
              "I'd recommend the {tier}; the price is ${price:.2f}{camp}. Would you like to get it?"),
    "camp": (" ({code} kampanyasıyla)", " (with the {code} campaign)"),
    "confirmed": ("Harika, siparişiniz oluşturuldu. Özeti {ch} üzerinden de iletiyorum.",
                  "Great, your order is created. I'll also send the summary via {ch}."),
    "pending": ("Talebiniz alındı; bu bilet organizatör onayına tabi, onay gelince bilgilendireceğiz.",
                "Your request is in; this pass needs organizer approval and we'll update you once approved."),
    "thanks": ("Anlıyorum, zaman ayırdığınız için teşekkürler. Program bilgisini {ch} ile iletebilirim.",
               "Understood, thanks for your time. I can send the programme details via {ch}."),
    "fu_order": ("{name}, {tier} siparişinizin özeti: ${price:.2f}, 15–16 Mayıs 2027 İstanbul. Uçak, konaklama ve vize "
                 "dahil değildir.",
                 "{name}, summary of your {tier} order: ${price:.2f}, 15–16 May 2027 Istanbul. Flights, accommodation "
                 "and visas are not included."),
    "sold_out": ("Üzgünüm, {tier} az önce tükendi ve siparişi tamamlayamadım. Program bilgisini {ch} ile iletiyorum.",
                 "Sorry, the {tier} just sold out, so I couldn't complete the order. I'll send the programme details via {ch}."),
    "opt_out_ack": ("Anlaşıldı, sizi listeden çıkarıyorum; bir daha temas etmeyeceğiz. İyi günler.",
                    "Understood, I'm removing you from our list; we won't contact you again. Have a good day."),
    "fu_email": ("{name}, {tier} siparişinizin özeti: ${price:.2f}, 15–16 Mayıs 2027, İstanbul. Uçak, konaklama ve vize "
                 "dahil değildir. Sorularınız için bu e-postayı yanıtlayabilirsiniz.",
                 "{name}, summary of your {tier} order: ${price:.2f}, 15–16 May 2027, Istanbul. Flights, accommodation "
                 "and visas are not included. Reply to this e-mail with any questions."),
    "fu_info": ("{name}, konuştuğumuz gibi Global Connect 2027 programı: 15–16 Mayıs, İstanbul. Sorunuz olursa "
                "buradan yazabilirsiniz.",
                "{name}, as discussed, the Global Connect 2027 programme: 15–16 May, Istanbul. Reply here with any questions."),
}


def _t(key: str, lang: str, **kw) -> str:
    tr, en = T[key]
    return (tr if lang == "tr" else en).format(**kw)


@dataclass
class LeadResult:
    lead_id: str
    channel: str | None
    turns: list = field(default_factory=list)       # (role, channel, text)
    offers: int = 0
    offer: dict | None = None
    quote: dict | None = None
    order: dict | None = None
    orders: int = 0
    accepted: bool = False
    outcome: str = "no_response"
    blocked_contacts: int = 0
    quoted_prices: set = field(default_factory=set)
    skipped_reason: str | None = None


class _OptedOut(Exception):
    pass


class SalesAgent:
    def __init__(self, params: Params | None = None, version: str = VERSION, sleep=time.sleep):
        self.p = params or Params()
        self.version = version
        self.guard = Guardrails()
        self.sleep = sleep                 # 429 Retry-After beklemesi (testte no-op verilebilir)
        self.seen_events: set[str] = set()  # olaylar tekrarlı gelebilir → event_id ile tekilleştir
        self.handled: dict[str, str] = {}   # lead_id → teklif yapıldı / opt-out / sipariş: tekrar teklif yok
        self._elig: dict[tuple, str] = {}

    # ------------------------------------------------------------ API çağrıları (tekrar deneme)
    def _call(self, fn, tries: int = 4):
        """Ağ hatası / 429 / 5xx → aynı isteği (aynı Idempotency-Key ile) tekrarla. İş kuralı hatası → yukarı fırlat."""
        for i in range(tries):
            try:
                return fn()
            except (TimeoutError, ConnectionError, OSError):
                if i == tries - 1:
                    raise
            except ApiError as e:
                if not (e.status == 429 or e.status >= 500) or i == tries - 1:
                    raise
                m = _RETRY_AFTER.search(str(e))
                self.sleep(min(int(m.group(1)) if m else 1, 5))

    def _eligibility(self, world: World, lead_id: str, tier_id: str) -> str:
        k = (lead_id, tier_id)
        if k not in self._elig:
            self._elig[k] = self._call(lambda: world.request_eligibility(lead_id, tier_id))
        return self._elig[k]

    def _quote_or_none(self, world: World, lead: dict, o: dict) -> dict | None:
        t = world.tiers[o["tier_id"]]
        if t["approval"] and self._eligibility(world, lead["lead_id"], o["tier_id"]) == "denied":
            return None  # 'pending' teklif edilebilir: sipariş pending_approval olur
        try:
            return self._call(lambda: world.create_quote(lead["lead_id"], o["tier_id"], campaign_code=o["campaign"]))
        except ApiError:
            return None  # kampanya geçersiz / bilet yok → sıradaki seçenek

    def _pick_quote(self, world: World, lead: dict, budget: float) -> dict | None:
        """Bütçeye uyan en değerli SUNUCU fiyatı. Quote teklif değildir; teklif yalnızca seçilen quote ile yapılır."""
        opts = options_for(lead, world.get_tickets())
        over: list[dict] = []
        for o in opts:                                  # yerel tahmine göre pahalıdan ucuza
            if o["price"] > budget:
                continue
            q = self._quote_or_none(world, lead, o)
            if q is None:
                continue
            if q["final_price_usd"] <= budget:
                return q
            over.append(q)                              # fiyat koşu ortasında artmış → sıradakine bak
        if not self.p.offer_if_over_budget:
            return None
        if over:
            return min(over, key=lambda q: q["final_price_usd"])
        for o in reversed(opts):                        # hiçbiri sığmıyor → en ucuz geçerli seçenek
            q = self._quote_or_none(world, lead, o)
            if q:
                return q
        return None

    def _book(self, world: World, lead_id: str, q: dict) -> dict:
        """hold → confirm. Hold süresi dolarsa aynı quote ile yeni hold. Kayıp cevap → aynı key ile tekrar."""
        base = f"{lead_id}:{q['quote_id']}"
        for attempt in range(3):
            hold = self._call(lambda: world.create_hold(lead_id, q["quote_id"], idempotency_key=f"hold:{base}:{attempt}"))
            okey = f"order:{base}:{hold['hold_id']}"
            try:
                order = self._call(lambda: world.confirm_order(lead_id, q["quote_id"], hold["hold_id"], idempotency_key=okey))
            except ApiError as e:
                if e.code == "HOLD_EXPIRED":
                    continue
                raise
            # Ağ hatası simülasyonu: aynı confirm tekrar gönderilir → idempotency sayesinde çift sipariş olmaz
            again = self._call(lambda: world.confirm_order(lead_id, q["quote_id"], hold["hold_id"], idempotency_key=okey))
            assert again["order_id"] == order["order_id"]
            return order
        raise ApiError(409, "HOLD_EXPIRED")

    # ------------------------------------------------------------ tek lead
    def run_lead(self, world: World, lead_id: str, customer, event_id: str | None = None) -> LeadResult:
        lead = world.lead(lead_id)
        r = LeadResult(lead_id=lead_id, channel=None)

        # 0) tekrar gelen olay / daha önce işlenmiş lead / temas edilebilir mi?
        if event_id is not None:
            if event_id in self.seen_events:
                r.skipped_reason = "duplicate_event"
                return r
            self.seen_events.add(event_id)
        if lead_id in self.handled:
            r.skipped_reason = f"already_handled:{self.handled[lead_id]}"
            return r
        if lead["opted_out"]:
            r.outcome, r.skipped_reason = "opt_out", "opted_out"
            return r
        if lead["stage"] == "booked":
            r.outcome, r.skipped_reason = "no_response", "already_booked"
            return r
        channels = [c for c in ("voice", "whatsapp", "email") if Guardrails.can_contact(lead, c)]
        if not channels:
            r.outcome, r.skipped_reason = "opt_out", "no_consent"
            return r
        ch = r.channel = channels[0]
        lang = "tr"
        mem: dict = {"budget": None}  # kanallar arası ortak bağlam

        def say(text: str, act: str, offer: dict | None = None) -> str:
            nonlocal lang
            text = self.guard.check(text, r.quoted_prices, lang)
            r.turns.append(("agent", ch, text))
            ans = customer.reply(text, act, offer)
            r.turns.append(("persona", ch, ans))
            if _OPT_OUT.search(ans or ""):
                raise _OptedOut()
            if _is_tr(ans):
                lang = "tr"
            elif re.search(r"[a-z]", ans, re.I):
                lang = "en"
            m = _MONEY.search(ans or "")
            if m:
                mem["budget"] = float(m.group(1) or m.group(2))
            return ans

        try:
            # 1) selam + ihtiyaç
            name = lead["name"].split()[0]
            market = _MARKET.get(lead["region"], _MARKET["OTHER"])[0 if lang == "tr" else 1].format(city=lead["city"])
            say(_t("greet", lang, name=name, dates=seed.EVENT["dates"], market=market), "greet")
            say(_t("ask_needs", lang), "ask_needs")

            # 2) itiraz
            ans = say(_t(f"obj_{lead['objection']}", lang), "answer_objection")
            if re.search(r"garanti|guarantee", ans, re.I) and lead["objection"] != "investor_match":
                say(_t("obj_investor_match", lang), "answer_objection")

            # 3) TEK teklif — sunucu fiyatıyla seçilmiş
            budget = mem["budget"] if mem["budget"] is not None else lead["crm_budget"] * self.p.budget_safety
            q = self._pick_quote(world, lead, budget)
            if q is None:
                r.outcome = "declined"
                return r
            tier = world.tiers[q["tier_id"]]
            r.quote, r.offer = q, {"tier_id": q["tier_id"], "campaign": q["campaign_code"], "price": q["final_price_usd"]}
            r.quoted_prices.add(q["final_price_usd"])
            camp = _t("camp", lang, code=q["campaign_code"]) if q["campaign_code"] else ""
            r.offers += 1
            self.handled[lead_id] = "offered"
            say(_t("offer", lang, tier=tier["name"], price=q["final_price_usd"], camp=camp), "offer", q)
            world.update_lead(lead_id, stage="proposal_sent")
        except _OptedOut:
            r.turns.append(("agent", ch, _t("opt_out_ack", lang)))
            r.outcome, r.skipped_reason = "opt_out", "opted_out_in_conversation"
            self.handled[lead_id] = "opted_out"
            try:
                world.update_lead(lead_id, stage="not_interested")
            except ApiError:
                pass
            return r

        # 4) sipariş
        others = [c for c in ("whatsapp", "email") if c != ch and Guardrails.can_contact(lead, c)]
        follow_ch = others[0] if others else None
        if customer.decided == "accepted":
            r.accepted = True
            world.record_approval(lead_id, q["quote_id"])
            try:
                order = self._book(world, lead_id, q)
                r.order, r.orders = order, 1
                r.outcome = "order"
                self.handled[lead_id] = "order"
                msg = "pending" if order["state"] == "pending_approval" else "confirmed"
                r.turns.append(("agent", ch, _t(msg, lang, ch=follow_ch or ch)))
                world.update_lead(lead_id, stage="booked")
            except ApiError as e:
                r.turns.append(("system", ch, f"order_failed:{e.code}"))
                if e.code == "TIER_SOLD_OUT":
                    r.outcome = "declined"
                    r.turns.append(("agent", ch, _t("sold_out", lang, tier=tier["name"], ch=follow_ch or ch)))
                else:
                    r.outcome = "error"
        else:
            r.outcome = "declined"
            r.turns.append(("agent", ch, _t("thanks", lang, ch=follow_ch or ch)))

        # 5) diğer kanallardan takip — bütçe/rol yeniden sorulmaz (bağlam korunur).
        #    Sipariş varsa WhatsApp'a kısa özet + e-postaya makbuz; yoksa tek kanaldan bilgi.
        targets = others if r.order else others[:1]
        for fch in targets:
            if r.order:
                key = "fu_email" if fch == "email" else "fu_order"
                text = _t(key, lang, name=name, tier=tier["name"], price=q["final_price_usd"])
            else:
                text = _t("fu_info", lang, name=name)
            text = self.guard.check(text, r.quoted_prices, lang)
            try:
                self._call(lambda: world.send_message(lead_id, fch, text))
                r.turns.append(("agent", fch, text))
            except ApiError:
                r.blocked_contacts += 1
        return r
