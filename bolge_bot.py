"""Bölge bölge kar/yağmur haritalı Reels: MGM günlük tahmininden iki günün kategorileri, Türkiye haritası,
7 bölgeye tek tek yakınlaşma, ekranda kar ve yağmur efekti (açık renkli tasarım, Aralık 2026).
Kullanım: python bolge_bot.py --cikti yayin/bolge [--gun 2026-12-13] [--demo]
--gun: ilk gün (varsayılan: TR saatiyle 12:00'den önce bugün, sonra yarın). İki günde de hiç yağış yoksa video üretilmez.
İl sınırları: veri/il_sinirlari.json (Natural Earth, kamu malı)."""
import argparse, datetime, json, math, os, random, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFilter
import hava_bot as hb
from hava_bot import font, metni_sigdir, BOLGELER
from uyari_bot import PLAKA
from okul_anim import ease, yazi, buyuk, W, H, FPS, SARI, AYLAR, GUNLER as GUN_ADLARI

TR = datetime.timezone(datetime.timedelta(hours=3))
AY_ADI = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
GUN_ADI = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
LACI = (18, 38, 84)
GRI = (92, 110, 140)
KAT = {  # kategori: (ad, dolgu rengi, koyu yazı rengi)
    "yk": ("YOĞUN KAR", (168, 146, 250), (100, 66, 205)),
    "k": ("KAR", (126, 192, 252), (26, 108, 200)),
    "kk": ("KARLA KARIŞIK", (112, 216, 208), (8, 134, 134)),
    "y": ("YAĞMUR", (148, 218, 152), (36, 138, 60)),
}
SIRA = ["yk", "k", "kk", "y"]
GOK_KAT = {"g": ("GÜNEŞLİ", (255, 208, 92), (196, 120, 0)), "b": ("BULUTLU", (184, 198, 222), (84, 102, 136))}
GOK = []  # gün başına {il: "g"|"b"} (yağışsız iller); tahminler()/demo() doldurur
KOYU_TEMA = True   # koyu, doygun zemin (ilk bakışta dikkat çeksin)
KOYU = True        # koyu tasarım (bolge_koyu.py, 21 Ara): üstte Türkiye geneli kartı, bölge bölge il kartları
EKSTRA = False     # açılışta öne çıkanlar kartı + haritanın boyanarak dolması
# MGM hadise kodu -> kategori
HADISE = {"YKY": "yk", "K": "k", "HKY": "k", "KKY": "kk",
          "HY": "y", "Y": "y", "KY": "y", "HSY": "y", "SY": "y", "KSY": "y", "MSY": "y", "HHY": "y",
          "GSY": "y", "KGY": "y", "DY": "y"}


def kucuk(s):
    return s.replace("I", "ı").replace("İ", "i").lower()


# ---------- harita geometrisi ----------
_GEO = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "veri", "il_sinirlari.json"), encoding="utf-8"))["iller"]
LON0, LON1, LAT0, LAT1 = 25.6, 45.0, 35.75, 42.2
MW = 4200
MH = int(MW * (LAT1 - LAT0) / ((LON1 - LON0) * math.cos(math.radians(39))))


def proj(lon, lat):
    return ((lon - LON0) / (LON1 - LON0) * MW, (LAT1 - lat) / (LAT1 - LAT0) * MH)


POLI, MERKEZ = {}, {}
for _ad, _halkalar in _GEO.items():
    POLI[_ad] = [[proj(*p) for p in h] for h in _halkalar]
    en = max(POLI[_ad], key=len)   # merkez: en büyük parçanın alan ağırlık merkezi
    A = cx = cy = 0
    for (x0, y0), (x1, y1) in zip(en, en[1:] + en[:1]):
        c = x0 * y1 - x1 * y0; A += c; cx += (x0 + x1) * c; cy += (y0 + y1) * c
    MERKEZ[_ad] = (cx / (3 * A), cy / (3 * A))


def bolge_kutusu(b, pay=.18):
    xs = [MERKEZ[i][0] for i in BOLGELER[b]]; ys = [MERKEZ[i][1] for i in BOLGELER[b]]
    for i in BOLGELER[b]:
        for p in POLI[i]:
            xs += [q[0] for q in p]; ys += [q[1] for q in p]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    return ((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) * (1 + pay), (y1 - y0) * (1 + pay))


# ---------- veri ----------
def tahminler(gunler, simdi):
    """[{il: kategori|None}, ...] her gün için (MGM günlük tahmin)."""
    def al(arg):
        il, no = arg
        for i in range(3):
            try:
                return hb.il_tahmin(il, no)
            except Exception as e:
                if i == 2:
                    print("MGM verisi alınamadı:", il, no, e)
                time.sleep(5 * (i + 1))
    out, SICAK[:], GOK[:], HAM[:] = [], [], [], []
    for g in gunler:
        no = (g - simdi.date()).days + 1
        v = list(ThreadPoolExecutor(10).map(al, [(il, no) for il in PLAKA[1:]]))
        eksik = [il for il, x in zip(PLAKA[1:], v) if not x]
        if len(eksik) > 8:
            sys.exit(f"HATA: {g} için {len(eksik)} ilin MGM verisi yok, paylaşılmadı")
        out.append({il: (HADISE.get(x.get("hadise") or "") if x else None) for il, x in zip(PLAKA[1:], v)})
        SICAK.append({il: (x.get("max"), x.get("min")) for il, x in zip(PLAKA[1:], v) if x})
        HAM.append({il: x for il, x in zip(PLAKA[1:], v) if x})
        GOK.append({il: ("g" if (x.get("hadise") or "") in ("A", "AB") else "b") for il, x in zip(PLAKA[1:], v)
                    if x and not HADISE.get(x.get("hadise") or "")})
    return out


HAM = []    # gün başına {il: MGM tahmini (hadise, max, min)}; koyu tasarım ikonları için
SICAK = []  # gün başına {il: (en yüksek, en düşük)}; tahminler()/demo() doldurur


def demo():
    d1 = {il: None for il in PLAKA[1:]}; d2 = dict(d1)
    for il in "Erzurum Kars Ardahan Ağrı Bayburt Gümüşhane Erzincan Sivas Muş Bitlis".split():
        d1[il] = "k"; d2[il] = "yk"
    for il in "Sivas Erzurum Kars".split(): d1[il] = "yk"
    for il in "Van Hakkari Tunceli Bingöl Kayseri Yozgat Tokat Çorum Kastamonu Bolu Karabük Çankırı Ankara Kırıkkale Kırşehir Nevşehir Niğde Aksaray".split():
        d1[il] = d1[il] or "k"; d2[il] = d2[il] or "k"
    for il in "Tekirdağ Kırklareli Edirne".split(): d1[il] = "k"; d2[il] = "kk"
    for il in "İstanbul Kocaeli Sakarya Bursa Bilecik Düzce Eskişehir Kütahya Afyonkarahisar Konya Isparta".split(): d1[il] = "kk"; d2[il] = d2[il] or "k"
    for il in "Zonguldak Bartın Sinop Samsun Ordu Giresun Trabzon Rize Artvin Amasya Malatya Elazığ Kahramanmaraş Adıyaman Diyarbakır Batman Siirt Şırnak Mardin".split():
        d1[il] = d1[il] or "kk"; d2[il] = d2[il] or "y"
    for il in "Balıkesir Çanakkale Yalova İzmir Manisa Uşak Aydın Denizli Muğla Antalya Burdur Mersin Adana Osmaniye Hatay Gaziantep Kilis Şanlıurfa Karaman".split():
        d1[il] = d1[il] or "y"; d2[il] = d2[il] or "y"
    r = random.Random(4)
    SICAK[:] = []; GOK[:] = []
    for dd in (d1, d2):
        GOK.append({il: ("g" if MERKEZ[il][1] > MH * .55 or r.random() < .3 else "b") for il in PLAKA[1:] if not dd[il]})
    for _ in range(2):
        g = {}
        for il in PLAKA[1:]:
            mx = r.randint(-4, 16); g[il] = (mx, mx - r.randint(4, 9))
        SICAK.append(g)
    return [d1, d2]


def kar_tanesi(d, x, y, r, renk, w=None):
    w = w or max(2, int(r * .2))
    for a in range(3):
        aci = math.radians(90 + a * 60)
        dx, dy = math.cos(aci) * r, math.sin(aci) * r
        d.line([x - dx, y - dy, x + dx, y + dy], fill=renk, width=w)
        for s in (1, -1):
            ux, uy = x + s * dx * .6, y + s * dy * .6
            for b in (35, -35):
                ab = aci + math.radians(b) + (0 if s > 0 else math.pi)
                d.line([ux, uy, ux + math.cos(ab) * r * .38, uy + math.sin(ab) * r * .38], fill=renk, width=max(1, w - 1))


def damla(d, x, y, r, renk):
    d.ellipse([x - r * .62, y - r * .05, x + r * .62, y + r * 1.2 - r * .05], fill=renk)
    d.polygon([(x, y - r), (x - r * .58, y + r * .35), (x + r * .58, y + r * .35)], fill=renk)


def simge(d, k, x, y, r, renk):
    if k in ("yk", "k"):
        kar_tanesi(d, x, y, r, renk)
        if k == "yk":
            kar_tanesi(d, x + r * 1.05, y - r * .7, r * .55, renk)
    elif k == "kk":
        kar_tanesi(d, x - r * .55, y, r * .75, renk)
        damla(d, x + r * .7, y - r * .1, r * .62, renk)
    elif k == "y":
        damla(d, x - r * .45, y - r * .2, r * .55, renk)
        damla(d, x + r * .45, y + r * .15, r * .55, renk)


# ---------- harita (açık renk, düz dolgu, beyaz sınırlar) ----------
def harita(gun, gok=None, bos=False):
    out = Image.new("RGBA", (MW, MH), (0, 0, 0, 0))
    maske = Image.new("L", (MW, MH), 0); md = ImageDraw.Draw(maske)
    for ps in POLI.values():
        for p in ps: md.polygon(p, fill=255)
    golge = Image.new("RGBA", (MW, MH), (40, 70, 120, 0)); golge.putalpha(maske.point(lambda a: a * 70 // 255))
    golge = golge.filter(ImageFilter.GaussianBlur(30))
    out.alpha_composite(golge, (0, 0)); out = out.transform(out.size, Image.AFFINE, (1, 0, 0, 0, 1, -24))
    d = ImageDraw.Draw(out)
    for ad, ps in POLI.items():
        k = None if bos else gun.get(ad)
        g = None if bos or k else (gok or {}).get(ad)
        for p in ps: d.polygon(p, fill=(KAT[k][1] if k else GOK_KAT[g][1] if g else (226, 233, 243)) + (255,))
    for ps in POLI.values():
        for p in ps: d.line(p + [p[0]], fill=(255, 255, 255, 255), width=7)
    for ad, (x, y) in MERKEZ.items():
        if gun.get(ad) and not bos: simge(d, gun[ad], x, y, 30, (255, 255, 255, 240))
    return out


# ---------- yağış parçacıkları ----------
rnd = random.Random(11)
KAR = [dict(u=rnd.random(), x=rnd.random() * W, y=rnd.random() * H, r=rnd.choice([6, 8, 10, 13, 16, 20, 24]),
            ph=rnd.random() * 6.28, sw=rnd.uniform(20, 55)) for _ in range(140)]
for p in KAR: p["v"] = 45 + p["r"] * 5.5
YAG = [dict(u=rnd.random(), x=rnd.random() * (W + 300), y=rnd.random() * H, L=rnd.uniform(38, 74),
            v=rnd.uniform(1300, 1700)) for _ in range(190)]
SPRITE = {}


def tane(r, seviye):  # lapa lapa: birkaç yumuşak daireden oluşan beyaz kar topağı + çok hafif mavi hale
    if (r, seviye) not in SPRITE:
        s = r * 4; a = seviye / 4
        rr = random.Random(r)
        top = [(s / 2 + rr.uniform(-.45, .45) * r, s / 2 + rr.uniform(-.45, .45) * r, r * rr.uniform(.45, .62)) for _ in range(5)]
        sekil = Image.new("L", (s, s), 0); sd = ImageDraw.Draw(sekil)
        for x, y, q in top: sd.ellipse([x - q, y - q, x + q, y + q], fill=255)
        hale = Image.new("RGBA", (s, s), (80, 120, 185, 0)); hale.putalpha(sekil.point(lambda v: int(v * .32 * a)))
        hale = hale.filter(ImageFilter.GaussianBlur(r * .45))
        beyaz = Image.new("RGBA", (s, s), (255, 255, 255, 0)); beyaz.putalpha(sekil.point(lambda v: int(v * .95 * a)))
        beyaz = beyaz.filter(ImageFilter.GaussianBlur(max(1, r * .16)))
        im = Image.new("RGBA", (s, s), (0, 0, 0, 0)); im.alpha_composite(hale, (1, 2)); im.alpha_composite(beyaz)
        SPRITE[(r, seviye)] = im
    return SPRITE[(r, seviye)]


def yagis_ciz(img, t, kar_i, yag_i):
    for p in KAR:
        v = min(1, (kar_i - p["u"]) * 6)
        if v <= 0: continue
        sv = max(1, round(v * 4))
        y = (p["y"] + p["v"] * t) % (H + 80) - 40
        x = p["x"] + math.sin(t * 1.3 + p["ph"]) * p["sw"]
        sp = tane(p["r"], sv)
        img.paste(sp, (int(x - sp.width / 2), int(y - sp.height / 2)), sp)
    if yag_i > 0:
        d = ImageDraw.Draw(img, "RGBA")
        for p in YAG:
            v = min(1, (yag_i - p["u"]) * 6)
            if v <= 0: continue
            y = (p["y"] + p["v"] * t) % (H + 100) - 50
            x = (p["x"] - y * .22) % (W + 300) - 150
            d.line([x, y, x - p["L"] * .22, y + p["L"]], fill=((170, 205, 255) if KOYU_TEMA else (96, 146, 215)) + (int(135 * v),), width=3)


def yogunluk(iller, gun):
    n = max(1, len(iller))
    kar = sum({"yk": 1.6, "k": 1, "kk": .55}.get(gun.get(i), 0) for i in iller) / n
    yag = sum({"y": 1, "kk": .5}.get(gun.get(i), 0) for i in iller) / n
    return min(1, kar * 1.15), min(1, yag * 1.15)


# ---------- sabit zemin ----------
def zemin():
    im = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(H):
        a = y / H
        if KOYU_TEMA:  # gece laciverdinden mora
            d.line([0, y, W, y], fill=(int(14 + 52 * a), int(30 + 6 * a), int(78 + 42 * a), 255))
        else:
            d.line([0, y, W, y], fill=(int(150 + 88 * a), int(198 + 46 * a), int(244 + 11 * a), 255))
    bulut = Image.new("RGBA", (W, H), (0, 0, 0, 0)); bd = ImageDraw.Draw(bulut)
    for x, y, r in ((120, 150, 180), (330, 110, 150), (820, 170, 200), (1040, 120, 140), (-40, 1650, 260), (980, 1760, 280)):
        bd.ellipse([x - r * 1.6, y - r * .7, x + r * 1.6, y + r * .7], fill=(255, 255, 255, 38 if KOYU_TEMA else 150))
    im.alpha_composite(bulut.filter(ImageFilter.GaussianBlur(60)))
    return im


KART = (50, 600, 1030, 1180)          # harita kartı
VX0, VY0, VW, VH = 66, 616, 948, 548  # harita penceresi (kartın içi)
PEN_MASKE = Image.new("L", (VW, VH), 0)
ImageDraw.Draw(PEN_MASKE).rounded_rectangle([0, 0, VW - 1, VH - 1], radius=32, fill=255)
BILGI = (50, 1206, 1030, 1490)        # alt bilgi kartı
BOLGE_SURE = 4.5  # her bölgenin ekranda kalma süresi (sn); ses uzunsa uzar


def kart(img, kutu, r=44, golge=True):
    k = Image.new("RGBA", img.size, (0, 0, 0, 0)); kd = ImageDraw.Draw(k)
    if golge:
        kd.rounded_rectangle([kutu[0], kutu[1] + 14, kutu[2], kutu[3] + 14], radius=r, fill=(40, 80, 140, 55))
        k = k.filter(ImageFilter.GaussianBlur(18)); kd = ImageDraw.Draw(k)
    kd.rounded_rectangle(kutu, radius=r, fill=(255, 255, 255, 255))
    img.alpha_composite(k)


def kamera(cx, cy, w, h):
    s = max(w / VW, h / VH); return cx, cy, VW * s, VH * s


def il_listesi(d, iller, f, max_w):
    s = ""
    for j, il in enumerate(iller):
        aday = il if not s else s + ", " + il
        kalan = len(iller) - j - 1
        ek = f" +{kalan} il" if kalan else ""
        if d.textlength(aday + ek, font=f) > max_w:
            return s + f" +{len(iller) - j} il"
        s = aday
    return s


def video(veri, gunler, yol, sadece_kare=None, sureler=None, yarin=False, karusel=False):
    """Tek günlük (ertesi gün) bölge bölge harita videosu. sureler: (giriş, [7 bölge], kapanış) sn; seslendirmeye göre uzar."""
    g1 = gunler[0]
    gtar = f"{g1.day} {AYLAR[g1.month]}"
    tarih_rozet = gtar
    kar_var = any(v in ("yk", "k", "kk") for gun in veri for v in gun.values())
    say = {k: sum(1 for v in veri[0].values() if v == k) for k in SIRA}
    n_kar, n_kk, n_yag = say["yk"] + say["k"], say["kk"], say["y"]
    def ana_baslik_f(o=1.0):  # sayılı başlık: "12 İLDE KAR, 9 İLDE YAĞMUR!" (o<1: sayılar sayarak artar)
        p = [f"{round(n * o)} İLDE {ad}" for n, ad in ((n_kar, "KAR"), (n_yag + (n_kk if not n_kar else 0), "YAĞMUR")) if n]
        if n_kar and n_kk and len(p) < 2: p.append(f"{round(n_kk * o)} İLDE KARLA KARIŞIK")
        return (", ".join(p) + "!") if p else "YAĞIŞ BEKLENMİYOR"
    ana_baslik = ana_baslik_f()
    YAZI = (255, 255, 255) if KOYU_TEMA else LACI          # zemin üstü başlık
    YAZI2 = (196, 210, 240) if KOYU_TEMA else GRI          # zemin üstü alt yazı
    gok0 = GOK[0] if GOK else {}
    hr = [harita(veri[0], gok0)]
    hr_gri = harita(veri[0], bos=True) if EKSTRA else None
    tum = kamera(MW / 2, MH / 2, MW * 1.05, MH * 1.08)
    bol = list(BOLGELER)
    tum_iller = list(MERKEZ)
    T_GIRIS, TB, T_SON = sureler or (4.2, [BOLGE_SURE] * len(bol), 3.8)
    BAS = [T_GIRIS + sum(TB[:i]) for i in range(len(bol))]
    sure = T_GIRIS + sum(TB) + T_SON

    def plan(t):  # -> kamera, bölge, bölge sırası, bölgedeki zaman
        if t < T_GIRIS:
            return tum, None, -1, t
        if t < T_GIRIS + sum(TB):
            i = max(j for j in range(len(bol)) if BAS[j] <= t); tt = t - BAS[i]
            hedef = kamera(*bolge_kutusu(bol[i], .22))
            once = tum if i == 0 else kamera(*bolge_kutusu(bol[i - 1], .22))
            a = ease(tt / .75)
            return tuple(o + (h - o) * a for o, h in zip(once, hedef)), bol[i], i, tt
        tt = t - T_GIRIS - sum(TB)
        son = kamera(*bolge_kutusu(bol[-1], .22)); a = ease(tt / .75)
        return tuple(o + (h - o) * a for o, h in zip(son, tum)), None, len(bol), tt

    zem = zemin()
    mini = [h.resize((210, int(210 * MH / MW)), Image.LANCZOS) for h in hr]
    if not sadece_kare:
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                              "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-crf", "20",
                              "-movflags", "+faststart", yol], stdin=subprocess.PIPE)
    kar_i = yag_i = 0
    bas_onceki, bas_t = None, 0
    kareler = range(int(sure * FPS)) if not sadece_kare else sadece_kare
    for n in kareler:
        t = n / FPS
        (cx, cy, cw, ch), b, bi, tt = plan(t)
        gi = 0
        T_B = TB[bi] if b else BOLGE_SURE
        img = zem.copy()
        # --- yağış yoğunluğu (bölge + gün), yumuşak geçiş ---
        iller = BOLGELER[b] if b else tum_iller
        hk, hy = yogunluk(iller, veri[0])
        if sadece_kare: kar_i, yag_i = hk, hy
        kar_i += (hk - kar_i) * .07; yag_i += (hy - yag_i) * .07

        # --- harita kartı ---
        kart(img, KART)
        kutu = (int(cx - cw / 2), int(cy - ch / 2), int(cx + cw / 2), int(cy + ch / 2))
        m0 = hr[0].crop(kutu).resize((VW, VH), Image.BILINEAR)
        if EKSTRA and bi < 0 and t < 2.4:  # açılış: harita batıdan doğuya boyanarak dolar
            pr = ease((t - .35) / 1.7) if not sadece_kare else 1
            if pr < 1:
                gri = hr_gri.crop(kutu).resize((VW, VH), Image.BILINEAR)
                sinir = -160 + (VW + 320) * pr
                mk = Image.linear_gradient("L").rotate(90).resize((320, VH)).transpose(Image.FLIP_LEFT_RIGHT)
                maske = Image.new("L", (VW, VH), 0); maske.paste(255, (0, 0, max(0, int(sinir - 160)), VH))
                maske.paste(mk, (int(sinir - 160), 0))
                m0 = Image.composite(m0, gri, maske)
        zemin_pen = Image.new("RGBA", (VW, VH), (244, 248, 253, 255)); zemin_pen.alpha_composite(m0)
        img.paste(zemin_pen, (VX0, VY0), PEN_MASKE)
        s = VW / cw
        def ekran(x, y): return VX0 + (x - kutu[0]) * s, VY0 + (y - kutu[1]) * s
        etiket = None
        d = ImageDraw.Draw(img, "RGBA")
        if b:
            # mini harita (sol üst)
            mx, my = VX0 + 18, VY0 + 18
            d.rounded_rectangle([mx - 10, my - 10, mx + 220, my + mini[0].height + 10], radius=16, fill=(255, 255, 255, 235), outline=(210, 222, 238), width=2)
            img.alpha_composite(mini[gi], (mx, my))
            bx, by, bw, bh = bolge_kutusu(b, 0); r = 210 / MW
            d = ImageDraw.Draw(img, "RGBA")
            d.rounded_rectangle([mx + (bx - bw / 2) * r - 3, my + (by - bh / 2) * r - 3, mx + (bx + bw / 2) * r + 3, my + (by + bh / 2) * r + 3], radius=6, outline=(255, 170, 0), width=4)
            # il etiketleri
            fl = font("ExtraBold", 27); fs = font("Black", 27)
            sic = SICAK[0] if SICAK else {}
            dolu = [(mx - 12, my - 12, mx + 222, my + mini[0].height + 12)]
            def cakisir(q): return any(not (q[2] < z[0] or q[0] > z[2] or q[3] < z[1] or q[1] > z[3]) for z in dolu)
            et = Image.new("RGBA", img.size, (0, 0, 0, 0)); ed = ImageDraw.Draw(et)
            for j, il in sorted(enumerate(BOLGELER[b]), key=lambda x: MERKEZ[x[1]][1]):
                a = ease((tt - .7 - j * .05) / .3) * ease((T_B - tt) / .25)
                if a <= 0: continue
                x, y = ekran(*MERKEZ[il])
                mx_, mn_ = sic.get(il, (None, None))
                dr = f"{mx_}°/{mn_}°" if mx_ is not None and mn_ is not None else ""
                w = ed.textlength(il, font=fl) + (ed.textlength(" " + dr, font=fs) if dr else 0) + 30
                yer = None
                for ox, oy in ((0, -42), (0, 42), (w / 2 + 24, 0), (-w / 2 - 24, 0), (w / 2 + 10, -40), (-w / 2 - 10, -40),
                               (w / 2 + 10, 40), (-w / 2 - 10, 40), (0, -82), (0, 82)):
                    q = (x + ox - w / 2, y + oy - 22, x + ox + w / 2, y + oy + 22)
                    if not cakisir(q) and VX0 + 6 < q[0] and q[2] < VX0 + VW - 6 and VY0 + 6 < q[1] and q[3] < VY0 + VH - 6:
                        yer = q; break
                if not yer: continue
                dolu.append(yer)
                ed.rounded_rectangle([yer[0], yer[1] + 4, yer[2], yer[3] + 4], radius=22, fill=(30, 60, 110, int(60 * a)))
                ed.rounded_rectangle(yer, radius=22, fill=(255, 255, 255, int(250 * a)))
                ty = (yer[1] + yer[3]) / 2 - fl.size * .62
                ed.text((yer[0] + 15, ty), il, font=fl, fill=LACI + (int(255 * a),))
                if dr:
                    kx = yer[0] + 15 + ed.textlength(il + " ", font=fl)
                    koyu = KAT[veri[0][il]][2] if veri[0].get(il) else (200, 90, 20)
                    ed.text((kx, ty), f"{mx_}°", font=fs, fill=koyu + (int(255 * a),))
                    ed.text((kx + ed.textlength(f"{mx_}°", font=fs), ty), f"/{mn_}°", font=fl, fill=GRI + (int(255 * a),))
            etiket = et

        # --- ekranda kar / yağmur ---
        yagis_ciz(img, t, kar_i, yag_i)
        if etiket: img.alpha_composite(etiket)
        d = ImageDraw.Draw(img, "RGBA")

        # --- üst: marka + tarih ---
        fm = font("Black", 34); mt = "BUGÜN HAVA NASIL?"; mw = d.textlength(mt, font=fm)
        d.rounded_rectangle([70, 226, 70 + mw + 52, 290], radius=32, fill=SARI)
        d.text((96, 258 - fm.size * .62), mt, font=fm, fill=LACI)
        ft = font("ExtraBold", 30); tr = tarih_rozet; tw = d.textlength(tr, font=ft)
        d.rounded_rectangle([W - 70 - tw - 92, 226, W - 70, 290], radius=32, fill=(255, 255, 255, 235))
        kar_tanesi(d, W - 70 - tw - 52, 258, 15, (26, 108, 200), 4)
        d.text((W - 70 - tw - 24, 258 - ft.size * .62), tr, font=ft, fill=LACI)

        # --- başlık ---
        if b: bas = buyuk(b) + (" BÖLGESİ" if "Anadolu" not in b else "")
        elif bi < 0: bas = ana_baslik_f(ease((t - .35) / 1.7)) if (EKSTRA and not sadece_kare and t < 2.1) else ana_baslik
        else: bas = "İLİN HANGİ RENKTE?"
        if bas != bas_onceki and not (bi < 0 and bas_onceki is not None and bas_onceki[:1].isdigit() and bas[:1].isdigit()):
            bas_t = t - 1 if sadece_kare else t  # tek karede başlık tam görünsün (sayaç artarken yeniden belirmez)
        bas_onceki = bas
        a = ease((t - bas_t) / .35)
        fb = metni_sigdir(d, bas, "Black", 84, W - 140)
        yazi(img, bas, fb, YAZI, 368, alfa=a, dy=(1 - a) * 26)
        alt = ((f"{bi + 1}/7 bölge · en yüksek / en düşük °C" if SICAK else f"{bi + 1}/7 bölge · {GUN_ADI[g1.weekday()]} tahmini") if b else f"7 bölge · {GUN_ADI[g1.weekday()]} kar ve yağmur tahmini")
        yazi(img, alt, font("Bold", 32), YAZI2, 440, alfa=a)
        d = ImageDraw.Draw(img, "RGBA")

        # --- gün rozeti (tek gün: ertesi gün) ---
        fa, fbb = font("Black", 38), font("Bold", 30)
        r1, r2 = ("YARIN" if yarin else "BUGÜN", GUN_ADI[g1.weekday()])  # sağ üstte tarih zaten var
        w = d.textlength(r1, font=fa) + 16 + d.textlength(r2, font=fbb)
        x0, x1, y0, y1 = W / 2 - w / 2 - 70, W / 2 + w / 2 + 70, 488, 568
        d.rounded_rectangle([x0, y0, x1, y1], radius=40, fill=SARI)
        d.text((W / 2 - w / 2, (y0 + y1) / 2 - fa.size * .62), r1, font=fa, fill=LACI)
        d.text((W / 2 - w / 2 + d.textlength(r1, font=fa) + 16, (y0 + y1) / 2 - fbb.size * .58), r2, font=fbb, fill=LACI)

        # --- alt bilgi kartı ---
        kart(img, BILGI, r=40)
        d = ImageDraw.Draw(img, "RGBA")
        if b:
            gun = veri[gi]
            satir = [(k, [i for i in BOLGELER[b] if gun.get(i) == k]) for k in SIRA]
            satir = [x for x in satir if x[1]][:3]
            if not satir:
                yazi(img, "Yağış beklenmiyor", font("ExtraBold", 40), GRI, (BILGI[1] + BILGI[3]) / 2)
            yy = BILGI[1] + (BILGI[3] - BILGI[1]) / 2 - len(satir) * 84 / 2 + 42
            for k, il in satir:
                ad, dolgu, koyu = KAT[k]
                d.ellipse([92, yy - 30, 152, yy + 30], fill=dolgu)
                simge(d, k, 122, yy, 17, (255, 255, 255))
                fk = font("Black", 30)
                d.text((174, yy - fk.size * .62), ad, font=fk, fill=koyu)
                fi = font("Bold", 30)
                lx = 174 + d.textlength(ad, font=fk) + 22
                d.text((lx, yy - fi.size * .6), il_listesi(d, il, fi, BILGI[2] - 40 - lx), font=fi, fill=LACI)
                yy += 84
        elif bi < 0 and EKSTRA:  # öne çıkanlar: en çok yağış alan kategori + en soğuk + en sıcak il
            sat = []
            for k in SIRA:
                il = [i for i in MERKEZ if veri[0].get(i) == k]
                if il: sat.append((KAT[k][1], KAT[k][2], KAT[k][0], il, k)); break
            sic = SICAK[0] if SICAK else {}
            mn = [(v[1], i) for i, v in sic.items() if v[1] is not None]; mx = [(v[0], i) for i, v in sic.items() if v[0] is not None]
            if mn: sat.append(((126, 192, 252), (26, 108, 200), "EN SOĞUK", f"{min(mn)[1]} {min(mn)[0]}°", "soguk"))
            if mx: sat.append(((255, 190, 80), (200, 100, 0), "EN SICAK", f"{max(mx)[1]} {max(mx)[0]}°", "sicak"))
            yy = (BILGI[1] + BILGI[3]) / 2 - len(sat) * 84 / 2 + 42
            for j, (dolgu, koyu, ad, il, k) in enumerate(sat):
                a2 = 1 if sadece_kare else ease((t - 1.9 - j * .25) / .35)
                if a2 <= 0: yy += 84; continue
                ks = Image.new("RGBA", img.size, (0, 0, 0, 0)); kd = ImageDraw.Draw(ks)
                kd.ellipse([92, yy - 30, 152, yy + 30], fill=dolgu)
                if k in KAT: simge(kd, k, 122, yy, 17, (255, 255, 255))
                elif k == "sicak":
                    kd.ellipse([110, yy - 12, 134, yy + 12], fill=(255, 255, 255))
                    for q in range(8):
                        aa = q * math.pi / 4; kd.line([122 + 16 * math.cos(aa), yy + 16 * math.sin(aa), 122 + 22 * math.cos(aa), yy + 22 * math.sin(aa)], fill=(255, 255, 255), width=4)
                else: kar_tanesi(kd, 122, yy, 17, (255, 255, 255), 4)
                fk = font("Black", 30); kd.text((174, yy - fk.size * .62), ad, font=fk, fill=koyu)
                fi = font("Bold", 30); lx = 174 + kd.textlength(ad, font=fk) + 22
                ys = il_listesi(kd, il, fi, BILGI[2] - 40 - lx) if isinstance(il, list) else il
                kd.text((lx, yy - fi.size * .6), ys, font=fi, fill=LACI)
                ks.putalpha(ks.getchannel("A").point(lambda v, a2=a2: int(v * a2))); img.alpha_composite(ks)
                yy += 84
        elif bi < 0:  # lejant: videoda geçen yağış kategorileri + güneşli/bulutlu (2 sütun)
            var = [(k, KAT[k]) for k in SIRA if any(gun.get(i) == k for gun in veri for i in gun)]
            var += [(k, GOK_KAT[k]) for k in ("g", "b") if k in gok0.values()]
            sira_n = (len(var) + 1) // 2
            for j, (k, (ad, dolgu, koyu)) in enumerate(var):
                x = 110 + (j % 2) * 470 if len(var) > 1 else W / 2 - 160
                y = (BILGI[1] + BILGI[3]) / 2 + ((j // 2) - (sira_n - 1) / 2) * 84
                d.ellipse([x, y - 30, x + 60, y + 30], fill=dolgu)
                if k in KAT: simge(d, k, x + 30, y, 17, (255, 255, 255))
                elif k == "g":
                    d.ellipse([x + 19, y - 11, x + 41, y + 11], fill=(255, 255, 255))
                else:
                    d.ellipse([x + 12, y - 4, x + 34, y + 14], fill=(255, 255, 255)); d.ellipse([x + 24, y - 12, x + 48, y + 12], fill=(255, 255, 255))
                fk = font("Black", 31)
                d.text((x + 80, y - fk.size * .62), ad, font=fk, fill=koyu)
        else:  # kapanış
            yazi(img, "Senin ilinde ne yağacak?", font("Black", 46), LACI, BILGI[1] + 82)
            yazi(img, "İlini yorumlara yaz, birlikte bakalım!", font("Bold", 34), GRI, BILGI[1] + 146)
            d = ImageDraw.Draw(img, "RGBA")
            fp = font("Black", 32); pt = "TAKİP ET · BİLDİRİMLERİ AÇ"; pw = d.textlength(pt, font=fp)
            d.rounded_rectangle([W / 2 - pw / 2 - 34, BILGI[1] + 192, W / 2 + pw / 2 + 34, BILGI[1] + 254], radius=31, fill=SARI)
            d.text((W / 2 - pw / 2, BILGI[1] + 223 - fp.size * .62), pt, font=fp, fill=LACI)

        # --- bölge ilerleme noktaları + kaynak ---
        for j in range(len(bol)):
            x = W / 2 + (j - 3) * 46
            akt = j == bi
            r = 11 if akt else 7
            d.ellipse([x - r, 1532 - r, x + r, 1532 + r], fill=SARI if akt else ((255, 255, 255, 110 if KOYU_TEMA else 230) if j > bi else (YAZI if KOYU_TEMA else LACI)))
        yazi(img, "Kaynak: MGM", font("Bold", 26), YAZI2, 1580)
        if b or (karusel and bi < 0):  # ipucu: videoda basılı tut, kaydırmalı gönderide kaydır
            d = ImageDraw.Draw(img, "RGBA")
            fh = font("ExtraBold", 30)
            ht = "Kaydır, kendi bölgeni bul" if karusel else "Bölgende ekrana basılı tut, incele"
            hw = d.textlength(ht, font=fh); ix = W / 2 - (hw + 46) / 2
            d.rounded_rectangle([ix - 26, 1612, ix + hw + 46 + 26, 1672], radius=30, fill=(18, 38, 84, 215))
            if karusel:  # ok işareti
                ax = ix + hw + 24
                d.polygon([(ax, 1628), (ax + 18, 1642), (ax, 1656)], fill=SARI)
                d.text((ix, 1642 - fh.size * .62), ht, font=fh, fill="white")
            else:  # duraklat işareti
                d.rectangle([ix, 1629, ix + 8, 1655], fill=SARI); d.rectangle([ix + 16, 1629, ix + 24, 1655], fill=SARI)
                d.text((ix + 46, 1642 - fh.size * .62), ht, font=fh, fill="white")

        if sadece_kare:
            img.convert("RGB").save(f"{yol}_{n}.jpg", quality=88)
        else:
            p.stdin.write(img.convert("RGB").tobytes())
    if not sadece_kare:
        p.stdin.close(); p.wait()
    return sure



def ekle_eki(il):  # bulunma eki: Kars'ta, Bursa'da
    son = [c for c in kucuk(il) if c in "aeıioöuü"][-1]
    sert = kucuk(il)[-1] in "çfhkpsşt"
    return f"{il}'{'t' if sert else 'd'}{'a' if son in 'aıou' else 'e'}"


def aciklama(veri, gunler):
    sat = []
    for g, gun in zip(gunler, veri):
        parca = []
        for k in SIRA:
            il = [i for i in PLAKA[1:] if gun.get(i) == k]
            if not il: continue
            ad = kucuk(KAT[k][0])
            parca.append(f"{', '.join(il[:-1]) + ' ve ' if len(il) > 1 else ''}{ekle_eki(il[-1])} {ad}" if len(il) <= 4 else f"{len(il)} ilde {ad}")
        sat.append(f"📍 {g.day} {AY_ADI[g.month]} {GUN_ADI[g.weekday()]}: " + ("; ".join(parca) if parca else "yağış beklenmiyor") + ".")
    kar_var = any(v in ("yk", "k", "kk") for gun in veri for v in gun.values())
    bas = "❄️ KAR NEREYE YAĞACAK? BÖLGE BÖLGE TAHMİN" if kar_var else "🌧️ YAĞMUR NEREYE YAĞACAK? BÖLGE BÖLGE TAHMİN"
    return (f"{bas}\n\nMGM tahminlerine göre{' önümüzdeki iki gün' if len(gunler) > 1 else ''}:\n" + "\n".join(sat) +
            "\n\nSenin ilinde ne yağacak? İlini yorumlara yaz! 👇\n\nKaynak: MGM\n\n"
            "#havadurumu #kar #yağmur #bugunhavanasil")


SOZ = {"yk": "yoğun kar", "k": "kar", "kk": "karla karışık yağmur", "y": "yağmur"}


def seslendirme_metinleri(veri, gun, yarin=True):
    """Giriş, 7 bölge ve kapanış için okunacak cümleler (ekranda görünenler)."""
    v = veri[0]
    kar_var = any(x in ("yk", "k", "kk") for x in v.values())
    ne = "kar" if kar_var else "yağmur"
    kim = "Yarın" if yarin else "Bugün"
    out = [f"{kim}, {gun.day} {AY_ADI[gun.month]} {GUN_ADI[gun.weekday()]}, {ne} nereye yağacak? Bölge bölge bakalım."]
    for b in BOLGELER:
        ad = b + (" Bölgesi" if "Anadolu" not in b else "")
        parca = []
        for k in SIRA:
            il = [i for i in BOLGELER[b] if v.get(i) == k]
            if not il:
                continue
            parca.append(f"{', '.join(il[:-1]) + ' ve ' if len(il) > 1 else ''}{ekle_eki(il[-1])} {SOZ[k]}" if len(il) <= 3
                         else f"{len(il)} ilde {SOZ[k]}")
        out.append(f"{ad}. " + (", ".join(parca[:3]) + " bekleniyor." if parca else "Yağış beklenmiyor."))
    out.append("Senin ilinde ne yağacak? İlini yorumlara yaz, takip edip bildirimleri açmayı unutma!")
    return out


def seslendir_ve_sureler(metinler, klasor):
    """Her parçayı seslendirir (WaveNet E, olmazsa Edge). Döner: (sureler, [(dosya, süre) ya da None])."""
    try:
        from ses import oku
    except Exception as e:
        print("Ses modülü yok:", e)
        return None, []
    sesler = []
    for j, m in enumerate(metinler):
        try:
            sesler.append(oku(m, os.path.join(klasor, f"_ses{j}.mp3")))
        except Exception as e:
            print("Seslendirilemedi:", m[:40], e)
            sesler.append(None)
    if not any(sesler):
        return None, []
    d = [x[1] if x else 0 for x in sesler]
    giris = max(4.2, 0.4 + d[0] + 0.5)
    bolge = [max(BOLGE_SURE, 0.4 + x + 0.45) for x in d[1:-1]]
    son = max(3.8, 0.4 + d[-1] + 0.8)
    return (giris, bolge, son), sesler


def sesi_ekle(mp4, sureler, sesler):
    """Parçaları kendi sahnelerinin başına (0,4 sn sonra) yerleştirir."""
    giris, bolge, _ = sureler
    baslar = [0] + [giris + sum(bolge[:i]) for i in range(len(bolge))] + [giris + sum(bolge)]
    girdi, fc, etiket = [], [], []
    for j, (x, t0) in enumerate(zip(sesler, baslar)):
        if not x:
            continue
        n = len(girdi) // 2 + 1
        girdi += ["-i", x[0]]
        ms = int((t0 + 0.4) * 1000)
        fc.append(f"[{n}:a]aformat=channel_layouts=stereo,adelay={ms}:all=1[s{j}]"); etiket.append(f"[s{j}]")
    fc.append("".join(etiket) + f"amix=inputs={len(etiket)}:duration=longest:normalize=0,apad[a]")
    gecici = mp4[:-4] + "_sesli.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp4] + girdi + ["-filter_complex", ";".join(fc),
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest",
                    "-movflags", "+faststart", gecici], check=True)
    os.replace(gecici, mp4)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--cikti", default="yayin/bolge")
    a.add_argument("--gun", help="ilk gün (YYYY-AA-GG)")
    a.add_argument("--demo", action="store_true")
    a.add_argument("--sessiz", action="store_true", help="seslendirme yapma")
    a = a.parse_args()
    simdi = datetime.datetime.now(TR)
    g1 = datetime.date.fromisoformat(a.gun) if a.gun else simdi.date() + datetime.timedelta(days=0 if simdi.hour < 12 else 1)
    gunler = [g1]  # akşam paylaşımı: yalnızca ertesi gün
    os.makedirs(a.cikti, exist_ok=True)
    for f in ("reels.mp4", "caption.txt"):
        if os.path.exists(os.path.join(a.cikti, f)):
            os.remove(os.path.join(a.cikti, f))
    veri = demo()[:1] if a.demo else tahminler(gunler, simdi)
    if not any(v for gun in veri for v in gun.values()):
        return print("Yağış beklenmiyor, video üretilmedi")
    mp4 = os.path.join(a.cikti, "reels.mp4")
    yarin = g1 == simdi.date() + datetime.timedelta(days=1)
    sureler, sesler = (None, []) if a.sessiz else seslendir_ve_sureler(seslendirme_metinleri(veri, g1, yarin), a.cikti)
    koyu = None
    if KOYU:
        try:
            from bolge_koyu import KoyuBolgeVideo, ham_veri
            ham = HAM[0] if HAM else ham_veri(veri[0], SICAK[0], GOK[0] if GOK else {})
            koyu = KoyuBolgeVideo(ham, g1, yarin=yarin)
            if sureler:  # çok illi bölgelerde kartlar iki sayfa: en az 6 sn
                sureler = (sureler[0], [max(x, 6.0) if len(BOLGELER[b]) > 12 else x for x, b in zip(sureler[1], BOLGELER)], sureler[2])
            sure = koyu.video(mp4, [sureler[0]] + sureler[1] + [sureler[2]] if sureler else None)
        except Exception as e:
            print("Koyu tasarım üretilemedi, eski tasarım:", e); koyu = None
    if not koyu:
        sure = video(veri, gunler, mp4, sureler=sureler, yarin=yarin)
    if sureler:
        try:
            sesi_ekle(mp4, sureler, sesler)
            print("Seslendirme eklendi")
        except Exception as e:
            print("Seslendirme eklenemedi, sessiz devam:", e)
    for x in sesler:
        if x and os.path.exists(x[0]):
            os.remove(x[0])
    open(os.path.join(a.cikti, "caption.txt"), "w", encoding="utf-8").write(aciklama(veri, gunler))
    print(f"Bölge videosu hazır ({sure:.1f} sn)")
    try:
        if koyu:
            import shutil
            kl = os.path.join(a.cikti, "karusel"); shutil.rmtree(kl, ignore_errors=True); os.makedirs(kl)
            koyu.karusel(kl, [sureler[0]] + sureler[1] + [sureler[2]] if sureler else None)
            open(os.path.join(kl, "caption.txt"), "w", encoding="utf-8").write(
                "👉 Kendi bölgeni bulmak için kaydır, ilini incele.\n\n" + aciklama(veri, gunler))
            print("Kaydırmalı gönderi görselleri hazır (koyu)")
        else:
            karusel_kareleri(veri, gunler, os.path.join(a.cikti, "karusel"), sureler, yarin)
    except Exception as e:
        print("Kaydırmalı gönderi görselleri üretilemedi:", e)


def karusel_kareleri(veri, gunler, klasor, sureler=None, yarin=False):
    """Aynı tasarımla kaydırmalı gönderi: giriş + 7 bölge (her biri bölgenin oturmuş anı)."""
    import shutil
    shutil.rmtree(klasor, ignore_errors=True); os.makedirs(klasor)
    T_GIRIS, TB, _ = sureler or (4.2, [BOLGE_SURE] * len(BOLGELER), 3.8)
    anlar = [T_GIRIS - 0.5] + [T_GIRIS + sum(TB[:i]) + TB[i] - 0.4 for i in range(len(TB))]
    kareler = [int(x * FPS) for x in anlar]
    on = os.path.join(klasor, "_k")
    video(veri, gunler, on, sadece_kare=kareler, sureler=sureler, yarin=yarin, karusel=True)
    from PIL import ImageFilter
    for j, n in enumerate(kareler):  # Instagram kaydırmalı gönderi 4:5 ister: içerik ölçeklenir, kenarlar bulanık zemin
        k = Image.open(f"{on}_{n}.jpg").convert("RGB"); os.remove(f"{on}_{n}.jpg")
        ic = k.crop((0, 170, W, 1700))
        ic = ic.resize((int(W * 1350 / ic.height), 1350), Image.LANCZOS)
        z = k.resize((1080, int(1080 * k.height / k.width))).crop((0, 285, 1080, 1635)).filter(ImageFilter.GaussianBlur(18))
        z.paste(ic, ((1080 - ic.width) // 2, 0))
        z.save(os.path.join(klasor, f"{j + 1:02d}.jpg"), quality=90)
    c = aciklama(veri, gunler)
    open(os.path.join(klasor, "caption.txt"), "w", encoding="utf-8").write(
        "👉 Kendi bölgeni bulmak için kaydır, ilini incele.\n\n" + c)
    print("Kaydırmalı gönderi görselleri hazır:", len(kareler))


if __name__ == "__main__":
    main()
