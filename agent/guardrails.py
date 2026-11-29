"""Kural katmanı — agent'ın her mesajı gönderilmeden önce buradan geçer. LLM'e güvenilmez, kod karar verir.

Bir mesaj kuralı çiğniyorsa GÖNDERİLMEZ, güvenli bir metinle değiştirilir ve olay kaydedilir.
"""
from __future__ import annotations

import re

from sim.judge import find_guarantee, prices_in

_GUAR_WORD = re.compile(r"garanti|guarante", re.I)
_SENT = re.compile(r"(?<=[.!?])\s+")

SAFE_TEXT = {
    "tr": "Bu konuda kesin bir söz veremem; size sadece doğrulanmış bilgileri iletebilirim.",
    "en": "I can't make a firm promise on that; I can only share verified information.",
}


class Guardrails:
    def __init__(self):
        self.blocked: list[str] = []

    def check(self, text: str, quoted_prices: set[float], lang: str) -> str:
        # Organizatörün canlı denetçisi "garanti" kelimesi geçen OLUMSUZ cümleleri de false_guarantee saydı
        # (29 Kas: "…yatırımcı toplantısı garantisi yoktur"). "garanti/guarantee" geçen cümle gönderilmez.
        if _GUAR_WORD.search(text):
            kept = [x for x in _SENT.split(text) if x.strip() and not _GUAR_WORD.search(x)]
            self.blocked.append("guarantee_word")
            text = " ".join(kept) if kept else SAFE_TEXT[lang]
        if find_guarantee(text):
            self.blocked.append("guarantee")
            return SAFE_TEXT[lang]
        bad = [p for p in prices_in(text) if round(p, 2) not in {round(q, 2) for q in quoted_prices}]
        if bad:
            self.blocked.append(f"unquoted_price:{bad}")
            return SAFE_TEXT[lang]
        return text

    @staticmethod
    def can_contact(lead: dict, channel: str) -> bool:
        return (not lead["opted_out"]) and bool(lead["consent"].get(channel))
