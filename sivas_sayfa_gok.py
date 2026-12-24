"""@sivasta.hava.nasil için gökyüzü tasarımı (eski Sivas hazır şablonundan esinli), 1080x1920 Reels.
Üstte SİVAS başlığı, merkez bugün/yarın kartları, ortada sesli okunan kısa hava yorumu, 4x4 ilçe kartları
(sırayla büyüyüp küçülür), altta Sivas binaları + paylaş bandı. Arka plan merkezdeki havaya göre hareketli.
Kullanım: sivas_sayfa_gok.py veri.json klasor [video] [ses] [hava=kar|yagmur|gunes|bulut|sis|firtina]"""
import sys, os, json, datetime, math, random, subprocess
REPO = os.environ.get("REPO") or os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, REPO); os.chdir(REPO)
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from hava_bot import font, ikon, HADISE, metni_sigdir

W, H = 1080, 1920
AY = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
GUN = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
GK = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]
LACI = (15, 28, 55); MAVI = (26, 86, 200); SARI = (255, 205, 40)
HESAP = "@sivasta.hava.nasil"

# Serdar (24 Ara): sabah kartı @adanahaber_tv ortak Reels'indeki mavi tema ile (yumuşak geçişli hareketli zemin, mavi cam kartlar,
# beyaz yazı, sarı vurgu). Yalnız sabah kartında (kare / video) açılır; duyuru kartları bu dosyadaki eski açık görünümü kullanır.
MAVI_TEMA = True
_MT = False
YAZI_MT, VURGU_MT, KART_MT = (255, 255, 255), (255, 236, 110), ((80, 160, 235), (45, 115, 205))


def _tema(ac):
    global _MT
    _MT = bool(ac and MAVI_TEMA)


def yazi_rengi(): return YAZI_MT if _MT else LACI
def vurgu_rengi(): return VURGU_MT if _MT else LACI


def sahne_mt(veri, tarih, tur=None):
    """Mavi tema zemini: merkezin havası; ilçelerde kar/yağmur varsa azı da görünür. Döner: (sahne, ek_yagmur, ek_kar)"""
    ts = tarih.isoformat(); tipler = [HADISE.get(v[ts].get("hadise") or "", ("", ""))[1] for v in veri["ilceler"].values() if ts in v]
    tip = HADISE.get(veri["merkez"].get(ts, {}).get("hadise") or "", ("", "bulut"))[1]; tipler.append(tip)
    if tur: tip = tur; tipler = [tur]
    sahne = {"gunes": "gunesli", "az_bulut": "parcali", "bulut": "bulutlu", "yagmur": "yagmurlu", "karla_yagmur": "karli", "kar": "karli",
             "firtina": "firtinali", "sis": "sisli"}.get(tip, "bulutlu")
    return sahne, any(x in ("yagmur", "firtina", "karla_yagmur") for x in tipler), any(x in ("kar", "karla_yagmur") for x in tipler)

# yerleşim
Y_TARIH, Y_MK, H_MK = 322, 372, 196
Y_YORUM, H_YORUM = 586, 176
Y_ILCE_ET, Y_ILCE, ADIM_Y, IW, IH = 782, 824, 112, 233, 102  # ilçe kartları kısa: altta minareli Sivas resmi tam görünsün
Y_BINA, Y_PIL, Y_BANT, H_BANT = 1320, 1486, 1560, 118

GOK = {  # üst renk, alt renk, bulut sayısı, bulut tonu
    "gunes": ((25, 135, 240), (150, 210, 250), 5, 255),
    "bulut": ((90, 135, 190), (190, 212, 236), 9, 240),
    "kar": ((112, 142, 184), (214, 226, 241), 8, 236),
    "yagmur": ((62, 86, 122), (150, 170, 196), 9, 205),
    "firtina": ((40, 52, 80), (110, 125, 150), 10, 170),
    "sis": ((160, 175, 192), (222, 228, 234), 4, 245),
}


def hava_turu(tip):
    return {"gunes": "gunes", "az_bulut": "gunes", "bulut": "bulut", "yagmur": "yagmur", "karla_yagmur": "kar",
            "kar": "kar", "firtina": "firtina", "sis": "sis"}.get(tip, "bulut")


def ruzgarli(veri, tarih):
    return (veri["merkez"].get(tarih.isoformat(), {}).get("ruzgar") or 0) >= RUZGAR_ESIK


def drc(v): return "–" if v is None else f"{v}°"


# ---------- arka plan ----------
def gradyan(ust, alt):
    k = np.linspace(0, 1, H)[:, None]
    a = (np.array(ust)[None, :] * (1 - k) + np.array(alt)[None, :] * k).astype(np.uint8)
    return Image.fromarray(np.repeat(a[:, None, :], W, axis=1), "RGB").convert("RGBA")


def bulut_sprite(w, h, ton, tohum):
    r = random.Random(tohum); s = Image.new("L", (w, h), 0); d = ImageDraw.Draw(s)
    for _ in range(9):
        cw = r.uniform(.25, .45) * w; cx = r.uniform(cw / 2, w - cw / 2); cy = r.uniform(.45, .7) * h
        d.ellipse([cx - cw / 2, cy - cw * .42, cx + cw / 2, cy + cw * .42], fill=255)
    d.rectangle([w * .12, h * .62, w * .88, h * .78], fill=255)
    s = s.filter(ImageFilter.GaussianBlur(14))
    out = Image.new("RGBA", (w, h), (ton, ton, min(255, ton + 8), 0)); out.putalpha(s.point(lambda a: a * 215 // 255)); return out


DUZ_ZEMIN = (248, 240, 224)  # Sivas sabah kartı: düz krem zemin, üstünde havaya göre kar/yağmur/rüzgar (Serdar'ın isteği, 21 Ara)
FOTO_ZEMIN = True  # Serdar: arka plan gerçekçi olsun, zemin rengi olmasın -> havaya göre gerçek fotoğraf (arka_plan/)
RUZGAR_ESIK = 25  # km/sa; merkezde bu ve üstü rüzgarda rüzgar çizgileri


GUNES_GOK = (380, 140, 560, 460)  # gunes_sahil_3 fotoğrafının yalnız gökyüzü + güneş kısmı (deniz/yol görünmesin, Sivas'a uysun)
FOTO_TUL_ALFA = 38  # Serdar (22 Ara): hava belli olsun; beyaz tül hafif


def foto_sec(tur, tarih=None):
    """Havaya göre arka_plan/ fotoğrafı (Serdar, 22 Ara: güneşlide açık mavi gök, karlıda karlı manzara, yağmurluda yağmur,
    bulutluda bulutlu gök, sisli sis). Hafif bulanık + hafif beyaz tül (yazılar okunsun, hava da belli olsun)."""
    import glob
    from PIL import ImageEnhance
    tarih = tarih or datetime.date.today()
    klasor = {"kar": "karli", "yagmur": "yagmurlu", "firtina": "firtinali", "sis": "sisli",
              "gunes": "gunesli", "bulut": "ruzgarli"}.get(tur, "sisli")
    kok = os.path.join(os.path.dirname(os.path.abspath(__file__)), "arka_plan")
    if tur == "gunes":
        fotolar = [os.path.join(kok, "gunesli", "gunes_sahil_3.jpg")]
    else:
        fotolar = sorted(glob.glob(os.path.join(kok, klasor, "*.jp*g"))) or sorted(glob.glob(os.path.join(kok, "sisli", "*.jp*g")))
    if tur == "bulut": fotolar = [f for f in fotolar if "gunduz" in f] or fotolar  # akşam karanlığı değil, gündüz bulutlu gök
    if not fotolar or not os.path.exists(fotolar[0]): return None
    src = Image.open(fotolar[tarih.toordinal() % len(fotolar)]).convert("RGB")
    if tur == "gunes": src = src.crop(GUNES_GOK)
    o = max(W / src.width, H / src.height); src = src.resize((int(src.width * o + 1), int(src.height * o + 1)), Image.LANCZOS)
    x0, y0 = (src.width - W) // 2, (src.height - H) // 2
    im = src.crop((x0, y0, x0 + W, y0 + H)).filter(ImageFilter.GaussianBlur(6 if tur == "gunes" else 2.5))
    im = ImageEnhance.Brightness(im).enhance(1.05).convert("RGBA")
    if tur == "gunes":  # sağ üstte güneş parıltısı
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
        gd.ellipse([700, -260, 1340, 380], fill=(255, 236, 170, 150)); gd.ellipse([880, -80, 1160, 200], fill=(255, 252, 230, 235))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(70)))
    im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, FOTO_TUL_ALFA)))
    return im


class Gokyuzu:
    def __init__(self, tur, duz=None, ruzgar=False, foto=None, tarih=None, yumusak=None):
        self.yumusak = yumusak  # (sahne, ek_yagmur, ek_kar): mavi temanın hareketli zemini
        self.tur = tur; ust, alt, n, ton = GOK[tur]; self.duz = duz; self.ruzgar = ruzgar or tur == "firtina"
        self.foto = foto_sec(tur, tarih) if foto else None
        if self.foto: duz = duz or (0, 0, 0); self.duz = duz
        self.zemin = Image.new("RGBA", (W, H), duz + (255,)) if duz else gradyan(ust, alt); r = random.Random(3)
        if duz: n = 0
        self.bulut = [(bulut_sprite(int(r.uniform(320, 560)), 210, ton, i), r.uniform(-300, W), r.uniform(-40, 1250 if tur != "gunes" else 700),
                       r.uniform(12, 34)) for i in range(n)]
        self.kar = [dict(x=r.uniform(0, W), y=r.uniform(0, H), r=r.choice([3, 4, 5, 6, 8, 10]), v=0, ph=r.uniform(0, 6.3)) for _ in range(170)]
        for p in self.kar: p["v"] = 40 + p["r"] * 12
        self.yag = [dict(x=r.uniform(0, W + 300), y=r.uniform(0, H), L=r.uniform(30, 60), v=r.uniform(1200, 1600)) for _ in range(200)]
        if tur == "gunes" and not duz:
            g = Image.new("RGBA", (700, 700), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
            for rr, a in [(330, 30), (250, 55), (170, 90), (110, 160)]:
                gd.ellipse([350 - rr, 350 - rr, 350 + rr, 350 + rr], fill=(255, 250, 220, a))
            self.hale = g.filter(ImageFilter.GaussianBlur(40))

    def foto_kare(self, t, sure=20.0):
        """Fotoğrafa yavaş yakınlaşma (Ken Burns) uygular."""
        z = 1 + .08 * min(t / sure, 1); w, h = int(W / z), int(H / z)
        x0, y0 = (W - w) // 2, int((H - h) * .4)
        return self.foto.crop((x0, y0, x0 + w, y0 + h)).resize((W, H), Image.BILINEAR)

    def ruzgar_ciz(self, d, t, renk):
        for k, p in enumerate(self.yag[:14]):
            y0 = (p["y"] * .9 + 60) % (H - 100); L = 260 + p["L"] * 4; x = (p["x"] * 2 + (700 + p["v"] * .3) * t) % (W + L + 200) - L - 100
            pts = [(x + L * u, y0 + 22 * math.sin(u * math.pi * 1.6 + k + t * 2)) for u in [i / 16 for i in range(17)]]
            d.line(pts, fill=renk, width=5, joint="curve")

    def kare(self, t):
        if self.yumusak:
            import yumusak_zemin
            sahne, yag, kar = self.yumusak
            img = yumusak_zemin.zemin("gokyuzu", sahne, (t / 6) % 1, W, H, ek_yagmur=yag, ek_kar=kar)  # 6 sn dikişsiz döngü
            if self.ruzgar and self.tur != "firtina": self.ruzgar_ciz(ImageDraw.Draw(img, "RGBA"), t, (255, 255, 255, 70))
            return img.convert("RGBA")
        img = self.foto_kare(t) if self.foto else self.zemin.copy()
        if self.duz:  # düz zemin: bulut, güneş, sis bandı yok; havaya göre kar / yağmur / rüzgar hareket eder
            d = ImageDraw.Draw(img, "RGBA")
            if self.ruzgar: self.ruzgar_ciz(d, t, (255, 255, 255, 120) if self.foto else (150, 170, 200, 150))
            if self.tur == "kar":
                for p in self.kar:
                    y = (p["y"] + p["v"] * t) % (H + 40) - 20; x = p["x"] + (60 if self.ruzgar else 18) * math.sin(t * 1.3 + p["ph"]); r = p["r"]
                    d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 225) if self.foto else (150, 178, 214, 210))
            elif self.tur in ("yagmur", "firtina"):
                for p in self.yag:
                    y = (p["y"] + p["v"] * t) % (H + 80) - 40; x = (p["x"] - .3 * p["v"] * t) % (W + 300) - 150
                    d.line([(x, y), (x + p["L"] * .3, y - p["L"])], fill=(235, 242, 252, 160) if self.foto else (110, 145, 195, 175), width=3)
                if self.tur == "firtina" and (t % 5.3) < .12:
                    d.rectangle([0, 0, W, H], fill=(255, 255, 255, 110))
            return img
        if self.tur == "gunes":
            cx, cy = 900, 150; nab = 1 + .04 * math.sin(t * 2)
            h = self.hale.resize((int(700 * nab), int(700 * nab))); img.alpha_composite(h, (int(cx - h.width / 2), int(cy - h.height / 2)))
            d = ImageDraw.Draw(img, "RGBA")
            for k in range(14):
                a = t * .25 + k * math.pi / 7
                d.polygon([(cx + 95 * math.cos(a - .05), cy + 95 * math.sin(a - .05)), (cx + 260 * math.cos(a), cy + 260 * math.sin(a)),
                           (cx + 95 * math.cos(a + .05), cy + 95 * math.sin(a + .05))], fill=(255, 250, 215, 70))
            d.ellipse([cx - 80, cy - 80, cx + 80, cy + 80], fill=(255, 252, 235, 255))
        if self.tur == "sis":
            d = ImageDraw.Draw(img, "RGBA")
        for sp, x0, y, v in self.bulut:
            x = (x0 + v * t + 400) % (W + 700) - 400
            img.alpha_composite(sp, (int(x), int(y)))
        d = ImageDraw.Draw(img, "RGBA")
        if self.tur == "kar":
            for p in self.kar:
                y = (p["y"] + p["v"] * t) % (H + 40) - 20; x = p["x"] + 18 * math.sin(t * 1.3 + p["ph"]); r = p["r"]
                d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 215))
        elif self.tur in ("yagmur", "firtina"):
            for p in self.yag:
                y = (p["y"] + p["v"] * t) % (H + 80) - 40; x = (p["x"] - .3 * p["v"] * t) % (W + 300) - 150
                d.line([(x, y), (x + p["L"] * .3, y - p["L"])], fill=(225, 235, 250, 150), width=3)
            if self.tur == "firtina" and (t % 5.3) < .12:
                d.rectangle([0, 0, W, H], fill=(255, 255, 255, 90))
        elif self.tur == "sis":
            for k in range(5):
                y = 250 + k * 330; x = 120 * math.sin(t * .3 + k)
                d.rounded_rectangle([x - 200, y, x + W + 200, y + 120], radius=60, fill=(255, 255, 255, 60))
        return img


# ---------- ön yüz ----------
def cam_kart(img, kutu, r=30, alfa=222):
    x0, y0, x1, y1 = [int(v) for v in kutu]
    g = Image.new("RGBA", img.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
    gd.rounded_rectangle([x0, y0 + 8, x1, y1 + 8], radius=r, fill=(20, 50, 110, 60))
    img.alpha_composite(g.filter(ImageFilter.GaussianBlur(10)))
    k = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0)); kd = ImageDraw.Draw(k)
    hh = y1 - y0
    if _MT:
        alfa = 192
        for y in range(hh):
            kd.line([(0, y), (x1 - x0, y)], fill=tuple(int(a + (b - a) * y / hh) for a, b in zip(*KART_MT)) + (alfa,))
    else:
      for y in range(hh):
        c = int(255 - 18 * y / hh); kd.line([(0, y), (x1 - x0, y)], fill=(c - 6, c, 255, alfa))
    m = Image.new("L", k.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, k.width - 1, k.height - 1], radius=r, fill=255)
    k.putalpha(Image.fromarray(np.minimum(np.array(k.split()[3]), np.array(m))))
    img.alpha_composite(k, (x0, y0))
    ImageDraw.Draw(img, "RGBA").rounded_rectangle([x0, y0, x1, y1], radius=r, outline=(255, 255, 255, 110 if _MT else 235), width=2 if _MT else 3)


def baslik_mt(img):
    """Mavi tema başlığı: sarı BUGÜN HAVA NASIL?, gölgeli beyaz SİVAS (ortak Reels'teki gibi)"""
    gl = Image.new("RGBA", img.size, (0, 0, 0, 0)); g = ImageDraw.Draw(gl); f1, fs = font("Black", 54), font("Black", 172)
    yer = (((W // 2, 44), "BUGÜN HAVA NASIL?", f1, VURGU_MT), ((W // 2, 104), "SİVAS", fs, YAZI_MT))
    for (x, y), s_, f, _ in yer: g.text((x + 3, y + 7), s_, font=f, fill=(6, 18, 52, 190), anchor="mt")
    img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(5))); d = ImageDraw.Draw(img, "RGBA")
    for (x, y), s_, f, renk in yer:
        d.text((x + 2, y + 5), s_, font=f, fill=(10, 24, 60), anchor="mt"); d.text((x, y), s_, font=f, fill=renk, anchor="mt")


def baslik_acik(img):
    d = ImageDraw.Draw(img, "RGBA")
    f1 = font("Black", 52); d.text((W // 2, 46), "BUGÜN HAVA NASIL?", font=f1, fill=LACI, stroke_width=3, stroke_fill=(255, 255, 255, 200), anchor="mt")
    # SİVAS: beyaz kontur, mavi geçişli yazı, altında sarı kavis
    fs = font("Black", 172); txt = "SİVAS"; y = 94
    bb0 = d.textbbox((0, y), txt, font=fs); x = (W - (bb0[2] - bb0[0])) // 2 - bb0[0]
    kav = Image.new("RGBA", img.size, (0, 0, 0, 0)); kd = ImageDraw.Draw(kav)
    bb = kd.textbbox((x, y), txt, font=fs); yb = bb[3] + 10; x0_, x1_ = bb[0] - 6, bb[2] + 24
    kd.polygon([(x0_, yb + 6), (x0_ + (x1_ - x0_) * .45, yb - 14), (x1_, yb - 8), (x0_ + (x1_ - x0_) * .5, yb + 2)], fill=(255, 196, 30, 255))
    img.alpha_composite(kav)
    gl = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(gl).text((x + 4, y + 10), txt, font=fs, fill=(10, 30, 80, 120))
    img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(8)))
    d = ImageDraw.Draw(img, "RGBA"); d.text((x, y), txt, font=fs, fill=(255, 255, 255), stroke_width=12, stroke_fill=(255, 255, 255))
    m = Image.new("L", img.size, 0); ImageDraw.Draw(m).text((x, y), txt, font=fs, fill=255)
    gr = gradyan((60, 120, 235), (10, 45, 150)); img.paste(gr, (0, 0), m)


def baslik(img, tarih):
    """Başlık bloğu ortalı (Serdar, 22 Ara): BUGÜN HAVA NASIL?, büyük SİVAS, koyu rozette büyük tarih."""
    if _MT: baslik_mt(img)
    else: baslik_acik(img)
    d = ImageDraw.Draw(img, "RGBA")
    # tarih: koyu lacivert rozet, büyük ve kalın beyaz yazı, sarı takvim simgesi
    ft = font("ExtraBold", 48); yazi = f"{tarih.day} {AY[tarih.month]} {tarih.year}, {GUN[tarih.weekday()]}"
    tw = d.textlength(yazi, font=ft); rh = 72; rw = tw + 128; rx = (W - rw) / 2; ry = Y_TARIH - rh / 2
    kat = Image.new("RGBA", img.size, (0, 0, 0, 0)); kd = ImageDraw.Draw(kat)
    kd.rounded_rectangle([rx, ry + 6, rx + rw, ry + rh + 6], radius=rh // 2, fill=(0, 0, 30, 70))
    kd.rounded_rectangle([rx, ry, rx + rw, ry + rh], radius=rh // 2, fill=LACI + (235,), outline=SARI, width=3)
    img.alpha_composite(kat.filter(ImageFilter.GaussianBlur(0))); d = ImageDraw.Draw(img, "RGBA")
    cx, cy = rx + 52, Y_TARIH + 1
    d.rounded_rectangle([cx - 20, cy - 18, cx + 20, cy + 20], radius=6, outline=SARI, width=4)
    d.rectangle([cx - 20, cy - 18, cx + 20, cy - 8], fill=SARI)
    for i in range(3):
        for j in range(2): d.rectangle([cx - 13 + i * 10, cy - 2 + j * 9, cx - 8 + i * 10, cy + 3 + j * 9], fill=SARI)
    d.text((rx + 90, Y_TARIH), yazi, font=ft, fill="white", anchor="lm")


def merkez_kart(img, kutu, etiket, v):
    cam_kart(img, kutu); d = ImageDraw.Draw(img, "RGBA"); x0, y0, x1, y1 = kutu
    ad, tip = HADISE.get((v or {}).get("hadise") or "", ("Değişken", "bulut"))
    ikon(d, tip, x0 + 105, (y0 + y1) / 2, 150); d = ImageDraw.Draw(img, "RGBA")
    tx = x0 + 200
    d.text((tx, y0 + 22), etiket, font=font("Black", 34), fill=vurgu_rengi())
    f = font("Black", 96); mx = drc((v or {}).get("max")); d.text((tx, y0 + 52), mx, font=f, fill=yazi_rengi())
    d.text((tx + d.textlength(mx, font=f) + 8, y0 + 98), f"/ {drc((v or {}).get('min'))}", font=font("Bold", 42), fill=yazi_rengi())
    fa = metni_sigdir(d, ad, "ExtraBold", 34, x1 - tx - 20); d.text((tx, y0 + 150), ad, font=fa, fill=yazi_rengi())


def sar(d, metin, f, gen):
    sat, cur = [], ""
    for k in metin.split():
        dn = (cur + " " + k).strip()
        if d.textlength(dn, font=f) <= gen: cur = dn
        else: sat.append(cur); cur = k
    if cur: sat.append(cur)
    return sat


def yorum_kutusu(img, metin):
    kutu = (52, Y_YORUM, W - 52, Y_YORUM + H_YORUM); cam_kart(img, kutu, r=30, alfa=232)
    d = ImageDraw.Draw(img, "RGBA")
    for bo in (36, 33, 30, 28, 26):
        f = font("Bold", bo); sat = sar(d, metin, f, W - 52 - 24 - 144); lh = int(bo * 1.3)
        if len(sat) * lh + 26 <= H_YORUM: break
    # sol kenarda konuşma balonu simgesi
    d.rounded_rectangle([74, Y_YORUM + H_YORUM / 2 - 26, 122, Y_YORUM + H_YORUM / 2 + 14], radius=10, fill=VURGU_MT if _MT else MAVI)
    d.polygon([(84, Y_YORUM + H_YORUM / 2 + 12), (84, Y_YORUM + H_YORUM / 2 + 28), (100, Y_YORUM + H_YORUM / 2 + 12)], fill=VURGU_MT if _MT else MAVI)
    for i in range(3): d.ellipse([84 + i * 12, Y_YORUM + H_YORUM / 2 - 10, 92 + i * 12, Y_YORUM + H_YORUM / 2 - 2], fill=(24, 60, 130) if _MT else (255, 255, 255))
    y0 = Y_YORUM + H_YORUM / 2 - len(sat) * lh / 2
    for j, s in enumerate(sat):
        d.text((144, y0 + j * lh + lh * .08), s, font=f, fill=yazi_rengi())


def ilce_tile(ad, v, soguk=False):
    tl = Image.new("RGBA", (IW + 24, IH + 24), (0, 0, 0, 0)); cam_kart(tl, (8, 6, IW + 8, IH + 6), r=24, alfa=228)
    d = ImageDraw.Draw(tl, "RGBA")
    if soguk: d.rounded_rectangle([8, 6, IW + 8, IH + 6], radius=24, outline=(232, 248, 255, 255) if _MT else (40, 120, 230, 255), width=5)
    tip = HADISE.get((v or {}).get("hadise") or "", ("", "bulut"))[1]
    ikon(d, tip, 56, 6 + IH / 2 + 4, 76); d = ImageDraw.Draw(tl, "RGBA")
    fa = metni_sigdir(d, ad, "ExtraBold", 31, IW - 100); d.text((98, 22), ad, font=fa, fill=yazi_rengi())
    f = font("Black", 44); mx = drc((v or {}).get("max")); d.text((98, 58), mx, font=f, fill=yazi_rengi())
    d.text((98 + d.textlength(mx, font=f) + 4, 74), f"/ {drc((v or {}).get('min'))}", font=font("Bold", 26), fill=yazi_rengi())
    return tl


def sivas_yapilari():
    """Minareli Sivas yapıları (yapilar/Sivas.png): ilçe kartlarının altı ile 'Hangi ilçedesin' bandı arasına
    minareleriyle tam sığacak kadar küçültülüp ortalanır. Resim yoksa eski şerit."""
    try:
        from il_ozel import il_binalari
        b0 = il_binalari("Sivas", W)
    except Exception:
        b0 = None
    if not b0:
        return bina_seridi()
    h = (Y_PIL + 24) - (Y_ILCE + 3 * ADIM_Y + IH - 30); w = int(b0.width * h / b0.height)
    im = Image.new("RGBA", (W, h), (0, 0, 0, 0)); im.alpha_composite(b0.resize((w, h), Image.LANCZOS), ((W - w) // 2, 0))
    return im


def bina_seridi():
    a = np.array(Image.open(os.path.join("tasarimlar", "Sivas", "0.png")).convert("RGB")).astype(int)[1100:1226]
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    gok = ((b - r > 40) & (b > 140)) | ((np.minimum(np.minimum(r, g), b) > 222) & ((np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)) < 22))
    al = np.where(gok, 0, 255).astype(np.uint8)
    im = Image.fromarray(np.dstack([a.astype(np.uint8), al]), "RGBA")
    m = im.split()[3].filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1)); im.putalpha(m)
    return im.resize((W, int(im.height * W / im.width * 1.32)), Image.LANCZOS)


def alt_bant(img):
    global _MT
    mt, _MT = _MT, False  # yorum bandı mavi temada da açık renk (ortak Reels'teki gibi)
    d = ImageDraw.Draw(img, "RGBA")
    # yorum çağrısı
    k = (96, Y_PIL, W - 96, Y_PIL + 62); cam_kart(img, k, r=31, alfa=238); d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle([118, Y_PIL + 13, 160, Y_PIL + 45], radius=8, fill=MAVI)
    for i in range(3): d.ellipse([126 + i * 10, Y_PIL + 25, 132 + i * 10, Y_PIL + 31], fill=(255, 255, 255))
    fp = font("ExtraBold", 34); t = "Hangi ilçedesin? Yorumlara yaz!"; d.text((178, Y_PIL + 31 - fp.size * .64), t, font=fp, fill=MAVI)
    # paylaş bandı
    x0, y0, x1, y1 = 52, Y_BANT, W - 52, Y_BANT + H_BANT
    g = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(g).rounded_rectangle([x0, y0 + 8, x1, y1 + 8], radius=30, fill=(80, 60, 0, 90))
    img.alpha_composite(g.filter(ImageFilter.GaussianBlur(10)))
    bt = gradyan((255, 222, 90), (255, 190, 20)).crop((0, 0, x1 - x0, y1 - y0))
    m = Image.new("L", bt.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, bt.width - 1, bt.height - 1], radius=30, fill=255)
    img.paste(bt, (x0, y0), m); d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle([x0, y0, x1, y1], radius=30, outline=(255, 255, 255, 220), width=3)
    bx, by = 112, (y0 + y1) / 2  # zil
    d.pieslice([bx - 32, by - 40, bx + 32, by + 30], 180, 360, fill=(20, 60, 140)); d.rectangle([bx - 32, by - 6, bx + 32, by + 18], fill=(20, 60, 140))
    d.polygon([(bx - 40, by + 18), (bx + 40, by + 18), (bx + 32, by + 6), (bx - 32, by + 6)], fill=(20, 60, 140))
    d.ellipse([bx - 9, by + 18, bx + 9, by + 34], fill=(20, 60, 140)); d.ellipse([bx - 6, by - 50, bx + 6, by - 38], fill=(20, 60, 140))
    d.text((176, y0 + 16), "Takip edip bildirimleri açarak destek ol!", font=metni_sigdir(d, "Takip edip bildirimleri açarak destek ol!", "Black", 40, x1 - 200), fill=LACI)
    d.text((176, y0 + 66), f"Sevdiklerinle paylaş • {HESAP}", font=font("Bold", 34), fill=LACI)
    fk = font("Bold", 26); kt = "Kaynak: Meteoroloji Genel Müdürlüğü (MGM) - İlçe tahminleri"
    d.text((W / 2 - d.textlength(kt, font=fk) / 2, y1 + 14), kt, font=fk, fill=YAZI_MT if mt else LACI, stroke_width=2,
           stroke_fill=(10, 30, 80, 120) if mt else (255, 255, 255, 150))
    _MT = mt


def ilce_listesi(veri, ts):
    def an(s): return s.replace("Ş", "Sz").replace("İ", "Iz").replace("Ç", "Cz").replace("Ö", "Oz").replace("Ü", "Uz").replace("Ğ", "Gz")
    il = sorted(veri["ilceler"].items(), key=lambda x: an(x[0]))
    return [(a, v.get(ts)) for a, v in il][:16]


def ilce_konum(i):
    c, r = i % 4, i // 4
    return 52 + c * 248 - 8, Y_ILCE + r * ADIM_Y - 6


def on_yuz(veri, tarih, yorum, haric=-1):
    """Saydam ön katman (arka plan hariç her şey); haric: o ilçe kartı çizilmez (büyüyen kart ayrıca konur)."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ts = tarih.isoformat(); yt = (tarih + datetime.timedelta(days=1)).isoformat()
    baslik(img, tarih)
    merkez_kart(img, (52, Y_MK, 530, Y_MK + H_MK), f"BUGÜN • {GK[tarih.weekday()]}", veri["merkez"].get(ts))
    merkez_kart(img, (550, Y_MK, 1028, Y_MK + H_MK), f"YARIN • {GK[(tarih.weekday() + 1) % 7]}", veri["merkez"].get(yt))
    if yorum: yorum_kutusu(img, yorum)
    d = ImageDraw.Draw(img, "RGBA")
    d.text((56, Y_ILCE_ET - 2), "İlçeler • Bugün", font=font("Black", 40), fill=vurgu_rengi(), stroke_width=3,
           stroke_fill=(10, 30, 80, 130) if _MT else (255, 255, 255, 170))
    b = sivas_yapilari()
    if _MT:
        import yumusak_zemin
        b = yumusak_zemin.yapi_uyumu("gokyuzu", sahne_mt(veri, tarih)[0], b)
    img.alpha_composite(b, (0, Y_PIL + 24 - b.height))  # minareli Sivas yapıları, kartların arkasında
    il = ilce_listesi(veri, ts)
    mins = [(v["min"], a) for a, v in il if v and v.get("min") is not None]; en = min(mins)[1] if mins else None
    for i, (a, v) in enumerate(il):
        if i != haric: img.alpha_composite(ilce_tile(a, v, a == en), ilce_konum(i))
    alt_bant(img)
    return img


GUVENLI, UST_BOSLUK = 0.86, 135  # Instagram tam ekranda iki yanı kırpar, altı yazılarla örter: ön katman güvenli alana küçültülür


def guvenli(fg):
    """Ön katmanı (yazı, kartlar) ortalayıp küçültür; gökyüzü arka planı tam ekran kalır."""
    w, h = int(W * GUVENLI), int(H * GUVENLI)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0)); out.alpha_composite(fg.resize((w, h), Image.BICUBIC), ((W - w) // 2, UST_BOSLUK))
    return out


def kare(veri, tarih, yorum, tur=None):
    tip = HADISE.get(veri["merkez"].get(tarih.isoformat(), {}).get("hadise") or "", ("", "bulut"))[1]
    _tema(True)
    try:
        g = Gokyuzu(tur or hava_turu(tip), DUZ_ZEMIN, ruzgarli(veri, tarih), FOTO_ZEMIN, tarih, yumusak=_MT and sahne_mt(veri, tarih, tur)).kare(1.0)
        g.alpha_composite(guvenli(on_yuz(veri, tarih, yorum))); return g.convert("RGB")
    finally:
        _tema(False)


def video(*a, **k):
    """Sabah videosu; mavi tema yalnız bu çizim sürerken açık"""
    _tema(True)
    try:
        return _video(*a, **k)
    finally:
        _tema(False)


def _video(veri, tarih, yol, yorum, sure=16, fps=24, tur=None):
    if _MT: fps = 30  # damla/kar akıcı görünsün
    ts = tarih.isoformat(); tip = HADISE.get(veri["merkez"].get(ts, {}).get("hadise") or "", ("", "bulut"))[1]
    gok = Gokyuzu(tur or hava_turu(tip), DUZ_ZEMIN, ruzgarli(veri, tarih), FOTO_ZEMIN, tarih, yumusak=_MT and sahne_mt(veri, tarih, tur)); il = ilce_listesi(veri, ts)
    mins = [(v["min"], a) for a, v in il if v and v.get("min") is not None]; en = min(mins)[1] if mins else None
    katman = {-1: on_yuz(veri, tarih, yorum)}; tiles = [ilce_tile(a, v, a == en) for a, v in il]
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
                          "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "21", "-preset", "veryfast", yol], stdin=subprocess.PIPE)
    BAS, ADIM = 1.0, .8; tur_s = BAS + ADIM * len(il) + .6
    for k in range(int(fps * sure)):
        t = k / fps; tt = (t - BAS) % tur_s if t >= BAS else -1
        i = int(tt // ADIM) if 0 <= tt < ADIM * len(il) else -1
        u = (tt % ADIM) / ADIM if i >= 0 else 0; b = 1 + .17 * math.sin(math.pi * u)
        if i not in katman: katman[i] = on_yuz(veri, tarih, yorum, haric=i)
        fg = katman[i].copy()
        if i >= 0:
            tl = tiles[i]; tw, th = int(tl.width * b), int(tl.height * b); x, y = ilce_konum(i)
            fg.alpha_composite(tl.resize((tw, th), Image.LANCZOS), (int(x + tl.width / 2 - tw / 2), int(y + tl.height / 2 - th / 2)))
        img = gok.kare(t); img.alpha_composite(guvenli(fg))
        p.stdin.write(img.convert("RGB").tobytes())
    p.stdin.close(); p.wait()


def yorum_metni(veri, tarih):
    from il_ozel import hava_yorumu, emojisiz
    ts = tarih.isoformat()
    return emojisiz(hava_yorumu("Sivas", veri["merkez"], [{"il": a, **v[ts]} for a, v in veri["ilceler"].items() if ts in v], tarih)).strip()


def canli(klasor):
    """Bot: MGM'den bugünün Sivas verisini çeker; klasöre reels.mp4, reels_kapak.jpg, hikaye.jpg, caption.txt yazar."""
    from il_ozel import veri_cek
    from ses import ses_hazirla, gerekli_sure, sesli_ekle
    TR = datetime.timezone(datetime.timedelta(hours=3)); tarih = datetime.datetime.now(TR).date()
    m, ilc = veri_cek("Sivas"); veri = {"merkez": m, "ilceler": ilc, "tarih": tarih.isoformat()}
    if tarih.isoformat() not in m: sys.exit("MGM'de bugünün Sivas tahmini yok, paylaşım yapılmadı")
    os.makedirs(klasor, exist_ok=True)
    json.dump(veri, open(os.path.join(klasor, "veri.json"), "w", encoding="utf-8"), ensure_ascii=False)
    yorum = yorum_metni(veri, tarih); print("Yorum:", yorum)
    k = kare(veri, tarih, yorum); k.save(os.path.join(klasor, "reels_kapak.jpg"), quality=92); k.save(os.path.join(klasor, "hikaye.jpg"), quality=92)
    okunacak = yorum + " Takip etmeyi ve paylaşmayı unutmayın."
    hazir = ses_hazirla(okunacak, os.path.join(klasor, "yorum.mp3")); sure = max(16, gerekli_sure(hazir[1])) if hazir else 16
    mp4 = os.path.join(klasor, "reels.mp4"); video(veri, tarih, mp4, yorum, sure=sure)
    if hazir: print("Ses:", sesli_ekle(mp4, okunacak, sure=sure, hazir=hazir))
    v = m[tarih.isoformat()]; ad = HADISE.get(v.get("hadise") or "", ("Değişken", ""))[0]
    cap = (f"📍 Sivas'ta bugün hava nasıl? {tarih.day} {AY[tarih.month]} {GUN[tarih.weekday()]}\n\n"
           f"Merkez: {ad}, {drc(v.get('max'))} / {drc(v.get('min'))}\n\n🗣️ {yorum}\n\n"
           "Hangi ilçedesin? Yorumlara yaz 👇 Takip et, sevdiklerinle paylaş!\n\nKaynak: Meteoroloji Genel Müdürlüğü (MGM)\n\n"
           "#Sivas #sivashava #sivashavadurumu #havadurumu #Sivasta")
    open(os.path.join(klasor, "caption.txt"), "w", encoding="utf-8").write(cap)
    print("Hazır:", klasor)


if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[1] == "canli":
    canli(os.path.abspath(sys.argv[2])); sys.exit(0)

if __name__ == "__main__":
    veri = json.load(open(sys.argv[1], encoding="utf-8")); out = os.path.abspath(sys.argv[2]); os.makedirs(out, exist_ok=True)
    tarih = datetime.date.fromisoformat(veri["tarih"]); arg = sys.argv[3:]
    tur = next((a.split("=")[1] for a in arg if a.startswith("hava=")), None)
    yorum = yorum_metni(veri, tarih); print("Yorum:", yorum)
    kare(veri, tarih, yorum, tur).save(f"{out}/sivas_gok.jpg", quality=90)
    if "video" in arg:
        sure, hazir = 16, None; okunacak = yorum + " Takip etmeyi ve paylaşmayı unutmayın."
        if "ses" in arg:
            from ses import ses_hazirla, gerekli_sure, sesli_ekle
            hazir = ses_hazirla(okunacak, f"{out}/sivas_gok_yorum.mp3")
            if hazir: sure = max(16, gerekli_sure(hazir[1]))
        mp4 = f"{out}/sivas_gok.mp4"; video(veri, tarih, mp4, yorum, sure=sure, tur=tur)
        if hazir: print("Ses:", sesli_ekle(mp4, okunacak, sure=sure, hazir=hazir))
    print("ok")
