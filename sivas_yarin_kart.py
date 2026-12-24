"""@sivasta.hava.nasil akşam "Yarın Sivas'ta" kartı - yeni tasarım (Serdar'ın örneği, 21 Ara):
koyu lacivert-mor degrade zemin (havaya göre renk), üstte altın hesap rozeti + tarih rozeti, büyük başlık,
"YARIN <gün>" altın rozeti, cam panelde gerçek sınırlı Sivas ilçe haritası (ilçe başına hava ikonu ve en yüksek/en düşük),
altta büyük hava kartı (merkez durumu ve sıcaklık), kaynak satırı. Arka plan havaya göre: güneşli / karlı / yağmurlu / bulutlu.
Kullanım: python sivas_yarin_kart.py veri.json cikti.jpg [--tur gunes|kar|yagmur|bulut] [--video cikti.mp4]"""
import sys, os, json, math, random, datetime, subprocess
from PIL import Image, ImageDraw, ImageFilter
from hava_bot import font, ikon, HADISE, metni_sigdir

W, H = 1080, 1920
AY = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
GUN = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
ALTIN = ((255, 214, 90), (240, 160, 30))
TEMA = {  # üst, alt zemin; harita dolgusu; parıltı
    "gunes": ((22, 44, 110), (70, 40, 120), (150, 205, 245), (255, 200, 90)),
    "bulut": ((30, 44, 80), (64, 58, 104), (170, 190, 215), (200, 210, 235)),
    "kar": ((18, 50, 110), (40, 78, 150), (200, 225, 250), (220, 240, 255)),
    "yagmur": ((16, 28, 52), (36, 50, 84), (130, 160, 200), (120, 170, 230)),
}


def tur_bul(hadise):
    tip = HADISE.get(hadise or "", ("", "bulut"))[1]
    return {"gunes": "gunes", "az_bulut": "gunes", "bulut": "bulut", "yagmur": "yagmur", "karla_yagmur": "kar",
            "kar": "kar", "firtina": "yagmur", "sis": "bulut"}.get(tip, "bulut")


# Serdar'ın örnek görselinden (21 Ara) alınan zemin: üstte çok koyu lacivert, alta doğru parlak mavi
ZEMIN = [(0.0, (6, 20, 46)), (0.23, (7, 24, 54)), (0.42, (10, 36, 85)), (0.62, (11, 52, 116)),
         (0.83, (23, 86, 163)), (1.0, (29, 112, 206))]


def zemin():
    img = Image.new("RGB", (W, H)); d = ImageDraw.Draw(img)
    for y in range(H):
        k = y / (H - 1); j = max(i for i, (a, _) in enumerate(ZEMIN) if a <= k)
        if j == len(ZEMIN) - 1: c = ZEMIN[-1][1]
        else:
            (a0, c0), (a1, c1) = ZEMIN[j], ZEMIN[j + 1]; u = (k - a0) / (a1 - a0)
            c = tuple(int(c0[i] + (c1[i] - c0[i]) * u) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)
    img = img.convert("RGBA"); g = Image.new("RGBA", img.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
    gd.ellipse([620, -380, 1500, 420], fill=(120, 150, 210, 46))  # sağ üstte hafif ışık
    gd.ellipse([-400, 1350, 700, 2300], fill=(60, 150, 255, 40))
    img.alpha_composite(g.filter(ImageFilter.GaussianBlur(140)))
    return img


def degrade(ust, alt):
    img = Image.new("RGB", (W, H)); d = ImageDraw.Draw(img)
    for y in range(H):
        k = y / H; d.line([(0, y), (W, y)], fill=tuple(int(ust[i] * (1 - k) + alt[i] * k) for i in range(3)))
    return img.convert("RGBA")


def altin_rozet(img, cx, y, yazi, f, pad=34, h=74):
    d = ImageDraw.Draw(img); w = int(d.textlength(yazi, font=f)) + 2 * pad
    k = Image.new("RGBA", (w, h)); kd = ImageDraw.Draw(k)
    for i in range(h):
        t = i / h; kd.line([(0, i), (w, i)], fill=tuple(int(ALTIN[0][j] * (1 - t) + ALTIN[1][j] * t) for j in range(3)) + (255,))
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=h // 2, fill=255)
    g = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(g).rounded_rectangle(
        [cx - w // 2, y + 8, cx + w // 2, y + h + 8], radius=h // 2, fill=(255, 170, 40, 110))
    img.alpha_composite(g.filter(ImageFilter.GaussianBlur(14)))
    img.paste(k, (cx - w // 2, y), m)
    ImageDraw.Draw(img).text((cx, y + h // 2), yazi, font=f, fill=(40, 26, 6), anchor="mm")
    return w


def cam_panel(img, kutu, r=40, alfa=46):
    x0, y0, x1, y1 = kutu
    bl = img.crop(kutu).filter(ImageFilter.GaussianBlur(18)); m = Image.new("L", bl.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, bl.width - 1, bl.height - 1], radius=r, fill=255)
    img.paste(bl, (x0, y0), m)
    kat = Image.new("RGBA", img.size, (0, 0, 0, 0))  # yarı saydam çizimler ayrı katmanda (RGBA'ya doğrudan çizilince karışmıyor)
    ImageDraw.Draw(kat).rounded_rectangle(kutu, radius=r, fill=(255, 255, 255, alfa), outline=(255, 255, 255, 120), width=3)
    img.alpha_composite(kat)


def _tane_sprite(r, bulan):
    """Yumuşak kenarlı kar tanesi: ortası parlak, kenara doğru sönen; yakındakiler bulanık (derinlik)."""
    m = int(r * 2 + bulan * 3 + 6); sp = Image.new("RGBA", (2 * m, 2 * m), (0, 0, 0, 0)); d = ImageDraw.Draw(sp)
    for i in range(8, 0, -1):
        rr = r * i / 8; a = int(255 * (1 - (i / 8) ** 2) ** .6)
        d.ellipse([m - rr, m - rr, m + rr, m + rr], fill=(255, 255, 255, a))
    return sp.filter(ImageFilter.GaussianBlur(bulan)) if bulan else sp


class Efekt:
    """Havaya göre hareketli katman: 3 katmanlı gerçekçi kar (uzak küçük/yavaş, yakın büyük/bulanık/hızlı),
    eğik yağmur çizgileri, güneşte yıldız parıltısı."""
    KATMAN = [  # adet, yarıçap aralığı, hız (px/sn), bulanıklık, opaklık, salınım
        (150, (1.6, 2.8), (40, 70), 0, .65, 10),
        (90, (3.0, 5.0), (75, 120), .7, .85, 18),
        (22, (8.0, 13.0), (150, 220), 3.5, .6, 30),
    ]

    def __init__(self, tur):
        r = random.Random(5); self.tur = tur; self.p = []
        if tur == "kar":
            for n, (r0, r1), (v0, v1), bl, op, sw in self.KATMAN:
                for _ in range(n):
                    rad = r.uniform(r0, r1); sp = _tane_sprite(rad, bl)
                    sp.putalpha(sp.getchannel("A").point(lambda a, op=op * r.uniform(.75, 1): int(a * op)))
                    self.p.append(dict(x=r.uniform(-40, W + 40), y=r.uniform(0, H), v=r.uniform(v0, v1), sw=sw * r.uniform(.6, 1.3),
                                       f=r.uniform(.4, 1.1), ph=r.uniform(0, 6.3), dr=r.uniform(-14, 6), sp=sp))
        else:
            self.p = [dict(x=r.uniform(0, W), y=r.uniform(0, H), r=r.choice([2, 3, 4, 5, 7]), v=r.uniform(50, 120),
                           ph=r.uniform(0, 6.3), L=r.uniform(30, 60), a=r.uniform(.5, 1)) for _ in range(150 if tur != "gunes" else 60)]

    def ciz(self, img, t):
        if self.tur == "kar":
            M = 60; kat = Image.new("RGBA", (W + 2 * M, H + 2 * M), (0, 0, 0, 0))
            for p in self.p:
                y = (p["y"] + p["v"] * t) % (H + 80) - 40
                x = (p["x"] + p["dr"] * t + p["sw"] * math.sin(t * p["f"] + p["ph"])) % (W + 80) - 40
                sp = p["sp"]; kat.alpha_composite(sp, (int(x + M - sp.width / 2), int(y + M - sp.height / 2)))
            img.alpha_composite(kat.crop((M, M, M + W, M + H)))
            return
        hedef = img; img = Image.new("RGBA", hedef.size, (0, 0, 0, 0)); d = ImageDraw.Draw(img)
        for p in self.p:
            if self.tur == "yagmur":
                v = 1300 * (.7 + .3 * p["a"]); y = (p["y"] + v * t) % (H + 80) - 40; x = (p["x"] - .25 * v * t) % (W + 200) - 100
                d.line([(x, y), (x + p["L"] * .25, y - p["L"])], fill=(200, 222, 255, int(130 * p["a"])), width=2 if p["a"] < .75 else 3)
            else:  # yıldız / parıltı
                a = int(90 + 90 * math.sin(t * 2 + p["ph"])); r = p["r"] * .5
                d.ellipse([p["x"] - r, p["y"] - r, p["x"] + r, p["y"] + r], fill=(255, 255, 255, max(0, a)))
        hedef.alpha_composite(img)


def harita_ciz(img, kutu, veri, tarih, tur):
    from il_harita import Harita, norm
    geo = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "veri", "ilce_sinirlari", "Sivas.json"), encoding="utf-8"))
    hr = Harita(geo, MW=2000)
    x0, y0, x1, y1 = kutu; pay = 18
    s = min((x1 - x0 - 2 * pay) / hr.MW, (y1 - y0 - 2 * pay) / hr.MH)
    ox, oy = x0 + (x1 - x0 - hr.MW * s) / 2, y0 + (y1 - y0 - hr.MH * s) / 2
    P = lambda q: (ox + q[0] * s, oy + q[1] * s)
    dolgu = TEMA[tur][2]
    # gölge + kabartma
    g = Image.new("RGBA", img.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
    for a, hs in hr.poli.items():
        for h in hs: gd.polygon([(x + 10, y + 18) for x, y in map(P, h)], fill=(5, 10, 40, 150))
    img.alpha_composite(g.filter(ImageFilter.GaussianBlur(12)))
    d = ImageDraw.Draw(img)
    for a, hs in hr.poli.items():
        for h in hs:
            d.polygon([(x, y + 8) for x, y in map(P, h)], fill=tuple(int(c * .7) for c in dolgu))
    for a, hs in hr.poli.items():
        for h in hs:
            d.polygon(list(map(P, h)), fill=dolgu + (255,))
    for a, hs in hr.poli.items():
        for h in hs:
            d.line(list(map(P, h)) + [P(h[0])], fill=(255, 255, 255, 255), width=3)
    t = tarih.isoformat()
    for a, (cx, cy) in hr.merkez.items():
        x, y = P((cx, cy))
        if norm(a) == norm("Sivas"):
            v = veri["merkez"].get(t)
        else:
            k = next((z for z in veri["ilceler"] if norm(z) == norm(a)), None); v = veri["ilceler"].get(k, {}).get(t) if k else None
        if not v: continue
        tip = HADISE.get(v.get("hadise") or "", ("", "bulut"))[1]
        ikon(d, tip, x, y - 20, 58); d = ImageDraw.Draw(img)
        d.text((x, y + 22), f"{v['max']}°/{v['min']}°", font=font("Black", 24), fill=(20, 34, 80), anchor="mm",
               stroke_width=4, stroke_fill=(255, 255, 255))
        if norm(a) == norm("Sivas"):
            d.text((x, y + 50), "Merkez", font=font("ExtraBold", 21), fill=(20, 34, 80), anchor="mm",
                   stroke_width=3, stroke_fill=(255, 255, 255))


def kare(veri, tarih, tur=None, efekt=None, t=0.0):
    m = veri["merkez"][tarih.isoformat()]
    tur = tur or tur_bul(m.get("hadise"))
    T = TEMA[tur]
    img = degrade(T[0], T[1])
    # yumuşak ışık halkaları
    g = Image.new("RGBA", img.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
    gd.ellipse([-300, -300, 700, 600], fill=T[3] + (40,)); gd.ellipse([600, 1300, 1500, 2200], fill=(150, 90, 220, 50))
    img.alpha_composite(g.filter(ImageFilter.GaussianBlur(120)))
    if efekt:
        kat = Image.new("RGBA", img.size, (0, 0, 0, 0)); efekt.ciz(kat, t); img.alpha_composite(kat)
    d = ImageDraw.Draw(img, "RGBA")
    # üst rozetler
    f = font("ExtraBold", 34)
    hw = altin_rozet(img, 0, 0, "", f) if False else None
    yazi = "@sivasta.hava.nasil"; w = int(d.textlength(yazi, font=f)) + 70
    altin_rozet(img, 90 + w // 2 - 10, 230, yazi, f, pad=35, h=70)
    ty = f"{tarih.day} {AY[tarih.month].upper()}"; tw = int(d.textlength(ty, font=f)) + 70
    kat = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(kat).rounded_rectangle([W - 90 - tw, 230, W - 90, 300], radius=35, fill=(255, 255, 255, 40), outline=(255, 255, 255, 140), width=2)
    img.alpha_composite(kat); d = ImageDraw.Draw(img, "RGBA")
    d.text((W - 90 - tw // 2, 265), ty, font=f, fill="white", anchor="mm")
    # başlık
    fb = metni_sigdir(d, "SİVAS'TA HAVA NASIL?", "Black", 92, W - 120)
    d.text((W // 2 + 3, 385 + 5), "SİVAS'TA HAVA NASIL?", font=fb, fill=(0, 0, 30, 120), anchor="mm")
    d.text((W // 2, 385), "SİVAS'TA HAVA NASIL?", font=fb, fill="white", anchor="mm")
    d.text((W // 2, 460), f"Merkez ve 16 İlçe • {GUN[tarih.weekday()]} Tahmini", font=font("Bold", 38), fill=(170, 210, 255), anchor="mm")
    altin_rozet(img, W // 2, 510, f"YARIN  {GUN[tarih.weekday()]}", font("Black", 40), pad=46, h=80)
    # harita paneli
    pk = (50, 625, W - 50, 1320)
    cam_panel(img, pk); harita_ciz(img, pk, veri, tarih, tur)
    # alt hava kartı
    ak = (50, 1355, W - 50, 1590); cam_panel(img, ak, r=36)
    d = ImageDraw.Draw(img, "RGBA")
    ad, tip = HADISE.get(m.get("hadise") or "", ("Değişken", "bulut"))
    ikon(d, tip, 200, 1470, 190); d = ImageDraw.Draw(img, "RGBA")
    d.text((330, 1400), ad.upper(), font=metni_sigdir(d, ad.upper(), "Black", 84, W - 450), fill="white")
    d.text((334, 1510), f"Sivas Merkez: {m['max']}°C / {m['min']}°C", font=font("Bold", 40), fill=(210, 225, 255))
    kat = Image.new("RGBA", img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(kat)
    d.text((W // 2, 1660), "Kaynak: MGM • Harita © OpenStreetMap katkıda bulunanlar", font=font("Regular", 28),
           fill=(255, 255, 255, 170), anchor="mm")
    img.alpha_composite(kat)
    return img.convert("RGB")


def video(veri, tarih, yol, tur=None, sure=8, fps=24):
    m = veri["merkez"][tarih.isoformat()]; tur = tur or tur_bul(m.get("hadise")); ef = Efekt(tur)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
                          "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22", "-preset", "veryfast", yol], stdin=subprocess.PIPE)
    sabit = kare(veri, tarih, tur).convert("RGBA")  # tasarım bir kez çizilir, kar/yağmur üstünden akar
    for k in range(int(sure * fps)):
        im = sabit.copy(); kat = Image.new("RGBA", im.size, (0, 0, 0, 0)); ef.ciz(kat, k / fps); im.alpha_composite(kat)
        p.stdin.write(im.convert("RGB").tobytes())
    p.stdin.close(); p.wait()


if __name__ == "__main__" and len(sys.argv) > 2:
    v = json.load(open(sys.argv[1], encoding="utf-8")); tarih = datetime.date.fromisoformat(v["tarih"])
    tur = sys.argv[sys.argv.index("--tur") + 1] if "--tur" in sys.argv else None
    kare(v, tarih, tur, Efekt(tur or tur_bul(v["merkez"][v["tarih"]]["hadise"])), 1.0).save(sys.argv[2], quality=92)
    if "--video" in sys.argv: video(v, tarih, sys.argv[sys.argv.index("--video") + 1], tur)


# ---------------------------------------------------------------- AKŞAM VİDEOSU (ilçeler bölge bölge, merkez üstte sabit)
PANEL = (50, 660, W - 50, 1150)        # harita paneli
KARTLAR_Y = 1172                       # bölgenin ilçe kartları (3 sütun)
Y_DUR, Y_BANT2 = 1438, 1500            # "durdurmak için basılı tut" ve takip/paylaş bandı
YON_SIRA = ["Kuzey", "Doğu", "Güney", "Batı"]


def ilce_veri(veri, ad, t):
    from il_harita import norm
    if norm(ad) == norm("Sivas"):
        return veri["merkez"].get(t)
    k = next((z for z in veri["ilceler"] if norm(z) == norm(ad)), None)
    return veri["ilceler"].get(k, {}).get(t) if k else None


class AksamVideo:
    KAPAK_YER = (49, 152, 49 + 982, 152 + 1746)  # kapakta karenin oturduğu yer (%91, 3:4 profil ızgarasının içinde)

    def __init__(self, veri, tarih, tur=None, grp=None, duzgun=False, kapak=False):
        """kapak=True: zemin kapak yerleşimine göre. duzgun=True: Türkçe büyük harf (İLÇELERİ, CUMARTESİ) ve haritada ikonların altında kalmayan ilçe adları."""
        from il_harita import Harita, gruplar
        from okul_anim import buyuk
        self.duzgun = duzgun; self.BUYUK = buyuk if duzgun else str.upper
        self.veri, self.tarih, self.t = veri, tarih, tarih.isoformat()
        self.m = veri["merkez"][self.t]; self.tur = tur or tur_bul(self.m.get("hadise")); T = TEMA[self.tur]
        geo = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "veri", "ilce_sinirlari", "Sivas.json"), encoding="utf-8"))
        self.h = Harita(geo, MW=2400); self.merkez_ad = next(a for a in geo if "merkez" in a.lower())
        self.grp = grp or gruplar(self.h, [a for a in geo if a != self.merkez_ad], self.merkez_ad)  # seslendirmeyle aynı sıra
        self.efekt = Efekt(self.tur)
        # sabit arka katman: zemin, rozetler, başlık, merkez kartı, boş cam panel, kaynak
        img = zemin()  # tüm havalarda örnek görseldeki lacivert-mavi zemin; hava farkı efekt ve ikonlarda
        if kapak:  # kapakta kare küçültülüp yerleştirilir; zemin o yere göre alınır ki birleşme izi olmasın
            img = img.crop(self.KAPAK_YER).resize((W, H), Image.LANCZOS)
        d = ImageDraw.Draw(img); f = font("ExtraBold", 32)
        yazi = "@sivasta.hava.nasil"; w = int(d.textlength(yazi, font=f)) + 66
        altin_rozet(img, 70 + w // 2, 120, yazi, f, pad=33, h=64)
        fb = metni_sigdir(d, "SİVAS'TA HAVA NASIL?", "Black", 88, W - 120)
        d.text((W // 2 + 3, 240), "SİVAS'TA HAVA NASIL?", font=fb, fill=(0, 0, 30), anchor="mm")
        d.text((W // 2, 235), "SİVAS'TA HAVA NASIL?", font=fb, fill="white", anchor="mm")
        altin_rozet(img, W // 2, 288, f"YARIN • {tarih.day} {self.BUYUK(AY[tarih.month])} {self.BUYUK(GUN[tarih.weekday()])}",
                    font("Black", 50), pad=44, h=88)  # tarih büyük ve belirgin
        d = ImageDraw.Draw(img)
        # merkez kartı (video boyunca sabit)
        mk = (50, 400, W - 50, 640); cam_panel(img, mk, r=36, alfa=56)
        d = ImageDraw.Draw(img); ad, tip = HADISE.get(self.m.get("hadise") or "", ("Değişken", "bulut"))
        self.merkez_tip = tip  # ikon her karede çizilir (bulut altındaki kar/yağmur hareket etsin)
        d.text((280, 428), "SİVAS MERKEZ", font=font("Black", 34), fill=(255, 214, 90))
        fs = font("Black", 112); ust = f"{self.m['max']}°"; alt = f" / {self.m['min']}°"
        sx = W - 80 - d.textlength(ust, font=fs) - d.textlength(alt, font=font("Black", 64))
        d.text((280, 472), ad, font=metni_sigdir(d, ad, "ExtraBold", 44, min(440, sx - 300) if duzgun else 440), fill="white")
        d.text((sx, 458), ust, font=fs, fill="white")
        d.text((sx + d.textlength(ust, font=fs), 500), alt, font=font("Black", 64), fill=(190, 210, 255))
        d.text((280, 540), "en yüksek / en düşük", font=font("Bold", 30), fill=(190, 210, 255))
        cam_panel(img, PANEL, r=40, alfa=40)
        # durdurmak için basılı tut
        kat = Image.new("RGBA", img.size, (0, 0, 0, 0)); kd = ImageDraw.Draw(kat); fd = font("ExtraBold", 32)
        dt = "Durdurmak için ekrana basılı tut"; dw = int(kd.textlength(dt, font=fd)) + 110
        kd.rounded_rectangle([W // 2 - dw // 2, Y_DUR, W // 2 + dw // 2, Y_DUR + 50], radius=25, fill=(255, 255, 255, 36), outline=(255, 255, 255, 120), width=2)
        bx = W // 2 - dw // 2 + 40; kd.rectangle([bx - 10, Y_DUR + 14, bx - 3, Y_DUR + 36], fill="white"); kd.rectangle([bx + 3, Y_DUR + 14, bx + 10, Y_DUR + 36], fill="white")
        kd.text((W // 2 + 22, Y_DUR + 25), dt, font=fd, fill="white", anchor="mm")
        kd.text((W // 2, 1650), "Kaynak: MGM • Harita © OpenStreetMap katkıda bulunanlar", font=font("Regular", 26),
                fill=(255, 255, 255, 170), anchor="mm")
        img.alpha_composite(kat)
        # takip et / paylaş bandı (sayfanın diğer paylaşımlarındaki altın bant)
        import sivas_sayfa_gok as sg
        x0, y0, x1, y1 = 52, Y_BANT2, W - 52, Y_BANT2 + 118
        g = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(g).rounded_rectangle([x0, y0 + 8, x1, y1 + 8], radius=30, fill=(0, 0, 20, 120))
        img.alpha_composite(g.filter(ImageFilter.GaussianBlur(10)))
        bt = sg.gradyan((255, 222, 90), (255, 190, 20)).crop((0, 0, x1 - x0, y1 - y0))
        m = Image.new("L", bt.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, bt.width - 1, bt.height - 1], radius=30, fill=255)
        img.paste(bt, (x0, y0), m); d = ImageDraw.Draw(img)
        bxx, by = 112, (y0 + y1) / 2; L = (20, 40, 100)
        d.pieslice([bxx - 32, by - 40, bxx + 32, by + 30], 180, 360, fill=L); d.rectangle([bxx - 32, by - 6, bxx + 32, by + 18], fill=L)
        d.polygon([(bxx - 40, by + 18), (bxx + 40, by + 18), (bxx + 32, by + 6), (bxx - 32, by + 6)], fill=L)
        d.ellipse([bxx - 9, by + 18, bxx + 9, by + 34], fill=L); d.ellipse([bxx - 6, by - 50, bxx + 6, by - 38], fill=L)
        tt = "Takip edip bildirimleri açarak destek ol!"
        d.text((176, y0 + 16), tt, font=metni_sigdir(d, tt, "Black", 40, x1 - 200), fill=L)
        d.text((176, y0 + 66), "Sevdiklerinle paylaş • @sivasta.hava.nasil", font=font("Bold", 34), fill=L)
        self.arka = img
        # harita (yüksek çözünürlük, bir kez): tümü normal + her bölge için vurgulu hali
        self.hr = {None: self._harita(None)}
        for g_ad, adlar in self.grp: self.hr[g_ad] = self._harita(set(adlar))

    def _harita(self, vurgu):
        h = self.h; dol = TEMA[self.tur][2]; M = Image.new("RGBA", (h.MW, h.MH + 30), (0, 0, 0, 0))
        g = Image.new("RGBA", M.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
        for hs in h.poli.values():
            for p in hs: gd.polygon([(x + 14, y + 26) for x, y in p], fill=(5, 10, 40, 160))
        M.alpha_composite(g.filter(ImageFilter.GaussianBlur(16))); d = ImageDraw.Draw(M)
        for a, hs in h.poli.items():
            c = dol if (vurgu is None or a in vurgu) else tuple(int(v * .55) for v in dol)
            for p in hs: d.polygon([(x, y + 12) for x, y in p], fill=tuple(int(v * .7) for v in c))
            for p in hs: d.polygon(p, fill=c)
        for hs in h.poli.values():
            for p in hs: d.line(p + [p[0]], fill=(255, 255, 255), width=5)
        return M

    def kamera(self, adlar, pay=.35):
        if adlar is None:
            return (self.h.MW / 2, self.h.MH / 2, self.h.MW * 1.04, self.h.MH * 1.04)
        return self.h.kutu(adlar, pay)

    def plan(self, sureler):
        """sureler: [giriş, bölge1, ..., kapanış] (sn). Döner: [(başlangıç, bitiş, grup_adı|None, adlar|None)]"""
        out, t = [], 0.0
        sahne = [(None, None)] + [(g, a) for g, a in self.grp] + [(None, None)]
        for (g, a), s in zip(sahne, sureler):
            out.append((t, t + s, g, a)); t += s
        return out

    def kare(self, t, plan, efekt=True):
        from okul_anim import ease
        i = max(j for j, p in enumerate(plan) if p[0] <= t); b, e, g, adlar = plan[i]
        hedef = self.kamera(adlar); once = self.kamera(plan[i - 1][3]) if i else hedef
        a = ease(min(1, (t - b) / .8)); cam = tuple(o + (q - o) * a for o, q in zip(once, hedef))
        x0, y0, x1, y1 = PANEL; pw, ph = x1 - x0 - 24, y1 - y0 - 24
        cx, cy, cw, ch = cam; oran = pw / ph
        if cw / ch < oran: cw = ch * oran
        else: ch = cw / oran
        M = self.hr[g] if g else self.hr[None]
        kutu = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
        harita = M.crop(tuple(int(v) for v in kutu)).resize((pw, ph), Image.BILINEAR)
        import hava_bot
        hava_bot.FAZ = (t / 3.0) % 1.0  # ikonlardaki kar/yağmur damlaları düşer, güneş ışınları döner
        img = self.arka.copy()
        ikon(ImageDraw.Draw(img), self.merkez_tip, 165, 520, 170)
        mk = Image.new("L", (pw, ph), 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, pw - 1, ph - 1], radius=30, fill=255)
        img.paste(harita, (x0 + 12, y0 + 12), Image.composite(harita.getchannel("A"), Image.new("L", (pw, ph), 0), mk))
        s = pw / cw; P = lambda q: (x0 + 12 + (q[0] - kutu[0]) * s, y0 + 12 + (q[1] - kutu[1]) * s)
        d = ImageDraw.Draw(img)
        gosterilen = adlar if adlar else [self.merkez_ad] + [z for _, zz in self.grp for z in zz]
        buyuk = adlar is not None
        if buyuk and self.duzgun:
            self._harita_adlari(img, adlar, P, t - b); gosterilen = []
        for k, ad in enumerate(gosterilen):
            v = ilce_veri(self.veri, "Sivas" if ad == self.merkez_ad else ad, self.t)
            if not v: continue
            x, y = P(self.h.merkez[ad])
            if not (x0 + 30 < x < x1 - 30 and y0 + 30 < y < y1 - 30): continue
            gec = max(0.0, min(1.0, (t - b - .6 - .35 * k) / .3)) if buyuk else 1.0
            if gec <= 0: continue
            tip = HADISE.get(v.get("hadise") or "", ("", "bulut"))[1]
            sz = int((80 if buyuk else 54) * (0.6 + 0.4 * gec))
            ikon(d, tip, x, y - sz * .35, sz); d = ImageDraw.Draw(img)
            if buyuk:  # haritada yalnız ikon ve kısa ad; derece alttaki kartlarda (küçük ilçelerde yazılar sıkışmasın)
                d.text((x, y + 26), ad, font=font("Black", 26), fill=(20, 34, 80), anchor="mm", stroke_width=4, stroke_fill="white")
            elif ad == self.merkez_ad:
                d.text((x, y + 24), "Merkez", font=font("ExtraBold", 22), fill=(20, 34, 80), anchor="mm", stroke_width=3, stroke_fill="white")
        # bölge başlığı + ilçe kartları
        if g:
            altin_rozet(img, W // 2, y0 - 34, self.BUYUK(g), font("Black", 32), pad=30, h=60)
            n = len(adlar); kol = 3; kw, kh = (W - 100 - 2 * 14) // kol, 122
            for k, ad in enumerate(adlar):
                gec = max(0.0, min(1.0, (t - b - .6 - .35 * k) / .3))
                if gec <= 0: continue
                v = ilce_veri(self.veri, ad, self.t)
                if not v: continue
                cx_ = 50 + (k % kol) * (kw + 14); cy_ = KARTLAR_Y + (k // kol) * (kh + 12) + int(20 * (1 - gec))
                cam_panel(img, (cx_, cy_, cx_ + kw, cy_ + kh), r=26, alfa=int(60 * gec)); d = ImageDraw.Draw(img)
                tip = HADISE.get(v.get("hadise") or "", ("", "bulut"))[1]
                ikon(d, tip, cx_ + 46, cy_ + kh // 2, 70); d = ImageDraw.Draw(img)
                d.text((cx_ + 90, cy_ + 12), ad, font=metni_sigdir(d, ad, "Black", 30, kw - 100), fill="white")
                fu = font("Black", 50); u = f"{v['max']}°"
                d.text((cx_ + 90, cy_ + 48), u, font=fu, fill="white")
                d.text((cx_ + 92 + d.textlength(u, font=fu), cy_ + 66), f"/ {v['min']}°", font=font("Black", 32), fill=(190, 210, 255))
        if efekt: self.efekt.ciz(img, t)
        hava_bot.FAZ = None
        return img.convert("RGB")

    def _harita_adlari(self, img, adlar, P, gecen, sz=80):
        """Önce ikonlar, sonra adlar; her ad ikonunun altında/üstünde/yanında, başka ikon ve adlarla en az çakışan yere yazılır."""
        import itertools
        f = font("Black", 26); d = ImageDraw.Draw(img); x0, y0, x1, y1 = PANEL
        var = [(ad, v, *P(self.h.merkez[ad])) for ad in adlar if (v := ilce_veri(self.veri, ad, self.t))]
        ik = [(x - sz * .42, y - sz * .78, x + sz * .5, y + sz * .12) for _, _, x, y in var]
        def yerler(ad, x, y):
            w = d.textlength(ad, font=f) / 2 + 5; h = 18; ym = y - sz * .33
            return [(cx - w, cy - h, cx + w, cy + h) for cx, cy in
                    ((x, y + 28), (x, y - sz * .78 - 16), (x + sz * .52 + w, ym), (x - sz * .46 - w, ym))]
        def ort(a, b):
            return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
        aday = [yerler(ad, x, y) for ad, _, x, y in var]
        def ceza(sec):
            q = [aday[i][j] for i, j in enumerate(sec)]
            c = sum((0, 60, 90, 90)[j] for j in sec)  # eşitse adı ikonun altında bırak
            c += sum(ort(a, b) for a in q for b in ik) + sum(ort(a, b) for a, b in itertools.combinations(q, 2))
            return c + sum(9999 for a in q if a[0] < x0 + 14 or a[2] > x1 - 14 or a[1] < y0 + 30 or a[3] > y1 - 14)
        sec = min(itertools.product(range(4), repeat=len(var)), key=ceza)
        gec = [max(0.0, min(1.0, (gecen - .6 - .35 * adlar.index(ad)) / .3)) for ad, *_ in var]  # ilçeler sırayla belirir
        for (_, v, x, y), g_ in zip(var, gec):
            if g_ > 0:
                s_ = int(sz * (.6 + .4 * g_))
                ikon(ImageDraw.Draw(img), HADISE.get(v.get("hadise") or "", ("", "bulut"))[1], x, y - s_ * .35, s_)
        d = ImageDraw.Draw(img)
        for (ad, *_), ye, j, g_ in zip(var, aday, sec, gec):
            if g_ <= 0: continue
            q = ye[j]
            d.text(((q[0] + q[2]) / 2, (q[1] + q[3]) / 2), ad, font=f, fill=(20, 34, 80), anchor="mm", stroke_width=4, stroke_fill="white")

    def kapak(self, yol):
        """Reels kapağı (duzgun=True, kapak=True ile kurulur): ilk bölgenin bütün ilçe kartları dolu karesi. Profil ızgarası kapağın
        ortasından 3:4 kestiği için (y 240-1680) içerik %91'e küçültülüp bu alana alınır; kar/yağmur yazıları örtmesin diye soluk."""
        x0, y0, x1, y1 = self.KAPAK_YER
        out = zemin()
        out.paste(self.kare(9.0, self.plan([1.0, 10.0]), efekt=False).resize((x1 - x0, y1 - y0), Image.LANCZOS), (x0, y0))
        ef = Image.new("RGBA", out.size, (0, 0, 0, 0)); self.efekt.ciz(ef, 9.0)
        ef.putalpha(ef.getchannel("A").point(lambda a: int(a * .4))); out.alpha_composite(ef)
        out.convert("RGB").save(yol, quality=93)

    def video(self, yol, sureler=None, fps=24):
        sureler = sureler or [2.5] + [4.0] * len(self.grp) + [2.5]
        pl = self.plan(sureler); sure = sum(sureler)
        p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
                              "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22", "-preset", "veryfast", yol], stdin=subprocess.PIPE)
        for k in range(int(sure * fps)):
            p.stdin.write(self.kare(k / fps, pl).tobytes())
        p.stdin.close(); p.wait()
