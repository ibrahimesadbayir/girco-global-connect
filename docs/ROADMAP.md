# Roadmap — Global Connect (Cmt 28 Kas 18:30 → Paz 29 Kas 16:00)

Teslim: **repo + canlı demo + sunum** · Puan: 25 sandbox (gizli senaryolar) + 75 jüri
Kısıt: canlı API'ye **21 request, saatte 1** · chat başına **tek teklif** (ikincisi eleme)

> Jüri 75 puan → demo ve hikâye en az agent kadar önemli. Dashboard ve sunum "sonradan" değil, paralel kol.

## Faz 0 — Kurulum · Cmt 18:30–19:30
| İbrahim | Ahmet |
|---|---|
| Repo iskeleti, `contracts/`, `sandbox/base.py` ✅ | Repoyu klonla, `.venv` kur, `make_example` çalıştır |
| Organizatörden gelen API dokümanını oku | Organizatöre açık soruları sor (aşağıda) |

**Çıkış kriteri:** ikimiz de `main`'i çekip çalıştırabiliyoruz.

## Faz 1 — Uçtan uca MVP · Cmt 19:30–23:00
| İbrahim | Ahmet |
|---|---|
| `sim/` mock sandbox + 1.000 persona (550/350/100) | `dashboard/` v0: koşu listesi, dönüşüm %, bölge kırılımı (örnek veriyle) |
| `agent/` v0: kurallar + karar motoru + tek LLM çağrısı | `dashboard/` evrim grafiği (`history.json`) |
| `sandbox/live.py` (doküman gelince) | `presentation/` slayt iskeleti |

**Çıkış kriteri:** `python -m agent.run --mock` → `runs/mock_*.json` → dashboard'da görünüyor.
**Milestone M1 (23:00):** ilk gerçek koşu agent v0 ile.

## Faz 2 — Gece: evrim + gerçek koşular · Cmt 23:00 → Paz 08:00
| İbrahim | Ahmet |
|---|---|
| `evolve/` offline evrim (mock'ta, DRY_RUN ucuz → LLM'li pahalı) | Koşu sonrası otomatik dashboard yenileme, koşular arası karşılaştırma |
| Her gerçek koşudan sonra mock'u gerçeğe kalibre et | Sohbet görüntüleyici (tek sohbeti tur tur oku) |
| **Nöbet 05:00–10:00** | **Nöbet 00:00–05:00** — her koşudan sonra kontrol listesi |

Nöbet kontrol listesi (her saat): koşu bitti mi · ihlal = 0 · hata sayısı · dönüşüm önceki koşuya göre · anormallikte diğerini uyandır.

## Faz 3 — Şampiyonu dondur + cila · Paz 08:00–13:00
| İbrahim | Ahmet |
|---|---|
| 10:00'da şampiyonu dondur (kalan koşular = donmuş şampiyon) | Dashboard son hali, mobil kontrol |
| Sunumun hikâyesi + rakamlar | Slayt tasarımı, ekran görüntüleri |
| README: mimari + nasıl çalışır | 60–90 sn yedek demo videosu |

## Faz 4 — Teslim · Paz 13:00–16:00
- **14:00** son gerçek koşu (21.) · **14:30 kod dondurma** — `main`'e sadece kritik fix
- 14:30–15:30 demo provası ×2 (kim ne söyler, hangi ekran)
- **15:30** teslim formu (repo linki, video, açıklama) — 16:00'ı bekleme

## 21 gerçek koşu planı
| Koşu | Saat (yaklaşık) | Amaç |
|---|---|---|
| 1–3 | 18:00–21:00 | Keşif: API davranışı, ham log → mock kalibrasyonu |
| 4–15 | 21:00–09:00 | Şampiyon vs. challenger (evrimden gelen en iyi 2 genom) |
| 16–21 | 09:00–14:00 | Donmuş şampiyon — istikrarlı puan |

## Organizatöre sorulacaklar (Ahmet)
- 21 request'e ne sayılıyor: sadece koşu başlatmak mı, her GET/POST mu?
- Final puan: en iyi koşu / son koşu / ortalama / toplam?
- Test/staging endpoint var mı? `/events` webhook mu polling mi?
- Bir koşunun süre limiti ve eşzamanlı istek limiti?
