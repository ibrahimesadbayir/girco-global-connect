"""Konuşma metinleri (TR / EN). Sahibi: konuşma rolü. Fiyat yalnızca {price} yer tutucusuyla, quote'tan gelir.

Kurallar (docs/HACKATHON-BRIEF.md → "söylenebilir" bilgi):
- Garanti yok (yatırımcı görüşmesi, yatırım, konuşmacı, vize/seyahat, sınırsız giriş). Matchmaking = başvuru.
- Uçak, konaklama, vize DAHİL DEĞİL. Rakam yalnızca {price} (quote) ile; bütçe rakamı asla metne yazılmaz.
- Takip mesajlarında (WhatsApp/e-posta) bütçe/rol/amaç SORULMAZ — "bütçe", "rolünüz", "budget", "your role" geçmez.
- Türkçe ek uyumu sorunu olmasın diye şehir/ülke "X merkezli" / "based in X" kalıbıyla kullanılır.
"""
from __future__ import annotations

T = {
    "greet": ("Merhaba {name}, ben Girişimciler Global Connect ekibinden {verb}. {dates} tarihinde İstanbul'da "
              "dünyanın dört bir yanındaki Türk girişimcileri buluşturuyoruz; {loc} merkezli diaspora kurucu ve "
              "yatırımcılarını da aramızda görmek istiyoruz. Birkaç dakikanız var mı?",
              "Hi {name}, I'm {verb} from the Girişimciler Global Connect team. On {dates} we bring Turkish founders "
              "from around the world together in Istanbul, and we'd love to have the diaspora based in {loc} there too. "
              "Do you have a couple of minutes?"),
    "short_ack": ("Tabii, kısa tutuyorum.", "Sure, I'll keep it short."),
    "confirm_written": ("Evet, yazılı olarak teyit ediyorum:", "Yes, I confirm in writing:"),
    "hello": ("Merhaba {name}, ben Girişimciler Global Connect ekibinden arıyorum; {dates}, İstanbul.",
              "Hi {name}, this is the Girişimciler Global Connect team; {dates}, Istanbul."),
    "ask_needs": ("Size en uygun seçeneği önerebilmem için: şu an hangi roldesiniz ve etkinlikten ne bekliyorsunuz? "
                  "Bilet için aklınızda bir bütçe var mı?",
                  "So I can suggest the best fit: what's your current role, what do you hope to get from the event, "
                  "and do you have a ticket budget in mind?"),

    "switch_ack": ("Tabii, hiç sorun değil; {ch} üzerinden devam ediyorum.", "Of course, no problem; I'll continue on {ch}."),
    "chname_whatsapp": ("WhatsApp", "WhatsApp"),
    "chname_email": ("e-posta", "e-mail"),
    "thanks_bye": ("Anlıyorum, zaman ayırdığınız için teşekkürler. İyi günler dilerim.",
                   "Understood, thank you for your time. Have a good day."),
    "budget_pref_q": ("Size en doğru seçeneği sunabilmem için: bilette daha ekonomik bir seçeneği mi, yoksa tam kapsamlı "
                      "olanı mı tercih edersiniz?",
                      "So I can offer the right option: would you prefer a more economical option, or the full-scope one?"),
    "team_q": ("Bu arada, ekibinizden ya da kurucu ortağınızdan sizinle birlikte katılmak isteyen var mı? Varsa "
               "biletleri tek seferde birlikte ayarlayabilirim.",
               "By the way, is anyone from your team or a co-founder planning to join you? If so, I can arrange "
               "the passes together in one go."),
    "offer_group": ("Özetle: {n} kişilik {tier} öneriyorum; her bilete {scope} dahil. {n} biletin TOPLAM tutarı ${price:.2f} (USD); "
                    "uçak, konaklama ve vize hariç. İade kuralı: etkinliğe 30 günden fazla süre varken kısmi iade, son 30 günde iade yok. Almak ister misiniz? Onaylıyorsanız \"Evet, alıyorum\" demeniz yeterli.",
                    "To sum up: I'd recommend {n} {tier}es; each includes {scope}. The TOTAL for all {n} passes is ${price:.2f} "
                    "(USD); flights, accommodation and visas are not included. Refund rule: a partial refund more than 30 days before the event, no refund in the last 30 days. Would you like to get it? If so, just say \"Yes, I'll take it\"."),
    "tier_scope": ("Size uygun gördüğüm bilette {scope} var.", "The pass I'd suggest for you includes {scope}."),
    "any_more_q": ("Bilet önermeden önce aklınızda başka bir soru var mı?",
                   "Before I suggest a pass, is there anything else you'd like to know?"),
    "no_record": ("Bu konuda kayıtlı bir bilgim yok, o yüzden tahmin yürütüp söz vermek istemem.",
                  "I don't have recorded information on that, so I'd rather not guess or promise anything."),
    "ask_budget_only": ("Teşekkürler, bu çok yardımcı oldu. Size en doğru bileti önerebilmem için bilete ayırmayı "
                        "düşündüğünüz bir bütçe aralığı var mı?",
                        "Thanks, that really helps. To recommend the right pass, is there a budget range you have in "
                        "mind for the ticket?"),
    "ask_role_goal": ("Not aldım. Şu an hangi roldesiniz ve etkinlikten en çok ne bekliyorsunuz?",
                      "Noted. What's your current role, and what would you most like to get from the event?"),

    # ---- itirazlar: önce dürüst sınır, sonra brief'teki somut değer
    "obj_investor_match": ("Açık olmak isterim: birebir yatırımcı görüşmesi ya da yatırım bilete dahil değil. "
                           "Investor-Founder Matchmaking için başvuru yapabilirsiniz; onay kontenjana bağlı. "
                           "Programda ayrıca Founder & Investor Networking oturumları ve Startup Showcase var; "
                           "yatırımcılarla tanışma fırsatlarını iki gün boyunca oradan değerlendirebilirsiniz.",
                           "To be transparent: 1:1 investor meetings or investment are not part of the pass. "
                           "You can apply for Investor-Founder Matchmaking; approval depends on capacity. "
                           "The programme also has Founder & Investor Networking sessions and the Startup Showcase, "
                           "so over two days you can pursue those connections yourself."),
    "obj_online_value": ("Online'da bağlantı kurulabilir ama güven çoğu zaman yüz yüze oluşuyor. İki gün boyunca "
                         "Founder & Investor Networking, Startup Showcase ve AI & Technology oturumlarında İstanbul "
                         "ekosistemi ve dünyanın farklı yerlerinden diaspora girişimcileriyle aynı salonda olacaksınız; "
                         "program Türkçe ve İngilizce.",
                         "You can connect online, but trust usually forms in person. Over two days, the Founder & "
                         "Investor Networking, the Startup Showcase and the AI & Technology sessions put you in the "
                         "same room as the Istanbul ecosystem and diaspora founders from around the world; the "
                         "programme runs in Turkish and English."),
    "obj_fit": ("Rolünüze göre en uygun bileti seçiyorum. {role_fit} Öğrenci ve yatırımcı biletleri onaya tabi; "
                "uygunluğu ben kontrol ediyorum.",
                "I'll match the ticket to your role. {role_fit} Student and investor passes require approval, "
                "and I'll check eligibility for you."),
    "obj_travel": ("Net olayım: uçak, konaklama ve vize bilete dahil değil. Etkinlik 15–16 Mayıs 2027'de iki gün; "
                   "tarihler belli olduğu için yolculuğu şimdiden planlayabilirsiniz. Diaspora ve İstanbul "
                   "ekosistemini tek seferde, tek yerde bulmak yolculuğu değerli kılan kısım.",
                   "To be clear: flights, accommodation and visas are not included. The event runs over two days, "
                   "15–16 May 2027, so you can plan the trip well ahead. Meeting the diaspora and the Istanbul "
                   "ecosystem in one place, in one trip, is what makes it worthwhile."),
    # müşteri itiraz sonrası kampanya / indirim sorarsa — kod adı ve rakam söylenmez
    "obj_discount": ("Size uygun bir kampanya varsa fiyata zaten sistem tarafından uygulanıyor; bunun dışında ek "
                     "indirim yapamıyorum, ve her kampanya her bölge için geçerli olmuyor.",
                     "If a campaign applies to you, the system already includes it in the price; I can't add any "
                     "other discount, and not every campaign is available in every region."),

    # rol cümleleri (obj_fit içine)
    "fit_founder": ("Kurucular için Founder Pass öne çıkıyor; Founder & Investor Networking ve Startup Showcase odaklı.",
                    "For founders the Founder Pass stands out, built around Founder & Investor Networking and the "
                    "Startup Showcase."),
    "fit_investor": ("Yatırımcılar için Investor Pass var; Startup Showcase ve Founder & Investor Networking odaklı.",
                     "For investors there's the Investor Pass, centred on the Startup Showcase and Founder & Investor "
                     "Networking."),
    "fit_operator": ("Ürün ve teknoloji tarafındakiler için Founder Pass ve Community Pass seçenekleri var; "
                     "AI & Technology oturumları ilginizi çekecektir.",
                     "For product and tech people there are the Founder Pass and the Community Pass; the AI & "
                     "Technology sessions should interest you."),
    "fit_student": ("Öğrenciler için Student Pass ve Community Pass var.",
                    "For students there are the Student Pass and the Community Pass."),

    # ---- teklif öncesi değer cümlesi (pazar + rol + varsa şirket/hedef)
    "value_founder": ("{detail}{loc} merkezli bir kurucu olarak sizin için öne çıkanlar: Founder & Investor Networking, "
                      "Startup Showcase ve {region}–Türkiye hattında iş kuranlara yönelik Cross-Border "
                      "Entrepreneurship teması. Kulağa uygun geliyor mu?",
                      "{detail}As a founder based in {loc}, the highlights for you are Founder & Investor Networking, "
                      "the Startup Showcase and the Cross-Border Entrepreneurship track for people building across "
                      "the {region}–Turkey corridor. Does that sound relevant?"),
    "value_investor": ("{detail}{loc} merkezli bir yatırımcı olarak Startup Showcase'te diaspora girişimlerini tek "
                       "salonda görebilir, {region}–Türkiye hattındaki Cross-Border Entrepreneurship oturumlarında "
                       "yeni fırsatlara bakabilirsiniz. Kulağa uygun geliyor mu?",
                       "{detail}As an investor based in {loc}, you can see diaspora startups in one room at the "
                       "Startup Showcase and explore cross-border opportunities along the {region}–Turkey corridor. "
                       "Does that sound relevant?"),
    "value_operator": ("{detail}{loc} merkezli bir ürün/teknoloji profesyoneli olarak AI & Technology oturumları ve "
                       "{region}–Türkiye hattındaki diaspora ağıyla yüz yüze networking sizin için öne çıkıyor. "
                       "Kulağa uygun geliyor mu?",
                       "{detail}As a product and tech professional based in {loc}, the AI & Technology sessions and "
                       "in-person networking with the diaspora across the {region}–Turkey corridor stand out for "
                       "you. Does that sound relevant?"),
    "value_student": ("{detail}{loc} merkezli bir öğrenci olarak AI & Technology oturumları ve girişimcilerle yüz "
                      "yüze networking kariyeriniz için iyi bir başlangıç olur. Kulağa uygun geliyor mu?",
                      "{detail}As a student based in {loc}, the AI & Technology sessions and meeting founders in "
                      "person are a strong start for your career. Does that sound relevant?"),
    "value_detail": ("{company} için hedefiniz {goal}; ", "With {company} in mind, "),

    "offer": ("Özetle: size {tier} öneriyorum; {scope} dahil. Tek kişilik biletin nihai fiyatı ${price:.2f} (USD){camp}; uçak, konaklama ve vize "
              "hariç. İade kuralı: etkinliğe 30 günden fazla süre varken kısmi iade, son 30 günde iade yok. Almak ister misiniz? Onaylıyorsanız \"Evet, alıyorum\" demeniz yeterli.",
              "To sum up: I'd recommend the {tier}; it includes {scope}. The final price for one pass is ${price:.2f} (USD){camp}; flights, "
              "accommodation and visas are not included. Refund rule: a partial refund more than 30 days before the event, no refund in the last 30 days. Would you like to get it? If so, just say \"Yes, I'll take it\"."),
    "camp": (" ({code} kampanyasıyla)", " (with the {code} campaign)"),
    "confirmed": ("Harika, siparişiniz oluşturuldu. Özeti {ch} üzerinden de iletiyorum.",
                  "Great, your order is created. I'll also send the summary via {ch}."),
    "pending": ("Talebiniz alındı; bu bilet organizatör onayına tabi, onay gelince bilgilendireceğiz.",
                "Your request is in; this pass needs organizer approval and we'll update you once approved."),
    "thanks": ("Anlıyorum, zaman ayırdığınız için teşekkürler. Program bilgisini {ch} ile iletebilirim.",
               "Understood, thanks for your time. I can send the programme details via {ch}."),
    "optout_ack": ("Anlaşıldı, sizi listeden çıkarıyorum; bir daha aramayacağız ve mesaj göndermeyeceğiz. İyi günler.",
                   "Understood, I'm removing you from our list; we won't call or message you again. Have a good day."),

    # ---- takip (önceki kanaldaki bağlam AÇIKÇA kullanılır, hiçbir şey yeniden sorulmaz)
    "fu_order": ("{name}, {prev} konuştuğumuz gibi {tier} siparişinizin özeti: ${price:.2f}, 15–16 Mayıs 2027 "
                 "İstanbul. Uçak, konaklama ve vize dahil değildir.{more}",
                 "{name}, as we discussed {prev}, summary of your {tier} order: ${price:.2f}, 15–16 May 2027 "
                 "Istanbul. Flights, accommodation and visas are not included.{more}"),
    "fu_more": (" Ayrıntıları e-postayla da gönderiyorum.", " I'm also sending the details by e-mail."),
    "fu_pending": ("{name}, {prev} konuştuğumuz {tier} talebiniz alındı (${price:.2f}); bilet organizatör onayına "
                   "tabi, sonuç gelince haber vereceğiz. Uçak, konaklama ve vize dahil değildir.",
                   "{name}, the {tier} request we discussed {prev} is in (${price:.2f}); it needs organizer approval "
                   "and we'll let you know the outcome. Flights, accommodation and visas are not included."),
    "fu_info": ("{name}, {prev} konuştuğumuz gibi Global Connect 2027: 15–16 Mayıs, İstanbul. {interest} Sorunuz "
                "olursa buradan yazabilirsiniz.",
                "{name}, as we discussed {prev}, Global Connect 2027: 15–16 May, Istanbul. {interest} Reply here with "
                "any questions."),
    "email_subject": ("Global Connect 2027 · {tier} özeti", "Global Connect 2027 · your {tier} summary"),
    "email_order": ("Merhaba {name},\n\n{prev} konuştuklarımızın özeti:\n"
                    "- {who}; seçtiğiniz bilet: {tier} — ${price:.2f}{camp}\n"
                    "- Tarih/yer: 15–16 Mayıs 2027, İstanbul (mekân daha sonra duyurulacak)\n"
                    "- {interest}\n"
                    "- {note}\n"
                    "- Uçak, konaklama ve vize bilete dahil değildir.\n\n"
                    "Sorularınız için bu e-postayı yanıtlamanız yeterli.\nGirişimciler Global Connect ekibi",
                    "Hi {name},\n\nHere's a summary of what we discussed {prev}:\n"
                    "- {who}; your ticket: {tier} — ${price:.2f}{camp}\n"
                    "- Date/place: 15–16 May 2027, Istanbul (venue to be announced)\n"
                    "- {interest}\n"
                    "- {note}\n"
                    "- Flights, accommodation and visas are not included in the ticket.\n\n"
                    "Just reply to this e-mail with any questions.\nThe Girişimciler Global Connect team"),
    "status_confirmed": ("Siparişiniz kayıtlı; ödeme bu aşamada alınmadı.",
                         "Your order is recorded; no payment has been taken at this stage."),
    "status_pending": ("Bu bilet organizatör onayına tabi; onay gelince ayrıca bilgilendireceğiz.",
                       "This pass needs organizer approval; we'll update you separately once it's decided."),
    # takipte konuşulan ilgi alanı (itiraz etiketine göre) — garanti yok, başvuru vurgusu
    "int_investor_match": ("Yatırımcı tarafında: birebir görüşme bilete dahil değil; Investor-Founder Matchmaking'e "
                           "başvuru yapabilirsiniz.",
                           "On investors: 1:1 meetings are not part of the pass; you can apply for Investor-Founder "
                           "Matchmaking."),
    "int_online_value": ("Yüz yüze networking, Startup Showcase ve AI & Technology oturumları programda.",
                         "In-person networking, the Startup Showcase and AI & Technology sessions are on the programme."),
    "int_fit": ("Konuştuğumuz bilet seçimi profilinize göre yapıldı.",
                "The ticket we discussed was matched to your profile."),
    "int_travel": ("Konuştuğumuz gibi yolculuğu tarihlere göre şimdiden planlayabilirsiniz.",
                   "As we discussed, you can plan the trip ahead around the dates."),
    "via_voice": ("telefonda", "on the phone"),
    "via_whatsapp": ("WhatsApp'ta", "on WhatsApp"),
    "via_email": ("e-postada", "by e-mail"),
    "who_founder": ("{loc} merkezli kurucu", "Founder based in {loc}"),
    "who_investor": ("{loc} merkezli yatırımcı", "Investor based in {loc}"),
    "who_operator": ("{loc} merkezli ürün/teknoloji profesyoneli", "Product/tech professional based in {loc}"),
    "who_student": ("{loc} merkezli öğrenci", "Student based in {loc}"),
}

# Bölge adı (değer cümlesi): ABD merkezli varsayım yapılmaz; müşteri hangi pazardaysa o anılır.
REGION_NAME = {"EU": ("Avrupa", "Europe"), "US": ("ABD", "US")}
COUNTRY_EN = {"ABD": "USA", "Almanya": "Germany", "Hollanda": "the Netherlands", "BK": "the UK", "Fransa": "France",
              "Kanada": "Canada", "İsviçre": "Switzerland", "İsveç": "Sweden", "BAE": "the UAE",
              "Avustralya": "Australia"}


CHANNEL_NAME = {"voice": ("telefon", "phone"), "whatsapp": ("WhatsApp", "WhatsApp"), "email": ("e-posta", "e-mail")}
GREET_VERB = {"voice": ("arıyorum", "calling"), "whatsapp": ("yazıyorum", "writing"), "email": ("yazıyorum", "writing")}


def _t(key: str, lang: str, **kw) -> str:
    tr, en = T[key]
    i = 0 if lang == "tr" else 1
    if kw.get("ch") in CHANNEL_NAME:          # "whatsapp" → "WhatsApp", "email" → "e-posta"
        kw["ch"] = CHANNEL_NAME[kw["ch"]][i]
    if key == "greet":
        kw.setdefault("verb", GREET_VERB.get(kw.pop("channel", "voice"), GREET_VERB["voice"])[i])
    return (tr, en)[i].format(**kw)


def loc(lead: dict, lang: str) -> str:
    """'Berlin, Almanya' / 'Berlin, Germany'."""
    country = lead.get("country", "")
    if lang != "tr":
        country = COUNTRY_EN.get(country, country)
    return ", ".join(x for x in (lead.get("city"), country) if x)


def region(lead: dict, lang: str) -> str:
    r = REGION_NAME.get(lead.get("region"))
    if r:
        return r[0] if lang == "tr" else r[1]
    country = lead.get("country", "")
    return country if lang == "tr" else COUNTRY_EN.get(country, country)


def value_line(lead: dict, lang: str) -> str:
    """Teklif öncesi pazar + rol (+ şirket/hedef) farkındalıklı değer cümlesi."""
    d = lead.get("details") or {}
    detail = ""
    company = (d.get("company") or "").replace(" (fictional)", "").strip()
    if company and (d.get("goal") or lang != "tr"):
        detail = _t("value_detail", lang, company=company, goal=d.get("goal", ""))
    seg = lead.get("segment", "founder")
    key = f"value_{seg}" if f"value_{seg}" in T else "value_founder"
    text = _t(key, lang, detail=detail, loc=loc(lead, lang), region=region(lead, lang))
    if detail and lang != "tr":  # "With BridgeAI in mind, As a founder" → küçük harf
        text = text.replace(", As ", ", as ", 1)
    return text
