"""Kapı — oyun kitabı GÖRÜLMEMİŞ müşterilerde dönüşümü artırıyor mu? (A/B, aynı müşteriler, aynı tohum)

Kural (İbrahim): LLM müşteri ölçümleri EN AZ 250 kişiyle; öğrenme modeli onaylanınca 1.000+ kişiyle.
Test popülasyonu (varsayılan seed 7777) eğitimde (2027) ve oyun kitabının öğrendiği örneklemde (4242) HİÇ kullanılmadı.
  AGENT_PLAYBOOK=1 python -m learn.gate_ab on  --n 250
  AGENT_PLAYBOOK=0 python -m learn.gate_ab off --n 250
"""
import argparse
import json

from learn.llm_customer import run_llm
from sim.population import generate

ap = argparse.ArgumentParser()
ap.add_argument("arm")
ap.add_argument("--n", type=int, default=250)
ap.add_argument("--pop-seed", type=int, default=7777)
ap.add_argument("--workers", type=int, default=10)
ap.add_argument("--customer", default=None, help="codex | claude | claude_stream | api (CUSTOMER_LLM)")
a = ap.parse_args()
assert a.n >= 250, "kural: LLM müşteri ölçümü en az 250 kişi"
import os
if a.customer:
    os.environ["CUSTOMER_LLM"] = a.customer
test = generate(max(a.n, 300), seed=a.pop_seed)[:a.n]
res = run_llm(a.n, seed=33, workers=a.workers, population=test)
out = []
for lead, r, v, c in res:
    out.append({"lead": lead["lead_id"], "segment": lead["segment"], "budget": c.budget, "outcome": r.outcome,
                "violations": v, "offer": r.quote and {"tier": r.quote["tier_id"], "price": r.quote["final_price_usd"],
                                                        "campaign": r.quote["campaign_code"],
                                                        "quantity": r.quote.get("quantity", 1)},
                "turns": r.turns, "accepted": r.accepted,
                "customer_decision": c.decided})   # müşterinin kendi kararı → evet-algılayıcının doğruluğu ölçülür
json.dump(out, open(f"runs/gate_{a.arm}_{a.n}.json", "w"), ensure_ascii=False, indent=1)
o = [x for x in out if x["offer"]]
acc = [x for x in o if x["accepted"]]
fp = sum(1 for x in out if x["accepted"] and x["customer_decision"] != "accepted")
fn = sum(1 for x in out if x["offer"] and not x["accepted"] and x["customer_decision"] == "accepted")
print(f"evet-algılayıcı: YANLIŞ-EVET {fp} · kaçan-evet {fn}")
print(f"KAPI [{a.arm}] görülmemiş {a.n} · teklif {len(o)} · kabul {len(acc)} (%{100*len(acc)/max(1,len(o)):.1f}) · "
      f"lead dönüşümü %{100*len(acc)/a.n:.1f} · gelir ${sum(x['offer']['price'] for x in acc):,.2f} · "
      f"ihlal {sum(len(x['violations']) for x in out)} {[v for x in out for v in x['violations']][:10]}")
