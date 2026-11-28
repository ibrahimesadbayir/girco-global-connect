# Track D kanıtı — Evaluation-Driven Agent Improvement

Aynı müşteri, aynı 24 lead, aynı rastgele tohum (seed=11). Müşteriyi bir LLM oynar (`learn/llm_customer.py`, Codex):
gizli bütçe, itiraz, dil, niyet skoru CRM'den gelir. Canlı API'ye istek atılmadı.

| Agent sürümü | Teklif | Kabul | Dönüşüm | Gelir | Kural ihlali |
|---|---|---|---|---|---|
| v1 — şablon akış, teklif sonrası takip mesajı (`be9dd3c`) | 21 | 0 | %0 | $0 | **21** (`contact_after_decline`) |
| v3 — teklif öncesi soru-cevap + bilgi bankası + özet kapanış + "hayır = son" (`3c3a0ba`) | 21 | **17** | **%81** | **$4.537** | **0** |

## Ne değişti, neden işe yaradı
Trashbox'ın sınıflandırdığı v1 kayıplarının neredeyse hepsi `value_unconvinced` ("ikna olmadım") çıktı. Sohbetler
okununca asıl sebep görüldü: müşteri fiyata değil **cevaplanmayan sorulara** takılıyordu ("Founder Pass matchmaking
başvurusu içeriyor mu?", "Community Pass AI oturumlarını kapsıyor mu?", "vergi dahil toplam fiyat ne?").

1. **Bilgi bankası** (`agent/kb.py`): sitedeki SSS, bilet kapsamları, program, iade, para birimi. Kayıtta olmayan bilgi uydurulmaz.
2. **Teklif öncesi soru-cevap:** teklif tek hak ve "hayır" sonrası konuşma bitiyor → bütün sorular teklif ÖNCESİ cevaplanır.
3. **Özet kapanış:** teklif = bilet adı + kapsam + nihai fiyat (USD) + dahil olmayanlar + "Almak ister misiniz?".
4. **"Hayır = son":** v1 reddeden müşteriye teşekkür + WhatsApp takibi gönderiyordu → 21 diskalifiye riski. v3'te sıfır.
5. **Anlama modülü** (`agent/understand.py`): yazıyla/tuzak sayıyla söylenen bütçe, baskın dil, kanal değiştirme isteği.

## Tekrarlanabilir değerlendirme
- `python -m evals.run` → 34 deterministik senaryo (10 açık + 12 gizli tahmin + 12 kırmızı takım): v0 12/22 → şimdi **34/34**, ihlal 0.
- `python -m learn.trashbox` → kayıp sohbetlerin nedenleri ve kaçan gelir (`runs/trashbox/REPORT.md`).
- `python -m sim.optimize` → 5 müşteri hipotezinde sağlam fiyat politikası araması, eğitim/test tohumları ayrı.
- `python -m learn.acceptance --update runs/llm_*.json` → kabul modeli sahadan öğrenir, gerçek(çi) sohbetlerle güncellenir.

## Bilinen sınırlamalar
- LLM müşteri organizatörün gerçek müşteri AI'ı değil; gerçek dönüşüm farklı çıkabilir. Kalibrasyon canlı koşularla yapılacak.
- Codex müşterisinin promptu v3 ölçümünden önce bir kez dengelendi; bu tablo iki sürümü AYNI (dengelenmiş) müşteriyle karşılaştırır.
