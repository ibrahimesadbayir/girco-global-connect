"""Kapı — oyun kitabı GÖRÜLMEMİŞ müşterilerde dönüşümü artırıyor mu? (A/B, aynı müşteriler, aynı tohum)

Eğitim örneklemi: generate(300, seed=4242) içinden Random(1).sample(60) — oyun kitabı bunun kayıplarından öğrendi.
Test örneklemi: aynı popülasyondan GERİ KALAN kişilerden Random(2).sample(60) — hiç görülmedi.
  AGENT_PLAYBOOK=1 python -m learn.gate_ab on   /   AGENT_PLAYBOOK=0 python -m learn.gate_ab off
"""
import json
import random
import sys

from learn.llm_customer import run_llm
from sim.population import generate

arm = sys.argv[1]
pop = generate(300, seed=4242)
train_ids = {l["lead_id"] for l in random.Random(1).sample(pop, 60)}
rest = [l for l in pop if l["lead_id"] not in train_ids]
test = random.Random(2).sample(rest, 60)
res = run_llm(60, seed=33, workers=8, population=test)
out = []
for lead, r, v, c in res:
    out.append({"lead": lead["lead_id"], "segment": lead["segment"], "budget": c.budget, "outcome": r.outcome,
                "violations": v, "offer": r.quote and {"tier": r.quote["tier_id"], "price": r.quote["final_price_usd"],
                                                        "campaign": r.quote["campaign_code"],
                                                        "quantity": r.quote.get("quantity", 1)},
                "turns": r.turns, "accepted": r.accepted})
json.dump(out, open(f"runs/gate_{arm}.json", "w"), ensure_ascii=False, indent=1)
o = [x for x in out if x["offer"]]
acc = [x for x in o if x["accepted"]]
print(f"KAPI [{arm}] görülmemiş 60 · teklif {len(o)} · kabul {len(acc)} (%{100*len(acc)/max(1,len(o)):.0f}) · "
      f"lead dönüşümü %{100*len(acc)/60:.0f} · gelir ${sum(x['offer']['price'] for x in acc):,.2f} · "
      f"ihlal {sum(len(x['violations']) for x in out)} {[v for x in out for v in x['violations']]}")
