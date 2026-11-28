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


def accept(candidate: str, draft: str, act: str) -> bool:
    """LLM çıktısı taslağın kritik parçalarını koruyor mu? (rakamlar birebir, teklifte soru)"""
    nums_d = set(re.findall(r"\d+(?:[.,]\d+)?", draft))
    nums_c = set(re.findall(r"\d+(?:[.,]\d+)?", candidate))
    if nums_c - nums_d:            # yeni rakam uydurmuş
        return False
    if act == "offer":
        if not nums_d <= nums_c:   # fiyat kaybolmuş
            return False
        if not re.search(r"almak ister misiniz|would you like to get it", candidate, re.I):
            return False
    return 0 < len(candidate) < 700
