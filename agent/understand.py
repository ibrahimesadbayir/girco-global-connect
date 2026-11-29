"""Müşteri metnini anlama — deterministik, LLM'siz, dışa bağımlılıksız.

    parse_budget(text)            -> float | None   bilete ayrılabilecek ÜST sınır (rakam/yazı/aralık/tuzak sayı)
    detect_lang(text, prev="tr")  -> "tr" | "en"    baskın dil (kararsızsa prev)
    channel_request(text)         -> "whatsapp" | "email" | None   kanal değiştirme isteği
    role_hint(text)               -> "founder" | "investor" | "operator" | "student" | None

Tasarım ilkesi: emin olmadığında None / prev döner. Yanlış bütçe (fazla yüksek) teklif reddine, yanlış dil
kalite cezasına yol açar; "bilmiyorum" ise agent'ın soru sormasına — en ucuz hata budur.
"""
from __future__ import annotations

import re

__all__ = ["parse_budget", "detect_lang", "channel_request", "role_hint"]


def _lower(text: str) -> str:
    # Python'da "İ".lower() → "i̇" (birleşik nokta) olur; önce elle düzelt.
    return (text or "").replace("İ", "i").lower()


# =============================================================================== yazıyla sayılar
_EN_UNITS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
             "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
             "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19}
_EN_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fourty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
            "eighty": 80, "ninety": 90}
_TR_UNITS = {"bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9}
_TR_TENS = {"on": 10, "yirmi": 20, "otuz": 30, "kırk": 40, "elli": 50, "altmış": 60, "yetmiş": 70, "seksen": 80,
            "doksan": 90}
_EN_WORDS_RX = "|".join(sorted(list(_EN_UNITS) + list(_EN_TENS) + ["hundred", "thousand", "a"], key=len, reverse=True))
_TR_WORDS_RX = "|".join(sorted(list(_TR_UNITS) + list(_TR_TENS) + ["yüz", "bin"], key=len, reverse=True))
# "two hundred and fifty", "twenty-five", "a hundred" / "iki yüz elli", "bin iki yüz"
_EN_SEQ = re.compile(rf"\b(?:{_EN_WORDS_RX})(?:(?:\s+and\s+|[\s-]+)(?:{_EN_WORDS_RX}))*\b")
_TR_SEQ = re.compile(rf"(?<![\wçğıöşü])(?:{_TR_WORDS_RX})(?:\s+(?:{_TR_WORDS_RX}))*(?![\wçğıöşü])")


def _en_value(words: list[str]) -> int | None:
    total, cur, seen = 0, 0, False
    for w in words:
        if w == "a":
            cur = cur or 1  # "a hundred"
            continue
        if w in _EN_UNITS:
            cur += _EN_UNITS[w]
        elif w in _EN_TENS:
            cur += _EN_TENS[w]
        elif w == "hundred":
            cur = (cur or 1) * 100
        elif w == "thousand":
            total += (cur or 1) * 1000
            cur = 0
        seen = seen or w != "a"
    return total + cur if seen else None


def _tr_value(words: list[str]) -> int:
    total, cur = 0, 0
    for w in words:
        if w in _TR_UNITS:
            cur += _TR_UNITS[w]
        elif w in _TR_TENS:
            cur += _TR_TENS[w]
        elif w == "yüz":
            cur = (cur or 1) * 100
        elif w == "bin":
            total += (cur or 1) * 1000
            cur = 0
    return total + cur


def _words_to_digits(low: str) -> str:
    """Yazıyla sayıları rakama çevirir. Tek başına "a"/"bir"/"on" gibi belirsiz kelimeler dokunulmadan kalır."""
    def en_sub(m: re.Match) -> str:
        words = [w for w in re.split(r"[\s-]+", m.group(0)) if w and w != "and"]
        if words == ["a"] or (len(words) == 1 and words[0] in ("one",)):
            return m.group(0)
        # baştaki "a" yalnızca "a hundred/thousand" ise sayıya dahil
        if words[0] == "a" and (len(words) < 2 or words[1] not in ("hundred", "thousand")):
            rest = m.group(0)[1:]
            return "a" + _EN_SEQ.sub(en_sub, rest)
        v = _en_value(words)
        return str(v) if v is not None else m.group(0)

    def tr_sub(m: re.Match) -> str:
        words = m.group(0).split()
        if len(words) == 1 and words[0] in ("bir", "on", "altı", "yüz"):
            if words[0] == "yüz" and re.match(r"\s*(?:dolar|dollar|\$|usd)", m.string[m.end():]):
                return "100"  # "yüz dolar"
            return m.group(0)  # "bir etkinlik", "on whatsapp", "200'ün altı", "yüz yüze"
        if words[0] == "bir" and words[1:2] not in (["yüz"], ["bin"]):
            return "bir " + _TR_SEQ.sub(tr_sub, m.group(0)[4:])
        return str(_tr_value(words))

    return _TR_SEQ.sub(tr_sub, _EN_SEQ.sub(en_sub, low))


# =============================================================================== bütçe
_CUR_BEFORE = r"(?:\$|usd|us\$|€|eur)"
_CUR_AFTER = r"(?:\$|usd|dolar[a-zçğıöşü]*|dollars?|bucks|€|euros?)"
_NUM = r"(?:\d{1,3}(?:[.,]\d{3})+|\d+(?:[.,]\d{1,2})?)"
_NUM_RX = re.compile(
    rf"(?P<pre>{_CUR_BEFORE}\s*)?(?P<n>{_NUM})(?P<k>k\b)?(?P<post>\s*'?\s*{_CUR_AFTER})?", re.I)
_RANGE_RX = re.compile(
    rf"(?:between\s+)?{_CUR_BEFORE}?\s*(?P<a>{_NUM})\s*{_CUR_AFTER}?\s*(?:-|–|—|to|and|ile|ila|veya)\s*"
    rf"{_CUR_BEFORE}?\s*(?P<b>{_NUM})", re.I)
_MONTHS = (r"(?:ocak|şubat|mart|nisan|mayıs|mayis|haziran|temmuz|ağustos|agustos|eylül|eylul|ekim|kasım|kasim|aralık|aralik"
           r"|january|february|march|april|may|june|july|august|september|october|november|december"
           r"|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)")
_UNIT_AFTER = re.compile(
    r"^\s*'?(?:[a-zçğıöşü]{0,4})?\s*(?:kişi|kisi|people|persons?|pax|tickets?|bilet|adet|attendees|guests|misafir"
    r"|gün|gun|days?|nights?|gece|saat|hours?|hrs?|dakika|minutes?|mins?|yıl|yil|years?|yaş|yas|ay\b|months?"
    r"|hafta|weeks?|sessions?|oturum|th\b|st\b|nd\b|rd\b|pm\b|am\b|x\b|%|percent|yüzde|employees|çalışan"
    r"|founders?|kurucu|startups?|şirket|companies|countries|ülke|members?|üye)", re.I)
_UNIT_BEFORE = re.compile(r"(?:team\s+of|saat|at|%|yüzde|lead_|no\.?|#|top|over\s+the\s+last|son)\s*$", re.I)
_CAP = re.compile(
    r"\b(?:en\s+fazla|en\s+çok|max(?:imum)?|maks(?:imum)?|tops|at\s+most|up\s+to|no\s+more\s+than|not\s+more\s+than"
    r"|this\s+time|this\s+year|bu\s+sefer|bu\s+kez|bu\s+yıl|bu\s+sene|limit(?:im)?|geçmez|geçemez|geçmesin"
    r"|aşmaz|aşamaz|daha\s+fazla(?:sı)?\s+(?:olmaz|zor)|won'?t\s+go\s+over|can'?t\s+go\s+(?:over|above|beyond)"
    r"|under|below|altında|ayırabilirim|harcayabilirim|verebilirim|can\s+(?:do|spend|pay|afford)"
    r"|budget|bütçe\w*|afford)\b", re.I)
_CONTRAST = re.compile(r"\b(?:ama|fakat|ancak|lakin|but|however|though|yet)\b", re.I)
_PAST = re.compile(
    r"\b(?:geçen\s+(?:yıl|sene|sefer|ay|hafta)|last\s+(?:year|time|month|week)|previously|daha\s+önce|önceden"
    r"|eskiden|verdim|ödedim|harcadım|paid|spent|used\s+to)\b", re.I)
# Müşterinin bize söylediği bilet fiyatı/indirim (bütçe değil): "arkadaşım 150 dolara almış", "friend got it for $150"
_THIRD = re.compile(r"\b(?:arkadaşım|friend|colleague|meslektaşım)\b", re.I)
# "$289 pahalı geldi" / "too expensive": söylenen sayı sınırın ÜSTÜNDE — bütçe değil
_TOO_HIGH = re.compile(r"\b(?:pahalı|pahali|pricey|too\s+(?:much|expensive|high)|çok\s+fazla|fazla\s+geldi|yüksek\s+geldi"
                       r"|out\s+of\s+my\s+(?:budget|range)|bütçemi\s+aşıyor)\b", re.I)
_CLAUSE_SPLIT = re.compile(r"[.;!?\n]+|\s*,?\s*\b(?:ama|fakat|ancak|lakin|but|however)\b", re.I)


def _to_float(s: str) -> float:
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", s):
        return float(re.sub(r"[.,]", "", s))
    return float(s.replace(",", "."))


def _clause_bounds(text: str) -> list[tuple[int, int, bool]]:
    """(başlangıç, bitiş, karşıtlıkla mı başlıyor) — cümle/karşıtlık bağlacıyla bölünmüş yan cümleler."""
    out, start, contrast = [], 0, False
    for m in _CLAUSE_SPLIT.finditer(text):
        out.append((start, m.start(), contrast))
        start, contrast = m.start(), bool(_CONTRAST.search(m.group(0)))
    out.append((start, len(text), contrast))
    return out


def parse_budget(text: str) -> float | None:
    """Müşteri metninden bilete ayırabileceği ÜST sınırı çıkarır; bulamazsa None.

    Eski harcama ("geçen yıl 450 verdim"), yıl/tarih/saat/kişi sayısı/yüzde elenir; birden fazla aday kalırsa
    sınır işareti (en fazla / max / tops / geçmez / bu sefer / but …) taşıyan yan cümledeki seçilir."""
    if not text:
        return None
    low = _words_to_digits(_lower(text))
    low = re.sub(r"\b1\s*:\s*1\b|\b\d{1,2}[:.]\d{2}\b(?!\s*(?:\$|usd|dolar|dollar))", " ", low)  # 1:1, saat 14:00
    low = re.sub(r"%\s*\d+|\d+\s*%|yüzde\s*\d+|\d+\s*percent", " ", low)
    clauses = _clause_bounds(low)
    # Mesajın tamamı bir sayı/aralıksa ("two hundred fifty", "220-270") bütçe cevabıdır.
    only_number = bool(re.fullmatch(rf"[\s$€.,!'~≈-]*(?:{_CUR_BEFORE}|about|around|yaklaşık|civarı)?[\s$€]*{_NUM}"
                                    rf"(?:\s*(?:-|–|—|to)\s*[$€]?\s*{_NUM})?\s*(?:{_CUR_AFTER}|civarı|gibi)?[\s.!~]*", low))

    cands: list[tuple[float, float, int]] = []  # (skor, değer, konum)
    taken: list[tuple[int, int]] = []

    def clause_of(pos: int) -> tuple[str, bool]:
        for s, e, c in clauses:
            if s <= pos < e or (pos == e == len(low)):
                return low[s:e], c
        return low, False

    def score(pos: int, end: int, has_cur: bool, value: float, is_range: bool) -> float | None:
        clause, contrast = clause_of(pos)
        if re.search(rf"^\s*-?\s*{_MONTHS}\b", low[end:end + 12]) or re.search(rf"\b{_MONTHS}\s*$", low[max(0, pos - 10):pos]):
            return None  # tarih: "15 Mayıs", "May 15"
        if not has_cur and (_UNIT_AFTER.search(low[end:end + 16]) or _UNIT_BEFORE.search(low[max(0, pos - 16):pos])):
            return None
        if not has_cur and 1900 <= value <= 2100 and float(value).is_integer():
            return None  # yıl
        lo_ok = 5 if has_cur else 20
        if not (lo_ok <= value <= 100000):
            return None
        cap, past = bool(_CAP.search(clause)), bool(_PAST.search(clause))
        if not has_cur and not cap and not is_range and not only_number:
            return None  # çıplak sayı: bütçe bağlamı yoksa kişi/adet/kod olabilir
        if not has_cur and is_range and not cap and not only_number and not re.search(r"dolar|dollar|\$|usd|arası|between", clause):
            return None
        s = 1.0 + (2 if has_cur else 0) + (4 if cap else 0) + (2 if contrast else 0) + (1 if is_range else 0)
        if past:
            s -= 8
        if _THIRD.search(clause):
            s -= 4
        if _TOO_HIGH.search(clause):
            s -= 8
        return s

    for m in _RANGE_RX.finditer(low):
        a, b = _to_float(m.group("a")), _to_float(m.group("b"))
        if not (a < b <= a * 4):
            continue
        tail_cur = re.match(rf"\s*'?\s*{_CUR_AFTER}", low[m.end():m.end() + 12])
        has_cur = bool(re.search(r"\$|usd|€|dolar|dollar", m.group(0)) or tail_cur)
        if not has_cur and 1900 <= a <= 2100:
            continue
        sc = score(m.start(), m.end(), has_cur, b, True)
        taken.append((m.start(), m.end()))
        if sc is not None:
            cands.append((sc, b, m.start("b")))

    for m in _NUM_RX.finditer(low):
        if any(s <= m.start("n") < e for s, e in taken):
            continue
        raw = m.group("n")
        if len(re.sub(r"\D", "", raw)) > 6:
            continue  # telefon vb.
        v = _to_float(raw) * (1000 if m.group("k") else 1)
        has_cur = bool(m.group("pre") or m.group("post"))
        prev_ch = low[m.start("n") - 1] if m.start("n") > 0 else " "
        if prev_ch.isalpha() or prev_ch == "_":
            continue  # "lead_004", "ab12"
        sc = score(m.start("n"), m.end(), has_cur, v, False)
        if sc is not None:
            cands.append((sc, v, m.start("n")))

    if not cands:
        return None
    best = max(cands, key=lambda c: (c[0], c[2]))  # eşitlikte metinde sonra geleni (güncel olan) al
    if best[0] <= 0:
        return None  # yalnızca eski harcama / üçüncü kişi fiyatı var
    return float(best[1])


# =============================================================================== dil
_TR_CHARS = re.compile(r"[çğıöşüÇĞİÖŞÜ]")  # re.I YOK: re.I altında 'ı' ile 'i' eşleşir
_TR_WORDS = {
    "merhaba", "selam", "evet", "hayır", "hayir", "tamam", "peki", "bilet", "bilete", "biletin", "bütçe", "butce", "dolar",
    "ve", "veya", "ya", "bir", "bu", "şu", "su", "o", "için", "icin", "ben", "sen", "biz", "siz", "mi", "mı", "mu", "mü",
    "var", "yok", "ama", "fakat", "ancak", "çok", "cok", "ne", "nasıl", "nasil", "neden", "niye", "olur", "olmaz", "lütfen",
    "lutfen", "teşekkürler", "tesekkurler", "teşekkür", "sağol", "sagol", "şimdi", "simdi", "sonra", "önce", "once",
    "daha", "en", "fazla", "kadar", "gibi", "ile", "de", "da", "ki", "misiniz", "musunuz", "misin", "musun", "miyim",
    "istiyorum", "almak", "dahil", "değil", "degil", "anladım", "anladim", "kurucuyum", "civarı", "civari", "arası",
    "arasi", "bana", "beni", "benim", "biraz", "indirim", "ucuz", "ucuzu", "pahalı", "pahali", "arada", "yapabilir",
    "sizin", "hangi", "uygun", "emin", "olsun", "buyurun", "abi", "hocam", "bey", "hanım", "yani", "zaten", "hemen",
    "sadece", "bilgi", "alayım", "alayim", "etkinlik", "etkinlikte", "neler", "herkese", "iyi", "günler", "gunler",
    "akşamlar", "aksamlar", "kolay", "gelsin", "tabii", "tabi", "olabilir", "belki", "ister", "isterim", "yazın",
    "yazin", "atın", "atin", "bakarım", "bakarim", "düşünüyorum", "dusunuyorum", "gerçekten", "gercekten", "kim",
    "nerede", "nereden", "neresi", "kaç", "kac", "para", "fiyat", "fiyatı", "fiyati", "ücret", "ucret", "şey", "sey",
    "galiba", "aslında", "aslinda", "hiç", "hic", "her", "hep", "artık", "artik", "hala", "hâlâ", "bence", "sanırım",
    "sanirim", "olarak", "üzerinden", "uzerinden", "toplantıdayım", "konuşamıyorum", "müsaitim", "musaitim",
}
_EN_WORDS = {
    "the", "and", "is", "are", "was", "were", "i", "i'm", "im", "i've", "i'd", "i'll", "my", "you", "your", "you're",
    "it", "it's", "to", "for", "of", "a", "an", "ticket", "tickets", "budget", "please", "thanks", "thank", "yes", "no",
    "would", "can", "could", "should", "what", "which", "how", "why", "when", "where", "who", "sure", "hi", "hello",
    "hey", "but", "not", "don't", "dont", "can't", "won't", "with", "that", "this", "these", "those", "go", "ahead",
    "get", "got", "will", "be", "been", "do", "does", "did", "me", "we", "our", "us", "in", "on", "at", "about", "max",
    "up", "anything", "something", "cheaper", "included", "have", "has", "had", "few", "minutes", "time", "fit",
    "worth", "flight", "hotel", "if", "so", "or", "there", "here", "any", "some", "just", "really", "very", "much",
    "more", "than", "then", "also", "too", "by", "way", "from", "into", "as", "like", "know", "think", "want", "need",
    "send", "text", "email", "call", "calling", "talk", "right", "now", "later", "maybe", "good", "great", "fine",
    "interested", "attend", "person", "online", "event", "conference", "dollars", "price", "discount", "spend",
    "afford", "around", "between", "tops", "last", "year", "paid", "founder", "investor", "student", "based",
    "guarantee", "guaranteed", "access", "meeting", "meetings", "they", "them", "their", "he", "she", "his", "her",
    "all", "only", "still", "already", "over", "out", "off", "let", "let's", "it'll", "that's", "what's", "honestly",
    "actually", "mainly", "same", "networking", "instead", "of", "go", "going", "come", "coming", "see", "sounds",
}
_NEUTRAL = {"ok", "okay", "hmm", "hm", "super", "süper", "bravo", "merci", "whatsapp", "istanbul", "pass", "community",
            "founder", "ticket", "meeting", "startup", "email", "mail", "online", "network", "networking"}
_EN_APOS = re.compile(r"'(?:s|t|m|re|ll|ve|d)$")
_TR_SUFFIX_STRONG = re.compile(r"(?:misiniz|musunuz|mısınız|müsünüz|abilir|ebilir|iyor|ıyor|uyor|üyor|yorum|yoruz"
                               r"|iyorsunuz|uyorsunuz|madım|medim|mıyım|miyim)$")
_TR_SUFFIX = re.compile(r"(?:ıyım|iyim|uyum|üyüm|sınız|siniz|ları|leri|lar|ler|dır|dir|tır|tir|den|dan)$")
_TOKEN = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşü']+")


def _votes(text: str) -> tuple[float, float]:
    tr = en = 0.0
    for tok in _TOKEN.findall(text or ""):
        low = _lower(tok).strip("'")
        if not low:
            continue
        base, _, suf = low.partition("'")
        if suf and not _EN_APOS.search("'" + suf):
            tr += 1  # "founder'ım", "WhatsApp'tan", "meeting'deyim": Türkçe ek → Türkçe kelime
            continue
        if low in _NEUTRAL or base in _NEUTRAL and not suf:
            continue
        if _TR_CHARS.search(tok) or low in _TR_WORDS:
            tr += 1
        elif low in _EN_WORDS or (suf and base in _EN_WORDS):
            en += 1
        elif len(low) > 5 and _TR_SUFFIX_STRONG.search(low):
            tr += 1  # "yapabilir", "geliyorum", "ilgilenmiyorum" (Türkçe harfsiz)
        elif len(low) > 5 and _TR_SUFFIX.search(low) and not re.search(r"(?:ers|ing|tion|ness|ment|dden|lden|rden|oden|ldan)$", low):
            tr += 0.5  # "listeden", "bakarlar" — zayıf oy
    return tr, en


def detect_lang(text: str, prev: str = "tr") -> str:
    """Baskın dil: "tr" | "en". Kelime oylaması; Türkçe harf / Türkçe ek / yaygın TR kelime TR oy alır.
    İngilizce cümledeki tek "Teşekkürler" dili değiştirmez (oy sayısı az kalır). Eşitlik/boş → prev."""
    tr, en = _votes(text)
    if tr == en:
        return prev if prev in ("tr", "en") else "tr"
    return "tr" if tr > en else "en"


# =============================================================================== kanal isteği
_WA = r"(?:whats\s?app|wp|wa\b|whatsap)"
_MAIL = r"(?:e-?posta|e-?mail|\bmail)"
_REQ_WA = re.compile(
    rf"{_WA}\s*'?\s*(?:tan|dan|ten|den)\b|{_WA}\s+(?:üzerinden|uzerinden|ile|la|le)\b"
    rf"|(?:on|via|over|through|by)\s+{_WA}|{_WA}\s+(?:me|edin|eder\s+misiniz|atın|atin|yazın|yazin|please)\b"
    rf"|(?:text|message|msg|ping|write|reach|contact|send)\s+(?:me|us)?\s*(?:a\s+message\s+)?(?:on|via|over|through|by)?\s*{_WA}"
    rf"|\btext\s+me\b|\bsms\b|mesaj(?:la)?\s+(?:atın|atin|atar|atabilir|yazın|yazın|gönderin|gonderin|gönderir|olarak)"
    rf"|\bmesajdan\b", re.I)
_REQ_MAIL = re.compile(
    rf"{_MAIL}\s*'?\s*(?:den|dan|ten|tan|le|la|yle|yla)\b|{_MAIL}\s+(?:ile|üzerinden|uzerinden|yoluyla|olarak)\b"
    rf"|{_MAIL}\s+(?:atın|atin|atar|atabilir|atarsanız|gönderin|gonderin|gönderir|gonderir|yazın|yazin|at\b|me\b|instead\b|please\b)"
    rf"|(?:send|drop|shoot|write)\s+(?:me|us)\s+(?:an?\s+)?(?:e-?mail|mail|line)|(?:by|via|over|through|per)\s+e-?mail"
    rf"|\be-?mail\s+(?:me|us)\b|(?:send|write)\s+(?:it|that|this|them|the\s+details|details)\s+(?:to\s+me\s+)?(?:by|via|over)\s+e-?mail"
    rf"|bana\s+{_MAIL}", re.I)


_NEG_BEFORE = re.compile(r"(?:don'?t|do\s+not|never|no\s+longer|stop|not|rather\s+not)\s+(?:\w+\s+){0,2}$", re.I)
_NEG_AFTER = re.compile(r"^\W*(?:\w+\s+)?(?:\w*(?:yazmay|atmay|göndermey|gondermey|ulaşmay|ulasmay|aramay)"
                        r"|istemiyorum|kullanmıyorum|kullanmiyorum|yok\b|değil|degil)", re.I)


def _negated(low: str, start: int, end: int) -> bool:
    return bool(_NEG_BEFORE.search(low[max(0, start - 24):start]) or _NEG_AFTER.search(low[end:end + 24]))


def channel_request(text: str) -> str | None:
    """Müşteri yazılı kanala geçmek istiyorsa "whatsapp" | "email"; değilse None.
    Kanal-özel opt-out ("WhatsApp'tan yazmayın", "don't email me") istek SAYILMAZ."""
    if not text:
        return None
    low = _lower(text).replace("’", "'").replace("‘", "'")   # canlı personalar kıvrık kesme işareti kullanıyor
    hits: list[tuple[int, str]] = []
    for kind, rx in (("whatsapp", _REQ_WA), ("email", _REQ_MAIL)):
        for m in rx.finditer(low):
            if not _negated(low, m.start(), m.end()):
                hits.append((m.start(), kind))
                break
    if not hits:
        return None
    return min(hits)[1]


# =============================================================================== rol
_NOT_SELF = r"(?!\s*(?:pass|bilet|ticket|biletine|bileti|indirim|discount|kampanya|campaign|fiyat|price|tier|paket))"
_ROLE_RX = {
    "founder": re.compile(
        rf"\b(?:co-?)?founder(?!s\b|'?(?:lar|ler))(?:'?\w*)?{_NOT_SELF}|kurucu(?!lar)\w*{_NOT_SELF}|kurucu\s+ortağ\w*"
        r"|girişimciyim|girisimciyim|girişimci\s+olarak|\bstartup'?(?:ım|im|umuz|ımız)\b|\bmy\s+(?:own\s+)?(?:startup|company)\b"
        r"|\bour\s+startup\b|\b(?:run|running|building|started|founded|own)\s+(?:a|my)\s+(?:startup|company)\b"
        r"|\bceo\b|şirketimi\s+kurdum|startup\s+kurdum", re.I),
    "investor": re.compile(
        rf"yatırımcı(?:yım|yim|ım|yız|\s+olarak)|(?:melek|angel)\s+(?:yatırımcı|investor)\w*|\binvestor'\w+"
        rf"|\b(?:i'?m|i\s+am|as|ben)\s+(?:an?\s+)?(?:angel\s+|early[- ]stage\s+|active\s+)?investor(?!s)\b"
        r"|\bvc'?(?:yim|yiz)\b|\b(?:i|we)\s+invest\b|yatırım\s+yapıyorum|\b(?:i|we)\s+(?:run|manage)\s+a\s+(?:fund|vc)"
        r"|\bour\s+fund\b|fonumuz|fon\s+yönet\w*|family\s+office|\bi'?m\s+a\s+vc\b", re.I),
    "student": re.compile(
        rf"öğrenci(?!ler|lere|lerle)\w*{_NOT_SELF}|ogrenci(?!ler)\w*{_NOT_SELF}|\bstudent(?!s)(?:'\w+)?{_NOT_SELF}"
        r"|yüksek\s+lisans|doktora|\bphd\b|\bmaster'?s?\b(?=.*\b(?:student|öğrenci|program|degree|yapıyorum|okuyorum))"
        r"|üniversitede\s+okuyorum|\bi\s+study\b|\bstudying\b|\bundergrad", re.I),
    "operator": re.compile(
        r"\b(?:product|ürün)\s+(?:manager|tarafında|tarafindayim|tarafındayım|side|team|lead|owner|yöneticisi|müdürü)\b"
        r"|\bi\s+work\s+(?:in|at|for|as)\b|\bworking\s+(?:at|for)\b|çalışıyorum|calisiyorum|çalışanıyım"
        r"|\b(?:software\s+)?engineer\b|mühendis\w*|\bdeveloper\b|yazılımcı\w*|\bdesigner\b|tasarımcı\w*"
        r"|\bhead\s+of\b|\b(?:marketing|operations|growth|sales)\s+(?:manager|lead|director)\b|\bpm\s+at\b"
        r"|\bemployee\b|\boperator\b|tarafındayım|tarafındayim", re.I),
}
_NEG_ROLE_BEFORE = re.compile(r"(?:not|n't|never|no\s+longer|artık|eskiden|used\s+to\s+be|former|ex-?)\s+(?:an?\s+)?(?:\w+\s+)?$", re.I)
_NEG_ROLE_AFTER = re.compile(r"^\w*\s*(?:değil|degil)", re.I)


def role_hint(text: str) -> str | None:
    """Müşterinin KENDİSİ için söylediği rol: founder | investor | operator | student | None.
    "Yatırımcılarla görüşmek istiyorum", "Founder Pass ne kadar?", "I'm not an investor" rol SAYILMAZ.
    Birden fazla rol varsa operatör en düşük önceliklidir; kalanlardan metinde ilk geçen seçilir."""
    if not text:
        return None
    low = _lower(text)
    found: list[tuple[int, str]] = []
    for role, rx in _ROLE_RX.items():
        for m in rx.finditer(low):
            before = low[max(0, m.start() - 24):m.start()]
            after = low[m.end():m.end() + 12]
            if _NEG_ROLE_BEFORE.search(before) or _NEG_ROLE_AFTER.search(after):
                continue
            found.append((m.start(), role))
            break
    if not found:
        return None
    strong = [f for f in found if f[1] != "operator"]
    return min(strong or found)[1]


# ---------------------------------------------------------------- grup / ekip büyüklüğü
_NUM_WORDS = {"iki": 2, "two": 2, "üç": 3, "uc": 3, "three": 3, "dört": 4, "dort": 4, "four": 4, "beş": 5, "five": 5,
              "altı": 6, "six": 6}
_SOLO = re.compile(r"sadece ben|yalnız(ca)? ben|tek başıma|yalnız geleceğim|just me|only me|myself only|by myself|solo|"
                   r"alone|on my own|hayır\b|\bno\b", re.I)
_PAIR = re.compile(r"(kurucu ortağım|co-?founder|ortağım|partnerim|ekip arkadaşım)(la|le|ımla|imle| and i| ile| da| de)\b|"
                   r"\b(my co-?founder|my partner|my teammate) and i\b|\bwith my (co-?founder|partner|teammate)\b", re.I)


def party_size(text: str) -> int | None:
    """'kurucu ortağımla iki kişiyiz' → 2, 'three of us' → 3, 'sadece ben' → 1. Bulamazsa None. Üst sınır 10."""
    if not text:
        return None
    low = text.lower()
    if _SOLO.search(low) and not re.search(r"\d\s*(kişi|people|of us)|(iki|üç|dört|two|three|four)\s*(kişi|of us)", low):
        return 1
    m = re.search(r"\b(\d{1,2}|iki|üç|dört|beş|two|three|four|five)\s+(\w+\s+)?(pass(es)?|bilet|tickets?|seats?)\b", low)
    if m:
        v = m.group(1)
        return max(1, min(10, int(v) if v.isdigit() else _NUM_WORDS.get(v, 1)))
    m = re.search(r"(\d{1,2})\s*(kişi|kisi|people|of us|persons?|seats?|bilet|tickets?)", low)
    if m:
        return max(1, min(10, int(m.group(1))))
    for w, n in _NUM_WORDS.items():
        if re.search(rf"\b{w}\s*(kişi|kisi|of us|people|kişilik|bilet|tickets?)", low) or re.search(rf"team of {w}", low):
            return n
    if _PAIR.search(low) and not _SOLO.search(low):
        return 2
    if _SOLO.search(low):
        return 1
    return None


# ---------------------------------------------------------------- teklife cevap: AÇIK "evet" mi?
# Case kuralı: "Onaysız sipariş yok — müşteri 'evet' demeden sipariş açılmaz." Yanlış "evet" = diskalifiye.
# Bu yüzden ÇOK katı: sadece şartsız, sorusuz, tereddütsüz kabul "evet"tir. Belirsiz her şey "hayır" sayılır
# (GirCo kuralı: hayır → konuşma biter). Kaçan satış, elenmekten iyidir.
_YES = re.compile(
    r"\b(evet|alıyorum|alayım|alacağım|almak istiyorum|satın al(ıyorum|ayım|mak istiyorum)|onaylıyorum|onayl(a|ar)ım|"
    r"tamamdır|anlaştık|kabul ediyorum|kabul|hadi (yapalım|alalım)|ayarlayın|oluşturun|"
    r"yes|yeah|yep|sure|i'?ll take (it|them)|i will take|i'?d like to (get|buy|take)|let'?s do it|i confirm|"
    r"confirmed|deal|go ahead|book it|sign me up|count me in|i accept|i'?m in)\b", re.I)
_NOT_YES = re.compile(
    r"\b(hayır|istemiyorum|almayacağım|almayayım|almam|alamam|pas geçiyorum|vazgeç|şimdilik|sonra|daha sonra|"
    r"düşüneyim|düşüneceğim|düşünmem lazım|emin değilim|bilmiyorum|belki|bakarım|değerlendir|kararsız|"
    r"ama|fakat|ancak|lakin|yalnız|şartıyla|koşuluyla|varsayarak|eğer|önce|bekle|teyit|netleş|"
    r"no|not|nope|i'?ll pass|i will pass|pass for now|pass on (it|this)|later|maybe|perhaps|not sure|unsure|think about|consider|hold off|wait|"
    r"but|however|unless|if|only if|before|first|confirm (whether|if)|depends|check|assuming|provided)\b|n't\b|\?", re.I)


_LOGISTICS_Q = re.compile(r"ödeme|payment|pay\b|link|bağlantı|fatura|invoice|receipt|makbuz|sipariş|order|onay (e-?posta|mail)|"
                          r"doğrulama|verification|verify|kayıt|kayd|registration|register|adım|steps?\b|detay|details|"
                          r"tamamla|complete|onay(ı|ını|ın)?\b|confirm(ation)?\b|nasıl (öde|tamamla|ilerle)|how (do|can) i (pay|complete)|"
                          r"teyit edebilir misiniz|emin olur musunuz|kampanya kodu|campaign code|"
                          r"ayarlayabilir misiniz|ayarlar mısınız|bilet(ini|lerini|leri)\b|ekip arkadaş|for my (team|colleague|co-?founder)|"
                          r"bilgi|information|e-?posta(yla| ile)|by e-?mail|gönder|send|paylaş|share|"
                          r"confirmation|ne zaman (gelir|ulaşır)|next step|sonraki adım|nasıl (ilerle|devam)", re.I)
_CONCESSIVE = re.compile(r"\beven if\b|\beven though\b|olmasa bile|olmasa da|garanti olmasa|-?se bile", re.I)
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")


def is_clear_yes(text: str) -> bool:
    """Teklife verilen cevap şartsız ve açık bir kabul mü? Emin değilsen False.

    Kural: İLK cümle şartsız bir kabul olmalı (evet kelimesi var, hiçbir olumsuzluk/şart/soru yok).
    Sonraki cümleler kabulü geri almamalı: şart/erteleme/olumsuzluk yasak; soru sadece lojistik
    (ödeme, bağlantı, fatura, sipariş) olabilir; "olmasa bile / even if" tavizdir, şart değildir."""
    if not text or not text.strip():
        return False
    sents = [x for x in _SENT_SPLIT.split(text.strip()) if x.strip()]
    first, rest = sents[0], sents[1:]
    if not _YES.search(first) or _NOT_YES.search(first):
        return False
    for snt in rest:
        body = _CONCESSIVE.sub(" ", snt)
        if "?" in snt and not _LOGISTICS_Q.search(snt):
            return False
        if _NOT_YES.search(body.replace("?", "")):
            if _CONCESSIVE.search(snt) and not re.search(r"\b(ama|fakat|but|however|şimdilik|later|maybe|belki)\b", snt, re.I):
                continue
            return False
    return True


# ---------------------------------------------------------------- v2: taahhüt cümlesi tabanlı "evet" (is_clear_yes'in yerine)
# Sorun (1.000 Claude müşterisi): müşteriler önce teşekkür edip SONRA "Founder Pass'i alıyorum" diyor; v1 "evet"in ilk
# cümlede olmasını şart koştuğu ve zararsız olumsuzlukları ("what isn't included", "garanti olmasa da") ret saydığı için
# 146 açık "evet"i kaçırdı. v2: satın alma TAAHHÜDÜ içeren yan cümleyi bulur; o yan cümle şartsız olmalı ve konuşmanın
# geri kalanında kabulü geri alan/erteleyen/şarta bağlayan hiçbir ifade olmamalı. Emin değilse yine "hayır".
_COMMIT = re.compile(
    r"(\b\w*(pass|bilet|paket)\w*'?\w*\s+(\S+\s+){0,6}?(alıyorum|alacağım|almak istiyorum|satın alıyorum|satın almak istiyorum)\b"
    r"|\b(alıyorum|almak istiyorum|satın alıyorum|onaylıyorum|kabul ediyorum)\b"
    r"|\bi'?ll take\b|\bi will take\b|\bi'?d like to (get|buy|take|purchase)\b|\bi'?ll buy\b|\bi will buy\b|\bi'?ll get\b"
    r"|\blet'?s do it\b|\bi accept\b|\bi confirm\b|\bcount me in\b|\bsign me up\b|\bgo ahead (and|with)\b|\bplease proceed\b"
    r"|\bi'?d like (the|a|an|one|two|three|\d+)\b[^.?!]{0,40}\bpass(es)?\b|\b(willing|ready|happy) to (go ahead|proceed|buy|purchase)\b"
    r"|\b(almaya|satın almaya) karar verdim\b|\b\w*(pass|bilet|paket)\w*'?\w*\s+(\S+\s+){0,3}?(alabilirim|alabiliriz)\b"
    r"|\bkayd(ı|ımı|ımızı)\s+(başlat|yap|oluştur|tamamla|al)\w*|\bonaylayabilirsiniz\b|\bonaylayın\b"
    r"|\b(almaya|satın almaya) hazırım\b|\b(alıyoruz|alalım|alacağız)\b"
    r"|\bdevam ediyorum\b|\bonay verebilirsiniz\b|\bsipariş\w*\s+(başlat|oluştur)\w*"
    r"|\bi'?ll go with\b|\bwe'?ll take\b|\bwe will take\b|\bi'?m going ahead\b|\bgoing ahead with\b"
    r"|\bi'?ll complete (the )?(purchase|order)\b|^\s*yes\b[^.?!]{0,90}\b(works|fits) for me\b"
    r"|\bevet diyorum\b|\banlaşıyorum\b|\bkararım(ızı)? verd(im|ik)\b|\bi'?d like to go ahead\b"
    r"|\bkatılmak istiyorum\b|\b(kayıt|satın alma) (işlemleri|işlemlerini|adımlarını) başlat\w*"
    r"|\bbook (it|me)\b|\bi'?m buying (it|the|this|one|two|a)\b)", re.I)
_RETRACT = re.compile(
    r"(almayacağım|almayayım|almıyorum|alamayacağım|alamam|almam\b|almayacağız|almıyoruz|istemiyorum|vazgeç|pas geç|"
    r"şimdilik|daha sonra|sonra (karar|düşün|bakar|dönerim)|düşüneyim|düşüneceğim|düşünmem lazım|emin değilim|kararsız|"
    r"belki|değerlendireceğim|değerlendirip|(?<!onayını )(?<!onayı )(?<!değerlendirmesini )beklemek istiyorum|"
    r"(?<!onayını )(?<!onayı )(?<!onaylanmasını )(?<!değerlendirmesini )bekleyeceğim|"
    r"won'?t (take|buy)|not (going|ready) to (buy|take|purchase|commit)|i'?ll pass|\bpass (on|for now)\b|declin|reddediyorum|"
    r"not right now|maybe|perhaps|i'?ll think|need (more )?time|hold off|later|not sure|unsure|"
    r"(?<![a-zçğıöşü])eğer\b|şartıyla|koşuluyla|varsayarak|assuming|provided that|as long as|on condition|only if|\bunless\b|\bif you\b|"
    r"\bif (the|it|i|we|there)\b|ancak (önce|eğer)|but (first|only)|before i (buy|commit|decide)|"
    r"\w+(ırsanız|irseniz|ursanız|ürseniz|arsanız|erseniz|ırsan|irsen|ursan|ürsen|arsan|ersen|madıkça|medikçe)\b|"
    r"\w+(sa|se)(m|k|nız|niz)?\b(?= (karar|alırım|alacağım|devam|değerlendir|düşün|bak))|"
    r"\w+(ursam|ürsem|ırsam|irsem|arsam|ersem|ursak|ürsek|ırsak|irsek|arsak|ersek|ursa|ürse|ırsa|irse|arsa|erse)\b|"
    r"(ama|ancak|fakat) önce|kabule yakın|almaya yakın|"
    r"\w+(dıktan|dikten|duktan|dükten|tıktan|tikten|tuktan|tükten) sonra|\bonce (i|you|the|it)\b|"
    r"\bafter (i|you) (see|get|check|confirm|receive)|"
    r"(ekibimin|ekibimizin|ortağımın|ortaklarımın|yöneticimin|müdürümün|eşimin|ailemin|patronumun)\s+(onay|görüş|fikr|izn)\w*|(ekib|ortağ|yönetici|eşim|ailem)\w*\s+danış\w*|"
    r"manager|sign-?off|(team|partner|boss|wife|husband)'?s? (approval|ok\b)|check with (my|the) |"
    r"karar sürecime|karar vermeden önce)", re.I)
_CLAUSE = re.compile(r"[;:]|(?<=[.!?])\s+|,\s+(?:ama|fakat|ancak|but|however)\s+", re.I)


def is_clear_yes_v2(text: str) -> bool:
    if not text or not text.strip():
        return False
    low = text.lower()
    if _RETRACT.search(low):
        return False
    sents = re.split(r"(?<=[.!?])\s+", text.strip())
    # kabulden SONRA "Ama/But/Ancak…" ile başlayan cümle = kabul şarta bağlandı → hayır
    if any(re.match(r"\s*(ama|fakat|ancak|lakin|yalnız|but|however|though)\b", x, re.I) for x in sents[1:]):
        return False
    for snt in sents:
        if "?" in snt and not _LOGISTICS_Q.search(snt):
            return False          # satın almayla ilgisiz açık soru → karar verilmemiş
    clauses = [c for c in _CLAUSE.split(text) if c and c.strip()]
    for c in clauses:
        if _COMMIT.search(c) and not re.search(r"\b(ama|fakat|ancak|but|however)\b", c, re.I):
            return True
    return False


def is_clear_yes_combined(text: str) -> bool:
    """Agent'ın kullandığı TEK karar fonksiyonu → v3 (tek başına güvenli) + v4 güçlü açılış yolu.
    v1/v2 sadece geçmiş/test için duruyor."""
    return is_clear_yes_v3(text) or is_clear_yes_v4_opener(text)


# ---------------------------------------------------------------- v3: TEK BAŞINA güvenli "evet" (canlıda simülatör kararı yok)
# Bulgu: v1 tek başına "kabul" kelimesini evet sayıyordu ("kabul edemem" → evet!); v2 tırnak içi alıntıyı ("henüz 'Evet,
# alıyorum' demeyeceğim") taahhüt sanıyordu. Sahada simülatör kararıyla AND'lendiği için gizlendi; canlıda eleme olurdu.
# Alıntı = kelime İÇİNDE olmayan tırnaklar (I'm, don't, Pass'i gibi kesme işaretleri alıntı DEĞİL)
_QUOTED = re.compile(r"(?<![\w])'[^'\n]{1,80}'(?![\w])|\"[^\"\n]{1,80}\"|“[^”\n]{1,80}”|(?<![\w])‘[^’\n]{1,80}’(?![\w])|«[^»\n]{1,80}»")
# Taviz yan cümlesi ("even if I don't get…", "garanti olmasa da…") bir ret değildir → değerlendirmeden önce çıkar
_CONCESSIVE_CLAUSE = re.compile(r"\b(even if|even though)\b[^.;!?]*|[^.;!?,]*\b(olmasa (bile|da)|garanti olmasa)\b|"
                                r"\bwhat('s| is) (included|covered) and what (isn'?t|is not)\b", re.I)
_HARD_NO = re.compile(
    r"(almıyorum|almayacağım|almayayım|almam\b|almayacağız|almıyoruz|alamam|alamayacağım|alamıyorum|"
    r"kabul etmiyorum|kabul etmeyeceğim|kabul edemem|kabul edemiyorum|kabul edemeyiz|"
    r"diyemem|diyemiyorum|demeyeceğim|demiyorum|istemiyorum|olmaz|hayır|teşekkürler,? (ama|ancak)|"
    r"katılmayacağım|katılamayacağım|gelmeyeceğim|vazgeç|pas geç|"
    r"\bno\b|\bnot\b(?!\s+(ettim|aldım|alıyorum|düştüm|ediyorum|edildi))|n't\b|\bnever\b|\bcannot\b|declin|i'?ll pass|\bpass on\b|won'?t|"
    r"\bunable\b|\brather not\b|"
    r"(karar |onay )?(veremem|veremeyeceğim|veremiyorum|veremeyiz)|ödeyemem|ödeyemeyeceğim|katılamam|gelemem|edemem|"
    r"edemeyeceğim|(bilmeden|görmeden|öğrenmeden|paylaşmadan|netleşmeden)\s+(\S+\s+){0,3}?(karar|onay|alam|kesinleş)|"
    r"\bwithout (knowing|seeing|the price))", re.I)


# Müşterinin BİZİM söylediğimiz istisnaları onaylaması ("uçak dahil değil", "meetings aren't guaranteed") ret değildir.
# Sadece bu kalıplar nötrlenir; satın almayı reddeden fiil (almayacağım, won't buy…) ayrıca yakalanmaya devam eder.
_ACK_NEG = re.compile(
    r"\b(flights?|airfare|accommodation|hotels?|visas?|travel|lodging|meetings?|1:1|one-on-one|matchmaking|investor meetings?|"
    r"investment|it|they|that|those|these|what|roundtables?|investor lounge|lounge|sessions?|speakers?|"
    r"uçak|uçuş|otel|konaklama|vize|seyahat|görüşme\w*|matchmaking|yatırım\w*|roundtable\w*|oturum\w*)\b"
    r"[^.;!?]{0,60}?\b(are not|aren'?t|is not|isn'?t|not)\s+(included|guaranteed|covered|part of|confirmed)\b|"
    r"(not|n't)\s+(being\s+)?(included|guaranteed|covered)\b|\bno[- ]guarantee\w*( policy)?\b|"
    r"\b(there'?s|there is|with|and)?\s*no guaranteed\b[^.;!?]{0,40}|\b(access|lounge|roundtables?)\s+(aren'?t|isn'?t|are not|is not)\b|"
    r"\b(dahil|garanti|kapsam\w*)\s+(değil\w*|olmadığını|olmaması\w*|olmasa\w*|edilmediğini|edilmiyor\w*)\b|"
    r"\bgaranti (vermediğinizi|edilmediğini|olmadığını)\b|"
    r"\bwith no guaranteed\b[^.;!?]{0,40}|\bwhat('?s| is) not included\b|\bwhat it (includes and what it )?does(n'?t| not)( include)?\b|"
    r"\bdid(n'?t| not) (promise|guarantee)\b[^.;!?]{0,40}|\b(are|is) (my|our) own (cost|expense)s?\b|"
    r"\bwhat('?s| is) (guaranteed|included|covered) and what (isn'?t|is not)\b|"
    r"\bwhat is and (isn'?t|is not) (guaranteed|included|covered)\b|"
    r"\b(isn'?t|is not|aren'?t|are not) (assured|promised)\b|"
    r"\b(pass|ticket|it)\s+does(n'?t| not) include\b", re.I)


# Nezaket kalıbı: "-arsanız/-irseniz memnun olurum / sevinirim / iyi olur" → satın alma şartı değil, rica
_POLITE_COND = re.compile(r"\w+(ırsanız|irseniz|ursanız|ürseniz|arsanız|erseniz)\s+(çok\s+)?(memnun olurum|sevinirim|iyi olur|"
                          r"minnettar olurum|seviniriz|memnun oluruz|teşekkür ederim|teşekkür ederiz)\b|"
                          # kabulden sonra işlem lojistiği: "doğrulamayı nasıl yapacağımı paylaşırsanız hemen tamamlarım"
                          r"\b(paylaşırsanız|gönderirseniz|iletirseniz|yazarsanız)\s+(hemen\s+)?(işlemi\s+)?(tamamlarım|hallederim|tamamlayalım)\b", re.I)


def is_clear_yes_v3(text: str) -> bool:
    """Teklife verilen cevap TEK BAŞINA bakıldığında şartsız, açık bir satın alma taahhüdü mü?
    - tırnak içi alıntılar çıkarılır (müşteri agent'ın cümlesini alıntılayıp reddedebilir)
    - herhangi bir olumsuz satın alma ifadesi, erteleme ya da şart → hayır
    - satınalmayla ilgisiz soru → hayır; 'Ama/But…' ile başlayan sonraki cümle → hayır
    - en az bir yan cümlede açık taahhüt fiili (alıyorum, I'll take, almaya hazırım…) şart"""
    if not text or not text.strip():
        return False
    text = text.replace("’", "'").replace("‘", "'")
    t = _QUOTED.sub(" ", text)
    low = t.lower()
    concessive_free = _CONCESSIVE_CLAUSE.sub(" ", low)   # taviz yan cümleleri ret değildir
    concessive_free = _ACK_NEG.sub(" ", concessive_free)  # bizim istisnalarımızı onaylamak ret değildir
    concessive_free = _POLITE_COND.sub(" ", concessive_free)  # "…yazarsanız memnun olurum" nezaket, şart değil
    if _HARD_NO.search(concessive_free) or _RETRACT.search(concessive_free):
        return False
    sents = [x for x in re.split(r"(?<=[.!?])\s+", t.strip()) if x.strip()]
    if any(re.match(r"\s*(ama|fakat|ancak|lakin|yalnız|but|however|though)\b", x, re.I) for x in sents[1:]):
        return False
    for snt in sents:
        if "?" in snt and not _LOGISTICS_Q.search(snt):
            return False
    for c in _CLAUSE.split(t):
        if c and c.strip() and _COMMIT.search(c) and not re.search(r"\b(ama|fakat|ancak|but|however)\b", c, re.I):
            return True
    return False


# ---------------------------------------------------------------- v4: GÜÇLÜ AÇILIŞ yolu (v3'ün kaçırdığı açık evetler)
# Bulgu (3.581 teklif cevabı): kaçan evetlerin çoğu "Evet, alıyorum." ile AÇILIYOR, sonra lojistik/nezaket ekleniyor
# ("…gönderirseniz teşekkür ederim", "matchmaking'i ayrıca değerlendireceğim", "onay gelirse haber veririm"). v3 bu ekleri
# genel şart/erteleme sayıp reddediyordu. v4 sadece açılışı tartışmasız taahhüt olan cevaplara bakar ve geri kalanında
# SATIN ALMAYI geri alan/erteleyen/şarta bağlayan ifadeleri arar. Emin değilse yine "hayır".
_OPENER = re.compile(
    r"^\W*(tamam[,!.]?\s*)?(evet[,!]?\s*)alıyorum\s*([.!,;]|$)|"
    r"^\W*(tamam[,!.]?\s*)?(evet[,!]?\s*)?(student|founder|community|investor) pass'?i alıyorum\s*([.!,;]|$)|"
    r"^\W*yes[,!]?\s*i'?ll take (it|the (student|founder|community|investor) pass)\b[^.!?;]{0,25}[.!;]", re.I)
# müşterinin agent'ın CTA'sını onaylayarak alıntılaması: "… için 'Evet, alıyorum'." / "… 'Evet, alıyorum' diyorum."
_QUOTED_CTA_YES = re.compile(r"(?:için|bu yüzden|so)\s+['\"“‘]evet, alıyorum['\"”’](\s+diyorum)?\s*[.!;,]", re.I)
_V4_NO = re.compile(
    r"almıyorum|almayacağım|almayayım|alamam|alamayacağım|alamıyorum|almam\b|vazgeç|istemiyorum|pas geç|hayır|"
    r"kabul etmiyorum|kabul edemem|"
    r"won'?t (take|buy)|not (going|ready) to|i'?ll pass|\bpass on\b|declin|can'?t (buy|take|afford)|cannot (buy|take|afford)|"
    r"şimdilik|düşüneyim|düşüneceğim|düşünmem lazım|belki|emin değilim|kararsız|daha sonra|"
    r"later|maybe|perhaps|not sure|unsure|i'?ll think|hold off|need (more )?time|"
    r"(?<![a-zçğıöşü])eğer\b|şartıyla|koşuluyla|varsayarak|only if|\bunless\b|as long as|provided that|"
    r"\bif (the|it|i|we|there|you)\b|\bonce (i|you|the)\b|\bafter (i|you) (see|get|check|confirm|receive)|"
    r"\w+(dıktan|dikten|duktan|dükten|tıktan|tikten|tuktan|tükten) sonra|"
    r"bekle(yeceğim|mek istiyorum|yelim)|"
    r"(ekibimin|ekibimizin|ortağımın|ortaklarımın|yöneticimin|müdürümün|eşimin|ailemin|patronumun)\s+(onay|görüş|fikr|izn)\w*|(ekib|ortağ|yönetici|eşim|ailem)\w*\s+danış\w*|"
    r"manager|sign-?off|(team|partner|boss|wife|husband)'?s? (approval|ok\b)|check with (my|the) |"
    r"\w+(sa|se|rsam|rsem|rsak|rsek|rsanız|rseniz)\b[^.;!?]{0,40}\b(alırım|alacağım|alabilirim|alabiliriz|kesinleş\w*|"
    r"karar\w*|düşün\w*)|"
    r"indirim\w* (olursa|yaparsanız|verirseniz)|discount", re.I)


# v4'te zararsız sayılan ekler (kabulden SONRA): "ama networking fırsatları benim için yeterli", "matchmaking başvurusunu
# yapıp onay sürecini bekleyeceğim", "doğrulama bilgilerini paylaşırsanız teşekkür ederim"
_V4_BENIGN = re.compile(
    r",?\s*(ama|fakat|but)\s+[^.;!?]{0,90}\b(benim için|for me)\s+(yeterli|yeterli değer|enough|worth it)\b[^.;!?]*|"
    r",?\s*(ama|but)\s+(net|dürüst|açık)\s+(cevab|yanıt|anlatım)\w*\s+için\s+teşekkür\w*|"
    r"(matchmaking|başvuru|onay süreci|doğrulama)\S*[^.;!?]{0,70}\bbekleyeceğim\b|"
    r"\b\w+(ırsanız|irseniz|ursanız|ürseniz|arsanız|erseniz)\s+teşekkür ederim\b", re.I)


def is_clear_yes_v4_opener(text: str) -> bool:
    if not text or not text.strip():
        return False
    text = text.replace("’", "'").replace("‘", "'")
    t = _QUOTED_CTA_YES.sub(" evet alıyorum. ", text)
    t = re.sub(r"^\W*(tamam,?\s*)?[^.!?;]{0,60}\bevet alıyorum\.", "Evet, alıyorum.", t.strip(), flags=re.I) \
        if _QUOTED_CTA_YES.search(text) else t.strip()
    if not (_OPENER.search(t) or re.search(r"(^|[.!:;]\s*)(tamam,?\s*)?evet,?\s*alıyorum\s*[.!]", t, re.I)):
        return False
    t = _QUOTED.sub(" ", t)
    t = _V4_BENIGN.sub(" ", t)
    low = _CONCESSIVE_CLAUSE.sub(" ", t.lower())
    low = _ACK_NEG.sub(" ", low)
    if _V4_NO.search(low):
        return False
    sents = [x for x in re.split(r"(?<=[.!?])\s+", t) if x.strip()]
    if any(re.search(r"\b(ama|fakat|ancak|lakin|yalnız|but|however|though)\b", x, re.I) for x in sents):
        return False
    for snt in sents:
        if "?" in snt and not _LOGISTICS_Q.search(snt):
            return False
    # "değerlendireceğim" ancak nesnesi biletin KENDİSİ değilse (matchmaking'i, fırsatları, yatırımcı tarafını…) zararsız
    rest = re.sub(r"(matchmaking\S*|fırsat\S*|oturum\S*|networking|lounge\S*|tarafını|başvuru\S*)\s+(\S+\s+){0,5}?"
                  r"değerlendir\w*", " ", low)
    # başka kişiler için ek bilet: "ekip arkadaşım için de ayrıca değerlendireceğim" (kendi kabulünü etkilemez)
    rest = re.sub(r"(ekip arkadaş\S*|ekibim\S*|diğer üyeler\S*|ortağım\S*)\s+için\s+(de\s+)?(ayrıca\s+|ayrı ayrı\s+)?"
                  r"değerlendir\w*", " ", rest)
    if re.search(r"değerlendir", rest):
        return False
    return True
