#!/usr/bin/env python3
"""
Valilik duyurusu tarzı "kurumsal" kart (uyarı ve okul tatili için):
açık buz mavisi karlı zemin, üstte büyük kar kristali, parlak mavi başlık bandı, buzlu beyaz metin paneli
(önemli kelimeler kırmızı-kalın), altta 4 ikonlu tavsiye şeridi, en altta lacivert hesap bandı.

Metinde *yıldız arası* kırmızı-kalın yazılır.
Kullanım (örnek üretir): python kurumsal_kart.py --cikti yayin/ornek
"""
import argparse, math, os, random, re
from PIL import Image, ImageDraw, ImageFilter
from hava_bot import font, destek_bandi

W, H = 1080, 1350
LACI = (14, 40, 82)
KIRMIZI = (176, 28, 36)
MAVI = (24, 96, 190)
HESAP = "@bugun.hava.nasil"


# ---------------------------------------------------------------- zemin
def zemin(w, h, tohum=1):
    rng = random.Random(tohum)
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):  # üstte koyuca buz mavisi, altta neredeyse beyaz kar
        t = y / (h - 1)
        c0, c1 = (96, 150, 205), (232, 242, 252)
        d.line([(0, y), (w, y)], fill=tuple(int(c0[i] + (c1[i] - c0[i]) * t ** 0.8) for i in range(3)))
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dv = ImageDraw.Draw(ov)
    for _ in range(26):  # bokeh
        r = rng.randint(20, 70)
        x, y = rng.randint(0, w), rng.randint(0, int(h * .7))
        dv.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, rng.randint(25, 60)))
    ov = ov.filter(ImageFilter.GaussianBlur(10))
    dv = ImageDraw.Draw(ov)
    for _ in range(220):  # kar taneleri
        r = rng.choice([2, 2, 3, 3, 4, 5])
        x, y = rng.randint(0, w), rng.randint(0, h)
        dv.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, rng.randint(150, 240)))
    # altta kar yığını (dalgalı beyaz)
    pts = [(0, h)] + [(x, h - 150 - 30 * math.sin(x / 140) - 15 * math.sin(x / 47)) for x in range(0, w + 20, 20)] + [(w, h)]
    dv.polygon(pts, fill=(248, 252, 255, 255))
    return Image.alpha_composite(img.convert("RGBA"), ov)


def kristal(d, cx, cy, R, renk=(255, 255, 255, 255), kalin=10):
    for k in range(6):
        t = math.radians(60 * k - 90)
        ex, ey = cx + R * math.cos(t), cy + R * math.sin(t)
        d.line([(cx, cy), (ex, ey)], fill=renk, width=kalin)
        for f, u in ((0.42, .3), (0.68, .24)):
            mx, my = cx + R * f * math.cos(t), cy + R * f * math.sin(t)
            for sg in (-1, 1):
                bt = t + sg * math.radians(48)
                d.line([(mx, my), (mx + R * u * math.cos(bt), my + R * u * math.sin(bt))], fill=renk, width=max(3, kalin - 3))
    d.ellipse([cx - kalin, cy - kalin, cx + kalin, cy + kalin], fill=renk)


def buyuk_kristal(img, cx, cy, R):
    """Mavi gölgeli, parlak beyaz kristal (görseldeki gibi)."""
    g = Image.new("RGBA", img.size, (0, 0, 0, 0))
    kristal(ImageDraw.Draw(g), cx, cy, R, (40, 110, 200, 170), 18)
    g = g.filter(ImageFilter.GaussianBlur(6))
    img.alpha_composite(g)
    kristal(ImageDraw.Draw(img), cx, cy, R, (255, 255, 255, 255), 11)


def buyuk_bulut(img, cx, cy, k=1.0):
    """Yağmur temalı kartlarda kristal yerine: beyaz bulut + mavi damlalar."""
    g = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    for dx, dy, r in ((-60, 10, 48), (-10, -20, 64), (55, 5, 52), (0, 25, 50)):
        gd.ellipse([cx + (dx - r) * k, cy + (dy - r) * k, cx + (dx + r) * k, cy + (dy + r) * k], fill=(40, 110, 200, 160))
    img.alpha_composite(g.filter(ImageFilter.GaussianBlur(8)))
    d = ImageDraw.Draw(img)
    for dx, dy, r in ((-60, 10, 44), (-10, -20, 60), (55, 5, 48)):
        d.ellipse([cx + (dx - r) * k, cy + (dy - r) * k, cx + (dx + r) * k, cy + (dy + r) * k], fill="white")
    d.rectangle([cx - 60 * k, cy + 10 * k, cx + 55 * k, cy + 52 * k], fill="white")
    for dx in (-45, -5, 35):
        x0, y0 = cx + dx * k, cy + 70 * k
        d.line([(x0, y0), (x0 - 10 * k, y0 + 30 * k)], fill=(60, 140, 230), width=int(9 * k))


def kar_kapagi(d, x0, y, x1, kal=22):
    """Panellerin üst kenarındaki kar birikintisi."""
    rng = random.Random(int(x0 + y))
    x = x0 + 10
    while x < x1 - 10:
        r = rng.randint(kal, kal + 16)
        d.ellipse([x - r, y - r * .7, x + r, y + r * .5], fill=(255, 255, 255, 255))
        x += r * 1.3


# ---------------------------------------------------------------- yazı
def zengin_sat(d, metin, fn, fk, genis):
    """'*kırmızı*' işaretli metni satırlara böler. Kelime = [(parça, kırmızı_mı), ...]: '(*bazı*)' gibi
    yapışık parçalar boşluksuz kalır. Döner: [[kelime, ...], ...]"""
    kelimeler, kirmizi, kel = [], False, []
    for i, p in enumerate(re.split(r"(\*)", metin)):
        if p == "*":
            kirmizi = not kirmizi; continue
        for j, k in enumerate(re.split(r"(\s+)", p)):
            if not k:
                continue
            if k.isspace():
                if kel:
                    kelimeler.append(kel); kel = []
            else:
                kel.append((k, kirmizi))
    if kel:
        kelimeler.append(kel)
    bosluk = d.textlength(" ", font=fn)
    gen = lambda kl: sum(d.textlength(t, font=fk if r else fn) for t, r in kl)
    satirlar, sat, gw = [], [], 0
    for kl in kelimeler:
        w = gen(kl)
        if sat and gw + w > genis:
            satirlar.append(sat); sat, gw = [], 0
        sat.append(kl); gw += w + bosluk
    if sat:
        satirlar.append(sat)
    return satirlar


def zengin_yaz(d, x, y, satirlar, fn, fk, aralik, genis, ortala=False):
    bosluk = d.textlength(" ", font=fn)
    for sat in satirlar:
        tw = sum(sum(d.textlength(t, font=fk if r else fn) for t, r in kl) + bosluk for kl in sat) - bosluk
        xx = x + (genis - tw) / 2 if ortala else x
        for kl in sat:
            for t, r in kl:
                d.text((xx, y), t, font=fk if r else fn, fill=KIRMIZI if r else LACI)
                xx += d.textlength(t, font=fk if r else fn)
            xx += bosluk
        y += aralik
    return y


# ---------------------------------------------------------------- ikonlar (basit çizimler, lacivert)
def ikon(d, tur, cx, cy, s=44):
    c = LACI
    def bulut(x, y, k=1.0):
        d.ellipse([x - 30 * k, y - 10 * k, x + 2 * k, y + 18 * k], fill=c)
        d.ellipse([x - 14 * k, y - 28 * k, x + 22 * k, y + 8 * k], fill=c)
        d.ellipse([x + 4 * k, y - 12 * k, x + 34 * k, y + 18 * k], fill=c)
        d.rectangle([x - 16 * k, y + 2 * k, x + 20 * k, y + 18 * k], fill=c)
    if tur in ("yagmur", "sel"):
        bulut(cx, cy - 12)
        for dx in (-18, 0, 18):
            d.line([(cx + dx, cy + 14), (cx + dx - 7, cy + 32)], fill=c, width=5)
    elif tur == "kar":
        bulut(cx, cy - 12)
        for dx in (-18, 0, 18):
            kristal(d, cx + dx, cy + 26, 8, c, 3)
    elif tur == "ruzgar":
        for i, (y, l) in enumerate(((-16, 56), (0, 70), (16, 46))):
            d.line([(cx - 36, cy + y), (cx - 36 + l, cy + y)], fill=c, width=6)
            d.arc([cx - 36 + l - 12, cy + y - 14, cx - 36 + l + 12, cy + y], 270, 180, fill=c, width=5)
    elif tur == "arac":
        d.rounded_rectangle([cx - 34, cy - 4, cx + 34, cy + 16], radius=7, fill=c)
        d.polygon([(cx - 22, cy - 4), (cx - 12, cy - 22), (cx + 14, cy - 22), (cx + 24, cy - 4)], fill=c)
        for dx in (-20, 20):
            d.ellipse([cx + dx - 8, cy + 10, cx + dx + 8, cy + 26], fill="white", outline=c, width=4)
        for y in (32, 40):
            d.line([(cx - 38, cy + y), (cx + 38, cy + y)], fill=c, width=3)
    elif tur == "semsiye":
        d.pieslice([cx - 36, cy - 30, cx + 36, cy + 30], 180, 360, fill=c)
        d.line([(cx, cy), (cx, cy + 28)], fill=c, width=5)
        d.arc([cx - 12, cy + 18, cx + 2, cy + 34], 0, 180, fill=c, width=5)
    elif tur == "okul":
        d.polygon([(cx - 36, cy - 8), (cx, cy - 34), (cx + 36, cy - 8)], fill=c)
        d.rectangle([cx - 30, cy - 8, cx + 30, cy + 30], fill=c)
        d.rectangle([cx - 8, cy + 10, cx + 8, cy + 30], fill="white")
        for dx in (-20, 14):
            d.rectangle([cx + dx, cy - 2, cx + dx + 8, cy + 6], fill="white")
    elif tur == "ev":
        d.polygon([(cx - 38, cy - 2), (cx, cy - 34), (cx + 38, cy - 2)], fill=c)
        d.rectangle([cx - 28, cy - 2, cx + 28, cy + 30], fill=c)
        d.rectangle([cx - 8, cy + 10, cx + 8, cy + 30], fill="white")
    elif tur == "termometre":
        d.rounded_rectangle([cx - 8, cy - 34, cx + 8, cy + 14], radius=8, outline=c, width=5)
        d.ellipse([cx - 16, cy + 8, cx + 16, cy + 38], fill=c)
        d.line([(cx, cy - 10), (cx, cy + 14)], fill=c, width=6)
    elif tur == "bilgi":
        d.ellipse([cx - 34, cy - 34, cx + 34, cy + 34], outline=c, width=6)
        d.text((cx, cy + 2), "i", font=font("ExtraBold", 48), fill=c, anchor="mm")


# ---------------------------------------------------------------- kart
def pill_dizilim(d, pillar, boy, genis):
    """İl çipleri (ör. 'Van · 7 ilçe'): satırlara sarılır. Döner: (satırlar, yazı boyutu, çip yüksekliği, toplam yükseklik)."""
    fs = int(boy * .86) if boy > 50 else 25
    f = font("ExtraBold", fs)
    ph, bos = fs + (26 if boy > 50 else 18), 12
    satirlar, sat, w = [], [], 0
    for il, alt in pillar:
        t = f"{il} · {alt}" if alt else il
        tw = d.textlength(t, font=f) + 36
        if sat and w + bos + tw > genis:
            satirlar.append(sat); sat, w = [], 0
        sat.append((t, tw)); w += tw + bos
    if sat:
        satirlar.append(sat)
    return satirlar, fs, ph, len(satirlar) * (ph + bos) + 4


def pill_ciz(d, pdz, x, y):
    satirlar, fs, ph, _ = pdz
    f = font("ExtraBold", fs)
    for sat in satirlar:
        cx = x
        for t, tw in sat:
            d.rounded_rectangle([cx, y, cx + tw, y + ph], radius=ph // 2, fill=(30, 100, 190), outline=(180, 215, 255), width=2)
            d.text((cx + tw / 2, y + ph / 2 + 1), t, font=f, fill="white", anchor="mm")
            cx += tw + 12
        y += ph + 12
    return y + 8


def kart(baslik1, baslik2, paragraflar, ipuclari, yol, kapanis="",
         tarih=None, kaynak="", tohum=1, h=H, tema="kar", pillar=None):
    """baslik1: büyük satır (ör. METEOROLOJİK UYARI), baslik2: ikinci satır. paragraflar: '*vurgu*'lu metinler.
    ipuclari: [(ikon, metin), ...] en fazla 4. tarih: (gün sayısı, 'ARALIK', 'ÇARŞAMBA · YARIN') verilirse rozet."""
    img = zemin(W, h, tohum)
    d = ImageDraw.Draw(img, "RGBA")
    M = 60
    # üst: hesap adı
    d.text((M, 40), "BUGÜN", font=font("ExtraBold", 38), fill=(255, 205, 0), stroke_width=2, stroke_fill=(14, 40, 82))
    d.text((M + d.textlength("BUGÜN", font=font("ExtraBold", 38)) + 10, 52), "HAVA NASIL?", font=font("Bold", 24), fill=(235, 245, 255))
    if tema == "yagmur":
        buyuk_bulut(img, W // 2, 150 if h <= 1400 else 220, 1.0 if h <= 1400 else 1.4)
    else:
        buyuk_kristal(img, W // 2, 140 if h <= 1400 else 200, 78 if h <= 1400 else 110)
    d = ImageDraw.Draw(img, "RGBA")

    # başlık bandı
    y = 250 if h <= 1400 else 340
    uzun = h > 1400  # Reels/hikâye (9:16): her şey daha büyük
    f1 = font("ExtraBold", 84 if uzun else 66)
    while d.textlength(baslik1, font=f1) > W - 2 * M - 80:
        f1 = font("ExtraBold", f1.size - 2)
    f2 = font("ExtraBold", 54 if uzun else 44)
    while d.textlength(baslik2, font=f2) > W - 2 * M - 70:
        f2 = font("ExtraBold", f2.size - 2)
    bh = 30 + f1.size + 12 + f2.size + 30
    g = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).rounded_rectangle([M + 6, y + 10, W - M + 6, y + bh + 14], radius=26, fill=(10, 40, 90, 120))
    img.alpha_composite(g.filter(ImageFilter.GaussianBlur(10)))
    d = ImageDraw.Draw(img, "RGBA")
    for i in range(bh):  # parlak mavi gradyan
        t = i / bh
        c = tuple(int(a + (b - a) * t) for a, b in zip((52, 140, 232), (14, 70, 160)))
        d.line([(M + 4, y + i), (W - M - 4, y + i)], fill=c)
    d.rounded_rectangle([M, y, W - M, y + bh], radius=26, outline=(200, 228, 255), width=5)
    g = Image.new("RGBA", img.size, (0, 0, 0, 0))  # cam parlaması (yarı saydam: ayrı katmanla karıştırılır)
    ImageDraw.Draw(g).rounded_rectangle([M + 12, y + 8, W - M - 12, y + bh * .42], radius=20, fill=(255, 255, 255, 40))
    img.alpha_composite(g)
    d = ImageDraw.Draw(img, "RGBA")
    kar_kapagi(d, M + 30, y + 2, M + 260, 18)
    kar_kapagi(d, W - M - 240, y + 2, W - M - 30, 18)
    d.text((W / 2 + 3, y + 30 + f1.size / 2 + 3), baslik1, font=f1, fill=(0, 30, 70, 120), anchor="mm")
    d.text((W / 2, y + 30 + f1.size / 2), baslik1, font=f1, fill="white", anchor="mm")
    d.text((W / 2, y + 30 + f1.size + 12 + f2.size / 2), baslik2, font=f2, fill=(255, 240, 160), anchor="mm")
    y += bh + 50

    # metin paneli
    ip_h = (300 if uzun else 200) if ipuclari else 0
    bant = 150 if uzun else 118  # sarı 'takip et / sevdiklerinle paylaş' bandı + boşluk
    alt_sinir = h - 100 - bant - ip_h - 50
    px0, px1 = M - 10, W - M + 10
    genis = px1 - px0 - 90
    for boy in ((58, 54, 50, 46, 42, 38) if uzun else (40, 38, 36, 34, 32, 30, 28, 26)):
        fn, fk = font("SemiBold", boy), font("ExtraBold", boy)
        bloklar = [zengin_sat(d, p, fn, fk, genis) for p in paragraflar]
        ic = sum(len(b) * (boy + 14) for b in bloklar) + (len(bloklar) - 1) * 22
        kompakt = bool(pillar) and not uzun  # 4:5 gönderide çipler varken tarih rozeti küçülür
        tarih_h = (190 if uzun else 112 if kompakt else 150) if tarih else 0
        ph = 50 + tarih_h + 40 + ic + 40 + (60 if kapanis else 0) + 30
        pdz = pill_dizilim(d, pillar, boy, genis) if pillar else None
        if pdz:
            ph += pdz[3]
        if y + ph <= alt_sinir:
            break
    if uzun:  # boşluk kalırsa panel ortada dursun
        y += max(0, (alt_sinir - y - ph) / 2)
    g = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).rounded_rectangle([px0, y + 8, px1, y + ph + 12], radius=30, fill=(30, 70, 130, 70))
    img.alpha_composite(g.filter(ImageFilter.GaussianBlur(12)))
    d = ImageDraw.Draw(img, "RGBA")
    g = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).rounded_rectangle([px0, y, px1, y + ph], radius=30, fill=(250, 252, 255, 232), outline=(255, 255, 255, 255), width=4)
    img.alpha_composite(g)
    d = ImageDraw.Draw(img, "RGBA")
    kar_kapagi(d, px0 + 20, y + 2, px1 - 20, 16)
    yy = y + 50
    if tarih:  # tarih rozeti (ortalı)
        no, ay, alt = tarih
        f_no, f_ay, f_alt = font("ExtraBold", 104), font("ExtraBold", 60), font("Bold", 36)
        if uzun:
            f_no, f_ay, f_alt = font("ExtraBold", 130), font("ExtraBold", 76), font("Bold", 44)
        elif pillar:
            f_no, f_ay, f_alt = font("ExtraBold", 74), font("ExtraBold", 44), font("Bold", 28)
        kw = max(100 if (pillar and not uzun) else 130, d.textlength(no, font=f_no) + 46)
        sw = max(d.textlength(ay, font=f_ay), d.textlength(alt, font=f_alt))
        x0 = W / 2 - (kw + 26 + sw) / 2
        rh = 160 if uzun else 92 if pillar else 130
        d.rounded_rectangle([x0, yy, x0 + kw, yy + rh], radius=22, fill=MAVI)
        d.text((x0 + kw / 2, yy + rh / 2 + 4), no, font=f_no, fill="white", anchor="mm")
        d.text((x0 + kw + 26, yy + 4), ay, font=f_ay, fill=LACI)
        d.text((x0 + kw + 28, yy + rh - f_alt.size - 12), alt, font=f_alt, fill=KIRMIZI)
        yy += tarih_h
    # süs çizgisi
    def susleme(yc):
        d.line([(W / 2 - 220, yc), (W / 2 - 34, yc)], fill=(70, 110, 170), width=3)
        d.line([(W / 2 + 34, yc), (W / 2 + 220, yc)], fill=(70, 110, 170), width=3)
        kristal(d, W / 2, yc, 18, (40, 100, 180, 255), 4)
    susleme(yy); yy += 40
    for i, b in enumerate(bloklar):
        yy = zengin_yaz(d, px0 + 45, yy, b, fn, fk, boy + 14, genis)
        yy += 22
        if i == 0 and pdz:  # ilk paragraftan sonra il çipleri
            yy = pill_ciz(d, pdz, px0 + 45, yy)
    yy += 4
    if kapanis:
        susleme(yy + 4)
        d.text((W / 2, yy + 52), kapanis, font=font("ExtraBold", 38), fill=LACI, anchor="mm")

    # ipucu şeridi
    if ipuclari:
        iy = h - 100 - bant - ip_h
        g = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).rounded_rectangle([px0, iy, px1, iy + ip_h - 20], radius=26, fill=(250, 252, 255, 228), outline=(255, 255, 255, 255), width=3)
        img.alpha_composite(g)
        d = ImageDraw.Draw(img, "RGBA")
        kar_kapagi(d, px0 + 20, iy + 2, px1 - 20, 12)
        n = len(ipuclari)
        cw = (px1 - px0) / n
        fi = font("Bold", 32 if uzun else 25)
        for i, (ik, mt) in enumerate(ipuclari):
            cx = px0 + cw * i + cw / 2
            if i:
                d.line([(px0 + cw * i, iy + 30), (px0 + cw * i, iy + ip_h - 50)], fill=(190, 205, 225), width=2)
            ikon(d, ik, cx, iy + (85 if uzun else 58))
            # metni 2-3 satıra sar, ortala
            sat, s = [], ""
            for k in mt.split():
                if d.textlength((s + " " + k).strip(), font=fi) <= cw - 26:
                    s = (s + " " + k).strip()
                else:
                    sat.append(s); s = k
            sat.append(s)
            for j, s in enumerate(sat[:3]):
                d.text((cx, iy + (165 if uzun else 112) + j * (38 if uzun else 28)), s, font=fi, fill=LACI, anchor="mm")

    # sarı destek bandı (eski kartlardaki gibi): takip + bildirim + sevdiklerinle paylaş
    if uzun:  # Reels/hikâye: takip etmeyenlere Instagram'ın alttaki "Takip et" düğmesini göster
        destek_bandi(d, M - 10, h - 100 - bant + 4, W - M + 10, h - 100 - 12, ust="Kaçırmamak için aşağıdan Takip Et'e dokun!")
    else:
        destek_bandi(d, M - 10, h - 100 - bant + 4, W - M + 10, h - 100 - 12)
    # alt bant
    d.rectangle([0, h - 90, W, h], fill=LACI)
    d.text((M, h - 45), HESAP, font=font("ExtraBold", 34), fill="white", anchor="lm")
    d.text((W - M, h - 45), kaynak or "Takip et · bildirimleri aç 🔔".replace(" 🔔", ""), font=font("Bold", 28),
           fill=(255, 214, 0), anchor="rm")
    img.convert("RGB").save(yol, quality=93)
    return yol


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cikti", default="yayin/ornek")
    a = ap.parse_args()
    os.makedirs(a.cikti, exist_ok=True)
    kart("METEOROLOJİK UYARI", "KUVVETLİ KAR YAĞIŞI · TURUNCU KOD",
         ["Meteoroloji Genel Müdürlüğü'nün son verilerine göre *9-10 Aralık* tarihlerinde *Erzurum, Kars, Ağrı ve Ardahan* "
          "genelinde *yoğun kar yağışı* ve yer yer *tipi* bekleniyor.",
          "*Ulaşımda aksama, buzlanma ve çığ* riski var. Zorunlu değilse yola çıkma, çıkacaksan zincirini "
          "ve battaniyeni yanına al. Dikkatli ol! ❄️".replace(" ❄️", "")],
         [("kar", "Yoğun kara hazırlıklı ol."), ("arac", "Zincirsiz yola çıkma."),
          ("ruzgar", "Tipiye dikkat et."), ("termometre", "Buzlanmaya dikkat!")],
         os.path.join(a.cikti, "kurumsal_uyari.jpg"), kaynak="Kaynak: MGM", tohum=3)
    kart("OKULLAR TATİL", "KAR YAĞIŞI NEDENİYLE EĞİTİME ARA",
         ["Valilik açıklamalarına göre *yarın 8 ilde* eğitime *1 gün ara* verildi. Bazı illerde tatil yalnızca "
          "*belirli ilçelerde* geçerli.",
          "Tatil olan il ve ilçelerin tam listesi *sonraki sayfada.* İlinin hava tahmini için yorumlara ilini yaz, hemen cevaplayalım!"],
         [("okul", "Karar valilikten."), ("ev", "Tadını evde çıkar."),
          ("arac", "Yolda dikkatli ol."), ("bilgi", "Liste sonraki sayfada.")],
         os.path.join(a.cikti, "kurumsal_okul.jpg"), kapanis="",
         tarih=("9", "ARALIK", "ÇARŞAMBA · YARIN"), kaynak="Kaynak: Valilikler", tohum=5)
    print("tamam")
