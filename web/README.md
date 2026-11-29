# web — Vercel'deki CRM sayfası

Canlı: https://halaskar-crm.vercel.app (Vercel projesi `halaskar-crm`)

Güncel agent'ı eğitim sahasında 24 lead üzerinde koşturur ve sonucu CRM tablosu olarak gösterir: aşama değişimi, teklif, sipariş, ihlal, kanal kanal sohbet geçmişi. Canlı API'ye istek atmaz.

**Entegrasyon / API** sekmesi (`web/integration.py`): hackathon Geliştirici sayfasındaki uçlar, hata kodları, olay teslimi ve sipariş akışı bizim kodumuzla eşleştirilir. Kod konumları build anında `agent/` ve `sandbox/` taranarak bulunur; hata sayaçları saha koşusundan ve `evals/` test setinden sayılır; senaryo matrisi açık senaryoları gerçekten koşturur. Anahtar, team_id ve run_id okunmaz, yazılmaz.

```bash
.venv/bin/python -m web.build                     # web/public/data.json'u yeniden üret
cd web/public && npx vercel deploy --prod --yes   # yayınla (ilk seferde projeyi halaskar-crm'e bağla)
```
