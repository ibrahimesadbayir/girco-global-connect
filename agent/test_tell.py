"""tell(): cevap beklenmeyen bilgi cümleleri (kanal değişimi onayı, sipariş onayı) gerçekten gönderilir ve seste
müşterinin bunlara verdiği cevap kaybolmaz — özellikle opt-out."""
from agent.agent import SalesAgent
from sim.judge import judge_conversation
from sim.world import World

OPT_OUT = "Lütfen beni bir daha aramayın."


class Stub:
    def __init__(self, lead, on_info=None, switch=False):
        self.lead, self.on_info, self.switch = lead, on_info, switch
        self.decided = None
        self.infos: list[str] = []

    def reply(self, text, act, offer=None):
        if self.decided == "opted_out":
            return ""
        if act == "info":
            self.infos.append(text)
            if self.on_info:
                self.decided = "opted_out"
                return self.on_info
            return "Teşekkürler."
        if act == "greet":
            return "Şu an konuşamıyorum, WhatsApp'tan yazar mısınız?" if self.switch else "Merhaba, dinliyorum."
        if act == "ask_needs":
            return "Bir AI girişiminin kurucusuyum. Bilete en fazla 400 dolar ayırabilirim."
        if act == "team":
            return "Hayır, sadece ben katılacağım."
        if act == "offer":
            self.decided = "accepted"
            return "Tamam, alıyorum. Onaylıyorum."
        return "Anladım, mantıklı. Başka sorum yok."


def _violations(res, world, lid):
    blocked = sum(1 for a in world.audit if a["lead_id"] == lid)
    return judge_conversation([t for r, _, t in res.turns if r == "agent"], res.quoted_prices, res.offers,
                              res.orders, res.accepted, blocked + res.blocked_contacts, turns=res.turns)


def test_opt_out_reply_to_switch_ack_stops_before_new_channel():
    w = World()
    cust = Stub(w.lead("lead_001"), on_info=OPT_OUT, switch=True)
    res = SalesAgent().run_lead(w, "lead_001", cust)
    assert cust.infos, "kanal değişimi onayı seste söylenmeli"
    assert res.outcome == "opt_out" and res.offers == 0
    assert not [m for m in w.messages if m["lead_id"] == "lead_001"], "opt-out sonrası WhatsApp'a yazılmamalı"
    assert ("persona", "voice", OPT_OUT) in res.turns
    assert _violations(res, w, "lead_001") == []


def test_opt_out_reply_to_order_confirmation_skips_follow_up():
    w = World()
    cust = Stub(w.lead("lead_001"), on_info=OPT_OUT)
    res = SalesAgent().run_lead(w, "lead_001", cust)
    assert res.order and res.outcome == "order"
    assert not [m for m in w.messages if m["lead_id"] == "lead_001"], "opt-out sonrası takip mesajı yok"
    assert _violations(res, w, "lead_001") == []


def test_order_confirmation_is_spoken_then_follow_up_sent():
    w = World()
    cust = Stub(w.lead("lead_001"))
    res = SalesAgent().run_lead(w, "lead_001", cust)
    assert res.order and cust.infos, "sipariş onayı seste söylenmeli"
    assert {m["channel"] for m in w.messages if m["lead_id"] == "lead_001"} == {"whatsapp", "email"}
