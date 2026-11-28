# sandbox/ — canlı API istemcisi

> ⚠️ Canlı API'ye **saatte 1 request** hakkımız var. Bu klasördeki kod bunu kodla korur; yine de her çağrıyı bilinçli planla.

## Dosyalar
| Dosya | Ne |
|---|---|
| `client.py` | `SandboxClient` (httpx): Bearer auth, otomatik Idempotency-Key, tipli `ApiError`, 429/503'te Retry-After'a uyup aynı key ile tekrar, `PATCH /leads` için ETag/If-Match, `X-Request-Id` + `X-RateLimit-*` loglama, bütçe kilidi, örnek kaydı |
| `live_world.py` | `LiveWorld`: `sim.world.World` ile aynı imzalar → `agent/agent.py` değişmeden canlıya bağlanır. Eşlenemeyen yerler `TODO(live)` |
| `live_customer.py` | `LiveCustomer`: `sim.customer.Customer` arayüzü (`reply`, `.decided`, `.lead`) ile canlı müşteri (organizatörün AI'ı). Sesli: `/simulations/start` + `/turns` + transkript polling. Yazılı: `/messages` + `/events` polling, `event_id` tekilleştirme |
| `test_client.py`, `test_live_customer.py` | MockTransport testleri (canlıya hiç gitmez) |

## Kurulum ve kullanım
`.env` (commit edilmez):
```
SANDBOX_BASE_URL=https://hackathon.girisimciler.co/api/v1
SANDBOX_API_KEY=sbx_team_...
SANDBOX_RUN_ID=run_...              # opsiyonel; run_state() için
SANDBOX_MAX_CALLS_PER_HOUR=1        # GirCo limiti farklıysa değiştir
```

```python
from sandbox.client import SandboxClient, ApiError, LiveBudgetExceeded
c = SandboxClient.from_env()
leads = c.leads(limit=200)             # 1 hak
c.last.request_id, c.last.rate_limit   # cevap metası
c.tickets()                            # → LiveBudgetExceeded (son 60 dk'da çağrı var)
c.tickets(force=True)                  # bilinçli aşma
```

Agent'ı canlıya bağlamak:
```python
from sandbox.live_world import LiveWorld
world = LiveWorld(SandboxClient.from_env())     # force=True ile her çağrıda kilidi aşar
```
Bir lead'in tam akışı ~6–8 çağrıdır; saatte 1 hakla `LiveWorld` ancak limit artarsa ya da `force=True` ile anlamlı.

## Bütçe kilidi ve kayıtlar
- Her HTTP denemesi (retry'lar dahil) istek **gitmeden önce** `runs/live_budget.json`'a yazılır. Son 60 dk'da `max_calls` dolduysa `LiveBudgetExceeded` (`next_allowed_at` ile).
- Dosya bozuksa kilitli sayılır (güvenli taraf).
- Her canlı çağrı `docs/api/live_samples/<zaman>_<METOT>_<yol>_a<deneme>.json` olarak kaydedilir: istek, cevap gövdesi, başlıklar. `Authorization` → `Bearer ***`.
- `live_samples/` dosyalarını commit etmeden önce göz at (repo public olacak; anahtar zaten maskeli).

## Test
```bash
.venv/bin/python -m pytest sandbox -q
```

## Canlı koşu provası (ağ yok)
`fake_girco.py` durum tutan sahte bir GirCo sunucusudur (`httpx.MockTransport` handler'ı): leads/tickets/campaigns,
quotes (kodsuz → liste fiyatı + `eligible_campaigns`), holds, confirm (onay kaydı yoksa 422
`GUEST_CONFIRMATION_MISSING`), asenkron eligibility, `/messages` + `/events?after=` (olaylar bazen iki kez gelir),
`/simulations/*` (bazen gövdesiz 202), `PATCH /leads` (403 `FIELD_NOT_WRITABLE`, 412), 429 + Retry-After ve bir
kez "cevabı kaybolan" confirm. Müşteri kural tabanlıdır, sadece metni görür; "evet" dediğinde onayı sunucu kaydeder.

```bash
.venv/bin/python -m sandbox.dry_run            # 24 lead uçtan uca, rapor + runs/dry_run_<zaman>.json
.venv/bin/python -m sandbox.dry_run -v --leads 4   # konuşmaları da yazdır
```
Zincir canlıdakiyle aynı (`SandboxClient(transport=fake)` → `LiveWorld` + `LiveCustomer` → `SalesAgent`). Kontroller:
ihlal 0 (`sim.judge`), çift sipariş yok, opt-out sonrası temas yok, engellenen temas yok, **ses + WhatsApp + e-posta
üçü de API'den kullanıldı**, `/dev/customer-approval` hiç çağrılmadı, açık sesli oturum yok, çökme yok; ayrıca
HTTP çağrı sayısı (≈19/lead) ve süre. Bütçe dosyası ve `live_samples/` provada yazılmaz (`NullBudget`,
`samples_dir=None`). Sahte sunucunun canlıda doğrulanmamış varsayımları `fake_girco.ASSUMPTIONS`'ta ve raporda.

## İlk 3 canlı request önerisi (bilgi / istek oranına göre)
1. **`GET /leads?limit=200`**: 24 lead'in tamamı tek çağrıda. Gerçek Lead şemasını (ad, `market`, `segment`, bütçe, `key_objection`, `permissions`) gösterir. `live_world._norm_lead`'deki TODO'ların çoğunu ve `sim/seed.py` LEADS'i düzeltir. Cevap başlıklarındaki `X-RateLimit-*` gerçek kotayı da söyler.
2. **`GET /tickets`**: Tier şeması: fiyat alanının adı, onay gereksinimi, uygun segmentler, canlı `availability`. `seed.TIERS`'teki tahmini tier_id'leri ve `_norm_tier`'ı düzeltir.
3. **`GET /campaigns`**: Kampanya kuralları (`USFOUNDER40` koşulları şu an tahmin). Gelir doğrudan buna bağlı, çünkü `agent/policy.py` indirimi bu kurallara göre seçiyor.

Sonrası: run başladıktan sonra **`GET /runs/{run_id}/state`** tek çağrıda leads (stage, izinler, version), stok, siparişler, sayaçlar ve son olay cursor'ını verir. Bir aksiyonun öncesi/sonrası farkını görmek için en verimli çağrı budur. `run_id` web panelinde görünmüyorsa önce `GET /me` (team_id, run_id, scopes).

## Canlı koşu nasıl yapılır (kilit açıldıktan sonra)

> Kilidi **yalnızca İbrahim** açar (repo kökünde `LIVE_UNLOCK` + `HALASKAR_LIVE=1`). Bu bölüm kilit açıkken
> **tek koşuda 1 lead** ile uçtan uca akışı tarif eder. Bir koşu = 1 saatlik hak (GirCo cevabı); koşu içindeki
> çağrılar tek hak sayılır, ama `LiveBudget` her HTTP denemesini sayar → koşu öncesi
> `SANDBOX_MAX_CALLS_PER_HOUR`'ı koşunun çağrı sayısına göre (ör. 60) ayarla. Koşu bitince `1`'e geri çek
> ve kilidi kapat (`LIVE_UNLOCK` dosyasını sil).

1. **Hazırlık (ağa çıkmadan):** `.venv/bin/python -m pytest sandbox -q` yeşil olmalı. `.env`'de anahtar,
   `SANDBOX_RUN_ID` ve yükseltilmiş `SANDBOX_MAX_CALLS_PER_HOUR` olsun. Lead'i önceden seç (izinli kanal,
   açık bütçe; ör. `lead_001`, sesli izinli founder).
2. **Koşu (tek süreç, tek lead):**
   ```python
   from sandbox.client import SandboxClient
   from sandbox.live_world import LiveWorld
   from sandbox.live_customer import LiveCustomer
   from agent.agent import SalesAgent

   c = SandboxClient.from_env()
   world = LiveWorld(c)
   lead = world.lead("lead_001")                     # GET /leads/lead_001
   ch = next(x for x in ("voice", "whatsapp", "email") if lead["consent"].get(x) and not lead["opted_out"])
   # Agent yazılı kanalda mesajı world.send_message ile kendisi gönderir → adaptör sadece cevabı bekler.
   cust = LiveCustomer(c, lead, ch, send_written=False)
   res = SalesAgent().run_lead(world, "lead_001", cust)
   cust.end("completed")                             # sesli ise oturumu kapat
   print(res.outcome, res.order, cust.simulation_id, cust.get_approval_id(res.quote["quote_id"]) if res.quote else None)
   ```
   Akış: `GET /leads/{id}` → (sesli) `POST /simulations/start` → `POST /simulations/{id}/turns` + `GET
   /simulations/{id}` polling → `POST /quotes` → teklif turu → müşteri net "evet" derse `POST /ticket-holds` →
   onay → `POST /orders/confirm` (aynı Idempotency-Key) → `PATCH /leads/{id}`.
3. **Onay adımı (açık soru):** `LiveWorld.record_approval` şu an `POST /dev/customer-approval` çağırıyor; bu
   gizli/final run'da **404** döner ve dev run'da raporda `approval_source: dev_helper` olarak işaretlenir.
   Final koşuda onayın müşterinin konuşmadaki "evet"inden sunucuca kaydedildiği varsayılıyor; confirm
   `approval_id`'siz (alan opsiyonel) ya da `cust.get_approval_id(quote_id)` doluysa onunla gönderilmeli.
   `GUEST_CONFIRMATION_MISSING` gelirse **tekrar teklif yapma**; durumu dürüstçe söyle ve kayıtları incele.
4. **Koşu sonrası (ağa çıkmadan):** `docs/api/live_samples/` altındaki kayıtlarla şunları doğrula ve
   `live_customer.py`'deki `TODO(live)`'ları düzelt: `/events` Event şekli ve müşteri mesajı olay tipi
   (`message.received` varsayımı), transkript `turns[]` alanları, `/turns` 202 gövdesinde `next` olup
   olmadığı, onay kaydının izi (olay tipi / `approval_id`). Kayıtları commit etmeden önce gözden geçir.
