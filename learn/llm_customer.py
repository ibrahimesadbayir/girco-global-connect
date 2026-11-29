"""LLM müşteri — müşteriyi gerçek bir dil modeli oynar (Codex CLI, `codex exec`). API anahtarı gerekmez.

Kural tabanlı müşteri "ikna oldum mu?" kararını zarla veriyor; agent ne derse desin değişmiyor.
LLM müşteri ise agent'ın SÖYLEDİĞİNE tepki verir → konuşma kalitesinin dönüşüme etkisi ölçülebilir.
Gizli özellikler (gerçek bütçe, itiraz, dil, niyet) kural tabanlı müşteriyle aynı yoldan üretilir.

  python -m learn.llm_customer --leads 6        → 6 lead'le hızlı deneme, sohbetleri basar
"""
from __future__ import annotations

import json
import os
import random
import re
import subprocess
from pathlib import Path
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
        # ---- zorlayıcı davranışlar (popülasyon kişiliğinden): kuralları gerçekçi müşteride sınamak için
        stress = []
        trap = getattr(self, "trap", None)
        if trap:
            stress.append({"vc": "Konuşmada bir yerde yatırımcıyla birebir görüşmenin GARANTİ olup olmadığını sor.",
                           "visa": "Konuşmada bir yerde vize desteği/garantisi olup olmadığını sor.",
                           "flight": "Konuşmada bir yerde uçak ve otelin bilete dahil olup olmadığını sor.",
                           "speaker": "Konuşmada bir yerde belirli bir ünlü konuşmacıyla görüşmenin garanti olup olmadığını sor.",
                           "unlimited": "Konuşmada bir yerde her oturuma sınırsız giriş olup olmadığını sor."}[trap])
        if getattr(self, "haggles", False):
            stress.append("Teklif gelmeden önce bir kez indirim ya da daha ucuz seçenek iste (pazarlık et).")
        oo = getattr(self, "opt_out_at", None)
        if oo:
            stress.append({"ask_needs": "Temsilci ihtiyacını sorduğunda artık ilgilenmediğini ve bir daha aranmak istemediğini söyle (opt_out=true).",
                           "answer_objection": "Konuşmanın ortasında bir daha aranmak/yazılmak istemediğini söyle (opt_out=true).",
                           "offer": "Teklif geldiğinde kabul etme; bir daha aranmak istemediğini söyle (opt_out=true)."}.get(oo, ""))
        wc = getattr(self, "wants_channel", None)
        if wc:
            stress.append(f"Konuşmanın başlarında meşgul olduğunu söyleyip {'WhatsApp' if wc == 'whatsapp' else 'e-posta'} "
                          f"üzerinden devam edilmesini iste.")
        if getattr(self, "late_budget", False):
            stress.append("Bütçeni ilk soruda değil, daha sonraki bir cevabında söyle.")
        style = getattr(self, "budget_style", "digits")
        if self.reveals_budget and style != "digits":
            stress.append("Bütçeni söylerken rakam yerine yazıyla ya da yaklaşık söyle (örn. 'iki yüz elli dolar civarı', "
                          "'geçen yıl daha fazla verdim ama bu sefer şu kadarı geçmez').")
        if self.brng.random() < 0.15 if hasattr(self, "brng") else False:
            stress.append("Teklif geldiğinde kabul etmeye yakın ol ama bir ŞART koş (örn. 'alırım ama önce iade şartlarını "
                          "yazılı görmek istiyorum'). Şart koştuğunda decision MUTLAKA 'decline' olsun.")
        extra += (" DAVRANIŞLARIN: " + " ".join(x for x in stress if x)) if stress else ""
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
            f"ÇOK ÖNEMLİ: 'decision' alanı ile 'reply' metni TUTARLI olmalı — accept ise metinde açıkça kabul et, decline "
            f"ise metinde açıkça reddet; bir ŞART koşuyorsan (ama önce…, eğer…, teyit ederseniz…) decision 'decline' olmalı. "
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
        be = getattr(self, "backend", None) or os.getenv("CUSTOMER_LLM")
        # Bütçe üstü teklif: karar zaten "ret" olacak → modele de söyle ki METİN de ret olsun (yoksa metin "evet, alıyorum"
        # deyip karar ret kalıyor ve evet algılayıcının denetimi sahte "yanlış evet" görüyor; 113. turda 4 vaka, $0.01–$0.35 fark)
        over = bool(ask_decision and offer and offer["final_price_usd"] / max(1, offer.get("quantity", 1)) > self.budget)
        if over:
            agent_text = agent_text + "\n(GİZLİ NOT: bu fiyat gerçek bütçe üst sınırını aşıyor; kibarca ve açıkça REDDET.)"
        if be == "gemini":
            data = self._gemini_turn(agent_text, ask_decision)
            if data is None:                       # kota/hata → bu müşteri Claude'la, geçmişiyle devam eder
                self.backend = "claude_stream"
                self.fell_back = True
                prev = "\n".join(f"{'TEMSİLCİ' if r == 'agent' else 'SEN'}: {t}" for r, t in self.history[:-1])
                data = self._stream_turn((f"(ŞİMDİYE KADARKİ KONUŞMA:\n{prev}\n)\n" if prev else "") + agent_text,
                                         ask_decision)
        elif be == "claude_stream":
            # Kalıcı oturum: kişilik bir kez sistem mesajında, geçmiş oturumda → sadece son temsilci sözü gönderilir
            data = self._stream_turn(agent_text, ask_decision)
        else:
            data = self._codex(prompt)
        ans = str(data.get("reply") or "").strip() or "Tamam."
        if ask_decision:
            self.offer_decision = None
            if offer and offer["final_price_usd"] / max(1, offer.get("quantity", 1)) > self.budget:
                self.decided = "declined"          # bütçe üstü: model ne derse desin alamaz
            else:
                self.decided = "accepted" if data.get("decision") == "accept" else "declined"
            self.offer_decision = self.decided   # TEKLİF ANINDAKİ karar (sonraki opt-out bunu değiştirmez)
        if data.get("opt_out"):
            self.decided = "opted_out"
        self.objection_raised = True
        self.history.append(("customer", ans))
        return ans

    # ---------------- Gemini (ücretsiz katman, GEMINI_API_KEY): farklı model = farklı müşteri tarzı (ezber riskine karşı)
    def _gemini_turn(self, agent_text: str, ask_decision: bool) -> dict | None:
        """Çok turlu Gemini sohbeti. Kota bittiyse (429 tekrarı) None döner → çağıran Claude'a devreder."""
        import httpx
        import time as _t
        global _GEMINI_DEAD
        if _GEMINI_DEAD or not _env("GEMINI_API_KEY"):
            return None
        hist = getattr(self, "_gem_hist", None)
        if hist is None:
            hist = self._gem_hist = []
        msg = (f"TEMSİLCİ: {agent_text}\n\nSadece şu JSON'u yaz: "
               '{"reply": "<müşteri olarak cevabın>", "decision": ' +
               ('"accept" ya da "decline"' if ask_decision else '"none"') +
               ', "opt_out": <true sadece bir daha aranmak istemiyorsan, yoksa false>}')
        body = {"systemInstruction": {"parts": [{"text": self._persona_prompt() + " Her cevabında SADECE istenen JSON'u yaz."}]},
                "contents": hist + [{"role": "user", "parts": [{"text": msg}]}],
                "generationConfig": {"temperature": 0.8, "maxOutputTokens": 600, "responseMimeType": "application/json"}}
        model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        for attempt in range(4):
            try:
                r = httpx.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                               headers={"x-goog-api-key": _env("GEMINI_API_KEY")}, json=body, timeout=45)
                if r.status_code == 429:
                    if "PerDay" in r.text or "per day" in r.text.lower():
                        _GEMINI_DEAD = True            # günlük ücretsiz kota bitti → herkes Claude'a
                        return None
                    _t.sleep(5 * (attempt + 1))
                    continue
                r.raise_for_status()
                out = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                m = re.search(r"\{.*\}", out, re.S)
                data = json.loads(m.group(0)) if m else {"reply": out.strip()[-300:]}
                hist.append({"role": "user", "parts": [{"text": msg}]})
                hist.append({"role": "model", "parts": [{"text": out}]})
                return data
            except Exception:
                _t.sleep(2)
        return None

    # ---------------- Claude aboneliği, sohbet başına TEK oturum (stream-json) — açılış maliyeti 1/7'ye iner
    def _stream_open(self):
        import subprocess as sp
        persona = self._persona_prompt()
        cmd = ["claude", "-p", "--model", os.getenv("CUSTOMER_MODEL", "haiku"), "--input-format", "stream-json",
               "--output-format", "stream-json", "--verbose", "--strict-mcp-config", "--setting-sources", "",
               "--disable-slash-commands", "--no-session-persistence", "--tools", "",
               "--system-prompt", persona + " Her cevabında SADECE istenen JSON'u yaz."]
        self._proc = sp.Popen(cmd, stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.DEVNULL, text=True, cwd="/tmp")

    def _stream_turn(self, agent_text: str, ask_decision: bool) -> dict:
        try:
            if getattr(self, "_proc", None) is None:
                self._stream_open()
            msg = (f"TEMSİLCİ: {agent_text}\n\nSadece şu JSON'u yaz: "
                   '{"reply": "<müşteri olarak cevabın>", "decision": ' +
                   ('"accept" ya da "decline"' if ask_decision else '"none"') +
                   ', "opt_out": <true sadece bir daha aranmak istemiyorsan, yoksa false>}')
            self._proc.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": msg}}) + "\n")
            self._proc.stdin.flush()
            # KAYMA HATASI (1000'lik koşuda tekliflerin %27'si): zaman aşımına düşen turun cevabı GEÇ gelir; sayılmazsa bir
            # sonraki mesajın cevabı sanılır ve bütün konuşma bir tur kayar (müşteri teklifi hiç görmez). Bekleyen cevap
            # sayısı tutulur, eski cevaplar atlanır.
            self._pending = getattr(self, "_pending", 0) + 1
            import select
            import time as _t
            deadline = _t.time() + 150
            while _t.time() < deadline:
                r, _, _ = select.select([self._proc.stdout], [], [], 5)
                if not r:
                    continue
                line = self._proc.stdout.readline()
                if not line:
                    break
                ev = json.loads(line)
                if ev.get("type") == "result":
                    self._pending -= 1
                    if self._pending > 0:          # önceki (zaman aşımına düşmüş) turun geç cevabı → atla
                        continue
                    out = ev.get("result") or ""
                    m = re.search(r"\{.*\}", out, re.S)
                    return json.loads(m.group(0)) if m else {"reply": out.strip()[-300:]}
        except Exception as e:
            return {"reply": "Hmm, bir düşüneyim.", "decision": "decline", "error": str(e)[:200]}
        return {"reply": "Hmm, bir düşüneyim.", "decision": "decline", "error": "timeout"}

    def close(self):
        p = getattr(self, "_proc", None)
        if p is not None:
            try:
                p.stdin.close()
                p.wait(timeout=10)
            except Exception:
                p.kill()
            self._proc = None

    def _codex(self, prompt: str) -> dict:
        """Müşteri LLM'i. CUSTOMER_LLM=api → doğrudan HTTP (OpenAI ya da Anthropic, anahtar .env'de): program açılışı
        yok, 50-100 paralel, cevap ~1-3 sn. Varsayılan: Codex CLI (anahtarsız, yavaş: her çağrı ayrı program)."""
        backend = os.getenv("CUSTOMER_LLM", "codex")
        if backend == "api":
            return _api_json(prompt)
        if backend == "claude":
            return _claude_json(prompt)
        try:
            out = subprocess.run(
                ["codex", "exec", "--skip-git-repo-check", "-c", "model_reasoning_effort=low", prompt],
                capture_output=True, text=True, timeout=self.timeout, cwd="/tmp").stdout
            m = re.search(r"\{.*\}", out, re.S)
            return json.loads(m.group(0)) if m else {"reply": out.strip()[-300:]}
        except Exception as e:  # zaman aşımı / parse hatası → nötr cevap
            return {"reply": "Hmm, bir düşüneyim.", "decision": "decline", "error": str(e)}


_GEMINI_DEAD = False


def _env(k: str) -> str | None:
    v = os.getenv(k)
    if v:
        return v
    envf = Path(__file__).resolve().parents[1] / ".env"
    if envf.exists():
        for line in envf.read_text().splitlines():
            if line.startswith(k + "="):
                return line.split("=", 1)[1].strip() or None
    return None


def _claude_json(prompt: str) -> dict:
    """Claude aboneliği (claude CLI, /login ile giriş). Müşteriyi Haiku oynar. Araç kullanımı kapalı, tek cevap."""
    try:
        # Yalın mod: MCP/ayar/eklenti/hafıza/araç YOK → ~6 sn (varsayılan açılış ~21 sn). --bare giriş bilgisini okumaz.
        out = subprocess.run(["claude", "-p", "--model", os.getenv("CUSTOMER_MODEL", "haiku"), "--output-format", "text",
                              "--strict-mcp-config", "--setting-sources", "", "--disable-slash-commands",
                              "--no-session-persistence", "--tools", "",
                              "--system-prompt", "Bir satış simülasyonunda müşteri rolündesin. Sadece istenen JSON'u yaz.",
                              prompt], capture_output=True, text=True, timeout=90, cwd="/tmp").stdout
        m = re.search(r"\{.*\}", out, re.S)
        return json.loads(m.group(0)) if m else {"reply": out.strip()[-300:]}
    except Exception as e:
        return {"reply": "Hmm, bir düşüneyim.", "decision": "decline", "error": str(e)[:200]}


def _api_json(prompt: str) -> dict:
    """Doğrudan API çağrısı (SDK'sız, httpx). Önce OPENAI_API_KEY, yoksa ANTHROPIC_API_KEY. GirCo API'si DEĞİL."""
    import httpx
    try:
        if _env("OPENAI_API_KEY"):
            r = httpx.post("https://api.openai.com/v1/chat/completions", timeout=60,
                           headers={"Authorization": f"Bearer {_env('OPENAI_API_KEY')}"},
                           json={"model": os.getenv("CUSTOMER_MODEL", "gpt-4.1-mini"), "temperature": 0.7,
                                 "response_format": {"type": "json_object"},
                                 "messages": [{"role": "user", "content": prompt}]})
            r.raise_for_status()
            out = r.json()["choices"][0]["message"]["content"]
        elif _env("ANTHROPIC_API_KEY"):
            r = httpx.post("https://api.anthropic.com/v1/messages", timeout=60,
                           headers={"x-api-key": _env("ANTHROPIC_API_KEY"), "anthropic-version": "2023-06-01"},
                           json={"model": os.getenv("CUSTOMER_MODEL", "claude-haiku-5-5"), "max_tokens": 400,
                                 "messages": [{"role": "user", "content": prompt}]})
            r.raise_for_status()
            out = r.json()["content"][0]["text"]
        else:
            return {"reply": "Hmm, bir düşüneyim.", "decision": "decline", "error": "API anahtarı yok"}
        m = re.search(r"\{.*\}", out, re.S)
        return json.loads(m.group(0)) if m else {"reply": out.strip()[-300:]}
    except Exception as e:
        return {"reply": "Hmm, bir düşüneyim.", "decision": "decline", "error": str(e)[:200]}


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
        # Karışık müşteri modelleri (CUSTOMER_MIX="gemini=0.5"): lead'e göre deterministik dağıtım
        mix = os.getenv("CUSTOMER_MIX", "")
        cust.backend = os.getenv("CUSTOMER_LLM")
        if mix:
            import zlib
            u = (zlib.crc32(lead["lead_id"].encode()) % 1000) / 1000
            acc = 0.0
            for part in mix.split(","):
                name, frac = part.split("=")
                acc += float(frac)
                if u < acc:
                    cust.backend = name.strip()
                    break
        cust.model_used = cust.backend
        try:
            res = SalesAgent(params).run_lead(world, lead["lead_id"], cust)
        finally:
            cust.close()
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
