# web — Vercel'deki CRM sayfası

Canlı: https://halaskar-crm.vercel.app (Vercel projesi `halaskar-crm`)

Güncel agent'ı eğitim sahasında 24 lead üzerinde koşturur ve sonucu CRM tablosu olarak gösterir: aşama değişimi, teklif, sipariş, ihlal, kanal kanal sohbet geçmişi. Canlı API'ye istek atmaz.

```bash
.venv/bin/python -m web.build                     # web/public/data.json'u yeniden üret
cd web/public && npx vercel deploy --prod --yes   # yayınla (ilk seferde projeyi halaskar-crm'e bağla)
```
