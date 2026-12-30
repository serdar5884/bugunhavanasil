"""Çarpıcı Reels (Serdar, 30-31 Ara 2026): harita, dev başlık, karlı/yağışlı iller tek tek, en soğuk/sıcak 5 il.
Verisini ve zaman çizelgesini carpici.py hazırlar ($CARPICI_IS/veri.json, zaman.json). Harita: veri/il_sinirlari.json (Natural Earth, kamu malı).
  CARPICI_IS=klasor python carpici_video.py . cikti.mp4 [--kare 0,45]"""
import json, math, os, random, subprocess, sys, wave, multiprocessing
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

REPO, CIKTI = sys.argv[1], sys.argv[2]
W, H, FPS = 1080, 1920, 30
SARI, BEYAZ, KIRMIZI, BUZ = (255, 214, 10), (255, 255, 255), (232, 24, 46), (120, 214, 255)

IS = os.environ["CARPICI_IS"]  # veri_cek.py ve ses_kur.py çıktıları
VERI = json.load(open(f"{IS}/veri.json"))
TUM = VERI["iller"]
T = VERI["metin"]  # başlıklar
ZAMAN = json.load(open(f"{IS}/zaman.json"))


def font(boyut, agirlik="Black"):
    f = ImageFont.truetype(f"{REPO}/fonts/Nunito.ttf", boyut)
    f.set_variation_by_name(agirlik)
    return f


FC = {}
def F(b, a="Black"):
    if (b, a) not in FC: FC[(b, a)] = font(b, a)
    return FC[(b, a)]


def ease(t): t = min(1, max(0, t)); return t * t * (3 - 2 * t)
def cik(t): t = min(1, max(0, t)); return 1 - (1 - t) ** 3
def geri(t):
    t = min(1, max(0, t)); c = 1.9
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def grad(w, h, renkler):
    y = np.linspace(0, 1, h); xs = np.linspace(0, 1, len(renkler))
    a = np.stack([np.interp(y, xs, [c[i] for c in renkler]) for i in range(3)], 1)
    return Image.fromarray(np.repeat(a[:, None, :], w, 1).astype(np.uint8), "RGB").convert("RGBA")


# ---------------- harita
SINIR = json.load(open(f"{REPO}/veri/il_sinirlari.json"))["iller"]
S, EGIK, K = 230, 0.98, math.cos(math.radians(39))
PAD = 900
def xy(lon, lat): return (PAD + (lon - 25.6) * K * S, PAD + (42.2 - lat) * S * EGIK)
MW, MH = int(xy(44.9, 0)[0] + PAD), int(xy(0, 35.7)[1] + PAD)
HALKA = {il: [[xy(*p) for p in r] for r in rs] for il, rs in SINIR.items()}
def merkez(il):
    r = max(HALKA[il], key=len); a = cx = cy = 0
    for (x0, y0), (x1, y1) in zip(r, r[1:] + r[:1]):
        c = x0 * y1 - x1 * y0; a += c; cx += (x0 + x1) * c; cy += (y0 + y1) * c
    return (cx / (3 * a), cy / (3 * a))


def harita_taban():
    img = Image.new("RGBA", (MW, MH), (0, 0, 0, 0))
    # gölge
    g = Image.new("RGBA", (MW, MH), (0, 0, 0, 0)); d = ImageDraw.Draw(g)
    for rs in HALKA.values():
        for r in rs: d.polygon([(x, y + 90) for x, y in r], fill=(0, 0, 0, 190))
    img.alpha_composite(g.filter(ImageFilter.GaussianBlur(45)))
    d = ImageDraw.Draw(img)
    for k in range(42, 0, -3):  # kalınlık
        t = k / 42
        for rs in HALKA.values():
            for r in rs: d.polygon([(x, y + k) for x, y in r], fill=(int(30 - 18 * t), int(84 - 52 * t), int(132 - 70 * t), 255))
    mask = Image.new("L", (MW, MH), 0); md = ImageDraw.Draw(mask)
    for rs in HALKA.values():
        for r in rs: md.polygon(r, fill=255)
    yuzey = grad(MW, MH, [(62, 118, 170), (40, 86, 138), (28, 66, 112)])
    rng = np.random.default_rng(7)  # arazi dokusu
    doku = sum(np.asarray(Image.fromarray((rng.random((MH // o, MW // o)) * 255).astype(np.uint8)).resize((MW, MH), Image.BICUBIC), float) * a
               for o, a in ((90, .55), (32, .3), (10, .15)))
    kabartma = (doku - np.roll(doku, (10, 10), (0, 1))) * 1.5
    y = np.asarray(yuzey, float); y[..., :3] = np.clip(y[..., :3] + kabartma[..., None], 0, 255)
    img.paste(Image.fromarray(y.astype(np.uint8), "RGBA"), (0, 0), mask)
    d = ImageDraw.Draw(img)
    for rs in HALKA.values():
        for r in rs: d.line(r + r[:1], fill=(178, 224, 255, 170), width=3)
    return img


PARCA = {"kar": ((90, 205, 255), (52, 140, 200), [(255, 255, 255), (214, 240, 255), (150, 208, 248)]),
         "yagmur": ((40, 230, 220), (10, 120, 130), [(190, 255, 246), (90, 224, 214), (30, 176, 188)]),
         "sicak": ((255, 140, 40), (170, 60, 10), [(255, 232, 150), (255, 168, 60), (240, 98, 30)])}
ISIK, YAN, USTRENK = PARCA[VERI["renk"]]


def il_katman(il):
    """Öne çıkan il: kabaran, parlayan parça. Döner: (görüntü, sol, üst)"""
    rs = HALKA[il]; xs = [p[0] for r in rs for p in r]; ys = [p[1] for r in rs for p in r]
    x0, y0, x1, y1 = int(min(xs)) - 70, int(min(ys)) - 100, int(max(xs)) + 70, int(max(ys)) + 90
    w, h = x1 - x0, y1 - y0
    yerel = [[(x - x0, y - y0) for x, y in r] for r in rs]
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    g = Image.new("RGBA", (w, h), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
    for r in yerel: gd.polygon([(x, y - 14) for x, y in r], fill=ISIK + (255,))
    img.alpha_composite(g.filter(ImageFilter.GaussianBlur(24)))
    d = ImageDraw.Draw(img)
    for k in range(20, -31, -3):
        for r in yerel: d.polygon([(x, y + k) for x, y in r], fill=YAN + (255,))
    mask = Image.new("L", (w, h), 0); md = ImageDraw.Draw(mask)
    for r in yerel: md.polygon([(x, y - 30) for x, y in r], fill=255)
    img.paste(grad(w, h, USTRENK), (0, 0), mask)
    d = ImageDraw.Draw(img)
    for r in yerel: d.line([(x, y - 30) for x, y in r + r[:1]], fill=(255, 255, 255, 255), width=5)
    return img, x0, y0


TABAN = harita_taban()
KARLI = ZAMAN["karli"]  # kuzeyden güneye, seslendirme sırası
SIRA = [TUM[il] for il in VERI["sira"]]
ALAN = VERI["alan"]  # "min" ya da "max"
ETIKETLI = VERI["etiketli"]
KATMAN = {il: il_katman(il) for il in KARLI}
MERKEZ = {il: merkez(il) for il in KARLI}


def yazi(img, xy_, metin, f, renk=BEYAZ, anchor="mm", cizgi=0, cizgi_renk=(4, 12, 34), golge=True):
    if golge:
        d = ImageDraw.Draw(img); b = d.textbbox(xy_, metin, font=f, anchor=anchor, stroke_width=cizgi)
        p = 40; g = Image.new("RGBA", (int(b[2] - b[0]) + 2 * p, int(b[3] - b[1]) + 2 * p), (0, 0, 0, 0))
        ImageDraw.Draw(g).text((xy_[0] - b[0] + p, xy_[1] - b[1] + p), metin, font=f, fill=(0, 0, 0, 200), anchor=anchor, stroke_width=cizgi + 4, stroke_fill=(0, 0, 0, 200))
        g = g.filter(ImageFilter.GaussianBlur(12))
        bindir(img, g, int(b[0]) - p, int(b[1]) - p + 12)
    ImageDraw.Draw(img).text(xy_, metin, font=f, fill=renk, anchor=anchor, stroke_width=cizgi, stroke_fill=cizgi_renk)


def bindir(img, kat, x, y, alfa=1.0):
    """Taşan katmanı kırparak bindirir."""
    if alfa <= 0.01: return
    if alfa < 1:
        kat = kat.copy(); kat.putalpha(kat.getchannel("A").point(lambda v: int(v * alfa)))
    sx, sy = max(0, -x), max(0, -y)
    if sx < kat.width and sy < kat.height and x < img.width and y < img.height:
        img.alpha_composite(kat, (max(0, x), max(0, y)), (sx, sy, min(kat.width, img.width - x), min(kat.height, img.height - y)))


def buyuk_yazi(img, cx, cy, metin, boyut, renk, olcek=1.0, alfa=1.0, maxw=1000):
    f = F(boyut)
    w = ImageDraw.Draw(img).textlength(metin, font=f)
    if w > maxw: f = F(int(boyut * maxw / w)); w = ImageDraw.Draw(img).textlength(metin, font=f)
    k = Image.new("RGBA", (int(w) + 140, int(boyut * 1.6)), (0, 0, 0, 0))
    yazi(k, (k.width / 2, k.height / 2), metin, f, renk, cizgi=max(4, boyut // 22))
    if abs(olcek - 1) > 0.004: k = k.resize((max(1, int(k.width * olcek)), max(1, int(k.height * olcek))), Image.BICUBIC)
    bindir(img, k, int(cx - k.width / 2), int(cy - k.height / 2), alfa)


def serit(img, cx, cy, metin, f, zemin=KIRMIZI, renk=BEYAZ, olcek=1.0, pad=(34, 14)):
    w = ImageDraw.Draw(img).textlength(metin, font=f); h = f.size + 2 * pad[1]
    k = Image.new("RGBA", (int(w) + 2 * pad[0] + 60, h + 60), (0, 0, 0, 0))
    g = Image.new("RGBA", k.size, (0, 0, 0, 0)); ImageDraw.Draw(g).rounded_rectangle([30, 40, k.width - 30, 40 + h], 14, fill=(0, 0, 0, 160))
    k.alpha_composite(g.filter(ImageFilter.GaussianBlur(14)))
    ImageDraw.Draw(k).rounded_rectangle([30, 30, k.width - 30, 30 + h], 14, fill=zemin)
    ImageDraw.Draw(k).text((k.width / 2, 30 + h / 2), metin, font=f, fill=renk, anchor="mm")
    if abs(olcek - 1) > 0.004: k = k.resize((max(1, int(k.width * olcek)), max(1, int(k.height * olcek))), Image.BICUBIC)
    bindir(img, k, int(cx - k.width / 2), int(cy - k.height / 2))


# ---------------- zaman çizelgesi (sn)
UCUS, LISTE, SON, SURE, CIP = (ZAMAN[k] for k in ("ucus", "liste", "son", "sure", "cip"))
IL_T = ZAMAN["il"]
KART_T = ZAMAN["kart"]  # 5. sıradan 1. sıraya
assert len(IL_T) == len(KARLI)
VURUS = [(0.0, 1.0), (LISTE, .7), (KART_T[-1], 1.0), (SON, .6)]

FON = grad(W, H, [(3, 8, 28), (9, 28, 70), (16, 54, 108), (5, 16, 44), (2, 6, 20)])
_g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(_g).ellipse([-200, 450, 1280, 1500], fill=(60, 150, 230, 80))
FON.alpha_composite(_g.filter(ImageFilter.GaussianBlur(190)))


def _buz_kenar():
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    r = np.sqrt(((xx - W / 2) / (W * .62)) ** 2 + ((yy - H / 2) / (H * .60)) ** 2)
    rng = np.random.default_rng(3)
    n = sum(np.asarray(Image.fromarray((rng.random((H // o, W // o)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), float) * a
            for o, a in ((60, .5), (16, .3), (4, .2))) / 255
    a = np.clip((r - .86 + (n - .5) * .55) * 2.2, 0, 1) * 175
    k = np.zeros((H, W, 4), np.uint8); k[..., :3] = (205, 235, 255); k[..., 3] = a.astype(np.uint8)
    return Image.fromarray(k, "RGBA")


BUZKENAR = _buz_kenar()


def tane(r, alfa, blur):
    s = int(r * 2 + blur * 4 + 4); k = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(k).ellipse([s / 2 - r, s / 2 - r, s / 2 + r, s / 2 + r], fill=(255, 255, 255, alfa))
    return k.filter(ImageFilter.GaussianBlur(blur)) if blur else k


rnd = random.Random(11)
KAR = []
for adet, r, alfa, blur, hiz in ((230, 2.5, 140, .5, 150), (90, 5, 200, 1, 320), (22, 14, 130, 6, 620), (7, 34, 90, 16, 900)):
    k = tane(r, alfa, blur)
    KAR += [(k, rnd.random() * (W + 200) - 100, rnd.random() * (H + 120), hiz * rnd.uniform(.8, 1.25), rnd.random() * 6.3, rnd.uniform(10, 45)) for _ in range(adet)]


def parcacik(img, t):
    if VERI["parcacik"] == "yagmur":
        k = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(k)
        for _, x, y, hiz, faz, sal in KAR:
            yy = (y + hiz * 4.5 * t) % (H + 120) - 60; boy = 14 + hiz / 14
            d.line([x, yy, x - boy * .25, yy + boy], fill=(190, 225, 255, 120), width=2 if hiz < 500 else 4)
        img.alpha_composite(k)
    elif VERI["parcacik"] == "kar":
        kar(img, t)


def kar(img, t):
    for k, x, y, hiz, faz, sal in KAR:
        yy = (y + hiz * t) % (H + 120) - 60
        xx = x + sal * math.sin(t * 1.7 + faz) - hiz * .12 * t
        xx = (xx + 100) % (W + 200) - 100
        bindir(img, k, int(xx), int(yy))


def kamera(t):
    """(harita x, harita y, ölçek, ekran y)"""
    genel = (xy(35.25, 0)[0], xy(0, 39.0)[1], 0.315 * (1 + 0.05 * t / UCUS), 1020)
    # karlı illerin tümü başlık ile sayaç arasına sığsın
    xs = [p[0] for il in KARLI for r in HALKA[il] for p in r]; ys = [p[1] for il in KARLI for r in HALKA[il] for p in r]
    olcek = min(960 / (max(xs) - min(xs)), 740 / (max(ys) - min(ys)), 1.0)
    dogu = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, olcek * (1 + 0.012 * max(0, t - UCUS - .9)), 900)
    k = ease((t - UCUS) / 0.95)
    s = math.exp(math.log(genel[2]) * (1 - k) + math.log(dogu[2]) * k)
    return (genel[0] + (dogu[0] - genel[0]) * k, genel[1] + (dogu[1] - genel[1]) * k, s, genel[3] + (dogu[3] - genel[3]) * k)


def harita_ciz(img, t):
    cx, cy, s, ey = kamera(t)
    x0, y0 = cx - W / 2 / s, cy - ey / s
    bw, bh = W / s, H / s
    m = 100
    sol, ust = int(max(0, x0 - m)), int(max(0, y0 - m))
    parca = TABAN.crop((sol, ust, int(min(MW, x0 + bw + m)), int(min(MH, y0 + bh + m))))
    for i, il in enumerate(KARLI):
        e = t - IL_T[i] if t >= UCUS else -1
        if t < UCUS - .45:  # açılışta hepsi yanık: konu ilk karede görülsün
            e = 9
        if e < 0 or (t >= UCUS - .45 and t < IL_T[i]): continue
        kat, kx, ky = KATMAN[il]
        zip_ = int((1 - geri(e / .35)) * 70)
        bindir(parca, kat, kx - sol, ky - ust - zip_, min(1, e / .1))
    olcekli = parca.resize((int(parca.width * s), int(parca.height * s)), Image.BILINEAR)
    bindir(img, olcekli, int((sol - x0) * s), int((ust - y0) * s))

    def ekran(p): return ((p[0] - x0) * s, (p[1] - y0) * s)
    if ETIKETLI and UCUS + .6 < t < LISTE:
        kutular = []  # yazılan il adları üst üste binmesin
        for i, il in enumerate(KARLI):
            e = t - IL_T[i]
            if e < 0: continue
            x, y = ekran((MERKEZ[il][0], MERKEZ[il][1] - 30))
            if e < .55:  # halka
                h = Image.new("RGBA", (W, H), (0, 0, 0, 0)); r = 30 + 260 * cik(e / .55)
                ImageDraw.Draw(h).ellipse([x - r, y - r * EGIK, x + r, y + r * EGIK], outline=(190, 235, 255, int(255 * (1 - e / .55))), width=8)
                img.alpha_composite(h)
            ad = il.replace("i", "İ").upper(); gen = ImageDraw.Draw(img).textlength(ad, font=F(32)) + 36
            for kay in (0, -52, 52, -104, 104):
                kutu = (x - gen / 2, y + kay - 26, x + gen / 2, y + kay + 26)
                if not any(kutu[0] < b[2] and b[0] < kutu[2] and kutu[1] < b[3] and b[1] < kutu[3] for b in kutular): break
            kutular.append(kutu); y += kay
            serit(img, x, y, il.replace("i", "İ").upper(), F(32), zemin=(6, 22, 56, 235), olcek=max(.05, geri(e / .3)), pad=(16, 5))


def ust_baslik(img, t):
    if t < UCUS + .25:
        cikis = ease((t - UCUS) / .3)
        dy = -520 * cikis
        o = 1.0 + .03 * (1 - cik(t / .22))
        serit(img, W / 2, 250 + dy, T["cip"], F(44), olcek=o)
        buyuk_yazi(img, W / 2, 410 + dy, T["baslik1"], 164, BEYAZ, o)
        o2 = 1.0 + .18 * max(0, math.sin(math.pi * min(1, max(0, (t - .1) / .3))))
        buyuk_yazi(img, W / 2, 600 + dy, T["baslik2"], 225, SARI, o2)
        if t >= CIP:
            serit(img, W / 2, 1420 - dy * .6, T["serit"], F(56), zemin=SARI, renk=(10, 16, 40), olcek=max(.05, geri((t - CIP) / .35)))
    elif t < LISTE:
        e = t - UCUS - .25
        o = max(.05, geri(e / .35))
        serit(img, W / 2, 255, T["ust"], F(46), olcek=o)
        buyuk_yazi(img, W / 2, 385, T["liste"], 92, BEYAZ, o)
        n = sum(t >= x for x in IL_T)
        if n:
            son = t - IL_T[n - 1]
            buyuk_yazi(img, W / 2, 1420, f"{n} İL", 170, SARI, 1 + .22 * (1 - cik(son / .25)))


def liste_sahne(img, t):
    img.alpha_composite(Image.new("RGBA", (W, H), (2, 8, 28, int(205 * ease((t - LISTE) / .3)))))
    o = 1 + .5 * (1 - cik((t - LISTE) / .22))
    buyuk_yazi(img, W / 2, 300, T["sira"], 150, BEYAZ, o)
    buyuk_yazi(img, W / 2, 462, "5 İL", 170, BUZ, o)
    for adim in range(5):
        sira = 4 - adim  # 0 = en soğuk
        e = t - KART_T[adim]
        if e < 0: continue
        v = SIRA[sira]; ilk = sira == 0
        yk = 168 if ilk else 136
        y = 580 if ilk else 580 + 188 + (sira - 1) * 156
        x = int(90 + 1100 * (1 - cik(e / .3)))
        k = Image.new("RGBA", (900, yk + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(k)
        if ilk:
            g = Image.new("RGBA", k.size, (0, 0, 0, 0)); ImageDraw.Draw(g).rounded_rectangle([14, 14, 886, yk + 14], 30, fill=(120, 214, 255, 255))
            k.alpha_composite(g.filter(ImageFilter.GaussianBlur(16)))
        zem = (232, 246, 255, 255) if ilk else (14, 40, 88, 245)
        ana = (6, 22, 56) if ilk else BEYAZ
        d.rounded_rectangle([14, 14, 886, yk + 14], 30, fill=zem)
        uclar = [x[ALAN] for x in SIRA]; yay = max(1, max(uclar) - min(uclar))
        pay = 1 - .45 * abs(v[ALAN] - SIRA[0][ALAN]) / yay
        d.rounded_rectangle([40, yk - 10, 40 + int(820 * pay * cik(e / .6)), yk + 2], 6, fill=(28, 150, 235) if ilk else BUZ)
        d.text((52, yk / 2 + 8), f"{sira + 1}", font=F(58), fill=(28, 120, 210) if ilk else SARI, anchor="lm")
        ad = v["il"].replace("i", "İ").upper(); boy = 74 if ilk else 60
        yer = 860 - 130 - d.textlength(f"{v[ALAN]}°", font=F(108 if ilk else 82)) - 24  # uzun il adı dereceye binmesin
        if d.textlength(ad, font=F(boy)) > yer: boy = int(boy * yer / d.textlength(ad, font=F(boy)))
        d.text((130, yk / 2 + 8), ad, font=F(boy), fill=ana, anchor="lm")
        derece = round(v[ALAN] * cik(e / .45))
        d.text((860, yk / 2 + 8), f"{derece}°", font=F(108 if ilk else 82), fill=(12, 96, 200) if ilk else BUZ, anchor="rm")
        bindir(img, k, x, y)


def son_sahne(img, t):
    img.alpha_composite(Image.new("RGBA", (W, H), (2, 8, 28, 215)))
    e = t - SON
    o = 1 + .5 * (1 - cik(e / .22))
    buyuk_yazi(img, W / 2, 440, "SİZİN ORADA", 140, BEYAZ, o)
    buyuk_yazi(img, W / 2, 620, "KAÇ DERECE?", 150, SARI, o)
    serit(img, W / 2, 790, "Yorumlara yaz", F(54, "ExtraBold"), zemin=(255, 255, 255, 255), renk=(8, 24, 60), olcek=max(.05, geri((e - .35) / .35)))
    if e > .5:
        L = 300; k = LOGO.resize((L, L), Image.LANCZOS); s = max(.05, geri((e - .5) / .4))
        k = k.resize((int(L * s), int(L * s)), Image.LANCZOS)
        bindir(img, k, int(W / 2 - k.width / 2), int(1080 - k.height / 2))
    if e > .75:
        buyuk_yazi(img, W / 2, 1310, "@bugun.hava.nasil", 76, BEYAZ)
        yazi(img, (W / 2, 1390), "takip etmeyi ve paylaşmayı unutmayın", F(44, "Bold"), BUZ)


LOGO = Image.open(f"{REPO}/logolar/bugun.hava.nasil.png").convert("RGBA")


def kare(n):
    t = n / FPS
    img = FON.copy()
    harita_ciz(img, t)
    parcacik(img, t)
    if t < LISTE: ust_baslik(img, t)
    elif t < SON: liste_sahne(img, t)
    else: son_sahne(img, t)
    if VERI["parcacik"] == "kar": img.alpha_composite(BUZKENAR)
    yazi(img, (W / 2, 1530), f"Kaynak: MGM · {VERI['alindi']} tahmini", F(30, "Bold"), (210, 228, 250))
    # flaş ve sarsıntı
    for vt, g in VURUS:
        e = t - vt
        if 0 <= e < .22 and n > 0:
            img.alpha_composite(Image.new("RGBA", (W, H), (235, 246, 255, int(150 * g * (1 - e / .22)))))
        if 0 <= e < .35 and n > 0:
            a = 22 * g * (1 - e / .35)
            buy = img.resize((int(W * 1.05), int(H * 1.05)), Image.BILINEAR)
            dx, dy = int(27 + a * math.sin(e * 95)), int(48 + a * math.cos(e * 77))
            img = buy.crop((dx, dy, dx + W, dy + H))
    return img.convert("RGB")


def ses(yol):
    """Kendi ürettiğimiz sesler: rüzgar, vuruş, il çınlaması, yükseliş, hafif alt ritim."""
    sr = 44100; N = int(SURE * sr); tt = np.arange(N) / sr
    rng = np.random.default_rng(5)
    def al(a, t0):
        i = int(t0 * sr); j = min(N, i + len(a)); cikis[i:j] += a[:j - i]
    cikis = np.zeros(N)
    g = np.fft.rfft(rng.standard_normal(N)); fr = np.fft.rfftfreq(N, 1 / sr)
    g *= np.exp(-((fr - 500) / 380) ** 2)
    r = np.fft.irfft(g, N); r /= np.abs(r).max()
    cikis += r * (.10 + .06 * np.sin(tt * 2.1) + .03 * np.sin(tt * 5.3))
    def vurus(g_=1.0):
        t = np.arange(int(1.4 * sr)) / sr
        f = 38 + 90 * np.exp(-t * 14)
        a = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 3.4)
        a += rng.standard_normal(len(t)) * np.exp(-t * 28) * .35
        return np.tanh(a * 1.8) * .75 * g_
    for vt, gg in VURUS: al(vurus(gg), vt)
    def cin(f0):
        t = np.arange(int(.6 * sr)) / sr
        return (np.sin(2 * np.pi * f0 * t) + .4 * np.sin(2 * np.pi * f0 * 2.76 * t)) * np.exp(-t * 9) * .22
    for i, x in enumerate(IL_T): al(cin(660 * 2 ** (i / 12)), x)
    for x in KART_T[:-1]: al(vurus(.45), x)
    def yuksel(d):
        t = np.arange(int(d * sr)) / sr
        n = np.diff(rng.standard_normal(len(t) + 1))
        return n * (t / d) ** 3 * .16 + np.sin(2 * np.pi * np.cumsum(120 + 500 * (t / d) ** 2) / sr) * (t / d) ** 2 * .14
    for bit in (UCUS + .9, LISTE, KART_T[-1], SON): al(yuksel(.85), bit - .85)
    for x in np.arange(.5, SURE - .5, .48):  # alt nabız
        t = np.arange(int(.3 * sr)) / sr
        al(np.sin(2 * np.pi * 55 * t) * np.exp(-t * 14) * .3, x)
    cikis *= np.minimum(1, (SURE - tt) / .5)
    cikis = np.tanh(cikis * 1.1) * .9
    soz = np.zeros(N)
    for dosya, t0 in ZAMAN["soz"]:
        ham = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", f"{IS}/{dosya}", "-f", "s16le", "-ac", "1", "-ar", str(sr), "-"],
                             capture_output=True, check=True).stdout
        a = np.frombuffer(ham, np.int16) / 32768
        i = int(t0 * sr); j = min(N, i + len(a)); soz[i:j] += a[:j - i]
    k = int(.12 * sr)
    konusuyor = np.minimum(1, np.convolve((np.abs(soz) > .02).astype(float), np.ones(k) / k, "same") * 4)
    cikis = np.clip(cikis * (.55 - .3 * konusuyor) + soz / max(.01, np.abs(soz).max()) * .93, -.98, .98)
    with wave.open(yol, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((cikis * 32767).astype(np.int16).tobytes())


if __name__ == "__main__":
    if "--kare" in sys.argv:
        for n in map(int, sys.argv[sys.argv.index("--kare") + 1].split(",")):
            kare(n).save(f"{CIKTI}_{n:03d}.jpg", quality=88)
        sys.exit()
    ses(f"{IS}/ses.wav")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-i", f"{IS}/ses.wav", "-c:v", "libx264", "-preset", "fast", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
                          "-shortest", "-movflags", "+faststart", CIKTI], stdin=subprocess.PIPE)
    with multiprocessing.Pool(4) as ex:
        for b in ex.imap(kare, range(int(SURE * FPS)), chunksize=4):
            p.stdin.write(b.tobytes())
    p.stdin.close(); p.wait()
    print("ok", p.returncode)
