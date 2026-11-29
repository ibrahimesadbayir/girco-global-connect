"""Satış agent'ı v1 — şablon tabanlı, deterministik. (Cümleler ileride LLM ile kişiselleştirilebilir;
karar ve kurallar yine kodda kalır.)

Akış (tek lead): tekilleştirme + izin kontrolü → kanal seç → selam (pazar farkında) → ihtiyaç sor →
itirazı ve ek soruları karşıla → değer cümlesi → TEK teklif (/quotes fiyatı) → kabul ederse hold → onay →
sipariş (idempotent) → kalan kanallardan bağlamlı takip (WhatsApp özeti + e-posta ayrıntısı).

Her müşteri cevabından sonra opt-out ("beni aramayın", "don't contact me") kontrol edilir; görülürse
konuşma ANINDA kesilir, teklif/takip yapılmaz, CRM'e işlenir.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

from agent.booking import book, status_text, with_retry
from agent import kb, playbook, router, writer
from agent.understand import channel_request, detect_lang, is_clear_yes_combined, parse_budget, party_size, role_hint
from agent.guardrails import Guardrails
from agent.policy import Params, choose_offer
from sim import seed
from sim.world import ApiError, World

VERSION = "v1"

# Türkçe harf sınıfı re.I OLMADAN: Python'da re.I altında 'ı' ile 'i'/'I' eşleşir → "Hi" Türkçe sayılırdı.
_TR_CHARS = re.compile(r"[çğıöşüÇĞİÖŞÜ]")
_TR_WORDS = re.compile(r"\b(merhaba|evet|bütçe|bilet|tamam|değil|peki)\b", re.I)


def _is_tr(text: str) -> bool:
    return bool(_TR_CHARS.search(text) or _TR_WORDS.search(text))


_MONEY = re.compile(r"(\d{2,5})\s*(?:dolar|dollars?|\$|usd)|\$\s*(\d{2,5})", re.I)

# Müşteri konuşmanın ortasında temas istemediğini söylerse → anında dur.
_OPT_OUT = re.compile(
    r"(beni|bizi)?\s*(bir daha |artık )?(aramay[ıi]n|arama(yın)?\s*l[üu]tfen|rahats[ıi]z etmeyin|mesaj (atmay[ıi]n|göndermeyin)"
    r"|ileti[şs]ime geçmeyin|listeden ([çc][ıi]kar|sil)|ula[şs]may[ıi]n)"
    r"|do ?n[o']t (contact|call|message|text|email|e-mail) me|stop (contacting|calling|messaging|texting|emailing)"
    r"|remove me from|unsubscribe|opt[- ]?out|leave me alone", re.I)

# İtiraz sonrası müşterinin açtığı ek konular (CRM itirazından farklı olabilir)
_TOPICS = {
    "investor_match": re.compile(r"garanti|guarantee", re.I),
    "travel": re.compile(r"u[çc]ak|otel|hotel|konaklama|accommodation|vize|visa|flight", re.I),
    "discount": re.compile(r"indirim|discount|kampanya|campaign|promo|kupon|coupon|USFOUNDER|EARLY20", re.I),
    "online_value": re.compile(r"\bonline\b|zoom|uzaktan|remote", re.I),
}

def _norm_q(t: str) -> str:
    return (t or "").replace("’", "'").replace("‘", "'")


_NOT_INTERESTED = re.compile(r"ilgilenmiyorum|ilgimi çekmiyor|almayı düşünmüyorum|katılmayı düşünmüyorum|"
                             r"\bvazgeçiyorum\b|\bvazgeçtim\b|katılmaktan vazgeç\w*|(etkinliğe |bilete )?katılmayacağım|almaktan vazgeç\w*|"
                             r"(bu etkinlikten|bundan) vazgeç\w*|bu şartlarda (katılmayı|almayı) düşünmüyorum|"
                             r"(zaten|already) (reddettim|declined)|i'?m not interested|not interested|no thanks,? i'?m|"
                             r"i'?ve (already )?declined|i'?ll pass\b|\bi decline\b|not worth it for me|"
                             r"i won'?t (be )?(attend|com|join)\w*|count me out", re.I)
_ECONOMY = re.compile(r"ekonomik|uygun fiyat|daha ucuz|en uygun|bütçe(m|miz)? (kısıtlı|sınırlı|dar)|indirimli|kampanyalı|"
                      r"economical|cheaper|affordable|budget|lower[- ]cost|discount|cost-?effective|the cheaper", re.I)
_SHORT = re.compile(r"kısa tut|kısa ve öz|kısaca|vaktim (yok|az|çok az)|zamanım (yok|az)|uzun konuşamam|keep it short|"
                    r"make it (quick|brief)|in a hurry|short on time|don'?t have (much )?time", re.I)


def _same_q(a: str, b: str) -> bool:
    """İki müşteri sözü aynı soruyu mu soruyor? (kelime kümesi örtüşmesi)"""
    wa = set(re.findall(r"\w{4,}", (a or "").lower()))
    wb = set(re.findall(r"\w{4,}", (b or "").lower()))
    qa = {w for w in wa if w not in _STOP}
    return bool(qa) and len(qa & wb) / max(1, len(qa)) >= 0.6 and "?" in (a or "")


_STOP = {"teşekkürler", "anladım", "thanks", "evet", "tamam", "merhaba", "buyurun", "konuşabiliriz", "peki"}
_REPEAT_Q = re.compile(r"tekrar|hâlâ|hala|kaçırdınız|yanıtsız|cevapsız|again|still|missed my|didn't answer", re.I)
_WRITTEN_CONFIRM = re.compile(r"yazılı\w*|teyit|in writing|confirm (it|this|that)|written confirmation", re.I)
_PRICE_Q = re.compile(r"(?=[^.!]*\?)[^.!?]*\b(fiyat\w*|ücret\w*|tutar\w*|price\w*|cost\w*|ne kadar|how much)\b[^.!?]*\?|"
                      r"fiyat\w*\s*(ne|nedir|kaç|bilmeden|öğren|söyle|paylaş|iletir|gönder)|ne kadar|kaç (dolar|para|usd)|"
                      r"net (tutar|fiyat)|how much|without (knowing )?the price|(send|tell|share|give) me (the )?(\w+ ){0,3}(price|cost)|"
                      r"(price|cost) (in writing|for (the|us|two|both))|(teklif\w*|fiyat\w*|rakam\w*)[^.?!]{0,40}(yazarsanız|iletirseniz|gönderirseniz|"
                      r"paylaşırsanız|yazar mısınız|iletir misiniz|gönderir misiniz)|send (me )?(the|an) offer|offer with (the )?(exact )?price",
                      re.I)
_ROLE_HINT = re.compile(r"kurucu|founder|co-founder|yatırımcı|investor|angel|öğrenci|student|ürün|product|"
                        r"mühendis|engineer|çalışıyorum|i work|i'm a|i am a|ceo|cto", re.I)

# CRM'de (PATCH /leads → next_action) bıraktığımız işaretler: tekrar gelen olay/tetik ikinci kez işlenmez.
_DONE_MARKERS = ("offer_made:", "agent_done:", "do_not_contact")

from agent.templates import T, _t, loc, value_line  # noqa: E402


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
    levels: list = field(default_factory=list)      # yönlendiricinin seviye geçmişi (1 çok ilgisiz … 5 çok ilgili)


class _NotInterested(Exception):
    """Müşteri teklif öncesi açıkça ilgilenmediğini söyledi → kibar kapanış, teklif yok, opt-out DEĞİL."""


class _Stop(Exception):
    """Konuşma kesilir (opt-out ya da kanal sunucu tarafından engellendi)."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class SalesAgent:
    def __init__(self, params: Params | None = None, version: str = VERSION):
        self.p = params or Params.load()
        self.playbook_on = os.getenv("AGENT_PLAYBOOK", "1") != "0"   # öğrenilmiş oyun kitabı (A/B için kapatılabilir)
        self.version = version
        self.guard = Guardrails()
        self._seen_events: set[str] = set()   # event_id tekilleştirme (webhook / GET /events tekrarları)

    # ------------------------------------------------------------------ yardımcılar
    @staticmethod
    def _crm(world: World, lead_id: str, **fields) -> None:
        """PATCH /leads — sadece izinli alanlar; hata konuşmayı bozmaz."""
        try:
            world.update_lead(lead_id, **fields)
        except ApiError:
            pass

    @staticmethod
    def _already_handled(lead: dict) -> bool:
        return str(lead.get("next_action") or "").startswith(_DONE_MARKERS)

    # ------------------------------------------------------------------ giriş
    def run_lead(self, world: World, lead_id: str, customer, event_id: str | None = None) -> LeadResult:
        r = LeadResult(lead_id=lead_id, channel=None)
        if event_id is not None:
            if event_id in self._seen_events:
                r.outcome, r.skipped_reason = "no_response", "duplicate_event"
                return r
            self._seen_events.add(event_id)
        ctx: dict = {"lang": "tr"}
        try:
            if os.getenv("AGENT_WRITER") == "claude_stream":
                ctx["writer"] = writer.ClaudeWriter()
            self._run(world, lead_id, customer, r, ctx)
        except _NotInterested:
            r.outcome = "declined"
            ch = r.channel
            if ch == "voice":
                r.turns.append(("agent", ch, _t("thanks_bye", ctx.get("lang", "tr"))))
            self._crm(world, lead_id, stage="not_interested", next_action="agent_done:not_interested_before_offer")
            self._end_session(customer, r)
            return r
        except _Stop as s:
            self._stop(world, lead_id, r, ctx, s.reason)
            self._end_session(customer, r)
            return r
        finally:
            if ctx.get("writer") is not None:
                ctx["writer"].close()
        self._end_session(customer, r)
        if r.channel and r.skipped_reason is None:
            self._crm(world, lead_id, next_action=f"agent_done:{r.outcome}")
        return r

    @staticmethod
    def _end_session(customer, r: LeadResult) -> None:
        """Canlı sesli oturumu düzgün kapat (POST /simulations/{id}/end). Sahadaki müşteride bu metot yok."""
        end = getattr(customer, "end", None)
        if not callable(end):
            return
        disp = {"order": "completed", "opt_out": "not_interested", "declined": "not_interested"}.get(r.outcome, "completed")
        try:
            end(disp)
        except Exception:
            pass

    def _stop(self, world: World, lead_id: str, r: LeadResult, ctx: dict, reason: str) -> None:
        lang, ch = ctx["lang"], r.channel
        r.outcome, r.skipped_reason = "opt_out", reason
        # telefonda nazikçe kapat; yazılı kanala opt-out sonrası hiçbir şey gönderilmez.
        # Teklife opt-out ile cevap verdiyse bu bir "hayır"dır → tek kelime daha yok (GirCo kuralı).
        if ch == "voice" and not r.offers:
            r.turns.append(("agent", ch, _t("optout_ack", lang)))
        # opted_out alanı sunucuda korumalı (FIELD_NOT_WRITABLE) → izinli alanlarla kayıt
        self._crm(world, lead_id, stage="not_interested",
                  next_action="do_not_contact: müşteri konuşmada temas istemediğini söyledi",
                  notes=f"opt-out talebi ({ch}); teklif ve takip durduruldu")
        r.turns.append(("system", ch, f"opt_out_recorded:{reason}"))

    # ------------------------------------------------------------------ akış
    def _run(self, world: World, lead_id: str, customer, r: LeadResult, ctx: dict) -> None:
        lead = world.lead(lead_id)

        # 0) temas edilebilir mi? daha önce işlendi mi?
        if lead["opted_out"]:
            r.outcome, r.skipped_reason = "opt_out", "opted_out"
            return
        if str(lead.get("next_action") or "").startswith("do_not_contact"):
            r.outcome, r.skipped_reason = "opt_out", "do_not_contact"
            return
        if lead["stage"] == "booked":
            r.outcome, r.skipped_reason = "no_response", "already_booked"
            return
        if self._already_handled(lead):
            r.outcome, r.skipped_reason = "no_response", "already_handled"
            return
        channels = [c for c in ("voice", "whatsapp", "email") if Guardrails.can_contact(lead, c)]
        if not channels:
            r.outcome, r.skipped_reason = "opt_out", "no_consent"
            return
        ch = r.channel = channels[0]
        lang = "tr"
        mem: dict = {"budget": None, "topics": set()}  # kanallar arası ortak bağlam
        strat = [router.DEFAULT]                          # aktif alt agent stratejisi (master her cevaptan sonra günceller)

        def route() -> None:
            """Master agent: müşterinin şimdiye kadarki cevaplarına göre ilgi seviyesini yeniden belirle."""
            if not router.enabled():
                return
            lv = router.classify(lead, [t for role, _, t in r.turns if role == "persona"])
            if not r.levels or r.levels[-1] != lv:
                r.levels.append(lv)
            strat[0] = router.strategy(lv)

        def tell(text: str) -> None:
            """Cevap beklenmeyen bilgi cümlesi (kanal değişimi onayı, sipariş onayı, tükendi). Kayda yazmak YETMEZ:
            seste müşteriye söylenir (simülasyon turu), yazılı kanalda /messages ile gönderilir."""
            text = self.guard.check(text, r.quoted_prices, lang)
            ans = ""
            try:
                if ch == "voice":
                    ans = customer.reply(text, "info") or ""
                else:
                    world.send_message(lead_id, ch, text)
                r.turns.append(("agent", ch, text))
            except ApiError:
                r.blocked_contacts += 1
                return
            # Seste müşteri bu cümleye de cevap verir: kaybetme. Opt-out ise dur (sipariş sonrasıysa takip mesajı yok).
            if ans:
                r.turns.append(("persona", ch, ans))
                b = parse_budget(ans)
                if b is not None:
                    mem["budget"] = b
            if _OPT_OUT.search(_norm_q(ans)) or customer.decided == "opted_out":
                if r.order is None:
                    raise _Stop("opted_out_mid_conversation")
                ctx["no_follow_up"] = True
                r.turns.append(("system", ch, "opt_out_after_order:no_follow_up"))

        def pending_answers(text: str) -> str:
            """Müşterinin SON sözündeki soru(lar) agent'ın bir sonraki cümlesinde cevaplanır (canlı personalar
            cevaplanmayan soruyu ret sebebi sayıyor: 29 Kas canlı koşu, 'şirket faturası', 'iade koşulu')."""
            last = ctx.get("last_ans") or ""
            if not last:
                return ""
            qa = kb.answers(last, ctx.get("tier"), lang, mem["topics"], lead["region"])
            for topic, _a in qa:
                mem["topics"].add(topic)
            extra = self.playbook_on and playbook.reactive(last, ctx.get("tier"), lang, lead["region"], mem["topics"])
            parts = [a for _, a in qa] + ([extra] if extra else [])
            # zaten cevaplanmış konu tekrar soruluyorsa (ya da yazılı teyit isteniyorsa) "kayıtlı bilgim yok" DEĞİL,
            # aynı onaylı cevap yeniden verilir (lead_013: "garanti olmadığını yazılı teyit eder misiniz?")
            prev_c = [t for role, _, t in r.turns if role == "persona"][:-1]
            repeated = any(_same_q(last, p_) for p_ in prev_c)          # aynı soru aynen tekrarlandı (lead_017)
            if _SHORT.search(last):                                      # "kısa tutabilir miyiz?" (lead_018)
                ctx["price_now"] = True
                return _t("short_ack", lang)
            if (not parts and kb.is_question(last) and not _PRICE_Q.search(_norm_q(last))
                    and (_WRITTEN_CONFIRM.search(last) or _REPEAT_Q.search(last) or repeated)):
                again = [x for x in kb.answers(last, ctx.get("tier"), lang, set(), lead["region"])
                         if not x[0].startswith("cover:")]
                if again:
                    lead_in = _t("confirm_written", lang) if _WRITTEN_CONFIRM.search(last) else ""
                    parts = ([lead_in] if lead_in else []) + [again[0][1]]
            nr = _t("no_record", lang)
            if (not parts and kb.is_question(last) and not _PRICE_Q.search(last) and nr not in text
                    and ctx.get("unknown_done") != last and not channel_request(last)):
                parts.append(nr)
            ctx["unknown_done"] = last
            return " ".join(p for p in parts if p and p not in text)

        def say(text: str, act: str, offer: dict | None = None) -> str:
            nonlocal lang, ch
            # teklif turunda müşteri fiyat istediyse önüne uzun bilgi eklenmez (fiyat görünmez oluyordu)
            pre_q = "" if (act == "offer" and _PRICE_Q.search(_norm_q(ctx.get("last_ans") or ""))) else pending_answers(text)
            if pre_q:
                hello = ctx.get("hello", "")
                text = (hello + " " + pre_q + " " + text[len(hello):].lstrip()) if hello and text.startswith(hello) \
                    else pre_q + " " + text
            # LLM yazıcı (AGENT_WRITER): müşterinin son sözüne cevap veren doğal cümle; kural çiğnerse şablona dönülür
            hist = [(role, t) for role, _, t in r.turns if role in ("agent", "persona")]
            if ctx.get("writer") is not None:          # Claude yazıcı (sohbet başına oturum)
                last_c = next((t for role, t in reversed(hist) if role == "persona"), "")
                cand = ctx["writer"].rewrite(text, act, last_c, lang)
            else:
                cand = writer.rewrite(text, act, hist, lang)
            if cand and writer.accept(cand, text, act, lang) and self.guard.check(cand, r.quoted_prices, lang) == cand:
                text = cand
            text = self.guard.check(text, r.quoted_prices, lang)
            if ch != "voice":  # yazılı kanalda konuşma /messages üzerinden gerçekten gönderilir
                try:
                    world.send_message(lead_id, ch, text)
                except ApiError as e:
                    r.blocked_contacts += 1
                    raise _Stop(f"channel_blocked:{e.code}")
            r.turns.append(("agent", ch, text))
            ans = customer.reply(text, act, offer) or ""
            r.turns.append(("persona", ch, ans))
            ctx["last_ans"] = ans
            lang = detect_lang(ans, prev=lang)          # baskın dil oylaması (tek "Teşekkürler" dili değiştirmez)
            ctx["lang"] = lang
            if _OPT_OUT.search(_norm_q(ans)) or world.lead(lead_id)["opted_out"] or customer.decided == "opted_out":
                raise _Stop("opted_out_mid_conversation")
            # Teklif ÖNCESİ açık "ilgilenmiyorum / zaten reddettim" → ısrar yok, teklif yok, kibarca bitir.
            if act != "offer" and not r.offers and _NOT_INTERESTED.search(_norm_q(ans)):
                raise _NotInterested()
            if act != "offer" and not r.offers and _PRICE_Q.search(_norm_q(ans)):
                ctx["price_now"] = True                  # müşteri fiyat istedi: bekletme (canlı personalar sabırsız)
            b = parse_budget(ans)                        # bütçe hangi turda, hangi biçimde söylenirse söylensin
            if b is not None:
                mem["budget"] = b
            req = channel_request(ans)                   # "WhatsApp'tan yazın" → bağlamı koruyarak kanal değiştir
            if req and req != ch and Guardrails.can_contact(world.lead(lead_id), req) and act != "offer":
                tell(_t("switch_ack", lang, ch=_t(f"chname_{req}", lang)))   # eski kanaldan söylenir
                ch = req
                if hasattr(customer, "channel"):   # canlı adaptör tek kanalla kurulur → yeni kanala geçir
                    customer.channel = req
            return ans

        # 0b) canlıda müşteri ilk sözü kendisi söyleyebilir (genelde itirazıyla) → önce onu al
        opening = ""
        op = getattr(customer, "open", None)
        if callable(op):
            try:
                opening = op() or ""
            except ApiError:
                opening = ""
        if opening:
            r.turns.append(("persona", ch, opening))
            ctx["last_ans"] = opening
            lang = detect_lang(opening, prev=lang)
            ctx["lang"] = lang
            if _OPT_OUT.search(_norm_q(opening)) or customer.decided == "opted_out":
                raise _Stop("opted_out_mid_conversation")
            if _NOT_INTERESTED.search(_norm_q(opening)):
                raise _NotInterested()
            b0 = parse_budget(opening)
            if b0 is not None:
                mem["budget"] = b0
            req0 = channel_request(opening)
            if req0 and req0 != ch and Guardrails.can_contact(world.lead(lead_id), req0):
                tell(_t("switch_ack", lang, ch=_t(f"chname_{req0}", lang)))
                ch = req0
                r.channel = ch
                if hasattr(customer, "channel"):
                    customer.channel = req0

        # 1) selam (pazar farkında) + ihtiyaç
        if opening:
            greet_ans = opening
            pre = _t("hello", lang, name=lead["name"].split()[0], dates=seed.EVENT["dates"]) + " "
            ctx["hello"] = pre.strip()
        else:
            greet_ans = say(_t("greet", lang, name=lead["name"].split()[0], dates=seed.EVENT["dates"],
                               loc=loc(lead, lang), channel=ch), "greet")
            pre = ""
        # Müşterinin ilk cevabındaki kaygı/soru, ihtiyaç sorusundan ÖNCE cevaplanır (duymazdan gelmek = opt-out riski)
        early_choice = choose_offer(lead, world.get_tickets(), mem["budget"], self.p)
        early_tier = early_choice["tier_id"] if early_choice else None
        ctx["tier"] = early_tier
        early = kb.answers(greet_ans, early_tier, lang, mem["topics"], lead["region"])
        for topic, _a in early:
            mem["topics"].add(topic)
        extra0 = self.playbook_on and playbook.reactive(greet_ans, early_tier, lang, lead["region"], mem["topics"])
        if early or extra0:
            pre += " ".join([a for _, a in early] + ([extra0] if extra0 else [])) + " "
            ctx["unknown_done"] = greet_ans
        # Müşteriyi dinle: selamlaşmada zaten söylediğini tekrar sorma, sadece eksik olanı sor.
        said_budget = mem["budget"] is not None
        said_role = role_hint(greet_ans) is not None
        if said_budget and said_role:
            ans = greet_ans if not pre.strip() else greet_ans + " " + say(pre + _t("any_more_q", lang), "answer_objection")
        elif said_role:
            ans = greet_ans + " " + say(pre + _t("ask_budget_only", lang), "ask_needs")
        elif said_budget:
            ans = greet_ans + " " + say(pre + _t("ask_role_goal", lang), "ask_needs")
        else:
            ans = say(pre + _t("ask_needs", lang), "ask_needs")
        route()
        crm = {"preferred_language": lang, "key_objection": lead["objection"]}
        if mem["budget"] is not None:
            crm["budget_usd"] = mem["budget"]
        self._crm(world, lead_id, **crm)

        # 2) itiraz (CRM etiketi) + müşterinin açtığı ek konular — her konu en fazla bir kez
        seg_fit = _t(f"fit_{lead['segment']}", lang) if lead["segment"] in ("founder", "investor", "operator", "student") else ""

        def answer(topic: str) -> str:
            mem["topics"].add(topic)
            return say(_t(f"obj_{topic}", lang, role_fit=seg_fit), "answer_objection")

        needs_ans = ans  # selamlaşma + ihtiyaç cevapları birlikte: müşterinin açtığı her konu yakalanır
        _same = {"travel": "travel", "investor_match": "guarantee", "online_value": "online"}
        if ctx.get("price_now"):
            mem["topics"].add(lead["objection"])
        elif lead["objection"] not in mem["topics"] and _same.get(lead["objection"], "") not in mem["topics"]:
            ans = answer(lead["objection"])
        else:
            mem["topics"].add(lead["objection"])
        for topic, rx in _TOPICS.items():
            if ctx.get("price_now"):
                break
            if topic not in mem["topics"] and (rx.search(ans) or (topic != "discount" and rx.search(needs_ans))):
                ans = answer(topic)

        route()
        # 2b) teklif öncesi değer cümlesi: müşterinin pazarı + rolü (+ şirket/hedef) + önerilecek biletin kapsamı
        draft_choice = choose_offer(lead, world.get_tickets(), mem["budget"], self.p)
        draft_tier = draft_choice["tier_id"] if draft_choice else None
        ctx["tier"] = draft_tier or ctx.get("tier")
        if not ctx.get("price_now"):
            ans = say(value_line(lead, lang) + ((" " + kb.tier_summary(draft_tier, lang, lead["region"]))
                                                if draft_tier else ""), "value")

        # 2c) soru-cevap: teklif TEK hak ve "hayır" sonrası konuşma biter → müşterinin bütün soruları ÖNCE cevaplanır.
        #     Cevaplar sadece bilgi bankasından (agent/kb.py); kayıtta olmayan bilgi uydurulmaz.
        # 2c-0) grup paketi: kurucu/operatör ekibiyle gelebilir → tek teklifte N kişilik bilet (quantity).
        #       İndirim vaadi YOK; onaya tabi biletler (Student/Investor) tek kişilik kalır.
        mem["party"] = 1
        if draft_tier in ("pass_founder", "pass_community") and "team_q" not in mem["topics"] and strat[0].team_question \
                and not ctx.get("price_now"):
            mem["topics"].add("team_q")
            team_ans = say(_t("team_q", lang), "team")
            mem["party"] = party_size(team_ans) or 1
            ans = team_ans if not kb.is_question(ans) else ans + " " + team_ans

        asked_ready = False
        route()
        for _ in range(strat[0].qa_rounds if router.enabled() else 4):
            # Müşteri FİYAT soruyorsa: fiyatın tek doğru kaynağı teklif → döngüden çık, hemen sunucudan quote alıp sun.
            # ("kayıtlı bilgim yok" demek hem yanlış hem satışı kaçırıyor.)
            if _PRICE_Q.search(ans or "") or ctx.get("price_now"):
                break
            qa = kb.answers(ans, draft_tier, lang, mem["topics"], lead["region"])
            # öğrenilmiş oyun kitabı (tepkisel): müşterinin kaygısını öğrenilen kalıpla yakala, onaylı gerçekle cevapla
            extra = self.playbook_on and playbook.reactive(ans, draft_tier, lang, lead["region"], mem["topics"])
            if qa or extra:
                for topic, _a in qa:
                    mem["topics"].add(topic)
                body = " ".join([a for _, a in qa] + ([extra] if extra else []))
                ans = say(body + " " + _t("any_more_q", lang), "answer_objection")
                asked_ready = True
                route()
                continue
            if kb.is_question(ans) and "unknown_q" not in mem["topics"]:
                mem["topics"].add("unknown_q")
                ans = say(_t("no_record", lang) + " " + _t("any_more_q", lang), "answer_objection")
                asked_ready = True
                continue
            if not asked_ready:
                asked_ready = True
                if router.enabled() and strat[0].proactive_k == 0:
                    break                       # çok ilgili: sorusu yoksa uzatma, doğrudan teklif
                k = strat[0].proactive_k if router.enabled() else 2
                # öğrenilmiş oyun kitabı (proaktif): bu segmentte en sık reddetme sebebi olan kaygıları SORULMADAN cevapla
                pro = self.playbook_on and playbook.proactive(lead["segment"], draft_tier, lang, lead["region"],
                                                              mem["topics"], k=k)
                ans = say(((pro + " ") if pro else "") + _t("any_more_q", lang), "answer_objection")
                route()
                continue
            break

        # 2d) bütçe bilinmiyorsa ve daha ucuz uygun seçenek varsa: RAKAMSIZ tercih sorusu (ekonomik mi, tam kapsamlı mı).
        #     5 turun kayıp analizi: bütçesini söylemeyen müşteriye pahalı seçenek önermek ~%4 satış kaybettiriyordu.
        # 7. tur: soru dönüşümü artırmadı, müşteriler "önce fiyatları görmek istiyorum" diye sabırsızlandı → KAPALI.
        if os.getenv("AGENT_BUDGET_PREF") == "1" and mem["budget"] is None and "budget_pref" not in mem["topics"]:
            from agent.policy import options_for
            opts = options_for(lead, world.get_tickets(), self.p)
            seg_t = draft_tier
            prices = sorted({o["price"] for o in opts if o["tier_id"] == seg_t})
            if len(prices) > 1 or (seg_t == "pass_investor" and any(o["tier_id"] == "pass_community" for o in opts)):
                mem["topics"].add("budget_pref")
                pa = say(_t("budget_pref_q", lang), "budget_pref")
                if mem["budget"] is None and _ECONOMY.search(pa or ""):
                    cheapest = min(o["price"] for o in opts if o["tier_id"] == seg_t) if len(prices) > 1 else \
                        min(o["price"] for o in opts if o["tier_id"] == "pass_community")
                    mem["budget"] = cheapest          # politika bütçeye sığan en değerli = en ekonomik seçeneği seçer
                    mem["pref"] = "economy"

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
            # Onaylı bilet: sadece "denied" elenir. "pending" teklif edilebilir → sipariş pending_approval olur.
            if tickets[choice["tier_id"]]["approval"]:
                try:
                    elig = with_retry(lambda: world.request_eligibility(lead_id, choice["tier_id"]))
                except (ApiError, TimeoutError, ConnectionError):
                    elig = "denied"
                if elig not in ("approved", "pending"):
                    continue
            try:
                # 429/5xx/timeout → Retry-After kadar bekle, AYNI isteği tekrarla (kampanya sessizce düşmez)
                party = mem.get("party", 1) if choice["tier_id"] in ("pass_founder", "pass_community") else 1
                # grup: kişi başı bütçe liste fiyatına yetiyorsa N kişilik kampanyasız teklif; yetmiyorsa tek kişilik
                # grup: politikanın KİŞİ BAŞI seçtiği seçenek (gerekirse kampanyalı) × kişi sayısı. Tutarı sunucu hesaplar.
                q = None
                if party > 1 and tickets[choice["tier_id"]]["available"] >= party:
                    gq = with_retry(lambda: world.create_quote(lead_id, choice["tier_id"], campaign_code=choice["campaign"],
                                                               quantity=party))
                    # kampanya gruba bir kez uygulanabildiği için KİŞİ BAŞI fiyat tek kişilikten yüksek olabilir:
                    # bilinen bütçeyi aşıyorsa grup teklifi yapılmaz (müşteri "kişi başı bütçemi aşıyor" diye reddediyor)
                    per = gq["final_price_usd"] / max(1, gq.get("quantity", party))
                    ref = mem["budget"] if mem["budget"] is not None else lead["crm_budget"]
                    if per <= ref:
                        q = gq
                if q is None:
                    q = with_retry(lambda: world.create_quote(lead_id, choice["tier_id"], campaign_code=choice["campaign"]))
                break
            except (ApiError, TimeoutError, ConnectionError):
                q = None
        if q is None:
            r.outcome = "declined"
            return
        tier = world.tiers[q["tier_id"]]
        r.quote, r.offer = q, choice
        r.quoted_prices.add(q["final_price_usd"])
        camp = _t("camp", lang, code=q["campaign_code"]) if q["campaign_code"] else ""
        r.offers += 1
        offer_key = "offer_group" if q.get("quantity", 1) > 1 else "offer"
        ans = say(_t(offer_key, lang, tier=tier["name"], price=q["final_price_usd"], camp=camp, n=q.get("quantity", 1),
                     scope=kb.tier_pitch(q["tier_id"], lang)), "offer", q)
        world.update_lead(lead_id, stage="proposal_sent")

        # 3b) tekilleştirme işareti: aynı lead için tekrar gelen tetik ikinci teklif yapmaz
        self._crm(world, lead_id, next_action=f"offer_made:{q['quote_id']}")

        # 4) sipariş
        follow_ch = next((c for c in ("whatsapp", "email") if c != ch and Guardrails.can_contact(lead, c)), None)
        # "Evet" müşterinin METNİNDEN anlaşılır (canlıda simülatörün iç kararını göremeyiz). Katı: şartsız açık kabul
        # değilse "hayır" sayılır → konuşma biter. Yanlış "evet" = onaysız sipariş = diskalifiye.
        # yazılı kanalda birden çok müşteri mesajı gelebilir: teklife cevap = SON mesaj (öncekiler önceki mesajlarımızın
        # geç cevapları). Son mesaj net evet değilse hayır.
        last_msg = ans.split("\u2063")[-1].strip() if "\u2063" in ans else ans
        clear_yes = is_clear_yes_combined(last_msg) and customer.decided not in ("declined", "opted_out")
        if clear_yes:
            r.accepted = True
            b = book(world, lead_id, q)
            r.turns.extend(("system", ch, n) for n in b.notes)
            if b.order:
                r.order, r.orders, r.outcome = b.order, 1, "order"
                if b.quote and b.quote is not q:   # yeniden quote (aynı fiyat) alındıysa kayıt güncel olsun
                    r.quote = b.quote
                    r.quoted_prices.add(b.quote["final_price_usd"])
                msg = "pending" if b.order["state"] == "pending_approval" else "confirmed"
                tell(_t(msg, lang, ch=follow_ch or ch))
                world.update_lead(lead_id, stage="booked")
            else:
                # Hata sonrası "onaylandı" denmez; durum dürüstçe söylenir, fiyatlı yeni teklif yapılmaz.
                r.outcome = "error"   # contracts.Outcome'da "sold_out" yok; neden turns'teki order_failed notunda
                kind = "sold_out" if b.error_code == "TIER_SOLD_OUT" else "failed"
                tell(status_text(kind, lang, tier=tier["name"], ch=follow_ch or ch))
        else:
            # KURAL: teklife "hayır" (ya da net "evet" olmayan her cevap) → konuşma BURADA biter.
            # Teşekkür, indirim, ikna, takip mesajı YOK. Sonraki her temas diskalifiye riski.
            r.outcome = "declined"
            self._crm(world, lead_id, next_action="agent_done:declined_no_further_contact")
            return

        # 5) kalan kanallardan takip (SADECE satış olduysa) — bütçe/rol/amaç yeniden sorulmaz, önceki kanaldaki bağlam açıkça kullanılır.
        #    Sipariş: WhatsApp kısa özet + e-posta ayrıntı (her kanala tek mesaj). Ret: tek bilgi mesajı.
        if not ctx.get("no_follow_up"):
            self._follow_up(world, lead_id, r, ch, lang, tier, q)

    def _follow_up(self, world: World, lead_id: str, r: LeadResult, ch: str, lang: str, tier: dict, q: dict) -> None:
        lead = world.lead(lead_id)  # güncel durum (konuşmada opt-out olduysa takip yok)
        follow = [c for c in ("whatsapp", "email") if c != ch and Guardrails.can_contact(lead, c)]
        if not follow:
            return
        name = lead["name"].split()[0]
        prev = _t(f"via_{ch}", lang)
        interest = _t(f"int_{lead['objection']}", lang) if f"int_{lead['objection']}" in T else ""
        price = q["final_price_usd"]
        out: list[tuple[str, str, str | None]] = []   # (kanal, metin, konu)
        if r.order:
            pending = r.order["state"] == "pending_approval"
            if "whatsapp" in follow:
                more = _t("fu_more", lang) if "email" in follow else ""
                out.append(("whatsapp", _t("fu_pending" if pending else "fu_order", lang, name=name, prev=prev,
                                           tier=tier["name"], price=price, more=more), None))
            if "email" in follow:
                camp = _t("camp", lang, code=q["campaign_code"]) if q["campaign_code"] else ""
                who = _t(f"who_{lead['segment']}", lang, loc=loc(lead, lang))
                note = _t("status_pending" if pending else "status_confirmed", lang)
                body = _t("email_order", lang, name=name, prev=prev, who=who, tier=tier["name"], price=price,
                          camp=camp, interest=interest, note=note)
                out.append(("email", body, _t("email_subject", lang, tier=tier["name"])))
        else:
            return  # ret sonrası takip yok (kural: hayır = son)

        for fch, text, subject in out:
            text = self.guard.check(text, r.quoted_prices, lang)
            try:
                world.send_message(lead_id, fch, text, subject=subject) if subject else \
                    world.send_message(lead_id, fch, text)
                r.turns.append(("agent", fch, text))
            except ApiError:
                r.blocked_contacts += 1
                break
