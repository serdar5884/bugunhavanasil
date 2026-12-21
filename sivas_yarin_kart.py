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


class Efekt:
    """Havaya göre hareketli katman: kar taneleri, yağmur çizgileri, yıldız parıltısı."""
    def __init__(self, tur):
        r = random.Random(5); self.tur = tur
        self.p = [dict(x=r.uniform(0, W), y=r.uniform(0, H), r=r.choice([2, 3, 4, 5, 7]), v=r.uniform(50, 120),
                       ph=r.uniform(0, 6.3), L=r.uniform(30, 60)) for _ in range(150 if tur != "gunes" else 60)]

    def ciz(self, img, t):
        d = ImageDraw.Draw(img, "RGBA")
        for p in self.p:
            if self.tur == "kar":
                y = (p["y"] + p["v"] * t) % (H + 40) - 20; x = p["x"] + 20 * math.sin(t * 1.2 + p["ph"]); r = p["r"]
                d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 210))
            elif self.tur == "yagmur":
                v = 1300; y = (p["y"] + v * t) % (H + 80) - 40; x = (p["x"] - .25 * v * t) % (W + 200) - 100
                d.line([(x, y), (x + p["L"] * .25, y - p["L"])], fill=(190, 215, 250, 120), width=3)
            else:  # yıldız / parıltı
                a = int(90 + 90 * math.sin(t * 2 + p["ph"])); r = p["r"] * .5
                d.ellipse([p["x"] - r, p["y"] - r, p["x"] + r, p["y"] + r], fill=(255, 255, 255, max(0, a)))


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
