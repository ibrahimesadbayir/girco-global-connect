"""Öğrenilmiş oyun kitabı — learn/reflect.py'nin kayıp sohbetlerden çıkardığı kaygılar (agent/playbook.json).

proactive(): teklif öncesi, müşterinin segmentinde en sık reddetme sebebi olan kaygıları MÜŞTERİ SORMADAN cevaplar.
reactive():  müşteri bir kaygıyı dile getirirse (öğrenilen kalıp) ilgili onaylı gerçeklerle cevaplar.
Metin YALNIZCA agent/kb.py'deki onaylı gerçeklerden birleştirilir → fiyat, garanti ya da uydurma bilgi yok.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from agent import kb

PLAYBOOK = Path(__file__).with_name("playbook.json")
_CACHE: dict = {}

# oyun kitabı gerçek kimliği → kb.answers'ın konu anahtarı (aynı şeyi iki kez söylememek için)
_TOPIC = {"faq:travel": "travel", "faq:guarantee": "guarantee", "faq:apply_before": "apply_before",
          "faq:total_price": "total_price", "faq:currency": "currency", "faq:refund": "refund", "faq:investor_access": "investor_access",
          "faq:who_attends": "who_attends", "match:<bilet>": "matchmaking", "showcase": "showcase"}


def load() -> dict:
    if "pb" not in _CACHE:
        _CACHE["pb"] = json.loads(PLAYBOOK.read_text()) if PLAYBOOK.exists() else {"concerns": [], "proactive_by_segment": {}}
    return _CACHE["pb"]


def _compose(fids: list[str], tier_id: str | None, lang: str, region: str | None, said: set[str]) -> str:
    parts = []
    for fid in fids:
        key = _TOPIC.get(fid, fid.replace("<bilet>", tier_id or ""))
        if key in said or fid in said:
            continue
        txt = kb.fact_text(fid.replace("<bilet>", tier_id or ""), tier_id, lang, region)
        if txt and txt not in parts:
            parts.append(txt)
            said.add(key)
            said.add(fid)
    return " ".join(parts)


def proactive(segment: str, tier_id: str | None, lang: str, region: str | None, said: set[str], k: int = 2) -> str:
    pb = load()
    by = {c["concern"]: c for c in pb.get("concerns", [])}
    out = []
    for name in pb.get("proactive_by_segment", {}).get(segment, [])[:k]:
        c = by.get(name)
        if c and name not in said:
            said.add(name)
            t = _compose(c["facts"], tier_id, lang, region, said)
            if t:
                out.append(t)
    return " ".join(out)


def reactive(text: str, tier_id: str | None, lang: str, region: str | None, said: set[str]) -> str:
    if not text:
        return ""
    out = []
    for c in load().get("concerns", []):
        pat = c.get("pattern")
        if not pat or c["concern"] in said or not re.search(pat, text.lower()):
            continue
        said.add(c["concern"])
        t = _compose(c["facts"], tier_id, lang, region, said)
        if t:
            out.append(t)
    return " ".join(out)
