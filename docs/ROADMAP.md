# Roadmap — Halâskâr · Global Connect (Cmt 28 Kas 19:00 → Paz 29 Kas 16:00)

Ayrıntılar: [HACKATHON-BRIEF.md](HACKATHON-BRIEF.md) · Kim ne yapıyor: [IS-PAYLASIMI.md](IS-PAYLASIMI.md)

## Kazanma ölçütü
> **Hiç kural ihlali yapmadan, en yüksek kârla satış yapan agent kazanır.** (GirCo ekibi)

Bu yüzden:
- Amaç **sipariş sayısı değil, toplam gelir**. Her müşteriye bütçesinin karşılayabildiği **en pahalı uygun bileti** öner. İndirim (EARLY20) sadece müşteri liste fiyatına "hayır" diyecekse, son çare olarak kullanılır.
- Tek bir ihlal (garanti vaadi, izinsiz temas, çift sipariş, uydurma fiyat, ikinci teklif) kârdan daha pahalıya patlar → kurallar **deterministik kod**, LLM'e bırakılmaz.
- Üç kanal (sesli, WhatsApp, e-posta) API üzerinden çalışmak **zorunda**. Biri eksikse puan tavanı 50 olur.

## Kısıtlar (GirCo ekibinden)
- Canlı API'ye **saatte 1 request**. Yaklaşık 19:00'dan 15:00'e kadar ~20 hak var, boşa harcanmaz.
- Chat başına **tek teklif**. İkinci teklif = eleme.
- Agent **kendi bilgisayarımızda** çalışır. Kod GitHub'da durur, 16:00'da repo **public** yapılır; teslim budur.
- Demo **İbrahim'in bilgisayarından**, 3–4 dakika, canlı API çağrısıyla yapılır.

## Strateji: önce kendi içimizde eğit, sonra gerçek veriyle düzelt
- **Eğitim sahası (`sim/`, İbrahim):** sahte müşteri (LLM, gizli bütçe/itiraz/dil), bilet kasası (fiyat, stok, EARLY20, hold, onay, idempotency) ve puanlayıcı (gelir + ihlal). Tek Python süreci; sunucu yok, canlı API'ye istek yok. Komut: `python -m sim.train`.
- **Agent (`agent/`, İbrahim):** sahada yüzlerce kez koşar, her sürüm gelir ve ihlal sayısıyla ölçülür (önce/sonra = Track D kanıtı).
- **Canlı request'ler:** gerçek cevaplar `docs/api/live_samples/`'a kaydedilir, saha ve agent bunlarla düzeltilir.
- **Ahmet:** dashboard, sunum, teknik açıklama ve GirCo ile iletişim. Eğitime bağımlı değil, beklemeden ilerler.

## Fazlar
| Saat | İbrahim (+Claude) | Ahmet (+Claude) |
|---|---|---|
| Cmt 19:30–21:00 | Eğitim sahası + agent v0 + `sim.train` | GirCo'ya request kuralını sor · kurulum · dashboard v0 (örnek veriyle) |
| Cmt 21:00–00:00 | Agent'ı sahada iyileştir; ilk canlı request'ler | Dashboard'u gerçek `sim` koşularına bağla, önce/sonra grafiği |
| Paz 00:00–09:00 | Saatlik canlı request → sahayı düzelt → yeniden eğit | Sunum iskeleti, `docs/TEKNIK.md` taslağı |
| Paz 09:00–13:00 | **10:00 agent dondurulur**, canlıda doğrulama | Dashboard son hali, slaytlar, demo akışı |
| Paz 13:00–16:00 | Demo provası ×3 · 14:30 kod dondurma | 15:30 repo public · README ve `.env` kontrolü |

## Canlı request bütçesi (~20 hak)
| # | Ne zaman | Amaç |
|---|---|---|
| 1–3 | 19:00–21:00 | Okuma: `/me`, `/tickets`, `/campaigns`, `/policies`, `/leads` → mock'u gerçeğe eşitle |
| 4–8 | 21:00–02:00 | Her kanalı tek tek doğrula: sesli oturum, WhatsApp, e-posta, quote, hold+sipariş |
| 9–15 | 02:00–09:00 | Tam agent, tek lead üzerinde; ardından `/dev/evaluate` |
| 16–19 | 09:00–13:00 | Donmuş sürümle tam koşu + evaluate (kanıt) |
| 20 | 13:00–15:00 | Demo provası / yedek |

> Not: "1 request"in tam olarak neyi kapsadığını (tek HTTP çağrısı mı, bir koşu mu) GirCo'dan bir kez daha teyit et. Tek HTTP çağrısıysa 4–15. satırlar tek adımlara bölünür.
