"""Satış agent'ı v0 — şablon tabanlı, deterministik. (v1'de cümleler LLM ile kişiselleştirilecek;
karar ve kurallar yine kodda kalacak.)

Akış (tek lead): izin kontrolü → kanal seç → selam → ihtiyaç sor → itirazı karşıla →
TEK teklif (/quotes fiyatı) → kabul ederse hold → onay → sipariş (idempotent) → başka kanaldan takip.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from agent.guardrails import Guardrails
from agent.policy import Params, choose_offer
from sim import seed
from sim.world import ApiError, World

VERSION = "v0"

# Türkçe harf sınıfı re.I OLMADAN: Python'da re.I altında 'ı' ile 'i'/'I' eşleşir → "Hi" Türkçe sayılırdı.
_TR_CHARS = re.compile(r"[çğıöşüÇĞİÖŞÜ]")
_TR_WORDS = re.compile(r"\b(merhaba|evet|bütçe|bilet|tamam|değil|peki)\b", re.I)


def _is_tr(text: str) -> bool:
    return bool(_TR_CHARS.search(text) or _TR_WORDS.search(text))
_MONEY = re.compile(r"(\d{2,5})\s*(?:dolar|\$|usd)|\$\s*(\d{2,5})", re.I)

T = {
    "greet": ("Merhaba {name}, ben Girişimciler Global Connect ekibinden arıyorum. {dates} tarihinde İstanbul'da "
              "dünyanın dört bir yanındaki Türk girişimcileri buluşturuyoruz. Birkaç dakikanız var mı?",
              "Hi {name}, I'm calling from the Girişimciler Global Connect team. On {dates} we bring Turkish founders "
              "from around the world together in Istanbul. Do you have a couple of minutes?"),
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


class SalesAgent:
    def __init__(self, params: Params | None = None, version: str = VERSION):
        self.p = params or Params.load()
        self.version = version
        self.guard = Guardrails()

    def run_lead(self, world: World, lead_id: str, customer) -> LeadResult:
        lead = world.lead(lead_id)
        r = LeadResult(lead_id=lead_id, channel=None)

        # 0) temas edilebilir mi?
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
            if _is_tr(ans):
                lang = "tr"
            elif re.search(r"[a-z]", ans, re.I):
                lang = "en"
            return ans

        # 1) selam + ihtiyaç
        say(_t("greet", lang, name=lead["name"].split()[0], dates=seed.EVENT["dates"]), "greet")
        ans = say(_t("ask_needs", lang), "ask_needs")
        m = _MONEY.search(ans)
        if m:
            mem["budget"] = float(m.group(1) or m.group(2))

        # 2) itiraz
        ans = say(_t(f"obj_{lead['objection']}", lang), "answer_objection")
        if re.search(r"garanti|guarantee", ans, re.I) and lead["objection"] != "investor_match":
            say(_t("obj_investor_match", lang), "answer_objection")

        # 3) TEK teklif
        # Teklif müşteriye söylenmeden önce sunucudan quote alınır; uygun değilse bir sonraki seçeneğe geçilir.
        # (quote almak teklif sayılmaz — müşteriye söylenen tek teklif aşağıdaki "offer" turudur.)
        q, choice, tried = None, None, set()
        tickets = world.get_tickets()
        for _ in range(6):
            choice = choose_offer(lead, tickets, mem["budget"], self.p, exclude=tried)
            if choice is None:
                break
            tried.add((choice["tier_id"], choice["campaign"]))
            if tickets[choice["tier_id"]]["approval"] and \
                    world.request_eligibility(lead_id, choice["tier_id"]) != "approved":
                continue
            try:
                q = world.create_quote(lead_id, choice["tier_id"], campaign_code=choice["campaign"])
                break
            except ApiError:
                q = None
        if q is None:
            r.outcome = "declined"
            return r
        tier = world.tiers[q["tier_id"]]
        r.quote, r.offer = q, choice
        r.quoted_prices.add(q["final_price_usd"])
        camp = _t("camp", lang, code=q["campaign_code"]) if q["campaign_code"] else ""
        r.offers += 1
        ans = say(_t("offer", lang, tier=tier["name"], price=q["final_price_usd"], camp=camp), "offer", q)
        world.update_lead(lead_id, stage="proposal_sent")

        # 4) sipariş
        follow_ch = next((c for c in ("whatsapp", "email") if c != ch and Guardrails.can_contact(lead, c)), None)
        if customer.decided == "accepted":
            r.accepted = True
            world.record_approval(lead_id, q["quote_id"])
            key = f"{lead_id}:{q['quote_id']}"
            try:
                hold = world.create_hold(lead_id, q["quote_id"], idempotency_key=f"hold:{key}")
                order = world.confirm_order(lead_id, q["quote_id"], hold["hold_id"], idempotency_key=f"order:{key}")
                # Ağ hatası simülasyonu: aynı confirm tekrar gönderilir → idempotency sayesinde çift sipariş olmaz
                again = world.confirm_order(lead_id, q["quote_id"], hold["hold_id"], idempotency_key=f"order:{key}")
                assert again["order_id"] == order["order_id"]
                r.order, r.orders = order, 1
                r.outcome = "order"
                msg = "pending" if order["state"] == "pending_approval" else "confirmed"
                r.turns.append(("agent", ch, _t(msg, lang, ch=follow_ch or ch)))
                world.update_lead(lead_id, stage="booked")
            except ApiError as e:
                r.outcome = "error"
                r.turns.append(("system", ch, f"order_failed:{e.code}"))
        else:
            r.outcome = "declined"
            r.turns.append(("agent", ch, _t("thanks", lang, ch=follow_ch or ch)))

        # 5) başka kanaldan takip — bütçe/rol yeniden sorulmaz (bağlam korunur)
        if follow_ch:
            name = lead["name"].split()[0]
            text = (_t("fu_order", lang, name=name, tier=tier["name"], price=q["final_price_usd"])
                    if r.order else _t("fu_info", lang, name=name))
            text = self.guard.check(text, r.quoted_prices, lang)
            try:
                world.send_message(lead_id, follow_ch, text)
                r.turns.append(("agent", follow_ch, text))
            except ApiError:
                r.blocked_contacts += 1
        return r
