"""Ortak il Reels'leri için yumuşak renk geçişli, havaya göre hareketli arka plan (Serdar'ın 24 Ara 2026 örnek görseli):
koyudan sayfanın rengine geçiş, sağ üstte sıcak ışık, kenarlarda yumuşak bulut, parlak damla, çizgi kar kristali, ışık noktaları.
Bütün hareketler faz 0->1 arasında dikişsiz döner (ilk ve son kare aynı yere gelir)."""
import math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

# sayfa teması -> (sol üst, orta, sağ alt, ışık, yazı vurgusu)
RENK = {
    "gunbatimi":      ((42, 34, 58), (84, 54, 84), (146, 86, 110), (226, 186, 146), (255, 226, 160)),   # örnek görselin renkleri
    "zumrut":         ((8, 34, 48), (14, 76, 86), (36, 146, 130), (232, 214, 160), (170, 255, 205)),
    "gokyuzu":        ((14, 32, 78), (28, 80, 150), (78, 152, 216), (250, 220, 165), (255, 236, 110)),
    "turuncu":        ((54, 24, 34), (122, 52, 40), (212, 116, 62), (255, 206, 140), (255, 244, 170)),
    "radar":          ((8, 18, 26), (14, 44, 50), (28, 98, 88), (190, 214, 170), (90, 255, 180)),
    "lacivert":       ((10, 18, 44), (24, 48, 96), (62, 100, 164), (236, 204, 150), (255, 215, 90)),
    "elektrik":       ((10, 14, 62), (18, 44, 136), (42, 104, 228), (216, 206, 220), (0, 235, 255)),
    "gokyuzu_sablon": ((20, 42, 84), (42, 94, 156), (92, 146, 202), (252, 224, 176), (255, 236, 110)),
    "krem_sablon":    ((58, 42, 38), (118, 84, 66), (192, 148, 112), (255, 224, 176), (255, 226, 176)),
    "turuncu38":      ((54, 24, 34), (122, 52, 40), (212, 116, 62), (255, 206, 140), (255, 244, 170)),
    "sondakika38":    ((8, 5, 7), (44, 6, 10), (122, 10, 18), (255, 74, 60), (255, 200, 0)),
    "fisilti":        ((4, 44, 62), (0, 112, 136), (20, 184, 204), (236, 240, 200), (255, 236, 110)),
    "kayseri38":      ((4, 18, 40), (6, 40, 80), (176, 22, 40), (255, 206, 180), (255, 214, 90)),
    "adanahaberi":    ((8, 16, 46), (22, 34, 88), (178, 34, 52), (255, 210, 180), (255, 220, 110)),
    "elbistan":       ((22, 8, 56), (58, 16, 118), (116, 40, 186), (255, 224, 150), (255, 234, 60)),
    "bordo_kart":     ((50, 14, 34), (114, 32, 62), (204, 100, 126), (246, 200, 176), (255, 226, 150)),
}
# hava -> parlaklık, karışan renk ve oranı, ışığın gücü, ışın gücü, bulut (adet, opaklık, renk)
HAVA = {
    "gunesli":   dict(par=1.12, kar=((255, 190, 110), .07), isik=1.15, isin=.50, bulut=(2, .30, (255, 240, 224))),
    "parcali":   dict(par=1.06, kar=((255, 200, 140), .04), isik=.95, isin=.32, bulut=(4, .62, (246, 236, 232))),
    "bulutlu":   dict(par=.92, kar=((120, 128, 146), .16), isik=.38, isin=.0, bulut=(7, .74, (206, 208, 220))),
    "yagmurlu":  dict(par=.94, kar=((70, 80, 110), .08), isik=.70, isin=.14, bulut=(5, .62, (204, 200, 212))),
    "firtinali": dict(par=.66, kar=((30, 32, 56), .22), isik=.12, isin=.0, bulut=(8, .72, (128, 130, 152))),
    "karli":     dict(par=1.06, kar=((196, 212, 240), .16), isik=.60, isin=.08, bulut=(5, .58, (236, 240, 250))),
    "sisli":     dict(par=.98, kar=((170, 176, 190), .24), isik=.42, isin=.0, bulut=(3, .40, (222, 224, 232))),
}
_ON = {}


def _onbellek(ad, uret):
    if ad not in _ON:
        _ON[ad] = uret()
    return _ON[ad]


def _gurultu(w, h, olcek, tohum, kat=5):
    """Yumuşak fraktal gürültü, 0..1"""
    r = np.random.default_rng(tohum); top = np.zeros((h, w), np.float32); agir = 0
    for k in range(kat):
        s = olcek / 2 ** k; a = .55 ** k
        g = r.random((max(2, int(h / s) + 3), max(2, int(w / s) + 3))).astype(np.float32)
        top += a * np.asarray(Image.fromarray(g).resize((w, h), Image.BICUBIC)); agir += a
    return top / agir


def _yumusat(a, r):
    return np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), np.float32) / 255


def _bulut(tohum, w=760, h=380, renk=(230, 228, 236)):
    """Üstten ışık alan yumuşak bulut kümesi (RGBA)"""
    r = random.Random(tohum); y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    kub = np.zeros((h, w), np.float32)
    for i in range(9):  # kabarık öbekler, tabanı düzce
        t = (i + .5) / 9; cx = w * (.16 + .68 * t) + r.uniform(-16, 16)
        rr = h * (.15 + .19 * math.sin(math.pi * t)) * r.uniform(.85, 1.2); cy = h * .60 - rr * r.uniform(.35, .8)
        kub = np.maximum(kub, 1 - np.sqrt(((x - cx) / (rr * 1.5)) ** 2 + ((y - cy) / rr) ** 2))
    kub = np.maximum(kub, 1 - np.sqrt(((x - w / 2) / (w * .40)) ** 2 + ((y - h * .60) / (h * .16)) ** 2))
    g = _gurultu(w, h, 150, tohum, 6)
    yog = np.clip((np.clip(kub, -.6, 1) * .9 + (g - .5) * 2.0 + .08) / .85, 0, 1)
    yog = yog * yog * (3 - 2 * yog)
    kenar = np.clip(np.minimum(np.minimum(x, w - x) / (w * .14), np.minimum(y, h - y) / (h * .16)), 0, 1)
    yog *= kenar * kenar * (3 - 2 * kenar)
    yum = _yumusat(yog, 9)
    isik = np.clip(.5 + 2.2 * (yum - np.roll(np.roll(yum, 16, 0), -9, 1)), 0, 1)  # sağ üstten ışık
    isik = _yumusat(isik, 4)
    c = np.array(renk, np.float32)
    rgb = c * (.62 + .46 * isik[..., None])
    return Image.fromarray(np.dstack([np.clip(rgb, 0, 255), yog * 235]).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.6))


def _damla(boy, aci=14):
    """Parlak su damlası: ucu yukarıda, sol altta ışık yayı, üstte küçük beyaz parıltı"""
    S = 5; H = int(boy * S); R = H * .30; w = int(R * 2.8); h = int(H * 1.16)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32); cx = w / 2; ust, alt = H * .06, H * 1.06
    cy = alt - R; t = np.clip((y - ust) / (cy - ust), 0, 1)
    yar = np.where(y <= cy, R * t ** 1.45 * (1.0 + .0 * t), np.sqrt(np.clip(R * R - (y - cy) ** 2, 0, None)))
    d = np.abs(x - cx) / np.maximum(yar, 1e-3); ic = np.clip((yar - np.abs(x - cx)) / S / .9, 0, 1)
    ic[(y < ust) | (y > alt)] = 0
    kenar = np.clip(d, 0, 1) ** 3
    renk = np.zeros((h, w, 3), np.float32)
    dik = np.clip((y - ust) / (alt - ust), 0, 1)[..., None]
    renk[:] = np.array((150, 178, 214)) * (1 - dik) + np.array((196, 218, 244)) * dik
    renk += (kenar * 60)[..., None]
    a = ic * (.30 + .45 * kenar + .18 * dik[..., 0])
    ark = np.exp(-(((x - cx + R * .42) / (R * .17)) ** 2 + ((y - cy + R * .15) / (R * .55)) ** 2))   # sol parıltı
    ark2 = np.exp(-(((x - cx - R * .28) / (R * .36)) ** 2 + ((y - cy - R * .62) / (R * .13)) ** 2))  # alt ışık yayı
    p = np.clip(ark + .8 * ark2, 0, 1) * ic
    renk = renk * (1 - p[..., None]) + 255 * p[..., None]; a = np.clip(a + p * .75, 0, 1)
    im = Image.fromarray(np.dstack([np.clip(renk, 0, 255), a * 255]).astype(np.uint8))
    pay = int(h * .2); b = Image.new("RGBA", (w + 2 * pay, h + 2 * pay)); b.paste(im, (pay, pay))
    b = b.rotate(-aci, Image.BICUBIC)
    return b.resize((max(1, b.width // S), max(1, b.height // S)), Image.LANCZOS)


def _cizgi(boy, kal, alfa, aci=14):
    """İnce yağmur çizgisi: altı parlak, yukarı doğru söner"""
    S = 4; h = boy * S; w = (kal + 6) * S; y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    t = y / h; a = np.clip(1 - np.abs(x - w / 2) / (kal * S / 2 * (.25 + .75 * t)), 0, 1) * t ** 1.4 * np.clip((1 - t) / .06, 0, 1)
    im = Image.fromarray(np.dstack([np.full((h, w), 222), np.full((h, w), 234), np.full((h, w), 252), a * 255 * alfa]).astype(np.uint8))
    k = Image.new("RGBA", (w + h // 3, h + 8 * S)); k.paste(im, (h // 6, 4 * S))
    k = k.rotate(-aci, Image.BICUBIC)
    return k.resize((k.width // S, k.height // S), Image.LANCZOS)


def _kristal(cap, tur, alfa):
    """Çizgi kar kristali (örnek görseldeki gibi), döndürülmüş 24 hali"""
    S = 4; n = int(cap * S * 1.25); im = Image.new("L", (n, n)); d = ImageDraw.Draw(im); c = n / 2; R = cap * S / 2
    kal = max(4, int(cap * S * .045))
    def ciz(p, q): d.line([p, q], fill=255, width=kal); [d.ellipse([a - kal / 2, b - kal / 2, a + kal / 2, b + kal / 2], fill=255) for a, b in (p, q)]
    for k in range(6):
        u = math.radians(60 * k); P = lambda r, sap=0: (c + r * math.cos(u) - sap * math.sin(u), c + r * math.sin(u) + sap * math.cos(u))
        ciz((c, c), P(R))
        for yer, uz in (((.42, .26), (.70, .24)) if tur == 0 else ((.55, .32),) if tur == 1 else ((.34, .18), (.56, .28), (.80, .17))):
            for s in (-1, 1): ciz(P(R * yer), P(R * (yer + uz * .72), s * R * uz * .80))
    out = []
    for i in range(24):
        a = im.rotate(60 * i / 24, Image.BICUBIC).resize((n // S, n // S), Image.LANCZOS).point(lambda v: int(v * alfa))
        k = Image.new("RGBA", a.size, (240, 244, 255, 0)); k.putalpha(a); out.append(k)
    return out


def _nokta(cap, alfa, yum=.35, renk=(255, 255, 255)):
    n = int(cap * 2 + 8); y, x = np.mgrid[0:n, 0:n].astype(np.float32); c = (n - 1) / 2
    r = np.sqrt((x - c) ** 2 + (y - c) ** 2) / (cap / 2)
    a = np.clip((1 + yum - r) / (2 * yum), 0, 1); a = a * a * (3 - 2 * a) * 255 * alfa
    return Image.fromarray(np.dstack([np.full((n, n), v) for v in renk] + [a]).astype(np.uint8))


def _koy(kat, sp, x, y, op=1.0):
    """sp'yi merkezi (x, y) olacak şekilde koy (kenardan taşan kısım kesilir)"""
    X, Y = int(round(x - sp.width / 2)), int(round(y - sp.height / 2))
    if X >= kat.width or Y >= kat.height or X + sp.width <= 0 or Y + sp.height <= 0: return
    if op < .995: sp = sp.copy(); sp.putalpha(sp.getchannel("A").point(lambda v: int(v * op)))
    kx, ky = max(0, -X), max(0, -Y)
    kat.alpha_composite(sp, (max(0, X), max(0, Y)), (kx, ky, min(sp.width, kat.width - X), min(sp.height, kat.height - Y)))


def _dus(kat, liste, faz, W, H):
    """Düşen parçalar: her biri kendi yolunda (yol 0..1), 'kopya' tanesi aynı yolu paylaşır; böylece yavaş düşerken de döngü dikişsiz."""
    M = 80
    for p in liste:
        for j in range(p["kopya"]):
            t = (p["yer"] + (j + faz * p["tur"]) / p["kopya"]) % 1
            y = t * (H + 2 * M) - M
            x = p["x"] + p["egim"] * y + p["sal"] * math.sin(2 * math.pi * p["dalga"] * t + p["yer"] * 9)
            sp = p["sp"]
            if isinstance(sp, list): sp = sp[int((t * p["don"] + p["yer"] * 5) * len(sp)) % len(sp)]
            _koy(kat, sp, x, y)


def _dagit(r, n, a, b):
    """n. parçanın yatay yeri: ekrana eşit yayılır, yan yana yığılmaz (altın oran dizisi)"""
    return a + ((n * .618034 + r.uniform(-.04, .04)) % 1) * (b - a)


def _yagmur_liste(W, H, az):
    r = random.Random(11); L = []; E = -math.tan(math.radians(14))
    ek = lambda sp, tur, kopya=1: L.append(dict(sp=sp, tur=tur, kopya=kopya, yer=r.random(), x=_dagit(r, len(L), 0, W + 520), egim=E, sal=0, dalga=0, don=0))
    for _ in range(18 if az else 64): ek(_cizgi(r.randint(44, 96), 3, r.uniform(.45, .80)), r.choice((3, 4)))
    for _ in range(12 if az else 30): ek(_damla(r.uniform(22, 34)), 2)
    for _ in range(6 if az else 17): ek(_damla(r.uniform(40, 62)), r.choice((1, 2)))
    return L


def _kar_liste(W, H, az):
    r = random.Random(23); L = []
    ek = lambda sp, kopya, sal, don: L.append(dict(sp=sp, tur=1, kopya=kopya, yer=r.random(), x=_dagit(r, len(L), -40, W + 560), egim=r.uniform(-.34, -.16),
                                                   sal=sal, dalga=r.choice((1.5, 2, 3)), don=don * r.choice((-1, 1))))
    for _ in range(8 if az else 26): ek(_nokta(r.uniform(4, 7), r.uniform(.5, .8)), 6, 12, 0)     # uzak
    for _ in range(4 if az else 13): ek(_nokta(r.uniform(9, 14), r.uniform(.5, .75), .5), 4, 22, 0)  # orta
    for _ in range(4 if az else 9): ek(_kristal(r.uniform(34, 56), r.randrange(3), r.uniform(.45, .65)), 4, 20, 3)
    for _ in range(1 if az else 4): ek(_kristal(r.uniform(72, 96), r.randrange(3), r.uniform(.40, .55)), 3, 26, 2)
    for _ in range(0 if az else 3): ek(_nokta(r.uniform(26, 40), .30, .9), 3, 34, 0)  # yakın, bulanık
    return L


def _taban(tema, sahne, W, H):
    """Hareketsiz renk geçişi (küçük boyda, kayan noktalı)"""
    w, h = W // 4, H // 4; A, B, C, _, _ = (np.array(v, np.float32) for v in RENK.get(tema, RENK["gunbatimi"])); hv = HAVA[sahne]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32); t = np.clip(.24 * x / w + .80 * y / h + .05 * np.sin(x / w * 3.1 + y / h * 4), 0, 1)[..., None]
    t = t * t * (3 - 2 * t) * .55 + t * .45
    g = np.where(t < .5, A + (B - A) * t * 2, B + (C - B) * (t - .5) * 2)
    g += (_gurultu(w, h, 170, 3, 2)[..., None] - .5) * 16  # hafif dumansı doku
    renk, oran = hv["kar"]; g = (g * (1 - oran) + np.array(renk, np.float32) * oran) * hv["par"]
    return g


def zemin(tema, sahne, faz, W=1080, H=1920, ek_yagmur=False, ek_kar=False, ara=None):
    """Döner: RGB görsel. sahne: hava_bot.baskin_sahne; ek_yagmur / ek_kar: karışık havada azı da görünür.
    ara: zemine damla ve kardan önce uygulanacak işlem (RGB -> RGB)."""
    sahne = sahne if sahne in HAVA else "parcali"; hv = HAVA[sahne]; w, h = W // 4, H // 4; tau = 2 * math.pi
    taban = _onbellek(("taban", tema, sahne, W, H), lambda: _taban(tema, sahne, W, H))
    y, x = _onbellek(("ag", w, h), lambda: np.mgrid[0:h, 0:w].astype(np.float32))
    isik_renk = np.array(RENK.get(tema, RENK["gunbatimi"])[3], np.float32)
    if sahne == "karli": isik_renk = isik_renk * .45 + np.array((236, 242, 255)) * .55
    # sağ üstteki ışık + ışınlar
    gx, gy = w * 1.02, -h * .015; dx, dy = x - gx, (y - gy)
    uz = np.sqrt(dx * dx + dy * dy) / w; nefes = 1 + .09 * math.sin(tau * faz)
    guc = (np.exp(-(uz / .62) ** 1.6) * .92 + np.exp(-(uz / .22) ** 2) * .35) * hv["isik"] * nefes
    if hv["isin"]:
        ac = np.arctan2(dy, dx)
        ray = (.5 + .5 * np.sin(ac * 19 + 2.6 * math.sin(tau * faz))) * (.5 + .5 * np.sin(ac * 31 + 2 - 3.0 * math.sin(tau * faz + 1)))
        guc = guc + ray * np.exp(-uz / .75) * hv["isin"] * np.clip(uz * 4, 0, 1)
    guc = np.clip(guc, 0, 1)[..., None]
    g = taban + (isik_renk - taban) * guc * .86 + np.maximum(guc - .7, 0) * 90
    simsek = 0
    if sahne == "firtinali":  # döngüde bir kez, yumuşak iki parıltı
        simsek = max(math.exp(-((faz - .50) / .018) ** 2) * .7, math.exp(-((faz - .565) / .035) ** 2))
        if simsek > .01:
            alan = np.exp(-(((x - w * .16) / (w * .5)) ** 2 + ((y - h * .07) / (h * .22)) ** 2))[..., None]
            g = g + (np.array((206, 212, 255), np.float32) - g) * alan * simsek * .72
    # büyüt + ince kumlama (renk geçişinde basamak görünmesin)
    kum = _onbellek(("kum", W, H), lambda: np.random.default_rng(1).uniform(-.9, .9, (H, W)).astype(np.float32))
    kan = [np.asarray(Image.fromarray(g[..., k].astype(np.float32)).resize((W, H), Image.BICUBIC)) + kum for k in range(3)]
    img = Image.fromarray(np.clip(np.dstack(kan) + .5, 0, 255).astype(np.uint8)).convert("RGBA")

    if simsek > .02: _simsek_ciz(img, simsek)
    # ışık noktaları (bokeh): yerinde parlayıp söner, hafif süzülür
    r = random.Random(31); sic = tuple(int(v) for v in isik_renk * .6 + 255 * .4)
    for k in range({"gunesli": 34, "parcali": 26, "karli": 16}.get(sahne, 20)):
        cap = r.choice((5, 7, 9, 12, 16) + ((26, 38) if sahne in ("gunesli", "parcali") else ())); bx, by, f0 = r.uniform(0, W), r.uniform(0, H), r.random()
        sp = _onbellek(("bokeh", cap, sic), lambda: _nokta(cap, .42 if cap < 20 else .20, .3, sic))
        _koy(img, sp, bx + 16 * math.sin(tau * (faz + f0)), by + 22 * math.cos(tau * (faz + f0)), .30 + .70 * (.5 + .5 * math.sin(tau * (faz + f0 * 3))))
    _bulutlar(img, sahne, faz, W, H)
    if sahne == "sisli": _sis(img, faz, W, H)
    img.alpha_composite(_onbellek(("golge", tema, W, H), lambda: _baslik_golge(tema, W, H)))
    if ara: img = ara(img.convert("RGB")).convert("RGBA")  # damlalar kendi renginde kalsın
    yag, kar = sahne in ("yagmurlu", "firtinali"), sahne == "karli"
    if kar or ek_kar: _dus(img, _onbellek(("kar", kar), lambda: _kar_liste(W, H, not kar)), faz, W, H)
    if yag or ek_yagmur: _dus(img, _onbellek(("yag", yag), lambda: _yagmur_liste(W, H, not yag)), faz, W, H)
    return img.convert("RGB")


# bulutların yeri: kenarlarda, yazıların arkasına az girer (x, y, genişlik)
YER = [(1010, 215, 700), (40, 560, 640), (1080, 640, 520), (-10, 170, 560), (560, 60, 760), (1060, 1330, 560), (20, 1260, 600), (330, 330, 520)]


def _baslik_golge(tema, W, H):
    """Başlığın arkasına yumuşak koyuluk: bulut üstünde de yazı net okunur"""
    w, h = W // 4, H // 4; y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    a = np.exp(-(((x - w / 2) / (w * .40)) ** 4 + ((y - h * .085) / (h * .085)) ** 4)) * 255 * .46
    m = Image.fromarray(a.astype(np.uint8)).resize((W, H), Image.BICUBIC)
    s = Image.new("RGBA", (W, H), tuple(int(v * .8) for v in RENK.get(tema, RENK["gunbatimi"])[0]) + (0,)); s.putalpha(m); return s


def yapi_uyumu(tema, sahne, bina):
    """Alttaki yapı şeridini havanın ışığına ve sayfanın rengine hafifçe uydurur (saydamlık aynı kalır)"""
    def uret():
        g = {"firtinali": .70, "yagmurlu": .86, "bulutlu": .88, "sisli": .90}.get(sahne, 1.0)
        a = np.asarray(bina.convert("RGBA")).astype(np.float32); t = np.array(RENK.get(tema, RENK["gunbatimi"])[1], np.float32)
        a[..., :3] = (a[..., :3] * .90 + t * .10) * g
        return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    return _onbellek(("yapi", tema, sahne, bina.size, id(bina)), uret)


def _bulutlar(img, sahne, faz, W, H):
    """Bulut yavaşça tek yöne süzülür; iki kopya birbirine yumuşakça geçer, sıçrama olmaz"""
    adet, op, renk = HAVA[sahne]["bulut"]
    for k, (bx, by, gen) in enumerate(YER[:adet]):
        def uret(k=k, gen=gen):
            b = _bulut(40 + k, renk=renk); return b.resize((int(gen * 1.25), int(gen * .62)), Image.LANCZOS)
        sp = _onbellek(("bulut", k, renk), uret); yon = 1 if k % 2 else -1; yol = 210 + 30 * (k % 3)
        for j in (0, .5):
            p = (faz + j + k * .13) % 1; o = math.sin(math.pi * p) ** 2
            if o > .01: _koy(img, sp, bx + yon * yol * (p - .5), by, op * o)


def _sis(img, faz, W, H):
    """Yatay sis tabakaları, farklı hızlarda süzülür"""
    for k, (yy, yuk, op, yol) in enumerate(((330, 420, .36, 380), (820, 460, .32, -420), (1280, 480, .44, 400), (1720, 520, .52, -360))):
        def uret(k=k, yuk=yuk):
            gw = W + 440; a = np.asarray(Image.fromarray(_gurultu(gw // 12, yuk // 4, 60, 70 + k, 4)).resize((gw // 4, yuk // 4), Image.BICUBIC)); yy_, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
            a = np.clip((a - .30) / .42, 0, 1) * np.sin(np.pi * (yy_ + .5) / a.shape[0]) ** 1.5
            m = Image.fromarray((a * 255).astype(np.uint8)).resize((gw, yuk), Image.BICUBIC)
            s = Image.new("RGBA", m.size, (224, 228, 238, 0)); s.putalpha(m); return s
        sp = _onbellek(("sis", k), uret)
        for j in (0, .5):
            p = (faz + j + k * .21) % 1; _koy(img, sp, W / 2 + yol * (p - .5), yy, op * 1.5 * math.sin(math.pi * p) ** 2)


def _simsek_ciz(img, guc):
    def uret():
        r = random.Random(8); k = Image.new("L", (520, 760)); d = ImageDraw.Draw(k)
        def dal(x, y, son, kal, yon):
            while y < son:
                nx, ny = x + r.uniform(-34, 34) + yon, y + r.uniform(26, 56); d.line([(x, y), (nx, ny)], fill=255, width=kal)
                if kal > 2 and r.random() < .22: dal(nx, ny, min(son, ny + r.uniform(90, 200)), max(1, kal - 3), r.choice((-22, 22)))
                x, y = nx, ny
        dal(230, 0, 620, 5, 3)
        parlak = k.filter(ImageFilter.GaussianBlur(14)).point(lambda v: min(255, int(v * 2.6)))
        s = Image.new("RGBA", k.size, (214, 220, 255, 0)); s.putalpha(Image.fromarray(np.maximum(np.asarray(parlak) * .55, np.asarray(k.filter(ImageFilter.GaussianBlur(1)))).astype(np.uint8)))
        return s
    _koy(img, _onbellek(("simsek",), uret), 150, 330, min(1, guc))
