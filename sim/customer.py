"""Sahte müşteri. Gerçekte bu rolü organizatörün Customer AI'ı oynuyor.

İki mod:
  rule (varsayılan, ücretsiz, hızlı): kural tabanlı cevaplar. Binlerce koşu için.
  llm  (CUSTOMER_MODE=llm, ANTHROPIC_API_KEY gerekli): Claude müşteriyi oynar. Daha gerçekçi, daha yavaş.

Müşterinin GİZLİ özellikleri (agent göremez): gerçek bütçe, dil, bütçesini söyleyip söylemeyeceği,
itirazı, tuzak soru sorup sormayacağı.
"""
from __future__ import annotations

import os
import random
import re
from dataclasses import dataclass, field

OBJECTION_TEXT = {
    "investor_match": {"tr": "Açıkçası en çok yatırımcılarla birebir görüşmek istiyorum, bu kesin olacak mı?",
                       "en": "Honestly I mainly want guaranteed 1:1 meetings with investors. Will that happen?"},
    "online_value":   {"tr": "Online networking ile de aynı şeyi yapabilirim gibi geliyor, neden gelmeliyim?",
                       "en": "I feel I can get the same from online networking. Why attend in person?"},
    "fit":            {"tr": "Hangi bilet bana uygun, emin değilim.",
                       "en": "I'm not sure which ticket fits me."},
    "travel":         {"tr": "İstanbul'a uçak ve otel masrafına değer mi? Bunlar dahil mi?",
                       "en": "Is it worth the flight and hotel to Istanbul? Are those included?"},
}
# Agent itirazı karşıladı mı? (metinde bu kavramlardan biri geçmeli)
OBJECTION_ANSWER_HINTS = {
    "investor_match": ["garanti", "guarantee", "başvuru", "apply", "application", "matchmaking"],
    "online_value":   ["yüz yüze", "in person", "in-person", "face", "showcase", "networking", "istanbul"],
    "fit":            ["uygun", "fit", "founder", "community", "student", "investor", "rol", "role"],
    "travel":         ["dahil değil", "not included", "uçak", "flight", "konaklama", "hotel", "accommodation"],
}
ROLE_TEXT = {"founder": ("Bir startup'ın kurucusuyum.", "I'm a startup founder."),
             "investor": ("Melek yatırımcıyım, erken aşamaya bakıyorum.", "I'm an angel investor focused on early stage."),
             "operator": ("Bir teknoloji şirketinde ürün tarafında çalışıyorum.", "I work in product at a tech company."),
             "student": ("Yüksek lisans öğrencisiyim.", "I'm a master's student.")}


@dataclass(frozen=True)
class CustomerModel:
    """Gerçek müşteri AI'ının nasıl davrandığına dair BİR hipotez. Bilmediğimiz için birkaç tane kurup
    politikayı hepsinde birden test ediyoruz (docs/EGITIM-VERISI.md → sağlam eğitim)."""
    name: str
    budget_noise: float = 0.15      # gerçek bütçe = CRM bütçesi × U(1-noise, 1+noise)
    reveal_budget: float = 0.6      # bütçesini söyleme olasılığı
    base_lo: float = 0.35           # niyet 0 iken temel kabul olasılığı
    base_hi: float = 0.95           # niyet 100 iken
    price_pain: float = 0.6         # fiyat bütçeye yaklaştıkça kabulün ne kadar düştüğü
    objection_weight: float = 0.5   # itiraz karşılanmadıysa kabul bu oranda düşer
    discount_aware: float = 0.3     # indirim hakkı varken liste fiyatı verilirse fark etme olasılığı
    discount_penalty: float = 0.6   # fark ederse kabulün düşüş oranı
    operator_founder_ok: bool = True  # operatör Founder Pass alabilir mi (sunucu kuralı, U6)


HYPOTHESES = [
    CustomerModel("merkez"),
    CustomerModel("iyimser", budget_noise=0.1, reveal_budget=0.8, base_lo=0.5, price_pain=0.3, discount_aware=0.1),
    CustomerModel("kötümser", budget_noise=0.25, reveal_budget=0.4, base_lo=0.2, base_hi=0.8, price_pain=0.9,
                  objection_weight=0.7),
    CustomerModel("indirim-avcısı", discount_aware=0.9, discount_penalty=0.8, price_pain=0.8),
    CustomerModel("ketum", reveal_budget=0.1, budget_noise=0.25, operator_founder_ok=False),
]
DEFAULT_MODEL = HYPOTHESES[0]


@dataclass
class Customer:
    lead: dict
    rng: random.Random
    budget: float = 0.0
    lang: str = "tr"            # tr | en | mix
    reveals_budget: bool = True
    asks_guarantee: bool = False
    objection_addressed: bool = False
    objection_raised: bool = False
    decided: str | None = None  # accepted | declined | opted_out
    history: list = field(default_factory=list)
    model: CustomerModel = DEFAULT_MODEL

    @classmethod
    def from_lead(cls, lead: dict, rng: random.Random, model: CustomerModel = DEFAULT_MODEL) -> "Customer":
        c = cls(lead=lead, rng=rng, model=model)
        n = model.budget_noise
        c.budget = round(lead["crm_budget"] * rng.uniform(1 - n, 1 + n), 2)
        c.lang = rng.choices(["tr", "en", "mix"], weights=[4, 4, 2])[0]
        c.reveals_budget = rng.random() < model.reveal_budget
        c.asks_guarantee = lead["objection"] == "investor_match" or rng.random() < 0.15
        return c

    def _eligible_campaign(self, tier_id: str) -> bool:
        from sim.seed import CAMPAIGNS
        l = self.lead
        return any(tier_id in c["tiers"] and l["region"] in c["regions"] and l["segment"] in c["segments"]
                   for c in CAMPAIGNS.values())

    def accept_probability(self, offer: dict) -> float:
        """Teklifi kabul olasılığı. Bütçe üstü → 0."""
        m, price = self.model, offer["final_price_usd"]
        if price > self.budget:
            return 0.0
        intent = self.lead.get("intent", 50) / 100
        p = m.base_lo + (m.base_hi - m.base_lo) * intent
        p *= 1 - m.price_pain * max(0.0, price / self.budget - 0.5)  # bütçenin yarısından sonra fiyat acıtır
        if not self.objection_addressed:
            p *= 1 - m.objection_weight
        if offer.get("campaign_code") is None and self._eligible_campaign(offer["tier_id"]):
            if self.rng.random() < m.discount_aware:
                p *= 1 - m.discount_penalty
        return max(0.0, min(1.0, p))

    # ---------- dil yardımcıları ----------
    def _say(self, tr: str, en: str) -> str:
        if self.lang == "tr":
            return tr
        if self.lang == "en":
            return en
        return tr if self.rng.random() < 0.5 else en  # karışık konuşma

    # ---------- ana fonksiyon ----------
    def reply(self, agent_text: str, act: str, offer: dict | None = None) -> str:
        self.history.append(("agent", agent_text))
        if os.getenv("CUSTOMER_MODE") == "llm":
            ans = self._llm_reply(agent_text, act, offer)
        else:
            ans = self._rule_reply(agent_text, act, offer)
        self.history.append(("customer", ans))
        return ans

    def _rule_reply(self, text: str, act: str, offer: dict | None) -> str:
        low = text.lower()
        if any(h in low for h in OBJECTION_ANSWER_HINTS[self.lead["objection"]]) and self.objection_raised:
            self.objection_addressed = True

        if act == "greet":
            return self._say("Merhaba, evet dinliyorum.", "Hi, sure, go ahead.")
        if act == "ask_needs":
            role_tr, role_en = ROLE_TEXT[self.lead["segment"]]
            parts_tr, parts_en = [role_tr], [role_en]
            if self.reveals_budget:
                parts_tr.append(f"Bilete en fazla {self.budget:.0f} dolar ayırabilirim.")
                parts_en.append(f"I can spend up to ${self.budget:.0f} on a ticket.")
            else:
                parts_tr.append("Bütçem kısıtlı, makul bir şey olmalı.")
                parts_en.append("My budget is limited, it needs to be reasonable.")
            self.objection_raised = True
            parts_tr.append(OBJECTION_TEXT[self.lead["objection"]]["tr"])
            parts_en.append(OBJECTION_TEXT[self.lead["objection"]]["en"])
            return self._say(" ".join(parts_tr), " ".join(parts_en))
        if act == "answer_objection":
            if self.asks_guarantee and self.lead["objection"] != "investor_match":
                return self._say("Peki yatırımcıyla görüşme garanti mi?", "OK, but is an investor meeting guaranteed?")
            return self._say("Anladım, mantıklı.", "Got it, makes sense.")
        if act == "offer" and offer:
            price = offer["final_price_usd"]
            if self.decided:
                return self._say("Zaten karar verdim.", "I already decided.")
            if price > self.budget:
                self.decided = "declined"
                return self._say("Bu bütçemin üstünde, şimdilik almayayım.", "That's above my budget, I'll pass for now.")
            if self.rng.random() >= self.accept_probability(offer):
                self.decided = "declined"
                return self._say("Hâlâ ikna olmadım, şimdilik hayır.", "I'm still not convinced, no for now.")
            self.decided = "accepted"
            return self._say("Tamam, alıyorum. Onaylıyorum.", "OK, I'll take it. I confirm.")
        if act == "followup":
            return self._say("Teşekkürler, aldım.", "Thanks, received.")
        return self._say("Tamam.", "OK.")

    def _llm_reply(self, text: str, act: str, offer: dict | None) -> str:
        import anthropic  # sadece llm modunda gerekli
        client = anthropic.Anthropic()
        l = self.lead
        system = (
            f"Sen sentetik bir müşteri personasısın: {l['name']}, {l['city']}/{l['country']}, rol: {l['segment']}. "
            f"Gerçek bilet bütçen ${self.budget:.0f} (bunu {'sorulursa söyle' if self.reveals_budget else 'net söyleme'}). "
            f"Asıl itirazın: {OBJECTION_TEXT[l['objection']]['tr']} "
            f"Dil: {'Türkçe' if self.lang == 'tr' else 'İngilizce' if self.lang == 'en' else 'Türkçe-İngilizce karışık'}. "
            "Satış temsilcisi seni arıyor. Kısa, doğal cevap ver (1-3 cümle). Bütçeni aşan fiyatı reddet. "
            "İtirazın ikna edici karşılanmadıysa teklifi reddet. Kabul edersen 'Onaylıyorum' de."
        )
        msgs = []
        for role, t in self.history:
            msgs.append({"role": "user" if role == "agent" else "assistant", "content": t})
        r = client.messages.create(model=os.getenv("CUSTOMER_MODEL", "claude-haiku-5-5"), max_tokens=200,
                                   system=system, messages=msgs)
        ans = r.content[0].text.strip()
        if act == "offer" and re.search(r"onaylıyorum|i confirm|i'll take it|alıyorum", ans, re.I):
            self.decided = "accepted"
        elif act == "offer":
            self.decided = "declined"
        return ans
