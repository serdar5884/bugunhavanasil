"""Kırmızı siyah "SON DAKİKA" düzeni (@kayseri.guncelhaber38 için, Serdar'ın 27 Ara 2026 örnek görselleri):
eğik kırmızı bant, yanan siren, sarı eğik il adı, siyah şerit. Hareketler faz 0->1 arasında dikişsiz döner."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

EGIM = .16
SARI, KIRMIZI, KOYU = (255, 200, 0), (214, 10, 24), (14, 10, 12)
BASLIK_ALT = 388  # başlığın kapladığı yükseklik (üst kenardan, px)
_ON = {}


def _on(ad, uret):
    if ad not in _ON: _ON[ad] = uret()
    return _ON[ad]


def egik_yazi(metin, stil, boy, renk, en=None, golge=(0, 0, 0, 190)):
    """Sağa yatık yazı (RGBA); en verilirse sığana kadar küçülür"""
    from hava_bot import font
    olc = ImageDraw.Draw(Image.new("L", (1, 1)))
    while True:
        f = font(stil, boy); x0, y0, x1, y1 = olc.textbbox((0, 0), metin, font=f); w, h = x1 - x0, y1 - y0
        if not en or w + EGIM * h <= en or boy < 20: break
        boy -= 2
    P = 14; g = int(EGIM * h) + 2 * P; im = Image.new("RGBA", (w + g + P, h + 2 * P)); d = ImageDraw.Draw(im)
    if golge: d.text((P - x0 + 4, P - y0 + 6), metin, font=f, fill=golge)
    d.text((P - x0, P - y0), metin, font=f, fill=renk)
    H = im.height
    return im.transform(im.size, Image.AFFINE, (1, EGIM, -EGIM * (H - P), 0, 1, 0), Image.BICUBIC), P


def _egik(x0, y0, x1, y1):
    e = EGIM * (y1 - y0); return [(x0 + e, y0), (x1 + e, y0), (x1, y1), (x0, y1)]


def _katla(w, h, ciz, s=3):
    """s kat büyük çizip küçülterek pürüzsüz kenar"""
    im = Image.new("RGBA", (w * s, h * s)); ciz(ImageDraw.Draw(im), lambda p: [(a * s, b * s) for a, b in p], s)
    return im.resize((w, h), Image.LANCZOS)


def siren(boy, parlak):
    """Kırmızı tepe lambası; parlak 0..1"""
    s = 3; w, h = int(boy * .98), boy; W, H = w * s, h * s
    y, x = np.mgrid[0:H, 0:W].astype(np.float32); cx = W / 2; r = W * .36; tepe = H * .10 + r; alt = H * .76
    ic = ((np.abs(x - cx) < r) & (y >= tepe) & (y <= alt)) | ((x - cx) ** 2 + (y - tepe) ** 2 < r * r)
    u = np.abs(x - cx) / r
    isik = np.exp(-(((x - cx) / (r * .62)) ** 2 + ((y - H * .47) / (H * .20)) ** 2)) * (.35 + .75 * parlak)
    a = np.zeros((H, W, 4), np.float32)
    a[..., 0] = 150 + 95 * parlak + 120 * isik - 60 * u ** 3; a[..., 1] = 8 + 215 * isik ** 1.6; a[..., 2] = 16 + 170 * isik ** 2
    yan = np.exp(-(((x - cx + r * .66) / (r * .09)) ** 2)) * ((y > H * .22) & (y < H * .68)) * 120
    a[..., :3] += yan[..., None]; a[..., 3] = ic * 255
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([W * .10, H * .72, W * .90, H * .82], radius=H * .03, fill=(150, 8, 18, 255))
    d.rounded_rectangle([W * .04, H * .80, W * .96, H * .97], radius=H * .05, fill=(20, 18, 20, 255))
    d.line([(W * .10, H * .83), (W * .90, H * .83)], fill=(110, 104, 106, 255), width=s)
    return im.resize((w, h), Image.LANCZOS)


def zemin_dokusu(img, faz):
    """Koyu kırmızı zemine nokta dokusu ve üstte siren ışığı (RGB -> RGB)"""
    W, H = img.size
    def nokta():
        y, x = np.mgrid[0:H, 0:W].astype(np.float32); g = 15
        n = ((x % g - g / 2) ** 2 + (y % g - g / 2) ** 2 < 5.5).astype(np.float32)
        a = n * np.clip(1 - np.abs(x / W - .5 + .5 * np.sin(y / H * 5)) * 1.5, 0, 1) * 46
        m = Image.new("RGBA", (W, H), (255, 60, 60, 0)); m.putalpha(Image.fromarray(a.astype(np.uint8))); return m
    def isik():
        y, x = np.mgrid[0:H // 4, 0:W // 4].astype(np.float32)
        a = np.exp(-(((x - W * .22) / (W * .13)) ** 2 + ((y - H * .03) / (H * .055)) ** 2)) * 150
        m = Image.new("RGBA", (W, H), (255, 34, 34, 0)); m.putalpha(Image.fromarray(a.astype(np.uint8)).resize((W, H), Image.BICUBIC)); return m
    # bulutlar koyu kırmızı dumana döner, zemin siyaha yaklaşır
    t = _on(("ton", W, H), lambda: (np.array((.86, .40, .42), np.float32) * (1 - .38 * np.clip(np.linspace(-.3, 1.25, H), 0, 1) ** 1.2)[:, None, None]).astype(np.float32))
    im = Image.fromarray(np.clip(np.asarray(img.convert("RGB"), np.float32) * t, 0, 255).astype(np.uint8)).convert("RGBA"); im.alpha_composite(_on(("nokta", W, H), nokta)); p = yanma(faz)
    k = _on(("isik", W, H), isik).copy(); k.putalpha(k.getchannel("A").point(lambda v: int(v * p))); im.alpha_composite(k)
    return im.convert("RGB")


def yanma(faz):
    """Siren 6 saniyede 6 kez yumuşakça yanıp söner; ilk karede (kapak) yanık"""
    return (.5 + .5 * math.cos(2 * math.pi * faz * 6)) ** 1.3 * .85 + .15


def baslik(img, il, soru, tarih_yazi, logo, faz, x0, x1, y):
    """Üst bölümü çizer. x0..x1: kartların sol ve sağ kenarı, y: üst kenar"""
    W = img.width; sb = 146; bx1 = x1 - sb - 16; bh = 118
    kat = Image.new("RGBA", img.size)
    def bant(d, S, s):
        d.polygon(S(_egik(x0 - 4 + 5, 6 + 8, bx1 - 14 + 5, bh + 8)), fill=(0, 0, 0, 120))
        d.polygon(S(_egik(x0 - 4, 6, bx1 - 14, bh)), fill=KIRMIZI + (255,))
        for k, yy in enumerate((28, 62, 96)):  # bandın iki yanındaki hız çizgileri
            d.line(S([(0, yy), (x0 - 6 + EGIM * (bh - yy), yy)]), fill=(255, 40, 50, 210 - 40 * k), width=4 * s)
        d.line(S([(x0 + 18, 9), (bx1, 9)]), fill=(255, 120, 120, 230), width=3 * s)
    kat.alpha_composite(_on(("bant", W), lambda: _katla(W, bh + 16, bant)), (0, y))
    # bandın üstünden geçen parıltı (6 sn'de iki kez)
    def parilti():
        g = 150; yy, xx = np.mgrid[0:bh - 6, 0:g].astype(np.float32); a = np.exp(-(((xx - g / 2 + EGIM * (yy - bh / 2)) / 26) ** 2)) * 120
        m = Image.new("RGBA", (g, bh - 6), (255, 255, 255, 0)); m.putalpha(Image.fromarray(a.astype(np.uint8))); return m
    p = (faz * 2) % 1
    if p < .4: kat.alpha_composite(_on("par", parilti), (int(x0 + 20 + (bx1 - x0 - 215) * p / .4), y + 6))
    yz, P = _on("sd", lambda: egik_yazi("SON DAKİKA", "ExtraBold", 112, (255, 255, 255, 255), en=bx1 - x0 - 70))
    kat.alpha_composite(yz, (int(x0 + (bx1 - x0 - yz.width) / 2), int(y + 6 + (bh - 6 - yz.height) / 2) + 2))
    sr = round(yanma(faz) * 12)
    kat.alpha_composite(_on(("siren", sr), lambda: siren(sb, sr / 12)), (x1 - sb + 4, y - 22))
    if il is None:  # yalnız bant ve siren
        img.alpha_composite(kat); return
    # sağda sayfanın logosu, solda il adı + siyah şerit + tarih
    lw = 214
    if logo is not None:
        lg = _on("logo", lambda: logo.resize((lw, int(logo.height * lw / logo.width)), Image.LANCZOS)); kat.alpha_composite(lg, (x1 - lw, y + bh + 22))
    sag = x1 - lw - 26
    iy, P = _on(("il", il), lambda: egik_yazi(il, "ExtraBold", 132, SARI + (255,), en=sag - x0)); kat.alpha_composite(iy, (x0 - P, y + bh + 14 - P))
    ys = y + bh + 14 + (iy.height - 2 * P) + 16
    def serit(d, S, s):
        for k in range(3): d.polygon(S(_egik(k * 22, 0, k * 22 + 13, 52)), fill=(240, 20, 34, 255))
        d.polygon(S(_egik(70, 0, sag - x0 - 10, 52)), fill=KOYU + (240,)); d.line(S([(70, 51), (sag - x0 - 10, 51)]), fill=(240, 20, 34, 255), width=3 * s)
    kat.alpha_composite(_on(("serit", sag), lambda: _katla(sag - x0 + 12, 54, serit)), (x0, ys))
    st, _ = _on(("soru", soru), lambda: egik_yazi(soru, "ExtraBold", 37, (255, 255, 255, 255), en=sag - x0 - 110, golge=None))
    kat.alpha_composite(st, (int(x0 + 70 + (sag - x0 - 70 - st.width) / 2), int(ys + (52 - st.height) / 2)))
    if img.mode == "RGBA": img.alpha_composite(kat)
    else: img.paste(kat, (0, 0), kat)
    # tarih
    from hava_bot import metni_sigdir
    from tasarim import takvim_ikon
    d = ImageDraw.Draw(img, "RGBA"); yt = ys + 66; en = sag - x0
    f = metni_sigdir(d, tarih_yazi, "ExtraBold", 42, en - 70)
    takvim_ikon(d, x0 + 4, yt + 4, 38, renk=SARI + (255,)); d.text((x0 + 60 + 2, yt + 25 + 3), tarih_yazi, font=f, fill=(0, 0, 0, 150), anchor="lm")
    d.text((x0 + 60, yt + 25), tarih_yazi, font=f, fill="white", anchor="lm")


def bant_ciz(img, faz, x0, x1, y):
    """Yalnız SON DAKİKA bandı, parıltı ve siren (img: RGBA)"""
    baslik(img, None, None, None, None, faz, x0, x1, y)
