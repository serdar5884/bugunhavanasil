"""Türkiye geneli kartı için dönüşümlü tasarımlar (manşet, kareler, sohbet, giyim rehberi). Veri: MGM tahmini, kurallarla yorum."""
from PIL import Image, ImageDraw, ImageFilter
import hava_bot
from hava_bot import baskin_sahne, sahne_ciz, font, ikon, metni_sigdir, destek_bandi, yorum_cagrisi, W
from genel_yorum import KISA, SAHNE_IKON, SAHNE_AD, bolge_yorumu, turkiye_yorumu, _liste
from tasarim import cam_kart

Y = (255, 205, 0)
AYLAR = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
RENK = {"karli": ((70, 130, 230), (30, 70, 160)), "yagmurlu": ((60, 110, 190), (30, 60, 130)), "sisli": ((120, 135, 160), (70, 85, 115)),
        "gunesli": ((255, 170, 40), (230, 110, 20)), "parcali": ((255, 185, 70), (225, 120, 40)), "bulutlu": ((110, 125, 150), (65, 80, 105)),
        "firtinali": ((110, 80, 170), (60, 40, 110))}
H = 1350


def _ctx(tum, tarih, gun):
    hepsi = [v for vs in tum.values() for v in vs]
    sahne = baskin_sahne([v for v in hepsi if v.get("hadise")], False)
    bolgeler = [b for b in tum if any(v.get("max") is not None for v in tum[b])]
    sah = {b: baskin_sahne([v for v in tum[b] if v.get("max") is not None], False) for b in bolgeler}
    baslik, cumle = turkiye_yorumu(tum, gun)
    kim = {1: "BUGÜN", 2: "YARIN", "hs": "HAFTA SONU"}.get(gun, "BUGÜN")
    return dict(tum=tum, tarih=tarih, gun=gun, hepsi=hepsi, sahne=sahne, bolgeler=bolgeler, sah=sah, baslik=baslik,
                cumle=[c for c in cumle if not c.startswith("Günün en sıcak") and not c.startswith("Senin bölgende")],
                kim=kim, tarih_s=f"{tarih.day} {AYLAR[tarih.month]}")


def _zemin(c, ton):
    hava_bot.H = H
    img = sahne_ciz(c["sahne"], "Türkiye").convert("RGBA")
    img.alpha_composite(Image.new("RGBA", img.size, ton))
    return img


def _alt(d):
    destek_bandi(d, 60, H - 150, W - 60, H - 50)
    d.text((60, H - 40), "Kaynak: Meteoroloji Genel Müdürlüğü (MGM)", font=font("Regular", 22), fill=(255, 255, 255, 170))


def _ort(d, y, t, boyut, fill="white", ms=W - 100):
    d.text((W / 2, y), t, font=metni_sigdir(d, t, "ExtraBold", boyut, ms), fill=fill, anchor="mm")


def _satirla(d, metin, fo, genis):
    sat, s = [], ""
    for k in metin.split():
        if s and d.textlength(s + " " + k, font=fo) > genis:
            sat.append(s); s = k
        else:
            s = (s + " " + k).strip()
    return sat + [s]


def manset(c):
    img = _zemin(c, (5, 10, 25, 110)); d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, 60, W, 150], fill=(215, 25, 40))
    d.text((60, 105), "SON DAKİKA", font=font("ExtraBold", 52), fill="white", anchor="lm")
    d.text((W - 60, 105), f"{c['tarih_s'].upper()} • HAVA", font=font("Bold", 40), fill="white", anchor="rm")
    sat = _satirla(d, c["baslik"].replace("\n", " "), font("ExtraBold", 100), W - 100)[:3]
    y0 = 255
    for i, t in enumerate(sat):
        _ort(d, y0 + i * 108, t, 100, Y if i == len(sat) - 1 and len(sat) > 1 else "white")
    ikon(d, SAHNE_IKON[c["sahne"]], W / 2, 650, 230)
    cam_kart(img, [60, 810, W - 60, 1090], 28, renk=((20, 40, 90), (10, 20, 60)), opak=215)
    d = ImageDraw.Draw(img, "RGBA")
    fy = font("SemiBold", 34)
    satirlar = []
    for cm in c["cumle"][:2]:
        satirlar += _satirla(d, cm, fy, W - 200)
    for i, t in enumerate(satirlar[:5]):
        d.text((100, 835 + i * 48), t, font=fy, fill="white")
    yorum_cagrisi(d, 100, 1115, W - 100, 1175)
    _alt(d); return img


def kareler(c):
    img = _zemin(c, (5, 12, 30, 140)); d = ImageDraw.Draw(img, "RGBA")
    d.text((60, 70), f"{c['kim']} BÖLGENDE", font=font("ExtraBold", 44), fill=Y)
    d.text((60, 125), "NE VAR?", font=font("ExtraBold", 100), fill="white")
    bs = c["bolgeler"]; x0, y0, g, tw, th = 60, 290, 24, (W - 120 - 24) // 2, 190
    for i, b in enumerate(bs):
        col, r = i % 2, i // 2
        tw2 = W - 120 if (i == len(bs) - 1 and len(bs) % 2) else tw
        x = x0 + col * (tw + g) if tw2 == tw else x0
        y = y0 + r * (th + g)
        s = c["sah"][b]
        cam_kart(img, [x, y, x + tw2, y + th], 26, renk=RENK[s], opak=235)
        d = ImageDraw.Draw(img, "RGBA")
        ikon(d, SAHNE_IKON[s], x + 85, y + th / 2 - 10, 100)
        d.text((x + 165, y + 70), KISA[b], font=metni_sigdir(d, KISA[b], "ExtraBold", 38, tw2 - 185), fill="white", anchor="lm")
        d.text((x + 165, y + 125), SAHNE_AD[s].capitalize(), font=font("SemiBold", 32), fill=(255, 255, 255, 230), anchor="lm")
    t = "Senin ilin hangisi? Yorumlara yaz, tahminini al!"
    d.text((W / 2, 1185), t, font=metni_sigdir(d, t, "Bold", 34, W - 120), fill=Y, anchor="mm")
    _alt(d); return img


def sohbet(c):
    img = _zemin(c, (5, 12, 30, 120)); d = ImageDraw.Draw(img, "RGBA")
    d.text((60, 70), f"{c['kim']} HAVA", font=font("ExtraBold", 50), fill=Y)
    d.text((60, 130), f"{c['tarih_s']} {c['tarih'].year} • herkes soruyor", font=font("Medium", 32), fill=(255, 255, 255, 220))
    tip = lambda v: __import__("hava_bot").HADISE.get(v.get("hadise") or "", ("", ""))[1]
    kar = [v["il"] for v in c["hepsi"] if tip(v) == "kar"]
    karma = [v["il"] for v in c["hepsi"] if tip(v) == "karla_yagmur"]
    yag = [v["il"] for v in c["hepsi"] if tip(v) in ("yagmur", "firtina")]
    gun_s = {"YARIN": "Yarın", "BUGÜN": "Bugün"}.get(c["kim"], "Hafta sonu")
    a1 = c["cumle"][0] if c["cumle"] and len(c["cumle"][0]) < 48 else f"Çoğu yerde hava {SAHNE_AD[c['sahne']]}"
    if kar:
        q2, a2 = "Kar nerelerde yağacak?", f"{_liste(kar, 3)} başta {len(kar)} ilde" if len(kar) > 3 else f"{_liste(kar)} ilinde"
    elif yag:
        q2, a2 = "Yağmur var mı?", f"{_liste(yag, 3)} başta {len(yag)} ilde" if len(yag) > 3 else f"{_liste(yag)} ilinde"
    elif karma:
        q2, a2 = "Kar yağacak mı?", f"{len(karma)} ilde karla karışık yağmur var"
    else:
        q2, a2 = "Yağış var mı?", "Büyük bölümde yağış yok!"
    ist = next((v for v in c["tum"].get("Marmara", []) if v.get("il") == "İstanbul" and v.get("max") is not None), None)
    a3 = (bolge_yorumu([ist]) + "!") if ist else "Bölgene göre değişiyor!"
    S = [(True, f"{gun_s} hava nasıl olacak?"), (False, a1 if a1.endswith(("!", ".")) else a1 + "!"),
         (True, q2), (False, a2), (True, "Peki İstanbul?"), (False, a3),
         (True, "Benim ilim ne olacak?"), (False, "Yorumuna il adını yaz, hemen yazayım!")]
    for i, (sol, t) in enumerate(S):
        fo = font("SemiBold", 36)
        if d.textlength(t, font=fo) > W - 190:
            fo = metni_sigdir(d, t, "SemiBold", 36, W - 190)
        w = d.textlength(t, font=fo) + 70
        x0 = 60 if sol else W - 60 - w
        y = 230 + i * 125
        d.rounded_rectangle([x0, y, x0 + w, y + 90], radius=40, fill=(255, 255, 255, 235) if sol else (40, 110, 230, 245))
        d.text((x0 + 35, y + 45), t, font=fo, fill=(20, 30, 50) if sol else "white", anchor="lm")
    destek_bandi(d, 60, H - 150, W - 60, H - 50)
    return img


def _giyim(s, mx):
    return {"karli": "Bot, atkı, bere şart" if mx < 3 else "Kalın mont, kar var", "yagmurlu": "Şemsiye + kalın mont" if mx < 12 else "Şemsiye + ince mont",
            "firtinali": "Şemsiye, sağanağa dikkat", "sisli": "Mont, sabah sisine dikkat", "gunesli": "İnce giyin, güneş var" if mx >= 18 else "Mont, güneş var",
            "parcali": "İnce mont yeter" if mx >= 12 else "Kalın mont, sıkı giyin", "bulutlu": "Mont al, hava kapalı"}[s]


def rehber(c):
    img = _zemin(c, (5, 12, 30, 120)); d = ImageDraw.Draw(img, "RGBA")
    _ort(d, 120, f"{c['kim']} NE GİYMELİ?" if c["kim"] != "HAFTA SONU" else "HAFTA SONU NE GİYMELİ?", 90)
    d.text((W / 2, 200), "Bölgene göre pratik rehber", font=font("Medium", 36), fill=Y, anchor="mm")
    n = len(c["bolgeler"]); kh = min(104, (H - 150 - 270 - 30) // n - 16)
    for i, b in enumerate(c["bolgeler"]):
        y = 270 + i * (kh + 16)
        s = c["sah"][b]
        mxs = sorted(v["max"] for v in c["tum"][b] if v.get("max") is not None)
        t = _giyim(s, mxs[len(mxs) // 2])
        cam_kart(img, [60, y, W - 60, y + kh], 26, renk=RENK[s], opak=225)
        d = ImageDraw.Draw(img, "RGBA")
        ikon(d, SAHNE_IKON[s], 120, y + kh / 2, int(kh * .74))
        d.text((190, y + kh * .3), KISA[b], font=font("ExtraBold", 32), fill=Y, anchor="lm")
        d.text((190, y + kh * .7), t, font=metni_sigdir(d, t, "SemiBold", 34, W - 280), fill="white", anchor="lm")
    _alt(d); return img


STILLER = [manset, kareler, sohbet, rehber]


def tasarim_kart(tum, tarih, yol, gun=1, H_=1350, stil=None):
    """stil: 0-3 yeni tasarımlar; None → güne göre dönüşümlü. H_=1920 → Reels/hikaye boyutu."""
    global H
    H = 1350
    c = _ctx(tum, tarih, gun)
    img = STILLER[stil % len(STILLER)](c).convert("RGB")
    if H_ != 1350:
        arka = img.resize((W, H_)).filter(ImageFilter.GaussianBlur(28))
        arka = Image.blend(arka, Image.new("RGB", arka.size, (8, 18, 40)), .35)
        arka.paste(img, (0, (H_ - 1350) // 2))
        img = arka
    img.save(yol, quality=93)
    return yol
