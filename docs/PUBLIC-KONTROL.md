# Public öncesi güvenlik taraması

Tarih: 29 Kasım 2026. Kapsam: bütün git geçmişi (`git fetch --all` sonrası `git log -p --all`, 25 ref, ~73 bin satır) ve çalışma ağacı (`.git`, `.venv` hariç). Geçmiş yeniden yazılmadı, force push yapılmadı.

## Sonuç: anahtar ya da token sızıntısı yok ✅
| Aranan | Geçmiş | Ağaç | Not |
|---|---|---|---|
| `sbx_team_` + gerçek anahtar | 0 | 0 | Yalnızca test sahtesi `sbx_team_TEST` (`sandbox/test_*.py`) ve yer tutucu `sbx_team_...` (`sandbox/README.md`). |
| `sk-…`, `sk-ant-` (OpenAI/Anthropic) | 0 | 0 | |
| `ghp_`, `gho_`, `github_pat_` | 0 | 0 | |
| `whsec_` (webhook sırrı) | 0 | 0 | |
| `ANTHROPIC_API_KEY=` / `OPENAI_API_KEY=` / `SANDBOX_API_KEY=` + değer | 0 | 0 | `.env.example` boş; README'de yalnızca `sbx_team_...`. |
| `Bearer <token>` | 0 | 0 | Yalnızca testte `Bearer sbx_team_TEST`. |
| AWS `AKIA…`, Google `AIza…`, Slack `xox…`, `PRIVATE KEY` | 0 | 0 | |
| Genel `api_key/token/secret/password = "<16+ karakter>"` | 0 | 0 | |
| Telefon numarası (`+90 5xx…`) | 0 | 0 | |
| Yerel yol `/Users/…` | 0 | 0 | |

## Gitignore ✅
- `.env` → `.gitignore:1`, `LIVE_UNLOCK` → `.gitignore:9`, `runs/*` → `.gitignore:6` (`git check-ignore -v` ile doğrulandı).
- Geçmişte hiç commit edilmemiş: `.env`, `LIVE_UNLOCK`, `runs/live_budget.json`, `.vercel/`. Geçmişte görülen tek env dosyası `.env.example`, o da boş.

## `docs/api/live_samples/` ✅
- Tek kayıt var: `20261128T180521_879117Z_POST_quotes_a1.json`. İçindeki başlık `"authorization": "Bearer ***"`, yani maskeli.
- Maskeleme kodda yapılıyor: `sandbox/client.py` `_mask_headers` her kayıtta Authorization'ı `Bearer ***` yapıyor (testi: `sandbox/test_client.py`, anahtarın dosyada geçmediğini doğruluyor).
- Kayıtta yalnızca sentetik `lead_001`, quote ve request id'leri var; kişisel veri yok.

## Dikkat edilmesi gerekenler (sızıntı değil, karar sizin) ⚠️
1. **Commit yazar e-postaları.** Public olunca GitHub'da herkes görebilir:
   - Ahmet'in 5 commit'i kişisel bir Gmail adresiyle (`assentz…@gmail.com`) yazılmış.
   - İbrahim'in 54 commit'i gerçek ad soyad ve `keyzap@ibrahim-MacBook-Air.local` ile yazılmış (bilgisayar adı, gerçek e-posta değil).
   - GitHub merge commit'leri zaten `noreply` adresiyle.
   - **Öneri:** hackathon için büyük olasılıkla sorun değil. Gizlemek istenirse iki yol var. (a) Bundan sonrası için: `git config user.email "<id>+<kullanıcı>@users.noreply.github.com"`. (b) Geçmişi temizlemek için `git filter-repo --mailmap mailmap.txt` + force push. (b) bütün açık PR'ları ve klonları bozar; teslim öncesi önerilmez, karar ekibin.
2. **`web/vercel-project.json`** ✅ gitignore'a alındı ve git takibinden çıkarıldı. Dosya yerelde duruyor, `web/deploy.sh` onu okuyor; yoksa nasıl oluşturulacağını söyleyip duruyor. Vercel `projectId`/`orgId` gizli anahtar değil (deploy için ayrıca token gerekir) ama eski commit'lerde hâlâ görünüyor. Geçmişten de silmek force push gerektirir, önerilmez.
3. **GitHub kullanıcı adı** `docs/IS-PAYLASIMI.md` içindeki clone URL'sinde ve merge commit mesajlarında geçiyor. Repo zaten bu hesapta olacağı için normal.
4. **Sentetik lead verisi** (`sim/seed.py`, `web/public/data.json`): adlar ve bütçeler kurgusal, hackathon sitesinden ya da üretilmiş. Gerçek kişi verisi değil.

## Public yapmadan hemen önce (son 5 dk)
```bash
git status --ignored | grep -E '\.env$|LIVE_UNLOCK'            # ignore listesinde görünmeli, staged olmamalı
git log -p --all | grep -E 'sbx_team_[A-Za-z0-9]{6,}|sk-[A-Za-z0-9_-]{16,}|ghp_|whsec_'   # boş olmalı
ls docs/api/live_samples/ && grep -ri authorization docs/api/live_samples/            # yalnızca "Bearer ***"
```
Canlı koşudan sonra `docs/api/live_samples/` altına yeni dosyalar gelecek. Commit etmeden önce bu üç komutu tekrar çalıştırın.
