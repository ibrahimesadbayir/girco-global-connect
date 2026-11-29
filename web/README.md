# web — Vercel'deki CRM sayfası

Canlı: https://halaskar-crm.vercel.app (Vercel projesi `halaskar-crm`)

Güncel agent'ı eğitim sahasında 24 lead üzerinde koşturur ve sonucu CRM tablosu olarak gösterir: aşama değişimi, teklif, sipariş, ihlal, kanal kanal sohbet geçmişi. Canlı API'ye istek atmaz.

**Entegrasyon / API** sekmesi (`web/integration.py`): hackathon Geliştirici sayfasındaki uçlar, hata kodları, olay teslimi ve sipariş akışı bizim kodumuzla eşleştirilir. Kod konumları build anında `agent/` ve `sandbox/` taranarak bulunur; hata sayaçları saha koşusundan ve `evals/` test setinden sayılır; senaryo matrisi açık senaryoları gerçekten koşturur. Anahtar, team_id ve run_id okunmaz, yazılmaz.

```bash
.venv/bin/python -m web.build                     # web/public/data.json'u yeniden üret
cd web/public && npx vercel deploy --prod --yes   # yayınla (ilk seferde projeyi halaskar-crm'e bağla)
```

**Giriş haritası** (Genel bakış'ın en üstü): `data.json`'daki siparişler ülke ve şehir bazında toplanır; ülkeler gelire göre renklenir, satış yapılan her şehirden İstanbul'a bir yay çizilir, yanında gelire göre ülke sıralaması durur (satıra tıklayınca Leadler o ülkenin siparişleriyle açılır). Dış CDN yok: ülke şekilleri `web/public/world-110m.json` içinde, önceden Mercator'a izdüşürülmüş SVG path olarak durur.

- Kaynak: [world-atlas](https://github.com/topojson/world-atlas) 2.0.2 `countries-110m.json` (ISC lisansı, © 2013-2019 Michael Bostock), o da [Natural Earth](https://www.naturalearthdata.com/) 1:110m verisinden (kamu malı) türetilmiştir.
- Yeniden üretmek gerekmez; gerekirse: `python3 -m web.make_world <world-atlas>/countries-110m.json`
