"""MGM uyarısı -> kurumsal (valilik duyurusu tarzı) kart içeriği. Samimi dil: resmi hitap ("vatandaşlarımız") yok."""
import datetime, re

AYLAR_TR = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
SEVIYE_AD = {"red": "KIRMIZI", "orange": "TURUNCU", "yellow": "SARI"}
TR = datetime.timezone(datetime.timedelta(hours=3))
SOLUK = [(0.04, 0.3, 0.96, 0.95)]  # kar/yağmur yazı panellerinde soluk akar

# (hadise anahtar kelimeleri, hareket türü, kart teması, samimi tavsiye, 4 ikon-ipucu) – ilk eşleşen
TAVSIYE = [
    (("Çığ",), "kar", "kar",
     "*Çığ riski* olan yamaçlardan uzak dur; kayak ve doğa yürüyüşünü ertele, yola çıkmadan önce yol durumunu öğren.",
     [("kar", "Yamaçlardan uzak dur."), ("arac", "Zincirsiz yola çıkma."), ("ruzgar", "Tipiye dikkat et."), ("bilgi", "Yol durumunu öğren.")]),
    (("Kar", "Buzlanma"), "kar", "kar",
     "*Ulaşımda aksama ve buzlanma* riski var. Zorunlu değilse yola çıkma, çıkacaksan zincirini ve battaniyeni yanına al. Dikkatli ol!",
     [("kar", "Yoğun kara hazırlıklı ol."), ("arac", "Zincirsiz yola çıkma."), ("termometre", "Buzlanmaya dikkat!"), ("ev", "Gerekmedikçe çıkma.")]),
    (("Yağış", "Sağanak", "Sel"), "yagmur", "yagmur",
     "*Ani sel, su baskını ve yıldırım* riskine dikkat. Dere yataklarından uzak dur, aracını su birikintilerine sokma.",
     [("yagmur", "Ani sele dikkat et."), ("ruzgar", "Fırtınaya dikkat et."), ("arac", "Suya girme, yolu bekle."), ("semsiye", "Şemsiyeni unutma.")]),
    (("Rüzgar", "Fırtına"), "ruzgar", "yagmur",
     "*Çatı uçması ve ağaç devrilmesi* riskine dikkat. Balkondaki eşyaları içeri al, aracını ağaç ve direk altına park etme.",
     [("ruzgar", "Fırtınaya dikkat et."), ("ev", "Eşyalarını içeri al."), ("arac", "Ağaç altına park etme."), ("bilgi", "Gelişmeleri takip et.")]),
    (("Sis",), "sis", "yagmur",
     "*Görüş mesafesi* çok düşebilir. Yolda hızını azalt, takip mesafeni artır ve sis farını aç.",
     [("arac", "Hızını azalt."), ("bilgi", "Sis farını aç."), ("ev", "Gerekmedikçe çıkma."), ("termometre", "Buzlanmaya dikkat!")]),
    (("Sıcak",), None, "yagmur",
     "*Sıcak çarpması* riskine dikkat. Öğle saatlerinde güneşe çıkma, bol su iç, yaşlılara ve çocuklara göz kulak ol.",
     [("termometre", "Bol su iç."), ("ev", "Öğlen gölgede kal."), ("bilgi", "Yaşlılara göz kulak ol."), ("semsiye", "Güneşten korun.")]),
    (("Soğuk",), "kar", "kar",
     "*Don ve buzlanma* riski var. Kalın giyin, sabah erken saatlerde yolda dikkatli ol, su sayacını donmaya karşı koru.",
     [("termometre", "Kalın giyin."), ("arac", "Yolda dikkatli ol."), ("ev", "Sayaçları koru."), ("kar", "Buzlanmaya dikkat!")]),
]


def _gun(iso):
    try:
        return datetime.datetime.fromisoformat(str(iso).replace("Z", "+00:00")).astimezone(TR).date()
    except Exception:
        return None


def tarih_yazi(u):
    b, e = _gun(u.get("baslangic")), _gun(u.get("bitis"))
    if not b:
        b = datetime.datetime.now(TR).date() + datetime.timedelta(days=1 if u.get("gun") == "tomorrow" else 0)
    if e and e > b:
        if b.month == e.month:
            return f"{b.day}-{e.day} {AYLAR_TR[e.month]} tarihlerinde"
        return f"{b.day} {AYLAR_TR[b.month]} - {e.day} {AYLAR_TR[e.month]} tarihlerinde"
    return f"{b.day} {AYLAR_TR[b.month]} günü"


def bilgi(u):
    """Döner: (kurumsal_kart.kart argümanları, hareket türü ya da None)"""
    hadise = " ".join(u["hadise"])
    sec = next((t for t in TAVSIYE if any(k.lower() in hadise.lower() for k in t[0])), TAVSIYE[2])
    iller = u.get("iller") or []
    if len(iller) > 8:
        il_yazi = ", ".join(iller[:8]) + f" ile {len(iller) - 8} il daha"
    elif len(iller) > 1:
        il_yazi = ", ".join(iller[:-1]) + " ve " + iller[-1]
    else:
        il_yazi = iller[0] if iller else "bazı iller"
    p1 = (f"Meteoroloji Genel Müdürlüğü'ne göre *{tarih_yazi(u)}* *{il_yazi}* çevresinde "
          f"*{', '.join(h.lower() for h in u['hadise'])}* bekleniyor.")
    # MGM metninden yalnızca olayı anlatan bir cümle (resmi hitaplı tavsiye cümleleri alınmaz)
    cumleler = [c.strip() for c in re.split(r"(?<=[.!])\s+", u.get("metin") or "") if c.strip()]
    ek = [c for c in cumleler if not re.search(r"vatandaş|dikkat|tedbir|olunmal|öneril|rica|gerekmek|duyurul", c, re.I)]
    if ek and len(ek[0]) < 200:
        p1 += " " + ek[0]
    hads = [h.upper() for h in u["hadise"][:2]]
    baslik2 = " · ".join(hads) + f" · {SEVIYE_AD.get(u['seviye'], '')} KOD"
    tohum = sum(map(ord, str(u.get("id", "x"))[-8:]))
    return dict(baslik1="METEOROLOJİK UYARI", baslik2=baslik2, paragraflar=[p1, sec[3]], ipuclari=sec[4],
                kaynak="Kaynak: MGM", tema=sec[2], tohum=tohum), sec[1]
