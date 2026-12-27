"""Bölge kartlarının / Reels'in başına: Türkiye geneli için ilgi çekici kısa hava yorumu ve kartı.
Yorum MGM verisinden kurallarla üretilir (uydurma yok): bölgelerin baskın havası, kar/yağış alan iller, en sıcak/soğuk."""
import datetime
from PIL import Image, ImageDraw
from hava_bot import (HADISE, BOLGELER, baskin_sahne, sahne_ciz, font, ikon, metni_sigdir, destek_bandi, yorum_cagrisi,
                      W, HESAP)

KISA = {"Marmara": "Marmara", "Ege": "Ege", "Akdeniz": "Akdeniz", "İç Anadolu": "İç Anadolu", "Karadeniz": "Karadeniz",
        "Doğu Anadolu": "Doğu", "Güneydoğu Anadolu": "Güneydoğu"}
SAHNE_IKON = {"gunesli": "gunes", "parcali": "az_bulut", "bulutlu": "bulut", "yagmurlu": "yagmur", "firtinali": "firtina",
              "karli": "kar", "sisli": "sis"}
SAHNE_AD = {"gunesli": "güneşli", "parcali": "parçalı bulutlu", "bulutlu": "bulutlu", "yagmurlu": "yağışlı",
            "firtinali": "sağanaklı", "karli": "karlı", "sisli": "sisli"}


def _liste(x, n=3):
    x = list(x)[:n]
    return ", ".join(x[:-1]) + " ve " + x[-1] if len(x) > 1 else (x[0] if x else "")


def _bulunma(ad):
    son = next(c for c in reversed(ad.lower()) if c in "aeıioöuü")
    return ad + "'" + ("t" if ad[-1].lower() in "çfhkpsşt" else "d") + ("a" if son in "aıou" else "e")


def bolge_yorumu(vs):
    """Bölge için rakamsız kısa yorum: 'Karlı ve dondurucu, yollar buzlu olabilir'"""
    s = baskin_sahne(vs, False)
    mx = sorted(v["max"] for v in vs)[len(vs) // 2]  # ortanca
    his = "sıcak" if mx >= 28 else "ılık" if mx >= 18 else "serin" if mx >= 10 else "soğuk" if mx >= 2 else "dondurucu soğuk"
    tavsiye = {"karli": "yollar buzlu olabilir", "yagmurlu": "şemsiyeyi unutma", "firtinali": "sağanağa dikkat",
               "sisli": "sabah sisine dikkat", "gunesli": "güneşin tadını çıkar", "parcali": "ince bir mont yeter" if mx >= 12
               else "sıkı giyin", "bulutlu": "kapalı bir gün" if mx >= 10 else "sıkı giyin"}[s]
    return f"{SAHNE_AD[s].capitalize()} ve {his}, {tavsiye}"


def turkiye_yorumu(tum, gun=1):
    """Döner: (başlık, [cümleler]). tum: {bölge: [{il, hadise, max, min, ...}]}"""
    kim = {1: "Bugün", 2: "Yarın", "hs": "Hafta sonu"}.get(gun, "Bugün")
    sahne = {b: baskin_sahne([v for v in vs if v.get("hadise")], False) for b, vs in tum.items() if vs}
    hepsi = [v for vs in tum.values() for v in vs if v.get("max") is not None]
    tip = lambda v: HADISE.get(v.get("hadise") or "", ("", ""))[1]
    from okul_tatil import NUFUS  # tanınan (kalabalık) iller önce yazılsın
    sira = lambda xs: sorted(xs, key=lambda i: NUFUS.index(i) if i in NUFUS else 99)
    kar = sira(v["il"] for v in hepsi if tip(v) == "kar")
    karma = sira(v["il"] for v in hepsi if tip(v) == "karla_yagmur")  # karla karışık yağmur ayrı sayılır (Serdar, 27 Ara 2026)
    yag = sira(v["il"] for v in hepsi if tip(v) in ("yagmur", "firtina"))
    soguk_b = [b for b, s in sahne.items() if s in ("karli", "yagmurlu", "firtinali")]
    acik_b = [b for b, s in sahne.items() if s in ("gunesli", "parcali")]
    sicak = max(hepsi, key=lambda v: v["max"]) if hepsi else None
    soguk = min(hepsi, key=lambda v: v["min"] if v["min"] is not None else 99) if hepsi else None

    # başlık her gün (sabah/akşam ayrı) sıradaki seçenekle değişir, hep aynı başlık çıkmaz
    sec = lambda xs: xs[(datetime.date.today().toordinal() * 2 + (0 if gun == 1 else 1)) % len(xs)]
    buyuk = lambda x: x.replace("i", "İ").upper()
    KIM = buyuk(kim)
    if soguk_b and acik_b:
        olay = {"karli": "KAR", "yagmurlu": "YAĞMUR", "firtinali": "SAĞANAK"}[sahne[soguk_b[0]]]
        baslik = sec([f"{KIM} TÜM BÖLGELERDE HAVA NASIL?",
                      iki if len(iki := f"{buyuk(_bulunma(KISA[soguk_b[0]]))} {olay}, {buyuk(_bulunma(KISA[acik_b[0]]))} GÜNEŞ!") <= 26
                      else f"BİR YANDA {olay}, BİR YANDA GÜNEŞ!",
                      "HANGİ BÖLGEDE HAVA NASIL?"])
    elif len(kar) >= 3:
        baslik = sec([f"{len(kar)} İLDE KAR VAR!", f"{len(kar)} İLDE KAR BEKLENİYOR!", f"{len(kar)} İL BEYAZA BÜRÜNÜYOR!"])
    elif len(yag) + len(karma) >= 10:
        baslik = sec(["ŞEMSİYELER HAZIR!", f"{len(yag) + len(karma)} İLDE YAĞIŞ VAR!", "YAĞMURA HAZIRLIKLI OLUN!"])
    elif len(acik_b) >= 5:
        baslik = sec(["GÜNEŞ YÜZÜNÜ GÖSTERDİ!", "GÜNEŞLİ BİR GÜN!", f"{KIM} HAVA YÜZ GÜLDÜRÜYOR!"])
    else:
        baslik = sec([f"{KIM} HAVA NASIL?", "TÜRKİYE'DE HAVA NASIL?", "HANGİ İLDE HAVA NASIL?"])

    c = []
    if soguk_b and acik_b:
        c.append(f"{kim} Türkiye'de bölgeler arasında fark büyük: {_liste([KISA[b] for b in soguk_b])} tarafında hava "
                 f"{SAHNE_AD[sahne[soguk_b[0]]]}, {_liste([KISA[b] for b in acik_b])} tarafında ise güneş yüzünü gösteriyor.")
    else:
        c.append(f"{kim} Türkiye'nin büyük bölümünde hava {SAHNE_AD[max(sahne.values(), key=list(sahne.values()).count)]}.")
    kk = f", {len(karma)} ilde karla karışık yağmur"
    if kar:
        c.append(f"{_liste(kar)}{' başta olmak üzere ' + str(len(kar)) + ' ilde' if len(kar) > 3 else ''} {'kar' + kk if karma else 'kar yağışı'} bekleniyor, "
                 "yola çıkacaklar dikkat!")
    elif len(yag) >= 3:
        c.append(f"{_liste(yag)}{' dahil ' + str(len(yag)) + ' ilde' if len(yag) > 3 else ''} yağmur{kk if karma else ''} var, şemsiyeyi unutmayın.")
    elif karma:
        c.append(f"{_liste(karma)}{' başta olmak üzere ' + str(len(karma)) + ' ilde' if len(karma) > 3 else ''} karla karışık yağmur bekleniyor, yola çıkacaklar dikkat!")
    if sicak and soguk:
        c.append(f"Günün en sıcak ili {sicak['max']}° ile {sicak['il']}, en soğuğu {soguk['min']}° ile {soguk['il']}.")
    c.append("Senin bölgende durum ne? Kaydır, kendi ilini bul!")
    return baslik, c


def yorum_karti(tum, tarih, yol, gun=1, H=1350):
    """Bölge kartlarından önce gelen yorum kartı (1080xH). Güne göre 5 stil arasında döner (0 = klasik)."""
    stil = (tarih.toordinal() + (0 if gun in (1, 2) else 1)) % 5
    if stil:
        try:
            import genel_tasarim
            return genel_tasarim.tasarim_kart(tum, tarih, yol, gun, H, stil - 1)
        except Exception as e:
            print("Yeni tasarım çizilemedi, klasik kullanılıyor:", e, flush=True)
    return _klasik_kart(tum, tarih, yol, gun, H)


def _klasik_kart(tum, tarih, yol, gun=1, H=1350):
    import hava_bot
    eski = hava_bot.H
    hava_bot.H = H
    try:
        hepsi = [v for vs in tum.values() for v in vs]
        img = sahne_ciz(baskin_sahne([v for v in hepsi if v.get("hadise")], False), "Türkiye").convert("RGBA")
    finally:
        hava_bot.H = eski
    from tasarim import cam_kart
    img.alpha_composite(Image.new("RGBA", img.size, (8, 18, 40, 70)))
    d = ImageDraw.Draw(img, "RGBA")
    M = 60
    oy = 150 if H > 1500 else 0
    baslik, cumle = turkiye_yorumu(tum, gun)
    kim = {1: "BUGÜN", 2: "YARIN", "hs": "HAFTA SONU"}.get(gun, "BUGÜN")
    aylar = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
    d.text((M, 50 + oy), f"{kim} TÜRKİYE'DE HAVA", font=font("ExtraBold", 44), fill=(255, 205, 0))
    d.text((M, 108 + oy), f"{tarih.day} {aylar[tarih.month]} {tarih.year}", font=font("Medium", 32), fill=(255, 255, 255, 220))
    fb = metni_sigdir(d, baslik, "ExtraBold", 92, W - 2 * M)
    d.text((M + 4, 166 + oy), baslik, font=fb, fill=(0, 0, 0, 120))
    d.text((M, 162 + oy), baslik, font=fb, fill="white")
    # yorum paragrafı
    fy = font("SemiBold", 33)
    cumle = [c for c in cumle if not c.startswith("Günün en sıcak")]  # kartta rakam yerine yorum (rakamlar açıklamada)
    cumle = cumle[:-1] if H < 1500 else cumle  # kare kartta son çağrı cümlesi yerine bölge şeridi
    sat = []
    for cm in cumle:
        s = ""
        for k in cm.split():
            if s and d.textlength(s + " " + k, font=fy) > W - 2 * M - 70:
                sat.append(s); s = k
            else:
                s = (s + " " + k).strip()
        sat.append(s)
        sat.append("")
    sat = sat[:-1]
    y0 = 290 + oy
    LH = 44
    bh = 40 + sum(LH if s else 16 for s in sat)
    cam_kart(img, [M, y0, W - M, y0 + bh], 28, renk=((40, 80, 150), (20, 45, 100)), opak=190)
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle([M + 18, y0 + 24, M + 26, y0 + bh - 24], radius=4, fill=(255, 205, 0))
    y = y0 + 22
    for s in sat:
        if s:
            d.text((M + 46, y), s, font=fy, fill="white")
        y += LH if s else 16
    # bölge şeridi: 7 bölge, baskın hava ikonu ve sıcaklık aralığı
    y = y0 + bh + 22
    d.text((M, y), "Bölge bölge kısaca", font=font("Bold", 30), fill=(255, 205, 0))
    y += 44
    bolgeler = [b for b in tum if any(v.get("max") is not None for v in tum[b])]
    alt = H - (130 if H > 1500 else 0)
    kh = max(50, min(96, (alt - 236 - y - (len(bolgeler) - 1) * 10) / len(bolgeler)))
    for i, b in enumerate(bolgeler):
        vs = [v for v in tum[b] if v.get("max") is not None]
        yy = y + i * (kh + 10)
        cam_kart(img, [M, yy, W - M, yy + kh], 20, renk=((40, 80, 150), (20, 45, 100)), opak=170)
        d = ImageDraw.Draw(img, "RGBA")
        s = baskin_sahne(vs, False)
        ikon(d, SAHNE_IKON[s], M + 46, yy + kh / 2, int(min(kh * .7, 60)))
        d.text((M + 92, yy + kh / 2), KISA[b], font=font("ExtraBold", 30), fill=(255, 205, 0), anchor="lm")
        yz = bolge_yorumu(vs)
        x2 = M + 92 + 230
        d.text((x2, yy + kh / 2), yz, font=metni_sigdir(d, yz, "SemiBold", 28, W - M - 20 - x2), fill="white", anchor="lm")
    yorum_cagrisi(d, M + 40, alt - 212, W - M - 40, alt - 160)
    destek_bandi(d, M, alt - 150, W - M, alt - 50)
    d.text((M, alt - 40), "Kaynak: Meteoroloji Genel Müdürlüğü (MGM)", font=font("Regular", 22), fill=(255, 255, 255, 170))
    img.convert("RGB").save(yol, quality=93)
    return yol
