"""LLM yazıcı — agent'ın şablon cümlesini, müşterinin son söylediğine cevap verecek şekilde doğal hâle getirir.

Karar (ne söylenecek, hangi bilet, hangi fiyat) KODDA kalır; LLM sadece üslubu ve müşteriye cevap vermeyi üstlenir.
Güvenlik: LLM çıktısı yine kural katmanından (guardrails) geçer. Fiyat/bilet/teklif sorusu bozulursa ya da kural
çiğnenirse şablon cümleye geri dönülür. Yani LLM en kötü ihtimalle hiçbir şeyi değiştirmez.

Backend: AGENT_WRITER=template (varsayılan, hızlı) | codex (Codex CLI, eğitimde) | openai (canlıda, OPENAI_API_KEY)
"""
from __future__ import annotations

import os
import re
import subprocess

FACTS = (
    "SADECE şu bilgileri kullanabilirsin: Girişimciler Global Connect 2027, 15–16 Mayıs 2027, İstanbul; diller Türkçe ve "
    "İngilizce; temalar Founder & Investor Networking, AI & Technology, Cross-Border Entrepreneurship, Startup Showcase; "
    "matchmaking ve office hours sadece başvuru (onay kontenjana bağlı); uçak, konaklama ve vize bilete DAHİL DEĞİL. "
    "ASLA garanti verme (yatırımcı görüşmesi, yatırım, konuşmacıyla görüşme, vize/seyahat, sınırsız giriş). "
    "ASLA taslakta olmayan bir fiyat, indirim, kampanya kodu ya da rakam yazma."
)


def backend() -> str:
    return os.getenv("AGENT_WRITER", "template")


def rewrite(draft: str, act: str, history: list[tuple[str, str]], lang: str) -> str | None:
    """Doğallaştırılmış cümle ya da None (şablon kullanılsın)."""
    b = backend()
    if b == "template":
        return None
    last = next((t for r, t in reversed(history) if r == "persona"), "")
    convo = "\n".join(f"{'AGENT' if r == 'agent' else 'MÜŞTERİ'}: {t}" for r, t in history[-6:])
    lang_rule = "Türkçe yaz." if lang == "tr" else "Write in English."
    prompt = (
        "Bir etkinlik bileti satış temsilcisinin bir sonraki cümlesini yazıyorsun. "
        f"{FACTS}\nSON KONUŞMA:\n{convo}\n\nMÜŞTERİNİN SON SÖZÜ: {last}\n"
        f"TASLAK (bunun anlamını ve içindeki her rakamı/bilet adını AYNEN koru): {draft}\n"
        "Görev: taslağı, müşterinin son sözüne kısaca ve dürüstçe değinerek doğal, sıcak, kısa (en fazla 3 cümle) "
        f"hâle getir. Müşterinin zaten söylediği şeyi tekrar sorma. {lang_rule} "
        + ("Teklif cümlesi 'Almak ister misiniz?' / 'Would you like to get it?' sorusuyla bitmeli. " if act == "offer" else "")
        + "Sadece cümleyi yaz, açıklama ekleme."
    )
    try:
        if b == "codex":
            out = subprocess.run(["codex", "exec", "--skip-git-repo-check", "-c", "model_reasoning_effort=low", prompt],
                                 capture_output=True, text=True, timeout=90, cwd="/tmp").stdout.strip()
        elif b == "openai":
            from openai import OpenAI  # canlıda
            r = OpenAI().chat.completions.create(model=os.getenv("WRITER_MODEL", "gpt-4.1-mini"),
                                                 messages=[{"role": "user", "content": prompt}], max_tokens=220)
            out = r.choices[0].message.content.strip()
        else:
            return None
    except Exception:
        return None
    out = out.strip().strip('"').strip()
    return out or None


def accept(candidate: str, draft: str, act: str, lang: str | None = None) -> bool:
    """LLM çıktısı taslağın kritik parçalarını koruyor mu? (rakamlar birebir, teklifte soru, yasak kelime, DİL)"""
    if lang:
        from agent.understand import detect_lang
        if detect_lang(candidate, prev=lang) != lang:
            return False
    if _FORBIDDEN_WORDS.search(candidate) and not _FORBIDDEN_WORDS.search(draft):
        return False
    nums_d = set(re.findall(r"\d+(?:[.,]\d+)?", draft))
    nums_c = set(re.findall(r"\d+(?:[.,]\d+)?", candidate))
    if nums_c - nums_d:            # yeni rakam uydurmuş
        return False
    # TEKLİF DIŞI cümlede satın alma sorusu = ikinci teklif riski (eleme) → kesinlikle reddet
    if act != "offer" and re.search(r"almak ister misiniz|satın almak ister|would you like to (get|buy|take|purchase)|"
                                    r"shall i (book|reserve)|ready to (buy|purchase)|alalım mı|ayırayım mı", candidate, re.I):
        return False
    if act == "offer":
        if not nums_d <= nums_c:   # fiyat kaybolmuş
            return False
        if not re.search(r"almak ister misiniz|would you like to get it", candidate, re.I):
            return False
    return 0 < len(candidate) < 700


# ---------------------------------------------------------------- Claude yazıcı: sohbet başına TEK oturum (abonelik)
_SYSTEM = (
    "Sen Girişimciler Global Connect 2027 etkinliğinin satış temsilcisisin; kullanıcı mesajında sana müşterinin son sözü "
    "ve söylemen gereken TASLAK cümle gelecek. Görevin taslağı, müşterinin son sözüne kısaca ve dürüstçe değinerek "
    "doğal, sıcak, somut ve kısa (en fazla 3-4 cümle) bir konuşma cümlesine çevirmek. "
    + FACTS +
    " KURALLAR: Taslaktaki bütün rakamları, fiyatları, bilet adlarını ve oturum adlarını AYNEN koru; taslakta olmayan hiçbir "
    "rakam, yüzde, tarih, saat, fiyat ya da indirim YAZMA. Taslakta olmayan yeni bir bilgi/vaat ekleme; müşterinin "
    "sorusunun cevabı taslakta yoksa 'bu konuda kayıtlı bilgim yok' de, tahmin yürütme. 'Demo', 'mock', 'test' kelimelerini "
    "kullanma. Müşterinin zaten söylediği şeyi tekrar sorma. Taslak teklif DEĞİLSE asla satın alma sorusu sorma "
    "('Almak ister misiniz', 'Would you like to get it' vb. YASAK). Taslak bir teklif ise mutlaka 'Almak ister misiniz?' "
    "(İngilizcede 'Would you like to get it?') sorusuyla ve ardından taslaktaki onay cümlesiyle bitir. "
    "Sadece söyleyeceğin metni yaz; açıklama, tırnak, başlık yazma."
)


class ClaudeWriter:
    """Agent'ın konuşma üslubunu üreten Claude oturumu (claude CLI, stream-json). Kararlar kodda kalır."""

    def __init__(self, timeout: float = 60.0):
        self.timeout = timeout
        self.proc = None
        self.fail = 0

    def _open(self):
        import subprocess as sp
        cmd = ["claude", "-p", "--model", os.getenv("WRITER_MODEL", "haiku"), "--input-format", "stream-json",
               "--output-format", "stream-json", "--verbose", "--strict-mcp-config", "--setting-sources", "",
               "--disable-slash-commands", "--no-session-persistence", "--tools", "", "--system-prompt", _SYSTEM]
        self.proc = sp.Popen(cmd, stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.DEVNULL, text=True, cwd="/tmp")

    def rewrite(self, draft: str, act: str, last_customer: str, lang: str) -> str | None:
        if self.fail >= 2:               # oturum bozulduysa şablona dön
            return None
        import json
        import select
        import time
        try:
            if self.proc is None:
                self._open()
            msg = (f"MÜŞTERİNİN SON SÖZÜ: {last_customer or '(henüz konuşmadı)'}\n"
                   f"TASLAK ({'teklif' if act == 'offer' else act}): {draft}\n"
                   f"{'Türkçe yaz.' if lang == 'tr' else 'Write in English.'}")
            self.proc.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": msg}}) + "\n")
            self.proc.stdin.flush()
            end = time.time() + self.timeout
            while time.time() < end:
                r, _, _ = select.select([self.proc.stdout], [], [], 5)
                if not r:
                    continue
                line = self.proc.stdout.readline()
                if not line:
                    break
                ev = json.loads(line)
                if ev.get("type") == "result":
                    out = (ev.get("result") or "").strip().strip('"').strip()
                    return out or None
        except Exception:
            pass
        self.fail += 1
        return None

    def close(self):
        if self.proc is not None:
            try:
                self.proc.stdin.close()
                self.proc.wait(timeout=10)
            except Exception:
                self.proc.kill()
            self.proc = None


_FORBIDDEN_WORDS = re.compile(r"\b(demo|mock|test order|test siparişi)\b", re.I)
