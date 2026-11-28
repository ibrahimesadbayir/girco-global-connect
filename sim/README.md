# sim — Eğitim sahası (Sahibi: İbrahim)

Canlı API'ye istek atmadan agent'ı koşturur ve ölçer. Sunucu yok, tek Python süreci.

| Dosya | Ne yapar |
|---|---|
| `seed.py` | Siteden alınan veri: 4 bilet, kampanyalar, 24 lead (izinler, bütçe, itiraz) |
| `world.py` | Bilet kasası + CRM: quote, hold, onay, sipariş, mesaj. Gerçek API'nin hata kodlarıyla |
| `customer.py` | Sahte müşteri. Gizli bütçe (CRM ±%20), dil (TR/EN/karışık), itiraz, tuzak sorular. `CUSTOMER_MODE=llm` → Claude oynar |
| `judge.py` | İhlal avcısı: garanti vaadi, teklifsiz fiyat, ikinci teklif, izinsiz temas, çift sipariş, onaysız sipariş |
| `train.py` | 24 lead × N tekrar → gelir, dönüşüm, ihlal; `--sweep` ile parametre taraması; `runs/`'a sonuç |

```bash
.venv/bin/python -m sim.train --reps 30 --sweep
```
