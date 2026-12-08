#!/usr/bin/env python3
"""Ana ızgaraya sabitlenecek tanıtım: animasyonlu Reels (1080x1920, ~22 sn, sesli + müzikli) ve 4 kartlı gönderi (1080x1350).
Kullanım: python tanitim_reels.py [klasör] [--sessiz]   (varsayılan klasör: yayin/tanitim2)
Aynı sahne fonksiyonları hem videoyu hem kartları çizer; kartlar sahnelerin son halidir."""
import glob, math, os, random, subprocess, sys
from PIL import Image, ImageDraw, ImageFilter
from hava_bot import font, HESAP
from tasarim import ikon3d

W, FPS = 1080, 25
SARI, LACI, BEYAZ = (255, 205, 0), (14, 26, 56), (255, 255, 255)
MAVI_BTN = (0, 149, 246)
KOK = os.path.dirname(os.path.abspath(__file__))

# Sahneler: (ad, süre sn). Seslendirme metni sahnelerle aynı sırada.
SAHNELER = [("giris", 3.6), ("sayilar", 3.6), ("neler", 5.4), ("yorum", 4.8), ("takip", 5.4)]
SES_METNI = ("Senin ilinde hava nasıl? Bugün Hava Nasıl'a hoş geldin! "
             "Seksen bir il, yedi bölge; her sabah ve her akşam burada. "
             "Okul tatili kararları, turuncu ve kırmızı uyarılar, kar, sel ve fırtına haberleri anında. "
             "Yorumlara ilini yaz, hemen cevaplayalım. "
             "Takip et, bildirimleri aç; hiçbir uyarıyı kaçırma!")


# ---------- yardımcılar ----------
def M(H, v, k):
    """Sahne merkezi: video (1920) ve kart (1350) için ayrı oran."""
    return H * (v if H > 1500 else k)


def kis(x, a=0.0, b=1.0):
    return 0.0 if x <= a else 1.0 if x >= b else (x - a) / (b - a)


def out_cubic(x):
    return 1 - (1 - x) ** 3


def out_back(x, s=1.7):
    x -= 1
    return x * x * ((s + 1) * x + s) + 1


_ikon_onbellek, _yazi_onbellek = {}, {}


ZAMAN = [0.0]  # genel saniye (ikon döngüsü için)


def ikon_sprite(tip, s):
    faz = round((ZAMAN[0] * .3) % 1 * 24) / 24  # güneş ışınları yavaş döner, parıltı nabız atar
    k = (tip, s, faz)
    if k not in _ikon_onbellek:
        im = Image.new("RGBA", (int(s * 2.4), int(s * 2.4)), (0, 0, 0, 0))
        ikon3d(im, tip, im.width // 2, im.height // 2, s, faz)
        _ikon_onbellek[k] = im
    return _ikon_onbellek[k]


def yazi_sprite(metin, stil, boyut, renk, golge=True):
    k = (metin, stil, boyut, renk, golge)
    if k not in _yazi_onbellek:
        f = font(stil, boyut)
        d0 = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
        x0, y0, x1, y1 = d0.textbbox((0, 0), metin, font=f)
        pad = 24
        im = Image.new("RGBA", (x1 - x0 + 2 * pad, y1 - y0 + 2 * pad), (0, 0, 0, 0))
        if golge:
            g = Image.new("RGBA", im.size, (0, 0, 0, 0))
            ImageDraw.Draw(g).text((pad - x0, pad - y0 + 6), metin, font=f, fill=(0, 10, 40, 140))
            im.alpha_composite(g.filter(ImageFilter.GaussianBlur(8)))
        ImageDraw.Draw(im).text((pad - x0, pad - y0), metin, font=f, fill=renk)
        _yazi_onbellek[k] = im
    return _yazi_onbellek[k]


def koy(img, spr, cx, cy, olcek=1.0, alfa=1.0, aci=0.0):
    """Sprite'ı merkezden (cx, cy) ölçekli/döndürülmüş/saydam yapıştırır."""
    if alfa <= 0.01 or olcek <= 0.01:
        return
    s = spr
    if abs(olcek - 1) > 0.005:
        s = s.resize((max(1, int(s.width * olcek)), max(1, int(s.height * olcek))), Image.BICUBIC)
    if abs(aci) > 0.1:
        s = s.rotate(aci, Image.BICUBIC, expand=True)
    if alfa < 0.999:
        a = s.getchannel("A").point(lambda v: int(v * alfa))
        s = s.copy(); s.putalpha(a)
    img.alpha_composite(s, (int(cx - s.width / 2), int(cy - s.height / 2)))


def yazi(img, metin, stil, boyut, renk, cx, cy, olcek=1.0, alfa=1.0, aci=0.0):
    koy(img, yazi_sprite(metin, stil, boyut, renk), cx, cy, olcek, alfa, aci)


def ikon(img, tip, s, cx, cy, olcek=1.0, alfa=1.0, aci=0.0):
    koy(img, ikon_sprite(tip, s), cx, cy, olcek, alfa, aci)


def panel(img, kutu, r, dolgu, cerceve=None, alfa=1.0, golge=True):
    x0, y0, x1, y1 = [int(v) for v in kutu]
    k = Image.new("RGBA", img.size, (0, 0, 0, 0))
    if golge:
        g = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).rounded_rectangle([x0, y0 + 14, x1, y1 + 14], r, fill=(0, 8, 30, int(110 * alfa)))
        k.alpha_composite(g.filter(ImageFilter.GaussianBlur(16)))
    d = ImageDraw.Draw(k)
    d.rounded_rectangle([x0, y0, x1, y1], r, fill=dolgu[:3] + (int(dolgu[3] * alfa) if len(dolgu) > 3 else int(255 * alfa),),
                        outline=(cerceve[:3] + (int(cerceve[3] * alfa),)) if cerceve else None, width=3)
    img.alpha_composite(k)


# ---------- arka plan ----------
_zemin = {}


def zemin(H):
    if H in _zemin:
        return _zemin[H]
    ust, alt = (8, 20, 52), (24, 98, 200)
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(H):
        k = (y / H) ** 1.2
        d.line([(0, y), (W, y)], fill=tuple(int(ust[i] * (1 - k) + alt[i] * k) for i in range(3)))
    im = im.convert("RGBA")
    parilti = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pd = ImageDraw.Draw(parilti)
    pd.ellipse([W * .45, -H * .12, W * 1.35, H * .32], fill=(255, 196, 60, 70))
    pd.ellipse([-W * .4, H * .62, W * .55, H * 1.1], fill=(90, 200, 255, 55))
    im.alpha_composite(parilti.filter(ImageFilter.GaussianBlur(140)))
    _zemin[H] = im
    return im


_rnd = random.Random(7)
KAR = [(_rnd.random(), _rnd.random(), _rnd.uniform(2, 7), _rnd.uniform(.04, .11), _rnd.random()) for _ in range(140)]


def kar_yagdir(img, t, H):
    d = ImageDraw.Draw(img, "RGBA")
    for x, y, r, hiz, faz in (KAR if H > 1500 else KAR[::2]):
        yy = ((y + t * hiz) % 1.05) * H - 20
        xx = x * W + math.sin(t * 1.3 + faz * 6.28) * 22
        a = int(110 + 120 * (r / 7))
        d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=(255, 255, 255, a))


def ust_serit(img, H, alfa=1.0):
    """Üstte küçük marka şeridi: BUGÜN (sarı) HAVA NASIL?"""
    f1, f2 = font("ExtraBold", 40), font("Bold", 30)
    d = ImageDraw.Draw(img, "RGBA")
    g = d.textlength("BUGÜN", font=f1) + 12 + d.textlength("HAVA NASIL?", font=f2)
    x, y = W / 2 - g / 2, 70 if H > 1500 else 44
    a = int(255 * alfa)
    d.text((x, y), "BUGÜN", font=f1, fill=SARI + (a,))
    d.text((x + d.textlength("BUGÜN", font=f1) + 12, y + 11), "HAVA NASIL?", font=f2, fill=BEYAZ + (a,))


# ---------- sahneler (t: sahne içi saniye; t büyükse son hali) ----------
def s_giris(img, t, H):
    cy = M(H, 0.42, 0.5)
    for i, (tip, dx, dy, s) in enumerate([("gunes", -170, -330, 300), ("bulut", 150, -300, 280), ("kar", 300, -470, 150)]):
        p = out_back(kis(t, .05 + i * .14, .65 + i * .14))
        sal = math.sin(t * 2.2 + i) * 10
        ikon(img, tip, s, W / 2 + dx, cy + dy + sal, olcek=p, alfa=min(1, p * 1.4))
    p1 = out_back(kis(t, .45, .95), 2.2)
    yazi(img, "Senin ilinde", "Black", 104, BEYAZ, W / 2, cy - 15, olcek=.6 + .4 * p1, alfa=kis(t, .45, .7))
    p2 = kis(t, .85, 1.3)
    yazi(img, "hava nasıl?", "Black", 150, SARI, W / 2, cy + 125, olcek=2.2 - 1.2 * out_cubic(p2), alfa=p2,
         aci=(1 - out_cubic(p2)) * -6)
    p3 = out_cubic(kis(t, 1.5, 2.1))
    yazi(img, "Türkiye'nin havası, her gün", "Regular", 50, BEYAZ, W / 2, cy + 280 + 40 * (1 - p3), alfa=p3)
    yazi(img, "tek sayfada.", "Bold", 50, BEYAZ, W / 2, cy + 345 + 40 * (1 - p3), alfa=p3)


def s_sayilar(img, t, H):
    cy = M(H, 0.44, 0.5)
    p0 = out_cubic(kis(t, 0, .4))
    yazi(img, "Bir bakışta Türkiye", "Black", 78, BEYAZ, W / 2, cy - 420 + 30 * (1 - p0), alfa=p0)
    kutular = [("81", "il", 81), ("7", "bölge", 7), ("2", "kez / gün", 2)]
    gen, ara = 300, 30
    x0 = W / 2 - (3 * gen + 2 * ara) / 2
    for i, (son, etiket, n) in enumerate(kutular):
        p = out_back(kis(t, .2 + i * .22, .75 + i * .22))
        if p <= 0:
            continue
        x = x0 + i * (gen + ara)
        y = cy - 190 + 80 * (1 - min(1, p))
        panel(img, [x, y, x + gen, y + 330], 44, (255, 255, 255, 34), (255, 255, 255, 90), alfa=min(1, p))
        sayi = str(int(round(n * out_cubic(kis(t, .3 + i * .22, 1.4 + i * .22)))))
        yazi(img, sayi, "Black", 150, SARI, x + gen / 2, y + 130, alfa=min(1, p))
        yazi(img, etiket, "Bold", 46, BEYAZ, x + gen / 2, y + 255, alfa=min(1, p))
    p4 = out_cubic(kis(t, 1.5, 2.1))
    panel(img, [W / 2 - 400, cy + 230, W / 2 + 400, cy + 350], 60, SARI + (255,), alfa=p4)
    yazi(img, "Her sabah ve her akşam", "Black", 54, LACI, W / 2, cy + 290, olcek=.85 + .15 * p4, alfa=p4)
    yazi(img, "Bugün + yarın hava durumu", "Regular", 46, BEYAZ, W / 2, cy + 420, alfa=out_cubic(kis(t, 1.9, 2.5)))


MADDELER = [("kar", "Okul tatili kararları", "Valilik duyurularına göre"),
            ("firtina", "Turuncu ve kırmızı uyarılar", "Meteoroloji Genel Müdürlüğü"),
            ("yagmur", "Son dakika hava haberleri", "Kar, sel, çığ, fırtına"),
            ("gunes", "Bugün ve yarın hava durumu", "7 bölge, 81 il")]


def s_neler(img, t, H):
    cy = M(H, 0.45, 0.52)
    p0 = out_cubic(kis(t, 0, .45))
    yazi(img, "Bu sayfada", "Regular", 60, BEYAZ, W / 2, cy - 470 + 30 * (1 - p0), alfa=p0)
    yazi(img, "neler var?", "Black", 100, SARI, W / 2, cy - 385 + 30 * (1 - p0), alfa=p0)
    y = cy - 270
    for i, (tip, ust, alt) in enumerate(MADDELER):
        p = out_cubic(kis(t, .35 + i * .38, .95 + i * .38))
        if p > 0:
            dx = (1 - p) * 700
            panel(img, [70 + dx, y, W - 70 + dx, y + 150], 40, (255, 255, 255, 40), (255, 255, 255, 80), alfa=p)
            vur = 1 + .18 * math.sin(math.pi * kis(t, .8 + i * .38, 1.3 + i * .38))
            ikon(img, tip, 110, 160 + dx, y + 75, olcek=vur, alfa=p)
            d = ImageDraw.Draw(img, "RGBA")
            d.text((250 + dx, y + 26), ust, font=font("Black", 46), fill=BEYAZ + (int(255 * p),))
            d.text((250 + dx, y + 86), alt, font=font("Regular", 36), fill=(205, 225, 255, int(255 * p)))
        y += 172


def balon(img, x0, y0, x1, ust, satirlar, dolgu, renk, alfa=1.0, f=None):
    f = f or font("Bold", 44)
    h = 76 + len(satirlar) * 58 + 22
    panel(img, [x0, y0, x1, y0 + h], 40, dolgu, alfa=alfa)
    d = ImageDraw.Draw(img, "RGBA")
    d.text((x0 + 34, y0 + 22), ust, font=font("Bold", 30), fill=renk[:3] + (int(170 * alfa),))
    for i, s in enumerate(satirlar):
        d.text((x0 + 34, y0 + 70 + i * 58), s, font=f, fill=renk[:3] + (int(255 * alfa),))
    return y0 + h


def s_yorum(img, t, H):
    cy = M(H, 0.44, 0.52)
    p0 = out_cubic(kis(t, 0, .45))
    yazi(img, "Yorumlara", "Regular", 64, BEYAZ, W / 2, cy - 450 + 30 * (1 - p0), alfa=p0)
    yazi(img, "ilini yaz!", "Black", 110, SARI, W / 2, cy - 360 + 30 * (1 - p0), alfa=p0)
    soru = "Sivas yarın nasıl?"
    n = int(len(soru) * kis(t, .5, 1.5))
    p1 = out_back(kis(t, .3, .7))
    if p1 > 0:
        imlec = "|" if (n < len(soru) and int(t * 4) % 2 == 0) else ""
        balon(img, 90, cy - 230, 760, "sen", [soru[:n] + imlec], (255, 255, 255, 240), LACI, alfa=min(1, p1))
    # yazıyor... noktaları
    if 1.7 < t < 2.4:
        panel(img, [W - 330, cy - 40, W - 90, cy + 50], 45, (30, 60, 120, 235))
        d = ImageDraw.Draw(img, "RGBA")
        for i in range(3):
            zipla = max(0, math.sin((t * 7) - i * .9)) * 12
            d.ellipse([W - 270 + i * 55 - 12, cy + 5 - zipla - 12, W - 270 + i * 55 + 12, cy + 5 - zipla + 12], fill=(255, 255, 255, 230))
    p2 = out_back(kis(t, 2.4, 2.85))
    if p2 > 0:
        satirlar = ["Sivas, yarın: Kar yağışlı", "En yüksek 1°, en düşük -6°", "Rüzgâr kuzeyden, 20 km/sa"]
        balon(img, 210, cy - 60 + 40 * (1 - min(1, p2)), W - 70, HESAP, satirlar, (22, 52, 110, 240), BEYAZ, alfa=min(1, p2),
              f=font("Bold", 42))
        ikon(img, "kar", 110, W - 140, cy - 40, olcek=min(1, p2), aci=math.sin(t * 2) * 8)
    p3 = out_cubic(kis(t, 3.1, 3.6))
    yazi(img, "İl, ilçe ya da gün yazabilirsin", "Bold", 44, BEYAZ, W / 2, cy + 330, alfa=p3)
    yazi(img, "örnek cevaptır", "Regular", 30, (190, 210, 240), W / 2, cy + 390, alfa=p3 * .8)


def s_takip(img, t, H):
    cy = M(H, 0.42, 0.52)
    p0 = out_back(kis(t, 0, .5))
    aci = math.sin(t * 9) * 16 * math.exp(-max(0, t - .5) * 1.1) + math.sin(t * 2.5) * 3
    zil = zil_sprite()
    koy(img, zil, W / 2, cy - (360 if H > 1500 else 330), olcek=p0 * (1 if H > 1500 else .62), aci=aci)
    p1 = out_cubic(kis(t, .3, .8))
    yazi(img, "Hiçbir uyarıyı", "Black", 92, BEYAZ, W / 2, cy - 140 + 30 * (1 - p1), alfa=p1)
    p2 = kis(t, .6, 1.05)
    yazi(img, "kaçırma!", "Black", 140, SARI, W / 2, cy - 20, olcek=2 - out_cubic(p2), alfa=p2)
    # Takip et düğmesi: belirir, parmakla dokunulur, "Takip ediliyor" olur
    p3 = out_back(kis(t, 1.2, 1.7))
    dokun = t > 2.6
    nabiz = 1 + (.05 * math.sin(t * 8) if 1.7 < t < 2.5 else 0) - (.06 if 2.5 < t < 2.7 else 0)
    if p3 > 0:
        o = min(1, p3) * nabiz
        bw, bh = 640 * o, 130 * o
        dolgu = (60, 72, 100, 255) if dokun else MAVI_BTN + (255,)
        panel(img, [W / 2 - bw / 2, cy + 130, W / 2 + bw / 2, cy + 130 + bh], 34 * o, dolgu, alfa=min(1, p3))
        yazi(img, "Takip ediliyor" if dokun else "Takip et", "Black", 60, BEYAZ, W / 2, cy + 130 + bh / 2, olcek=o, alfa=min(1, p3))
        if 1.9 < t < 3.0:  # parmak
            k = out_cubic(kis(t, 1.9, 2.5))
            px, py = W / 2 + 140 + 260 * (1 - k), cy + 230 + 220 * (1 - k)
            d = ImageDraw.Draw(img, "RGBA")
            a = int(255 * (1 - kis(t, 2.8, 3.0)))
            d.ellipse([px - 34, py - 34, px + 34, py + 34], fill=(255, 255, 255, a), outline=(14, 26, 56, a), width=5)
            if 2.5 < t < 2.9:
                r = 34 + 90 * kis(t, 2.5, 2.9)
                d.ellipse([px - r, py - r, px + r, py + r], outline=(255, 255, 255, int(200 * (1 - kis(t, 2.5, 2.9)))), width=6)
    p4 = out_back(kis(t, 2.9, 3.4))
    if p4 > 0:
        o = min(1, p4)
        panel(img, [W / 2 - 330, cy + 310, W / 2 + 330, cy + 420], 55, SARI + (255,), alfa=o)
        yazi(img, "Bildirimleri aç", "Black", 54, LACI, W / 2, cy + 365, olcek=.8 + .2 * o, alfa=o)
    p5 = out_cubic(kis(t, 3.5, 4.0))
    yazi(img, "Sevdiklerinle paylaş", "Bold", 48, BEYAZ, W / 2, cy + 500, alfa=p5)
    yazi(img, HESAP, "Black", 64, BEYAZ, W / 2, cy + 580, alfa=p5)


_zil = None


def zil_sprite():
    global _zil
    if _zil is None:
        s = 230
        im = Image.new("RGBA", (s * 2, s * 2), (0, 0, 0, 0))
        g = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([s * .25, s * .25, s * 1.75, s * 1.75], fill=SARI + (90,))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(40)))
        d = ImageDraw.Draw(im)
        x, y = s * .55, s * .45
        d.ellipse([s - 18, y - 30, s + 18, y + 6], fill=SARI)
        d.pieslice([x, y, x + s * .9, y + s * 1.1], 180, 360, fill=SARI)
        d.rectangle([x, y + s * .54, x + s * .9, y + s * .82], fill=SARI)
        d.polygon([(x - s * .14, y + s * .95), (x + s * 1.04, y + s * .95), (x + s * .9, y + s * .78), (x, y + s * .78)], fill=SARI)
        d.ellipse([s - 30, y + s * .93, s + 30, y + s * 1.12], fill=SARI)
        d.ellipse([x + s * .18, y + s * .14, x + s * .34, y + s * .5], fill=(255, 240, 170))
        _zil = im
    return _zil


SAHNE_F = {"giris": s_giris, "sayilar": s_sayilar, "neler": s_neler, "yorum": s_yorum, "takip": s_takip}


def kare(H, ad, t, tg):
    ZAMAN[0] = tg
    img = zemin(H).copy()
    kar_yagdir(img, tg, H)
    ust_serit(img, H)
    SAHNE_F[ad](img, t, H)
    return img


# ---------- video ----------
def video(k, sessiz=False):
    sessiz_mp4 = os.path.join(k, "_goruntu.mp4")
    H = 1920
    toplam = sum(s for _, s in SAHNELER)
    gecis = .35
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                          "-pix_fmt", "yuv420p", sessiz_mp4], stdin=subprocess.PIPE)
    bas = 0.0
    sinirlar = []
    for ad, s in SAHNELER:
        sinirlar.append((ad, bas, s)); bas += s
    for i in range(int(toplam * FPS)):
        tg = i / FPS
        j = max(n for n, (_, b, _) in enumerate(sinirlar) if b <= tg + 1e-9)
        ad, b, s = sinirlar[j]
        im = kare(H, ad, tg - b, tg)
        if j > 0 and tg - b < gecis:  # yumuşak geçiş: önceki sahnenin son hâli kayarak çıkar
            onceki = kare(H, sinirlar[j - 1][0], sinirlar[j - 1][2], tg)
            a = out_cubic((tg - b) / gecis)
            im = Image.blend(onceki, im, a)
        p.stdin.write(im.convert("RGB").tobytes())
    p.stdin.close(); p.wait()

    muzikler = sorted(glob.glob(os.path.join(KOK, "muzik", "*.mp3")))
    muzik = next((m for m in muzikler if "uplifting" in m), muzikler[0] if muzikler else None)
    out = os.path.join(k, "reels.mp4")
    muzikli = os.path.join(k, "_muzikli.mp4")
    if muzik:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", sessiz_mp4, "-ss", "8", "-i", muzik,
                        "-af", f"afade=t=in:d=0.6,afade=t=out:st={toplam - 1.5}:d=1.5", "-map", "0:v", "-map", "1:a",
                        "-t", str(toplam), "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", muzikli], check=True)
    else:
        os.replace(sessiz_mp4, muzikli)
    sesli = False
    if not sessiz:
        try:
            from ses import konus, seslendir
            sy, d = konus(SES_METNI, os.path.join(k, "_ses.mp3"))
            seslendir(muzikli, sy, d, out, muzik=0.16 if muzik else None, min_sure=toplam, gecik=0.5, nefes=0.8)
            sesli = True
        except Exception as e:
            print("Seslendirme yapılamadı, müzikli sürüm kullanılıyor:", e)
    if not sesli:
        os.replace(muzikli, out)
    for f in glob.glob(os.path.join(k, "_*")):
        os.remove(f)
    if muzik:
        open(os.path.join(k, "muzik.txt"), "w").write(os.path.basename(muzik))
    # kapak: giriş sahnesinin son hali
    kare(1920, "giris", 99, 1.0).convert("RGB").save(os.path.join(k, "reels_kapak.jpg"), quality=93)
    return out, sesli


# ---------- kartlı gönderi ----------
def kartlar(k):
    H = 1350
    from hava_bot import destek_bandi
    yollar = []
    for i, (ad, _) in enumerate(SAHNELER):
        if ad == "sayilar":
            continue
        img = kare(H, ad, 99, 1.3)
        d = ImageDraw.Draw(img, "RGBA")
        if ad == "giris":
            # kapak: kaydır ipucu + sarı destek bandı
            yazi(img, "Kaydır  >>", "Bold", 38, SARI, W / 2, H - 230)
            destek_bandi(d, 56, H - 165, W - 56, H - 60)
        no = len(yollar) + 1
        for n in range(4):
            r = 9
            x = W / 2 - 45 + n * 30
            d.ellipse([x - r, H - 32 - r, x + r, H - 32 + r], fill=(255, 255, 255, 240 if n == no - 1 else 90))
        y = os.path.join(k, f"{no:02d}_{ad}.jpg")
        img.convert("RGB").save(y, quality=93)
        yollar.append(y)
    return yollar


CAPTION = ("🌤 Senin ilinde hava nasıl?\n\n"
           "Bugün Hava Nasıl'a hoş geldin! 81 il, 7 bölge; her sabah bugünün, her akşam yarının hava durumu burada.\n\n"
           "📍 Bu sayfada:\n"
           "🏫 Okul tatili kararları (valilik duyurularına göre)\n"
           "⚠️ Turuncu ve kırmızı kodlu meteorolojik uyarılar\n"
           "🔴 Son dakika: kar, sel, çığ, fırtına\n"
           "☀️ Bugün ve yarın hava durumu, bölge bölge\n\n"
           "💬 Yorumlara ilini, ilçeni ya da günü yaz; Meteoroloji Genel Müdürlüğü verisiyle hemen cevaplayalım!\n\n"
           "🔔 Takip et, bildirimleri aç, hiçbir uyarıyı kaçırma.\n"
           "📤 Sevdiklerinle paylaş 👉 @bugun.hava.nasil\n\n"
           "#havadurumu #meteoroloji #okultatili #kar #türkiye")


if __name__ == "__main__":
    k = next((a for a in sys.argv[1:] if not a.startswith("--")), "yayin/tanitim2")
    os.makedirs(k, exist_ok=True)
    if "--video-yok" not in sys.argv:
        out, sesli = video(k, sessiz="--sessiz" in sys.argv)
        print("Reels:", out, "(sesli)" if sesli else "(müzikli, sessiz)")
    print("Kartlar:", kartlar(k))
    open(os.path.join(k, "caption.txt"), "w", encoding="utf-8").write(CAPTION)
