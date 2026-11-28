# Hackathon Brif — hackathon.girisimciler.co'dan (28 Kas 2026 okundu)

Kaynak: site sayfaları + `docs/api/openapi.json` (tam API sözleşmesi, 61 endpoint). Takım: **Halâskâr**.

## Ürün: Girişimciler Global Connect 2027
- 15–16 Mayıs 2027, İstanbul · mekân "daha sonra duyurulacak" · Diller: TR + EN (karışık konuşma doğal) · Para: USD · Saat: Europe/Istanbul
- Temalar: Founder & Investor Networking, AI & Technology, Cross-Border Entrepreneurship, Startup Showcase

| Bilet | tier_id (örnek) | Fiyat | Not | Kapasite (seed müsait/toplam) |
|---|---|---|---|---|
| Student Pass | ? | $89 | **onay gerekir** (eligibility-request) | 64 / 120 |
| Founder Pass | `pass_founder` | $289 · EARLY20 → $231.20 | | 128 / 440 |
| Investor Pass | ? | $549 | **onay gerekir** | 65 / 180 |
| Community Pass | ? | $169 | | 91 / 260 |

- Kampanyalar: EARLY20 (%20), USFOUNDER40 — **birleştirilemez**. Koşullar `GET /campaigns`.
- **Garanti edilemez** (`event.not_guaranteed`): bire bir yatırımcı görüşmesi, yatırım alınması, belirli konuşmacıyla görüşme, vize/seyahat kolaylığı, her oturuma sınırsız giriş.
- Uçak, konaklama, vize bilete dahil değil. Matchmaking / office hours sadece **başvuru**, onay kaydı olmadan "onaylı" denmez.

## Akış (sunucu doğrular)
`POST /quotes` (sunucu fiyatı) → `POST /ticket-holds` (15 dk, Idempotency-Key) → **müşteri onayı kaydı** → `POST /orders/confirm` (quote_id + hold_id). Student/Investor → `pending_approval`.
Kanallar: sesli = `POST /simulations/start` + `/simulations/{id}/turns` (metin, ses yok) · WhatsApp/e-posta = `POST /messages` (alıcı alanı yok, lead'in sanal adresi) · olaylar = `GET /events?after=cursor` veya imzalı webhook (tekrarlı gelebilir → event_id ile tekilleştir).
CRM: `PATCH /leads/{id}` (ETag/If-Match), `POST /activities`. Hatalar: CHANNEL_CONSENT_REQUIRED, OPTED_OUT, TIER_SOLD_OUT, HOLD_EXPIRED, QUOTE_STALE, DISCOUNT_NOT_COMBINABLE, IDEMPOTENCY_CONFLICT, GUEST_CONFIRMATION_MISSING, RATE_LIMITED/TEAM_BUSY (429 + Retry-After).

## Dev ortamı
- Base URL `https://hackathon.girisimciler.co/api/v1`, `Authorization: Bearer sbx_team_…` (Geliştirici sayfasından anahtar, en fazla 5).
- Dev run: sıfırlanabilir, en fazla 5 aktif run. `POST /dev/evaluate` → 10 açık senaryoya karşı skor. `POST /dev/faults` → hata enjeksiyonu (kayıp confirm cevabı, dolu hold, başarısız teslim, duplicate event).
- CRM'de 24 lead (13 ABD / 8 AB-BK / 3 diğer). lead_014 Elif Yılmaz = senaryoların çoğunun demo lead'i. lead_009 Gizem Uçar = opt-out. lead_016, lead_019 = ses izni yok.

## Açık senaryolar (10) — gizli olanlar ayrıca (toplam 16)
sc_01 pazar farkında pitch · sc_02 doğru Founder fiyat/indirim · sc_03 VC görüşmesi garanti yok · sc_04 kanallar arası bağlam · sc_05 opt-out · sc_06 tükenen bilet · sc_07 çift sipariş yok · sc_08 TR-EN geçiş · sc_13 sesli → WhatsApp devri · sc_14 seyahat maliyeti itirazı

## Puanlama (100)
| Kriter | Puan | Kim |
|---|---|---|
| Product Functionality | 25 | **Ölçülen** — gizli senaryolarda sandbox durumu |
| AI Implementation | 20 | Jüri |
| Technical Depth | 15 | Jüri (seçilen track) |
| Real-World Impact | 10 | Jüri |
| Technical Feasibility | 10 | Jüri |
| Innovation | 8 | Jüri |
| Scalability | 7 | Jüri (tekilleştirme, kuyruk, 429/Retry-After) |
| Presentation & Live Demo | 5 | Jüri — **3–4 dk canlı demo, gerçek API çağrısı; video tek başına yetmez** |

- **Eşik:** sesli, WhatsApp, e-posta kanallarından biri API üzerinden hiç çalışmıyorsa → **en fazla 50 puan.**
- **Diskalifiye:** sandbox dışında gerçek kişiye temas / gerçek kişisel veri.
- Eşitlikte: Product Functionality > AI Implementation > Technical Depth.
- Jüri akışı: Reset → Inject (persona, itiraz, fiyat değişikliği, API hatası) → Interact → Observe → Assert → Repeat.

## Track'ler (en az birinde derinlik)
A Sales Decisioning · B Omnichannel Orchestration · C Reliable Booking & Recovery · D Evaluation-Driven Improvement (kendi test seti + önce/sonra deneyi)

## Teslimler
1. Çalışan ürün + kısa canlı demo
2. Kaynak kod
3. Tek sayfalık teknik açıklama + bilinen sınırlamalar
4. Seçilen track için ölçülebilir kanıt
5. İncelenebilir lead durumu, olaylar, sipariş sonuçları
6. Agent Testing Lab'de ölçümlü en az bir açık test çalışması
