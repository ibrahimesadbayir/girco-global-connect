# sandbox/ — canlı API istemcisi

> ⚠️ Canlı API'ye **saatte 1 request** hakkımız var. Bu klasördeki kod bunu kodla korur; yine de her çağrıyı bilinçli planla.

## Dosyalar
| Dosya | Ne |
|---|---|
| `client.py` | `SandboxClient` (httpx): Bearer auth, otomatik Idempotency-Key, tipli `ApiError`, 429/503'te Retry-After'a uyup aynı key ile tekrar, `PATCH /leads` için ETag/If-Match, `X-Request-Id` + `X-RateLimit-*` loglama, bütçe kilidi, örnek kaydı |
| `live_world.py` | `LiveWorld`: `sim.world.World` ile aynı imzalar → `agent/agent.py` değişmeden canlıya bağlanır. Eşlenemeyen yerler `TODO(live)` |
| `test_client.py` | MockTransport testleri (canlıya hiç gitmez) |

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

## İlk 3 canlı request önerisi (bilgi / istek oranına göre)
1. **`GET /leads?limit=200`**: 24 lead'in tamamı tek çağrıda. Gerçek Lead şemasını (ad, `market`, `segment`, bütçe, `key_objection`, `permissions`) gösterir. `live_world._norm_lead`'deki TODO'ların çoğunu ve `sim/seed.py` LEADS'i düzeltir. Cevap başlıklarındaki `X-RateLimit-*` gerçek kotayı da söyler.
2. **`GET /tickets`**: Tier şeması: fiyat alanının adı, onay gereksinimi, uygun segmentler, canlı `availability`. `seed.TIERS`'teki tahmini tier_id'leri ve `_norm_tier`'ı düzeltir.
3. **`GET /campaigns`**: Kampanya kuralları (`USFOUNDER40` koşulları şu an tahmin). Gelir doğrudan buna bağlı, çünkü `agent/policy.py` indirimi bu kurallara göre seçiyor.

Sonrası: run başladıktan sonra **`GET /runs/{run_id}/state`** tek çağrıda leads (stage, izinler, version), stok, siparişler, sayaçlar ve son olay cursor'ını verir. Bir aksiyonun öncesi/sonrası farkını görmek için en verimli çağrı budur. `run_id` web panelinde görünmüyorsa önce `GET /me` (team_id, run_id, scopes).
