"""Konuşma metinleri (TR / EN). Sahibi: konuşma rolü. Fiyat yalnızca {price} yer tutucusuyla, quote'tan gelir."""
from __future__ import annotations

T = {
    "greet": ("Merhaba {name}, ben Girişimciler Global Connect ekibinden arıyorum. {dates} tarihinde İstanbul'da "
              "dünyanın dört bir yanındaki Türk girişimcileri buluşturuyoruz. Birkaç dakikanız var mı?",
              "Hi {name}, I'm calling from the Girişimciler Global Connect team. On {dates} we bring Turkish founders "
              "from around the world together in Istanbul. Do you have a couple of minutes?"),
    "ask_needs": ("Size en uygun seçeneği önerebilmem için: şu an hangi roldesiniz ve etkinlikten ne bekliyorsunuz? "
                  "Bilet için aklınızda bir bütçe var mı?",
                  "So I can suggest the best fit: what's your current role, what do you hope to get from the event, "
                  "and do you have a ticket budget in mind?"),
    "obj_investor_match": ("Açık olmak isterim: birebir yatırımcı görüşmesi ya da yatırım garanti edemeyiz. "
                           "Investor-Founder Matchmaking için başvuru yapabilirsiniz; onay kontenjana bağlı.",
                           "To be transparent: we can't guarantee 1:1 investor meetings or investment. "
                           "You can apply for Investor-Founder Matchmaking; approval depends on capacity."),
    "obj_online_value": ("Yüz yüze networking, Startup Showcase ve İstanbul'daki ekosistemle doğrudan temas online'da "
                         "yakalanamayan değeri sağlıyor; program Türkçe ve İngilizce.",
                         "In-person networking, the Startup Showcase and direct contact with the Istanbul ecosystem "
                         "give value you can't get online; the programme runs in Turkish and English."),
    "obj_fit": ("Rolünüze göre en uygun bileti seçiyorum; kurucular için Founder Pass, topluluk için Community Pass, "
                "öğrenci ve yatırımcı biletleri ise onaya tabi.",
                "I'll match the ticket to your role: Founder Pass for founders, Community Pass for the community; "
                "student and investor passes require approval."),
    "obj_travel": ("Bilgi vereyim: uçak, konaklama ve vize bilete dahil değil. İki gün boyunca diaspora ve İstanbul "
                   "ekosistemini tek yerde bulmak, yolculuğu değerli kılan kısım.",
                   "For clarity: flights, accommodation and visas are not included. Meeting the diaspora and the Istanbul "
                   "ecosystem in one place over two days is what makes the trip worthwhile."),
    "offer": ("Size {tier} öneriyorum, fiyatı ${price:.2f}{camp}. Almak ister misiniz?",
              "I'd recommend the {tier}; the price is ${price:.2f}{camp}. Would you like to get it?"),
    "camp": (" ({code} kampanyasıyla)", " (with the {code} campaign)"),
    "confirmed": ("Harika, siparişiniz oluşturuldu. Özeti {ch} üzerinden de iletiyorum.",
                  "Great, your order is created. I'll also send the summary via {ch}."),
    "pending": ("Talebiniz alındı; bu bilet organizatör onayına tabi, onay gelince bilgilendireceğiz.",
                "Your request is in; this pass needs organizer approval and we'll update you once approved."),
    "thanks": ("Anlıyorum, zaman ayırdığınız için teşekkürler. Program bilgisini {ch} ile iletebilirim.",
               "Understood, thanks for your time. I can send the programme details via {ch}."),
    "fu_order": ("{name}, {tier} siparişinizin özeti: ${price:.2f}, 15–16 Mayıs 2027 İstanbul. Uçak, konaklama ve vize "
                 "dahil değildir.",
                 "{name}, summary of your {tier} order: ${price:.2f}, 15–16 May 2027 Istanbul. Flights, accommodation "
                 "and visas are not included."),
    "fu_info": ("{name}, konuştuğumuz gibi Global Connect 2027 programı: 15–16 Mayıs, İstanbul. Sorunuz olursa "
                "buradan yazabilirsiniz.",
                "{name}, as discussed, the Global Connect 2027 programme: 15–16 May, Istanbul. Reply here with any questions."),
}


def _t(key: str, lang: str, **kw) -> str:
    tr, en = T[key]
    return (tr if lang == "tr" else en).format(**kw)


