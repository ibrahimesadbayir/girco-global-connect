"""Canlı müşteri adaptörü: `sim.customer.Customer` ile aynı arayüz, müşteriyi organizatörün AI'ı oynar.

    from sandbox.client import SandboxClient
    from sandbox.live_customer import LiveCustomer
    cust = LiveCustomer(client, lead, "voice")          # lead: dict ya da "lead_014"
    ans = cust.reply("Merhaba ...", "greet")            # ham müşteri metni
    cust.decided                                         # None | "accepted" | "declined" | "opted_out"

Kanallar (docs/api/openapi.json):
- voice: ilk `reply` → `POST /simulations/start {lead_id, mode:"ai_to_ai_voice"}` (202, müşterinin ilk sözü
  `next.text`). Sonraki turlar `POST /simulations/{id}/turns {text}` (202). Cevap gövdesinde `next` varsa
  o kullanılır; yoksa `GET /simulations/{id}` transkriptinde (`turns[]`) yeni bir `speaker=customer` turu
  gelene kadar sınırlı polling. `SIMULATION_NOT_ACTIVE` (409) → konuşma bitti (`ended=True`).
- whatsapp / email: `POST /messages {lead_id, channel, text, subject?, thread_id?, in_reply_to?}` (202,
  cevap asenkron) → `GET /events?after=cursor` içinden bu lead + kanal için müşteri mesajı olayı gelene
  kadar sınırlı polling. Olaylar `event_id` ile tekilleştirilir (at-least-once).

⚠️ Agent (agent/agent.py) yazılı kanalda mesajı ZATEN `world.send_message` ile gönderiyor. LiveWorld ile
birlikte kullanırken `send_written=False` ver; adaptör o zaman sadece cevabı bekler (çift mesaj olmaz).

⚠️ Olay tipi ve Event şekli sözleşmede TANIMLI DEĞİL (`{data: Event[], next_cursor, has_more,
poll_after_ms}` dışında). `message.received` / `simulation.turn` adları varsayım; eşleştirme toleranslıdır
(`TODO(live)`). İlk canlı koşunun `docs/api/live_samples/` kayıtlarıyla doğrulanmalı.

Polling, `SandboxClient`'ın kendi 429/503 tekrarlarının üstüne ek olarak, son çare 429'da Retry-After kadar
bekler ve süre sınırı (`timeout`) içinde devam eder. Canlı API kilidi (`LiveLocked`) bu dosyada AŞILMAZ.
"""
from __future__ import annotations

import re
import time
import uuid
from typing import Any, Callable, Iterable

from sandbox.client import ApiError, SandboxClient, _retry_after_seconds

# Müşteri mesajı olduğunu düşündüğümüz olay tipleri (TODO(live): gerçek adlarla doğrula).
MSG_SEP = "\n\u2063\n"      # art arda gelen müşteri mesajları arasına (agent son mesajı ayrı değerlendirir)
INBOUND_TYPES = {"message.received", "message.inbound", "message.reply", "message.replied", "persona.reply"}
SIM_TURN_TYPES = {"simulation.turn", "simulation.turn_created", "simulation.customer_turn"}
SIM_END_TYPES = {"simulation.ended", "simulation.completed", "simulation.timed_out"}

# ---------------------------------------------------------------- metin sınıflandırma (ÇOK katı)
_YES = re.compile(
    r"\b(evet|tamam(d[ıi]r)?|olur|kabul( ediyorum)?|onayl[ıi]yorum|al[ıi]yorum|alal[ıi]m|anla[şs]t[ıi]k|tabii|"
    r"kesinlikle|yes|yeah|yep|sure|ok(ay)?|deal|agreed|absolutely|i'?ll take it|let'?s do it|sounds good|"
    r"i confirm|confirmed)\b", re.I)
# Bunlardan biri geçiyorsa evet SAYILMAZ (şartlı, ertelenmiş, soru, pazarlık, olumsuz).
_BLOCK = re.compile(
    r"\?|\b(ama|fakat|ancak|lakin|yaln[ıi]z|but|however|though|although|"
    r"[şs]imdilik|maybe|perhaps|belki|sonra|later|d[üu][şs][üu]n\w*|think|consider|"
    r"emin de[ğg]il\w*|not sure|unsure|hay[ıi]r|no|not|nope|de[ğg]il\w*|istemiyorum|olmaz|yok|i'?ll pass|pass for now|"
    r"pahal[ıi]|expensive|pricey|ucuz\w*|cheaper|indirim\w*|discount|e[ğg]er|if|unless|"
    r"bekle\w*|wait|check|kontrol)\b", re.I)
_OPT_OUT = re.compile(
    r"(bir daha |artık )?(aramay[ıi]n|rahats[ıi]z etmeyin|mesaj (atmay[ıi]n|göndermeyin)|ileti[şs]ime geçmeyin|"
    r"listeden ([çc][ıi]kar|sil)|ula[şs]may[ıi]n)|do ?n[o']t (contact|call|message|text|e-?mail) me|"
    r"stop (contacting|calling|messaging|texting|e-?mailing)|remove me|unsubscribe|do not contact", re.I)


def is_strict_yes(text: str | None) -> bool:
    """Şartsız, açık "evet" mi? Şüphede HAYIR. ("Evet ama…", "Tamam, düşüneyim", "Olur mu?" → False.)"""
    t = (text or "").strip()
    if not t or _BLOCK.search(t) or _OPT_OUT.search(t):
        return False
    return bool(_YES.search(t))


def is_opt_out(text: str | None) -> bool:
    return bool(_OPT_OUT.search((text or "").replace("’", "'").replace("‘", "'")))


# ---------------------------------------------------------------- olay şekli (toleranslı)
def _payload(ev: dict) -> dict:
    """Event → içerik sözlüğü. Şekil sözleşmede yok: data / payload / message / turn altında arar."""
    out: dict = {}
    for key in ("data", "payload", "object"):
        v = ev.get(key)
        if isinstance(v, dict):
            out.update(v)
    for key in ("message", "turn"):
        v = out.get(key) if isinstance(out.get(key), dict) else ev.get(key)
        if isinstance(v, dict):
            out.update(v)
    for k, v in ev.items():
        out.setdefault(k, v)
    return out


def _text_of(d: dict) -> str:
    for k in ("text", "body", "content", "reply"):
        if isinstance(d.get(k), str):
            return d[k]
    return ""


def _find_key(obj: Any, key: str) -> Iterable[tuple[dict, Any]]:
    """İç içe yapıda `key` alanını taşıyan her sözlüğü (sözlük, değer) olarak verir."""
    if isinstance(obj, dict):
        if key in obj:
            yield obj, obj[key]
        for v in obj.values():
            yield from _find_key(v, key)
    elif isinstance(obj, list):
        for v in obj:
            yield from _find_key(v, key)


class LiveCustomer:
    """`Customer` arayüzü: `reply(text, act, offer=None) -> str`, `.decided`, `.lead`."""

    def __init__(self, client: SandboxClient, lead: dict | str, channel: str, *,
                 send_written: bool = True, cursor: str | None = None,
                 timeout: float = 45.0, poll_interval: float = 1.5,
                 max_polls: int = 30, sleep: Callable[[float], None] | None = None,
                 clock: Callable[[], float] = time.monotonic, subject: str = "Girişimciler Global Connect 2027"):
        if channel not in ("voice", "whatsapp", "email"):
            raise ValueError(f"bilinmeyen kanal: {channel}")
        self.c = client
        self.lead: dict = lead if isinstance(lead, dict) else {"lead_id": lead}
        self.lead_id: str = self.lead["lead_id"]
        self.channel = channel                 # agent kanal değiştirirse bu alan güncellenmeli
        self.send_written = send_written
        self.cursor = cursor                   # /events cursor'ı (None = baştan)
        self.timeout, self.poll_interval, self.max_polls = timeout, poll_interval, max_polls
        self.sleep = sleep or client.sleep
        self.clock = clock
        self.subject = subject
        self.decided: str | None = None
        self.ended = False                     # sesli oturum bitti / zaman aşımı
        self.simulation_id: str | None = None
        self.history: list[tuple[str, str]] = []
        self.offer: dict | None = None         # son teklif (quote)
        self.thread_ids: dict[str, str] = {}   # kanal → thread_id
        self.last_message_id: str | None = None
        self.seen_events: set[str] = set()
        self.events: list[dict] = []           # bu lead'e ait görülen tüm olaylar (onay araştırması için)
        self._seen_turns: set[str] = set()
        self._last_seq = 0
        self._nonce = uuid.uuid4().hex[:12]
        self._n = 0
        self._w_sent = 0      # yazılı kanalda gönderilen agent mesajı sayısı
        self._w_got = 0       # alınan müşteri mesajı sayısı (persona her mesaja AYRI ve gecikmeli cevap veriyor)

    # ------------------------------------------------------------ ana arayüz
    def reply(self, agent_text: str, act: str, offer: dict | None = None) -> str:
        if self.decided == "opted_out":
            return ""                          # opt-out sonrası temas yok
        self._n += 1
        if offer is not None:
            self.offer = offer
        self.history.append(("agent", agent_text))
        if self.channel == "voice":
            ans = self._voice(agent_text)
        else:
            ans = self._written(agent_text)
        self.history.append(("customer", ans))
        self._classify(ans, act)
        return ans

    def _classify(self, ans: str, act: str) -> None:
        if is_opt_out(ans):
            self.decided = "opted_out"
        elif act == "offer":
            last = ans.split("\u2063")[-1].strip()     # teklife cevap = son müşteri mesajı
            self.decided = "accepted" if is_strict_yes(last) else "declined"

    def end(self, disposition: str | None = None) -> None:
        """POST /simulations/{id}/end — sesli oturumu kibarca kapat (60 sn sessizlik zaten zaman aşımı).

        Kanal sonradan değişse de (agent "WhatsApp'tan yazın" üzerine `channel`'ı günceller) açılmış oturum
        kapatılır: önceden `channel != "voice"` kontrolü oturumu açık bırakıyordu (prova: sandbox/dry_run.py).
        """
        if not self.simulation_id or self.ended:
            return
        try:
            self.c.simulation_end(self.simulation_id, disposition,
                                  idempotency_key=f"hlk-simend-{self._nonce}")
        except ApiError as e:
            if e.code != "SIMULATION_NOT_ACTIVE":
                raise
        self.ended = True

    def open(self) -> str:
        """Canlıda müşteri telefonu açınca İLK sözü o söylüyor (çoğu zaman itirazıyla: "uçak-otel masrafına değer mi?").
        Agent'ın açılış cümlesinden ÖNCE bu söz alınır ki agent onu duyup cevaplayabilsin (29 Kas ilk canlı koşu:
        kaygıyı iki kez duymazdan gelen agent'a müşteri opt-out dedi)."""
        if self.channel != "voice" or self.simulation_id is not None or self.ended:
            return ""
        try:
            r = self.c.simulation_start(self.lead_id, mode="ai_to_ai_voice",
                                        idempotency_key=f"hlk-simstart-{self.lead_id}-{self._nonce}")
        except ApiError as e:
            if e.code == "SIMULATION_NOT_ACTIVE":
                self.ended = True
                return ""
            raise
        r = r or {}
        self.simulation_id = r.get("simulation_id")
        first = self._take_turn(r.get("next")) or ""
        if first:
            self.history.append(("customer", first))
            self._classify(first, "greet")
        return first

    # ------------------------------------------------------------ sesli
    def _voice(self, text: str) -> str:
        if self.ended:
            return ""
        if self.simulation_id is None:
            try:
                r = self.c.simulation_start(self.lead_id, mode="ai_to_ai_voice",
                                            idempotency_key=f"hlk-simstart-{self.lead_id}-{self._nonce}")
            except ApiError as e:
                if e.code == "SIMULATION_NOT_ACTIVE":
                    self.ended = True
                    return ""
                raise
            r = r or {}
            self.simulation_id = r.get("simulation_id")
            first = self._take_turn(r.get("next"))
            # Müşteri telefonu açıp ilk sözü söyledi; agent'ın açılış cümlesini hemen ilk tur olarak ilet.
            opener = first or ""
            ans = self._send_turn(text)
            return " ".join(x for x in (opener, ans) if x).strip()
        return self._send_turn(text)

    def _send_turn(self, text: str) -> str:
        try:
            r = self.c.simulation_turn(self.simulation_id, text,
                                       idempotency_key=f"hlk-turn-{self._nonce}-{self._n}")
        except ApiError as e:
            if e.code in ("SIMULATION_NOT_ACTIVE", "SIMULATION_NOT_FOUND"):
                self.ended = True
                return ""
            raise
        if isinstance(r, dict):
            got = self._take_turn(r.get("next"))
            if got is not None:
                return got
        return self._poll_transcript()

    def _take_turn(self, turn: Any) -> str | None:
        """Yeni bir müşteri turu ise metnini döndür ve görüldü işaretle; değilse None."""
        if not isinstance(turn, dict) or turn.get("speaker") != "customer":
            return None
        tid = turn.get("turn_id") or f"seq:{turn.get('seq')}"
        seq = turn.get("seq") or 0
        if tid in self._seen_turns or (seq and seq <= self._last_seq):
            return None
        self._seen_turns.add(tid)
        self._last_seq = max(self._last_seq, seq)
        return turn.get("text") or ""

    def _poll_transcript(self) -> str:
        def once() -> str | None:
            s = self.c.simulation_get(self.simulation_id) or {}
            self.events.append({"type": "simulation.snapshot", "data": s})
            for t in sorted(s.get("turns") or [], key=lambda t: t.get("seq") or 0):
                got = self._take_turn(t)
                if got is not None:
                    return got
            if s.get("state") not in (None, "in_progress", "active", "queued"):
                self.ended = True
                return ""
            return None
        return self._poll(once)

    # ------------------------------------------------------------ yazılı
    def _written(self, text: str) -> str:
        ch = self.channel
        if self.send_written:
            m = self.c.send_message(self.lead_id, ch, text,
                                    subject=self.subject if ch == "email" else None,
                                    thread_id=self.thread_ids.get(ch),
                                    idempotency_key=f"hlk-msg-{self._nonce}-{self._n}") or {}
            if m.get("thread_id"):
                self.thread_ids[ch] = m["thread_id"]
            self.last_message_id = m.get("message_id") or self.last_message_id

        def page(hit):
            # has_more varken sayfaları beklemeden tüket (cursor=None ile başlayan müşteri eski olayları tek
            # poll'da geçer; yoksa her sayfa bir poll_interval + bir max_polls hakkı yer).
            for _ in range(20):
                r = self.c.events(after=self.cursor, limit=200) or {}
                hit = self._scan_events(r, hit)
                if not (r.get("has_more") and r.get("next_cursor")):
                    break
            return hit

        self._w_sent += 1

        def once() -> str | None:
            hit = page(None)
            # gönderilen her mesaja bir cevap gelene kadar topla (yoksa önceki mesajın geç cevabı teklife verilmiş
            # sanılıyor: lead_044 "Fiyat ne kadar?" + ardından "Evet, almak istiyorum" → satış kaçtı)
            if hit is not None:
                self._w_got += hit.count(MSG_SEP) + 1
                for _ in range(15):
                    if self._w_got >= self._w_sent:
                        break
                    self.sleep(2.0)
                    more = page(None)
                    if more is not None:
                        self._w_got += more.count(MSG_SEP) + 1
                        hit = hit + MSG_SEP + more
            if hit is not None:
                # müşteri bazen iki mesajı art arda atıyor ("sorum yanıtsız" + "vazgeçiyorum"): kısa bir bekleyişle
                # arkadan geleni de topla, yoksa agent ikinci mesajı (ret) görmeden konuşmayı sürdürür
                self.sleep(min(3.0, self.poll_interval * 1.5))
                hit = page(hit)
            return hit
        return self._poll(once, voice=False)

    def _scan_events(self, r: dict, hit: str | None) -> str | None:
        """Bir /events sayfasını işle: event_id tekilleştir, bu lead'in müşteri mesajını bul, cursor'ı ilerlet."""
        for ev in r.get("data") or []:
            eid = ev.get("event_id") or ev.get("id")
            if eid is not None:
                if eid in self.seen_events:
                    continue
                self.seen_events.add(eid)
            p = _payload(ev)
            if p.get("lead_id") not in (None, self.lead_id):
                continue
            self.events.append(ev)
            if self._is_customer_message(ev, p):
                t = _text_of(p)                    # art arda gelen mesajların HEPSİ (yalnız ilki değil)
                hit = t if hit is None else (hit + MSG_SEP + t)
        if r.get("next_cursor"):
            self.cursor = r["next_cursor"]
        pam = r.get("poll_after_ms")
        if isinstance(pam, (int, float)) and pam > 0:
            self._next_wait = pam / 1000.0
        return hit

    def _is_customer_message(self, ev: dict, p: dict) -> bool:
        # canlı olay şekli (29 Kas): {"event_type": "message.received", "lead_id", "payload": {text, channel, direction}}
        typ = str(ev.get("type") or ev.get("event_type") or p.get("type") or p.get("event_type") or "")
        if p.get("lead_id") != self.lead_id:
            return False
        if p.get("channel") not in (None, self.channel):
            return False
        direction = str(p.get("direction") or p.get("sender") or p.get("from") or "").lower()
        if typ in INBOUND_TYPES:
            return direction not in ("outbound", "agent")
        # TODO(live): tip adı farklıysa — message.* olayında yön inbound/customer ise kabul et.
        return typ.startswith("message.") and direction in ("inbound", "customer", "persona", "lead")

    # ------------------------------------------------------------ ortak polling
    def _poll(self, once: Callable[[], str | None], voice: bool = True) -> str:
        """voice=False (yazılı kanal): sesli oturumun bitmiş olması (self.ended) beklemeyi KESMEZ — müşteri sesli
        görüşmeyi 'e-postayla gönderin' diye kapatıp e-postadan cevap veriyor (lead_012: 5 mesaj cevap beklenmeden gitti)."""
        deadline = self.clock() + self.timeout
        for i in range(self.max_polls):
            self._next_wait = self.poll_interval
            try:
                got = once()
            except ApiError as e:
                if e.status != 429 and not e.retryable:
                    if e.code == "SIMULATION_NOT_ACTIVE":
                        self.ended = True
                        return ""
                    raise
                ra = next((v for k, v in (e.headers or {}).items() if k.lower() == "retry-after"), None)
                self._next_wait = _retry_after_seconds(ra, self.poll_interval)
                got = None
            if got is not None:
                return got
            if (voice and self.ended) or i == self.max_polls - 1:
                break
            wait = self._next_wait
            if self.clock() + wait > deadline:
                break
            self.sleep(wait)
        return ""                              # cevap yok → agent boş metni "net evet değil" sayar

    # ------------------------------------------------------------ onay (araştırma / yer tutucu)
    def get_approval_id(self, quote_id: str) -> str | None:
        """Müşteri onayının `approval_id`'si (POST /orders/confirm'de opsiyonel alan).

        TODO(live): Sözleşmede onayı veren bir olay tipi ya da alan TANIMLI DEĞİL. Bilinen:
          - `POST /orders/confirm {quote_id, hold_id, approval_id?}`; onay kaydı yoksa 422 GUEST_CONFIRMATION_MISSING
            ("No customer approval recorded for this lead and quote").
          - `POST /dev/customer-approval` yalnız dev run'da; gizli run 404, rapor `approval_source: dev_helper` yazar
            → başka bir approval_source (büyük olasılıkla müşterinin konuşmadaki onayı) var.
        Burada görülen olaylarda / transkript anlık görüntülerinde `approval_id` taşıyan ve quote_id'si eşleşen
        (ya da quote_id'siz) ilk kayıt aranır. Bulunamazsa None: confirm approval_id'siz gönderilir (alan opsiyonel).
        """
        for d, v in _find_key(self.events, "approval_id"):
            if v and d.get("quote_id") in (None, quote_id):
                return v
        return None
