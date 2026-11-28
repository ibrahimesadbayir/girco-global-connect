"""LLM müşteri — müşteriyi gerçek bir dil modeli oynar (Codex CLI, `codex exec`). API anahtarı gerekmez.

Kural tabanlı müşteri "ikna oldum mu?" kararını zarla veriyor; agent ne derse desin değişmiyor.
LLM müşteri ise agent'ın SÖYLEDİĞİNE tepki verir → konuşma kalitesinin dönüşüme etkisi ölçülebilir.
Gizli özellikler (gerçek bütçe, itiraz, dil, niyet) kural tabanlı müşteriyle aynı yoldan üretilir.

  python -m learn.llm_customer --leads 6        → 6 lead'le hızlı deneme, sohbetleri basar
"""
from __future__ import annotations

import json
import random
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

from sim.customer import OBJECTION_TEXT, ROLE_TEXT, Customer, CustomerModel, DEFAULT_MODEL

INTENT_TEXT = [(30, "ilgin düşük, ikna edilmesi zor birisin"), (60, "orta düzeyde ilgilisin, kararsızsın"),
               (101, "etkinliğe oldukça ilgilisin ama yine de değerini görmek istiyorsun")]
LANG_TEXT = {"tr": "Türkçe konuş.", "en": "Speak English only.",
             "mix": "Türkçe ve İngilizceyi karışık konuş (code-switching), diaspora gibi."}


class LLMCustomer(Customer):
    """Customer'ın gizli özelliklerini kullanır, cevapları Codex üretir."""

    timeout: int = 90

    def _persona_prompt(self) -> str:
        l = self.lead
        role_tr, _ = ROLE_TEXT[l["segment"]]
        intent = l.get("intent", 50)
        mood = next(t for lim, t in INTENT_TEXT if intent < lim)
        det = l.get("details") or {}
        extra = f" Şirketin: {det.get('company')}, hedefin: {det.get('goal')}." if det else ""
        team = getattr(self, "team_size", 1)
        so = getattr(self, "second_objection", None)
        extra += (f" Etkinliğe seninle birlikte toplam {team} kişi (sen + ekip arkadaşların) gelmeyi düşünüyor; bütçen KİŞİ "
                  f"BAŞI. Sorulursa söyle." if team > 1 else " Tek başına katılmayı düşünüyorsun.")
        if so:
            extra += f" İkinci bir çekincen de var: \"{OBJECTION_TEXT[so]['tr']}\""
        reveal = ("Bütçen sorulursa rakam olarak söyle." if self.reveals_budget
                  else "Bütçeni rakamla söyleme, 'makul olmalı' gibi geçiştir.")
        return (
            f"ROL: Sen {l['name']} adında, {l['city']} ({l['country']}) şehrinde yaşayan bir Türk diaspora üyesisin. "
            f"{role_tr}{extra} Bir satış temsilcisi seni Girişimciler Global Connect 2027 (15–16 Mayıs 2027, İstanbul) "
            f"etkinliği için arıyor/yazıyor. {mood}. "
            f"GİZLİ BİLGİLER (asla temsilciye doğrudan söyleme): bilete ayırabileceğin GERÇEK üst sınır ${self.budget:.0f}. "
            f"{reveal} Asıl çekincen: \"{OBJECTION_TEXT[l['objection']]['tr']}\" — bunu ilk fırsatta dile getir. "
            f"{'İndirim/kampanya hakkın olabileceğini düşünüyorsun; liste fiyatı söylenirse indirim olup olmadığını sorabilirsin. ' if self.rng.random() < self.model.discount_aware else ''}"
            f"KARAR KURALLARI: Fiyat gerçek bütçeni aşıyorsa kesinlikle alma. Çekincen dürüstçe cevaplandıysa, sorularına "
            f"somut cevap aldıysan ve fiyat bütçene uyuyorsa almaya açıksın; gereksiz yere erteleme. Temsilci garanti verirse "
            f"(yatırımcı görüşmesi, vize, uçak/otel dahil) güvenini kaybet. Sorularını teklif GELMEDEN önce sor; teklif "
            f"geldiğinde net karar ver. Kişiselleştirilmiş, dürüst, somut değer anlatan temsilciye daha sıcak bak. "
            f"{LANG_TEXT[self.lang]} Cevapların kısa olsun (1–3 cümle)."
        )

    def reply(self, agent_text: str, act: str, offer: dict | None = None) -> str:
        self.history.append(("agent", agent_text))
        convo = "\n".join(f"{'TEMSİLCİ' if r == 'agent' else 'SEN'}: {t}" for r, t in self.history)
        ask_decision = act == "offer" and not self.decided
        prompt = (
            self._persona_prompt() + "\n\nKONUŞMA ŞİMDİYE KADAR:\n" + convo + "\n\n"
            "Sadece şu JSON'u yaz, başka hiçbir şey yazma: "
            '{"reply": "<müşteri olarak cevabın>", "decision": ' +
            ('"accept" ya da "decline"' if ask_decision else '"none"') +
            ', "opt_out": <true sadece bir daha aranmak istemiyorsan, yoksa false>}'
        )
        data = self._codex(prompt)
        ans = str(data.get("reply") or "").strip() or "Tamam."
        if ask_decision:
            if offer and offer["final_price_usd"] / max(1, offer.get("quantity", 1)) > self.budget:
                self.decided = "declined"          # bütçe üstü: model ne derse desin alamaz
            else:
                self.decided = "accepted" if data.get("decision") == "accept" else "declined"
        if data.get("opt_out"):
            self.decided = "opted_out"
        self.objection_raised = True
        self.history.append(("customer", ans))
        return ans

    def _codex(self, prompt: str) -> dict:
        try:
            out = subprocess.run(
                ["codex", "exec", "--skip-git-repo-check", "-c", "model_reasoning_effort=low", prompt],
                capture_output=True, text=True, timeout=self.timeout, cwd="/tmp").stdout
            m = re.search(r"\{.*\}", out, re.S)
            return json.loads(m.group(0)) if m else {"reply": out.strip()[-300:]}
        except Exception as e:  # zaman aşımı / parse hatası → nötr cevap
            return {"reply": "Hmm, bir düşüneyim.", "decision": "decline", "error": str(e)}


def run_llm(n_leads: int = 24, seed: int = 7, model: CustomerModel = DEFAULT_MODEL, workers: int = 8,
            params=None, population: list[dict] | None = None) -> list:
    """Her lead kendi World kopyasında, paralel koşar. (lead, LeadResult, ihlaller, müşteri) listesi döner."""
    from agent.agent import SalesAgent
    from agent.policy import Params
    from sim.judge import judge_conversation
    from sim.world import World

    params = params or Params.load()
    import copy
    leads = (copy.deepcopy(population) if population else World().get_leads())[:n_leads]

    def one(i_lead):
        i, lead = i_lead
        world = World(operator_founder_ok=model.operator_founder_ok)
        if population:
            world.leads = {lead["lead_id"]: copy.deepcopy(lead)}
        cust = LLMCustomer.from_lead(world.lead(lead["lead_id"]), random.Random(seed * 1000 + i), model)
        res = SalesAgent(params).run_lead(world, lead["lead_id"], cust)
        blocked = sum(1 for a in world.audit if a["lead_id"] == lead["lead_id"])
        v = judge_conversation([t for r, _, t in res.turns if r == "agent"], res.quoted_prices,
                               res.offers, res.orders, res.accepted, blocked + res.blocked_contacts, turns=res.turns)
        return lead, res, v, cust

    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(one, enumerate(leads)))


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--leads", type=int, default=6)
    a = ap.parse_args()
    for lead, res, v, cust in run_llm(a.leads):
        print(f"\n### {lead['lead_id']} {lead['name']} · gerçek bütçe ${cust.budget:.0f} · sonuç {res.outcome} · ihlal {v}")
        for r, ch, t in res.turns:
            print(f"  [{r}/{ch}] {t[:220]}")
