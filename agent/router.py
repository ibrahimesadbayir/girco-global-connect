"""Master agent (yönlendirici): müşterinin ilgisini 5 seviyeye ayırır ve her seviyeye ayrı bir alt agent stratejisi verir.

Seviyeler: 1 çok ilgisiz · 2 ilgisiz · 3 orta · 4 ilgili · 5 çok ilgili.

Sınıflandırma açıklanabilir bir skordur (0–100):
  önsel   = CRM niyet skoru (varsa) ya da CRM aşaması
  sinyal  = müşterinin konuşmadaki cevapları: olumlu/heyecan, satın alma sinyali (fiyat/bütçe/indirim/kayıt/ekip),
            tereddüt/şüphe, kısa-kuru cevaplar, "ilgilenmiyorum". Ölçüm (101–107, 3.170 teklif): metin sinyali zayıf,
            ayırıcı olan CRM niyeti → önsel baskın, metin sinyali küçük düzeltme.
Skor her müşteri cevabından sonra yeniden hesaplanır → seviye konuşma içinde değişebilir (dinamik yönlendirme).

ÖNEMLİ: Alt agent'lar SADECE üslup ve strateji bakımından farklıdır (soru-cevap derinliği, proaktif kaygı sayısı,
ekip sorusu, yazıcı tonu). Kurallar (tek teklif, fiyat sadece /quotes, "hayır = son", katı evet algılayıcı, garanti
yok, izin) agent.py + guardrails'te ORTAK ve dokunulmazdır; bu modül hiçbir kuralı gevşetemez.

AGENT_ROUTER=0 → yönlendirici kapalı (eski tek agent davranışı; A/B için).
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass

LEVEL_NAMES = {1: "çok ilgisiz", 2: "ilgisiz", 3: "orta", 4: "ilgili", 5: "çok ilgili"}

_STAGE_PRIOR = {"new": 45, "contacted": 45, "interested": 60, "qualified": 64, "proposal_sent": 55,
                "not_interested": 20}

_POSITIVE = re.compile(
    r"harika|süper|çok güzel|ilgimi çek|ilginç|heyecan|kesinlikle|çok isterim|katılmak istiyorum|tam (da )?aradığım|"
    r"mükemmel|merak ediyorum|sounds (great|good|interesting|amazing)|interest(ed|ing)|excit|love to|would love|"
    r"perfect|definitely|count me|great opportunity|looking forward|keen", re.I)
_BUYING = re.compile(
    r"fiyat|ücret|ne kadar|kaç dolar|bütçe|indirim|kampanya|nasıl kayıt|kayıt ol|bilet al|ekip arkadaş|ortağım|birlikte gel|"
    r"price|cost|how much|budget|discount|register|sign up|book|my team|co-?founder|bring (my|a)", re.I)
_HESITANT = re.compile(
    r"emin değilim|bilmiyorum|pek (emin|ilgi)|şüphe|değer mi|değip değmeyeceğ|gerek var mı|meşgul|zamanım (yok|az)|"
    r"pahalı|çok yüksek|uzak|düşünmem lazım|kararsız|"
    r"not sure|unsure|skeptic|doubt|worth it|is it worth|busy|no time|expensive|too much|too pricey|far away|"
    r"hesitant|on the fence|not convinced|why would i|what'?s the point", re.I)
_NOT_INTERESTED = re.compile(r"ilgilenmiyorum|ilgimi çekmiyor|almayı düşünmüyorum|not interested|no thanks|"
                             r"i'?ll pass", re.I)


@dataclass(frozen=True)
class Strategy:
    """Bir alt agent'ın davranış ayarları. Kurallara ve fiyata dokunan hiçbir ayar YOK."""
    level: int
    qa_rounds: int          # teklif öncesi soru-cevap döngüsünün en fazla tur sayısı
    proactive_k: int        # sorulmadan cevaplanacak (oyun kitabı) kaygı sayısı; 0 = proaktif yok
    team_question: bool     # grup/ekip sorusu sorulsun mu
    tone: str               # yazıcıya verilen üslup ipucu (yazıcı kapalıysa etkisiz)


# Ayarlar 101–107. turların 3.170 teklifinden çıkarıldı (seviye × konuşma uzunluğu → satış):
#  çok ilgili/ilgili müşteri KISA konuşmada daha çok alıyor (5–6 agent turu %35–42, 7–8 tur %26–31);
#  ilgisiz müşteri ise UZUN konuşmada (4–5 tur %12–24, 7–8 tur %31–33) → kaygıları sorulmadan giderilmeli.
STRATEGIES = {
    5: Strategy(5, qa_rounds=1, proactive_k=0, team_question=True,
                tone="Müşteri çok istekli: kısa, enerjik ve net ol; gereksiz anlatımı atla."),
    4: Strategy(4, qa_rounds=2, proactive_k=1, team_question=True,
                tone="Müşteri ilgili: sıcak ol, sorularını somut cevapla, değeri bir cümleyle bağla."),
    3: Strategy(3, qa_rounds=4, proactive_k=2, team_question=True,
                tone="Müşteri kararsız: sabırlı ve güven verici ol, kaygılarını dürüstçe gider."),
    2: Strategy(2, qa_rounds=4, proactive_k=3, team_question=True,
                tone="Müşteri mesafeli: saygılı ol, baskı yapma, kaygılarını somut gerçeklerle gider."),
    1: Strategy(1, qa_rounds=4, proactive_k=3, team_question=False,
                tone="Müşteri ilgisiz: kibar ve sakin ol, zorlamadan somut faydayı ve güvenceleri anlat."),
}


def enabled() -> bool:
    return os.getenv("AGENT_ROUTER", "1") != "0"


def prior(lead: dict) -> float:
    if isinstance(lead.get("intent"), (int, float)):
        return float(lead["intent"])
    return float(_STAGE_PRIOR.get(str(lead.get("stage") or ""), 45))


def signal(replies: list[str]) -> float:
    """Müşteri cevaplarından ilgi sinyali (kabaca −40 … +30)."""
    s = 0.0
    for t in replies:
        t = t or ""
        if _NOT_INTERESTED.search(t):
            s -= 30
            continue
        s += 3 * min(2, len(_POSITIVE.findall(t)))
        s += 4 * min(1, len(_BUYING.findall(t)))      # fiyat/bütçe/kayıt/ekip konuşan müşteri daha çok alıyor
        s -= 3 * min(2, len(_HESITANT.findall(t)))
        if 0 < len(t.split()) < 6 and "?" not in t:
            s -= 6
    return max(-40.0, min(20.0, s))


def score(lead: dict, replies: list[str]) -> float:
    return max(0.0, min(100.0, prior(lead) + signal(replies)))


def level_of(sc: float) -> int:
    return 1 if sc < 25 else 2 if sc < 40 else 3 if sc < 56 else 4 if sc < 70 else 5


def classify(lead: dict, replies: list[str]) -> int:
    return level_of(score(lead, replies))


def strategy(level: int) -> Strategy:
    return STRATEGIES[level]


DEFAULT = STRATEGIES[3]
