"""İle özel haritalı Reels (örnek, Aralık 2026): il haritası ve ilçe sınırları, önce il merkezi, sonra ilçe grupları
tek tek yakınlaşır; ekranda kar/yağmur efekti, açık renkli tasarım, bölümler WaveNet E ile okunur.
Kullanım: python il_harita.py --il Sivas --cikti yayin/il_harita [--gun 1] [--demo] [--veri veri.json] [--sessiz]
İlçe sınırları: veri/ilce_sinirlari/<İl>.json (geoBoundaries / OpenStreetMap, ODbL; © OpenStreetMap katkıda bulunanlar)."""
import argparse, datetime, json, math, os, subprocess
from PIL import Image, ImageDraw, ImageFilter
from hava_bot import font, metni_sigdir, HADISE as HAD_AD
from okul_anim import ease, yazi, buyuk, W, H, FPS, SARI, AYLAR
import bolge_bot as bb
from bolge_bot import (KAT, SIRA, HADISE, LACI, GRI, GUN_ADI, AY_ADI, kucuk, simge, kar_tanesi, yagis_ciz, zemin, kart,
                       KART, VX0, VY0, VW, VH, PEN_MASKE, BILGI, ekle_eki, sesi_ekle)

TR = datetime.timezone(datetime.timedelta(hours=3))
KAT2 = dict(KAT)
KAT2["a"] = ("AÇIK", (255, 226, 130), (176, 120, 0))
KAT2["b"] = ("BULUTLU", (206, 216, 230), (90, 106, 136))
SIRA2 = SIRA + ["b", "a"]
SOZ = {"yk": "yoğun kar", "k": "kar", "kk": "karla karışık yağmur", "y": "yağmur"}
GECE = False          # --tema gece: koyu lacivert "Kış gecesi" görünümü (il sayfaları), sarı yok
HESAP_ETIKET = None   # üstteki marka etiketi (ör. "@sivasta.hava.nasil")
BUZ = (140, 210, 255)
ACIK_GECE = ((178, 216, 248), (30, 110, 190))  # il sayfası "açık" rengi (açık mavi, sarı yok)


def zemin_gece():
    im = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(im)
    for y in range(H):
        a = y / H; d.line([0, y, W, y], fill=(int(14 + 26 * a), int(30 + 48 * a), int(62 + 68 * a), 255))
    k = Image.new("RGBA", (W, H), (0, 0, 0, 0)); kd = ImageDraw.Draw(k)
    for kat, (yb, al) in enumerate([(1640, 22), (1720, 34)]):
        pts = [(0, H)] + [(x, yb - 120 * abs(math.sin(x / (170 + 60 * kat) + kat)) - 40 * math.sin(x / 47)) for x in range(0, W + 60, 60)] + [(W, H)]
        kd.polygon(pts, fill=(255, 255, 255, al))
    im.alpha_composite(k)
    return im


def kart_(img, kutu, r=44):
    if not GECE: return kart(img, kutu, r=r)
    k = Image.new("RGBA", img.size, (0, 0, 0, 0)); kd = ImageDraw.Draw(k)
    kd.rounded_rectangle([kutu[0], kutu[1] + 12, kutu[2], kutu[3] + 12], radius=r, fill=(0, 0, 0, 70))
    k = k.filter(ImageFilter.GaussianBlur(16)); kd = ImageDraw.Draw(k)
    kd.rounded_rectangle(kutu, radius=r, fill=(28, 54, 96, 255), outline=(84, 124, 176, 255), width=3)
    img.alpha_composite(k)


YON = ["Doğu", "Kuzeydoğu", "Kuzey", "Kuzeybatı", "Batı", "Güneybatı", "Güney", "Güneydoğu"]


def kategori(hadise):
    h = hadise or ""
    if h in HADISE: return HADISE[h]
    return "a" if h in ("A", "AB", "PB", "SCK") else "b"


def norm(s):
    return kucuk(s).replace("â", "a").replace(" merkez", "").strip()


def acil(il, ilce_veri, tarih):
    """-> geo, {ilçe: {kat, max, min, hadise, ruzgar}}, merkez_ad"""
    geo = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "veri", "ilce_sinirlari", il + ".json"),
                         encoding="utf-8"))
    merkez_ad = next(k for k in geo if norm(k) == norm(il))
    t = tarih.isoformat()
    durum = {}
    for ad in geo:
        if ad == merkez_ad:
            v = ilce_veri["merkez"].get(t)
        else:
            k = next((x for x in ilce_veri["ilceler"] if norm(x) == norm(ad)), None)
            v = ilce_veri["ilceler"].get(k, {}).get(t) if k else None
        if v:
            durum[ad] = dict(v, kat=kategori(v.get("hadise")))
    return geo, durum, merkez_ad


class Harita:
    def __init__(self, geo, MW=3200):
        lons = [p[0] for hs in geo.values() for h in hs for p in h]; lats = [p[1] for hs in geo.values() for h in hs for p in h]
        self.lon0, self.lon1, self.lat0, self.lat1 = min(lons), max(lons), min(lats), max(lats)
        k = math.cos(math.radians((self.lat0 + self.lat1) / 2))
        pay = 0.06
        dx, dy = (self.lon1 - self.lon0) * k, (self.lat1 - self.lat0)
        self.s = MW / (dx * (1 + 2 * pay)); self.k = k
        self.ox, self.oy = pay * dx * self.s, pay * dy * self.s
        self.MW, self.MH = MW, int(dy * (1 + 2 * pay) * self.s)
        self.poli = {a: [[self.p(*q) for q in h] for h in hs] for a, hs in geo.items()}
        self.merkez = {}
        for a, ps in self.poli.items():
            en = max(ps, key=len); A = cx = cy = 0
            for (x0, y0), (x1, y1) in zip(en, en[1:] + en[:1]):
                c = x0 * y1 - x1 * y0; A += c; cx += (x0 + x1) * c; cy += (y0 + y1) * c
            self.merkez[a] = (cx / (3 * A), cy / (3 * A))

    def p(self, lon, lat):
        return (self.ox + (lon - self.lon0) * self.k * self.s, self.oy + (self.lat1 - lat) * self.s)

    def kutu(self, adlar, pay=.25):
        xs = [q[0] for a in adlar for h in self.poli[a] for q in h]; ys = [q[1] for a in adlar for h in self.poli[a] for q in h]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        return ((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) * (1 + pay), (y1 - y0) * (1 + pay))

    def ciz(self, durum, merkez_ad):
        MW, MH = self.MW, self.MH
        out = Image.new("RGBA", (MW, MH), (0, 0, 0, 0))
        maske = Image.new("L", (MW, MH), 0); md = ImageDraw.Draw(maske)
        for ps in self.poli.values():
            for q in ps: md.polygon(q, fill=255)
        golge = Image.new("RGBA", (MW, MH), (40, 70, 120, 0)); golge.putalpha(maske.point(lambda a: a * 80 // 255))
        out.alpha_composite(golge.filter(ImageFilter.GaussianBlur(26)).transform(out.size, Image.AFFINE, (1, 0, 0, 0, 1, -20)))
        d = ImageDraw.Draw(out)
        for a, ps in self.poli.items():
            k = durum.get(a, {}).get("kat")
            for q in ps: d.polygon(q, fill=(KAT2[k][1] if k else ((70, 96, 140) if GECE else (226, 233, 243))) + (255,))
        for ps in self.poli.values():
            for q in ps: d.line(q + [q[0]], fill=(16, 34, 66, 255) if GECE else (255, 255, 255, 255), width=6)
        # il dış sınırı: koyu ince çizgi
        dis = maske.filter(ImageFilter.MaxFilter(9)); ic = maske.filter(ImageFilter.MinFilter(3))
        cizgi = Image.new("RGBA", (MW, MH), ((200, 225, 255) if GECE else LACI) + (0,))
        cizgi.putalpha(Image.eval(Image.composite(Image.new("L", (MW, MH), 0), dis, ic), lambda v: v * 110 // 255))
        out.alpha_composite(cizgi)
        d = ImageDraw.Draw(out)
        for a, (x, y) in self.merkez.items():
            k = durum.get(a, {}).get("kat")
            if k in KAT: simge(d, k, x, y, 26, (255, 255, 255, 235))
        x, y = self.merkez[merkez_ad]   # il merkezi: yıldızlı nokta
        d.ellipse([x - 16, y - 16, x + 16, y + 16], fill=LACI + (255,), outline=(255, 255, 255, 255), width=5)
        return out


def gruplar(h, ilceler, merkez_ad, hedef=4.5):
    """İlçeleri merkezin çevresinde açıya göre ardışık yaylara böler; her grup bir yön adıyla."""
    cx, cy = h.merkez[merkez_ad]
    n = len(ilceler); G = max(1, min(8, round(n / hedef)))
    if G == 1: return [("İlçeler", list(ilceler))]
    def acisi(a): return math.atan2(cy - h.merkez[a][1], h.merkez[a][0] - cx)
    # k-ortalama: başlangıç merkezleri pusula yönlerindeki en uzak ilçeler, kümeler coğrafi olarak derli toplu
    pt = {a: h.merkez[a] for a in ilceler}
    yonler0 = [math.radians(90 - 360 / G * i) for i in range(G)]
    ks = [max(ilceler, key=lambda a: (pt[a][0] - cx) * math.cos(y) - (pt[a][1] - cy) * math.sin(y)) for y in yonler0]
    km = [pt[a] for a in dict.fromkeys(ks)]
    for _ in range(30):
        kume = [[] for _ in km]
        for a in ilceler:
            kume[min(range(len(km)), key=lambda i: (pt[a][0] - km[i][0]) ** 2 + (pt[a][1] - km[i][1]) ** 2)].append(a)
        kume = [k for k in kume if k]
        km = [(sum(pt[a][0] for a in k) / len(k), sum(pt[a][1] for a in k) / len(k)) for k in kume]
    G = len(kume)
    en_iyi = (0, kume)
    import itertools
    yonler = [(90, "Kuzey"), (0, "Doğu"), (270, "Güney"), (180, "Batı")] if G <= 4 else \
        [(i * 45, YON[i]) for i in range(8)]
    ort = []
    for p in en_iyi[1]:
        mx = sum(math.cos(acisi(a)) for a in p); my = sum(math.sin(acisi(a)) for a in p)
        ort.append(math.degrees(math.atan2(my, mx)) % 360)
    def fark(a, b): return min(abs(a - b), 360 - abs(a - b))
    sec = min(itertools.permutations(yonler, G), key=lambda pm: sum(fark(o, y[0]) for o, y in zip(ort, pm)))
    out = [(y[1] + " ilçeleri", p) for y, p in zip(sec, en_iyi[1])]
    # okuma sırası: kuzeyden saat yönünde
    sira = {y: i for i, y in enumerate(["Kuzey", "Kuzeydoğu", "Doğu", "Güneydoğu", "Güney", "Güneybatı", "Batı", "Kuzeybatı"])}
    return sorted(out, key=lambda x: sira[x[0].split()[0]])


def derece(v):
    return f"{v}°" if v is not None else "–"


def liste_metni(adlar, kat):
    if len(adlar) <= 3:
        return f"{', '.join(adlar[:-1]) + ' ve ' if len(adlar) > 1 else ''}{ekle_eki(adlar[-1])} {SOZ[kat]}"
    return f"{len(adlar)} ilçede {SOZ[kat]}"


def metinler(il, tarih, durum, merkez_ad, grp, yarin):
    kim = "Yarın" if yarin else "Bugün"
    out = [f"{kim}, {tarih.day} {AY_ADI[tarih.month]} {GUN_ADI[tarih.weekday()]}, {ekle_eki(il)} hava nasıl?"]
    m = durum.get(merkez_ad, {})
    ad = HAD_AD.get(m.get("hadise") or "", ("",))[0]
    km = m.get("kat")
    ilk = (f"{il} merkezde {SOZ[km]} bekleniyor." if km in SOZ else f"{il} merkezde hava {kucuk(ad) if ad else 'değişken'}.")
    out.append(ilk + f" En yüksek {derece(m.get('max'))}, en düşük {derece(m.get('min'))}.")
    for g, adlar in grp:
        parca = []
        for k in SIRA:
            x = [a for a in adlar if durum.get(a, {}).get("kat") == k]
            if x: parca.append(liste_metni(x, k) if len(x) < len(adlar) or len(x) <= 3 else f"tüm ilçelerde {SOZ[k]}")
        tmin = [(durum[a]["min"], a) for a in adlar if a in durum and durum[a].get("min") is not None]
        soguk = min(tmin) if tmin else None
        if parca: parca[0] = parca[0][0].upper() + parca[0][1:]
        s = f"{g}. " + (", ".join(parca[:3]) + " bekleniyor." if parca else "Yağış beklenmiyor.")
        if soguk: s += f" En soğuk {soguk[1]}, {derece(soguk[0])}."
        out.append(s)
    out.append(f"Senin ilçende hava nasıl? Yorumlara yaz, {ekle_eki(il).split(chr(39))[0]}'daki yakınlarına da gönder!".replace(
        f"{il}'daki", f"{ekle_eki(il)}ki"))
    return out


def video(il, tarih, geo, durum, merkez_ad, yol, sureler=None, yarin=False, sadece_kare=None):
    h = Harita(geo)
    hr = h.ciz(durum, merkez_ad)
    ilceler = [a for a in geo if a != merkez_ad]
    grp = gruplar(h, ilceler, merkez_ad)
    sahne = [("merkez", [merkez_ad])] + grp
    def kam(cx, cy, w, hh):
        s = max(w / VW, hh / VH); return cx, cy, VW * s, VH * s
    tum = kam(h.MW / 2, h.MH / 2, h.MW * 1.04, h.MH * 1.04)
    hedefler = [kam(*h.kutu(adlar, .9 if g == "merkez" else .3)) for g, adlar in sahne]
    T_GIRIS, TB, T_SON = sureler or (4.2, [4.0] * len(sahne), 4.0)
    BAS = [T_GIRIS + sum(TB[:i]) for i in range(len(sahne))]
    sure = T_GIRIS + sum(TB) + T_SON

    def plan(t):
        if t < T_GIRIS: return tum, -1, t
        if t < T_GIRIS + sum(TB):
            i = max(j for j in range(len(sahne)) if BAS[j] <= t); tt = t - BAS[i]
            once = tum if i == 0 else hedefler[i - 1]; a = ease(tt / .8)
            return tuple(o + (q - o) * a for o, q in zip(once, hedefler[i])), i, tt
        tt = t - T_GIRIS - sum(TB); a = ease(tt / .8)
        return tuple(o + (q - o) * a for o, q in zip(hedefler[-1], tum)), len(sahne), tt

    YAZI, YAZI2 = ((255, 255, 255), (190, 210, 235)) if GECE else (LACI, GRI)
    KYAZI, KYAZI2 = YAZI, YAZI2                     # kart içi yazı (açık temada kart beyaz)
    KOYU = GECE or bb.KOYU_TEMA                      # zemin koyu: zemin üstü yazılar beyaz
    if KOYU and not GECE: YAZI, YAZI2 = (255, 255, 255), (196, 210, 240)
    say = {k: sum(1 for v in durum.values() if (v or {}).get("kat") == k) for k in SIRA}
    n_kar, n_kk, n_yag = say["yk"] + say["k"], say["kk"], say["y"]
    parca = [f"{n} İLÇEDE {ad}" for n, ad in ((n_kar, "KAR"), (n_yag + (n_kk if not n_kar else 0), "YAĞMUR")) if n]
    if n_kar and n_kk and len(parca) < 2: parca.append(f"{n_kk} İLÇEDE KARLA KARIŞIK")
    giris_bas = (buyuk(ekle_eki(il)) + " " + ", ".join(parca) + "!") if parca else buyuk(ekle_eki(il)) + " HAVA NASIL?"
    VURGU = BUZ if GECE else SARI
    zem = zemin_gece() if GECE else zemin()
    GUV = bool(HESAP_ETIKET)  # ayrı il sayfası (ör. @sivasta.hava.nasil)
    if GUV: from sivas_sayfa_gok import guvenli
    mini_w = 200; mini = hr.resize((mini_w, int(mini_w * h.MH / h.MW)), Image.LANCZOS)
    if not sadece_kare:
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                              "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-crf", "20",
                              "-movflags", "+faststart", yol], stdin=subprocess.PIPE)
    kar_i = yag_i = 0; bas_onceki, bas_t = None, 0
    gun_ad = GUN_ADI[tarih.weekday()]
    for n in (range(int(sure * FPS)) if not sadece_kare else sadece_kare):
        t = n / FPS
        (cx, cy, cw, ch), si, tt = plan(t)
        aktif = sahne[si] if 0 <= si < len(sahne) else None
        adlar = aktif[1] if aktif else list(geo)
        n_ = max(1, len(adlar))
        hk = min(1, 1.15 * sum({"yk": 1.6, "k": 1, "kk": .55}.get(durum.get(a, {}).get("kat"), 0) for a in adlar) / n_)
        hy = min(1, 1.15 * sum({"y": 1, "kk": .5}.get(durum.get(a, {}).get("kat"), 0) for a in adlar) / n_)
        if sadece_kare: kar_i, yag_i = hk, hy
        kar_i += (hk - kar_i) * .07; yag_i += (hy - yag_i) * .07
        T_B = TB[si] if aktif else 4
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0)) if GUV else zem.copy()
        kart_(img, KART)
        kutu = (int(cx - cw / 2), int(cy - ch / 2), int(cx + cw / 2), int(cy + ch / 2))
        m0 = hr.crop(kutu).resize((VW, VH), Image.BILINEAR)
        pen = Image.new("RGBA", (VW, VH), (22, 44, 80, 255) if GECE else (244, 248, 253, 255)); pen.alpha_composite(m0)
        img.paste(pen, (VX0, VY0), PEN_MASKE)
        s = VW / cw
        def ekran(x, y): return VX0 + (x - kutu[0]) * s, VY0 + (y - kutu[1]) * s
        d = ImageDraw.Draw(img, "RGBA")
        et = None
        if aktif:
            mx, my = VX0 + 18, VY0 + 18
            d.rounded_rectangle([mx - 10, my - 10, mx + mini_w + 10, my + mini.height + 10], radius=16, fill=(28, 54, 96, 240) if GECE else (255, 255, 255, 235),
                                outline=(84, 124, 176) if GECE else (210, 222, 238), width=2)
            img.alpha_composite(mini, (mx, my))
            bx, by, bw, bh = h.kutu(adlar, 0); r = mini_w / h.MW
            d = ImageDraw.Draw(img, "RGBA")
            d.rounded_rectangle([mx + (bx - bw / 2) * r - 3, my + (by - bh / 2) * r - 3, mx + (bx + bw / 2) * r + 3,
                                 my + (by + bh / 2) * r + 3], radius=6, outline=BUZ if GECE else (255, 170, 0), width=4)
            fl, ft_ = font("ExtraBold", 30), font("Black", 30)
            dolu = [(mx - 12, my - 12, mx + mini_w + 12, my + mini.height + 12)]
            def cakisir(q): return any(not (q[2] < z[0] or q[0] > z[2] or q[3] < z[1] or q[1] > z[3]) for z in dolu)
            et = Image.new("RGBA", img.size, (0, 0, 0, 0)); ed = ImageDraw.Draw(et)
            for j, a_ in sorted(enumerate(adlar), key=lambda x: h.merkez[x[1]][1]):
                al = ease((tt - .8 - j * .06) / .3) * ease((T_B - tt) / .25)
                if al <= 0: continue
                v = durum.get(a_, {})
                ad = a_.replace(" merkez", "")
                sic = derece(v.get("max")) if v else ""
                dus = (" / " + derece(v.get("min"))) if v and v.get("min") is not None else ""  # en yüksek / en düşük
                w = ed.textlength(ad, font=fl) + (ed.textlength(" " + sic, font=ft_) if sic else 0) + \
                    (ed.textlength(dus, font=ft_) if sic and dus else 0) + 32
                x, y = ekran(*h.merkez[a_])
                yer = None
                for ox, oy in ((0, -46), (0, 46), (w / 2 + 28, 0), (-w / 2 - 28, 0), (0, -90), (0, 90)):
                    q = (x + ox - w / 2, y + oy - 23, x + ox + w / 2, y + oy + 23)
                    if not cakisir(q) and VX0 + 6 < q[0] and q[2] < VX0 + VW - 6 and VY0 + 6 < q[1] and q[3] < VY0 + VH - 6:
                        yer = q; break
                if not yer: continue
                dolu.append(yer)
                ed.rounded_rectangle([yer[0], yer[1] + 4, yer[2], yer[3] + 4], radius=23, fill=(30, 60, 110, int(60 * al)))
                ed.rounded_rectangle(yer, radius=23, fill=(255, 255, 255, int(250 * al)))
                ty = (yer[1] + yer[3]) / 2 - fl.size * .62
                ed.text((yer[0] + 16, ty), ad, font=fl, fill=LACI + (int(255 * al),))
                if sic:
                    koyu = KAT2[v["kat"]][2]
                    sx = yer[0] + 16 + ed.textlength(ad + " ", font=fl)
                    ed.text((sx, ty), sic, font=ft_, fill=koyu + (int(255 * al),))
                    if dus:
                        ed.text((sx + ed.textlength(sic, font=ft_), ty), dus, font=ft_, fill=(120, 132, 150, int(255 * al)))
        if not GUV: yagis_ciz(img, t, kar_i, yag_i)
        if et: img.alpha_composite(et)
        d = ImageDraw.Draw(img, "RGBA")
        # üst: marka + tarih
        fm = font("Black", 34); mt = HESAP_ETIKET or "BUGÜN HAVA NASIL?"; mw = d.textlength(mt, font=fm)
        d.rounded_rectangle([70, 226, 70 + mw + 52, 290], radius=32, fill=VURGU)
        d.text((96, 258 - fm.size * .62), mt, font=fm, fill=LACI)
        ft = font("ExtraBold", 30); tr = f"{tarih.day} {AYLAR[tarih.month]}"; tw = d.textlength(tr, font=ft)
        d.rounded_rectangle([W - 70 - tw - 92, 226, W - 70, 290], radius=32, fill=(255, 255, 255, 235))
        kar_tanesi(d, W - 70 - tw - 52, 258, 15, (26, 108, 200), 4)
        d.text((W - 70 - tw - 24, 258 - ft.size * .62), tr, font=ft, fill=LACI)
        # başlık
        if aktif and aktif[0] == "merkez": bas = buyuk(il) + " MERKEZ"
        elif aktif: bas = buyuk(aktif[0])
        elif si < 0: bas = giris_bas
        else: bas = "İLÇENDE HAVA NASIL?"
        if bas != bas_onceki: bas_onceki, bas_t = bas, (t - 1 if sadece_kare else t)  # tek karede başlık tam görünsün
        a = ease((t - bas_t) / .35)
        yazi(img, bas, metni_sigdir(d, bas, "Black", 84, W - 140), YAZI, 368, alfa=a, dy=(1 - a) * 26)
        alt = (f"{si + 1}/{len(sahne)} · {gun_ad} · en yüksek / en düşük" if aktif else f"Merkez ve {len(ilceler)} ilçe · {gun_ad} tahmini")
        yazi(img, alt, font("Bold", 32), YAZI2, 440, alfa=a)
        d = ImageDraw.Draw(img, "RGBA")
        fa, fbb = font("Black", 38), font("Bold", 30)
        r1, r2 = ("YARIN" if yarin else "BUGÜN", gun_ad)
        w = d.textlength(r1, font=fa) + 16 + d.textlength(r2, font=fbb)
        x0, x1, y0, y1 = W / 2 - w / 2 - 70, W / 2 + w / 2 + 70, 488, 568
        d.rounded_rectangle([x0, y0, x1, y1], radius=40, fill=VURGU)
        d.text((W / 2 - w / 2, (y0 + y1) / 2 - fa.size * .62), r1, font=fa, fill=LACI)
        d.text((W / 2 - w / 2 + d.textlength(r1, font=fa) + 16, (y0 + y1) / 2 - fbb.size * .58), r2, font=fbb, fill=LACI)
        # alt bilgi kartı
        kart_(img, BILGI, r=40)
        d = ImageDraw.Draw(img, "RGBA")
        orta = (BILGI[1] + BILGI[3]) / 2
        if aktif and aktif[0] == "merkez":
            v = durum.get(merkez_ad, {}); k = v.get("kat", "b")
            ad_, dolgu, koyu = KAT2[k]
            d.ellipse([96, orta - 74, 244, orta + 74], fill=dolgu)
            if k in KAT: simge(d, k, 170, orta, 40, (255, 255, 255))
            else:
                d.ellipse([170 - 34, orta - 34, 170 + 34, orta + 34], fill=(255, 255, 255))
            hadi = HAD_AD.get(v.get("hadise") or "", ("Değişken",))[0]
            fh = metni_sigdir(d, hadi, "Black", 46, BILGI[2] - 300)
            d.text((276, orta - 70 - fh.size * .3), hadi, font=fh, fill=(dolgu if GECE else koyu))
            fd = font("Black", 40); fk = font("Bold", 30)
            x = 276
            for et_, val in (("En yüksek", derece(v.get("max"))), ("En düşük", derece(v.get("min")))):
                d.text((x, orta + 4), et_, font=fk, fill=YAZI2)
                d.text((x, orta + 42), val, font=fd, fill=YAZI)
                x += 230
            if v.get("ruzgar") is not None:
                d.text((x, orta + 4), "Rüzgâr", font=fk, fill=YAZI2)
                d.text((x, orta + 42), f"{v['ruzgar']} km/sa", font=fd, fill=YAZI)
        elif aktif:
            satir = [(k, [a_.replace(" merkez", "") for a_ in adlar if durum.get(a_, {}).get("kat") == k]) for k in SIRA2]
            satir = [x for x in satir if x[1]][:2]
            tmin = [(durum[a_]["min"], a_) for a_ in adlar if durum.get(a_, {}).get("min") is not None]
            if tmin: satir.append(("soguk", min(tmin)))
            yy = orta - len(satir) * 84 / 2 + 42
            for k, il_ in satir:
                if k == "soguk":
                    d.ellipse([92, yy - 30, 152, yy + 30], fill=(60, 90, 140) if GECE else (232, 238, 248))
                    fk = font("Black", 30); d.text((174, yy - fk.size * .62), "EN SOĞUK", font=fk, fill=YAZI2)
                    fi = font("Bold", 30); lx = 174 + d.textlength("EN SOĞUK", font=fk) + 22
                    d.text((lx, yy - fi.size * .6), f"{il_[1]} {derece(il_[0])}", font=fi, fill=YAZI)
                    fz = font("Black", 26); d.text((122 - d.textlength("°C", font=fz) / 2, yy - fz.size * .62), "°C", font=fz, fill=YAZI)
                    yy += 84; continue
                ad_, dolgu, koyu = KAT2[k]
                d.ellipse([92, yy - 30, 152, yy + 30], fill=dolgu)
                if k in KAT: simge(d, k, 122, yy, 17, (255, 255, 255))
                else: d.ellipse([108, yy - 14, 136, yy + 14], fill=(255, 255, 255))
                fk = font("Black", 30); d.text((174, yy - fk.size * .62), ad_, font=fk, fill=(dolgu if GECE else koyu))
                fi = font("Bold", 30); lx = 174 + d.textlength(ad_, font=fk) + 22
                d.text((lx, yy - fi.size * .6), bb.il_listesi(d, il_, fi, BILGI[2] - 40 - lx).replace(" il", " ilçe"),
                       font=fi, fill=YAZI)
                yy += 84
        elif si < 0:
            var = [k for k in SIRA2 if any(x.get("kat") == k for x in durum.values())][:4]
            for j, k in enumerate(var):
                ad_, dolgu, koyu = KAT2[k]
                x = 110 + (j % 2) * 470 if len(var) > 1 else W / 2 - 160
                y = orta + ((j // 2) * 104 - 52 if len(var) > 2 else 0)
                d.ellipse([x, y - 34, x + 68, y + 34], fill=dolgu)
                if k in KAT: simge(d, k, x + 34, y, 19, (255, 255, 255))
                else: d.ellipse([x + 18, y - 16, x + 50, y + 16], fill=(255, 255, 255))
                fk = font("Black", 33); d.text((x + 88, y - fk.size * .62), ad_, font=fk, fill=(dolgu if GECE else koyu))
        else:
            yazi(img, "Senin ilçende hava nasıl?", font("Black", 46), KYAZI, BILGI[1] + 82)
            yazi(img, "Yorumlara yaz, yakınlarına gönder!", font("Bold", 34), KYAZI2, BILGI[1] + 146)
            d = ImageDraw.Draw(img, "RGBA")
            fp = font("Black", 32); pt = "TAKİP ET · BİLDİRİMLERİ AÇ"; pw = d.textlength(pt, font=fp)
            d.rounded_rectangle([W / 2 - pw / 2 - 34, BILGI[1] + 192, W / 2 + pw / 2 + 34, BILGI[1] + 254], radius=31, fill=VURGU)
            d.text((W / 2 - pw / 2, BILGI[1] + 223 - fp.size * .62), pt, font=fp, fill=LACI)
        n_s = len(sahne)
        for j in range(n_s):
            x = W / 2 + (j - (n_s - 1) / 2) * 46; akt = j == si; r = 11 if akt else 7
            d.ellipse([x - r, 1532 - r, x + r, 1532 + r], fill=VURGU if akt else (((255, 255, 255, 80) if GECE else (255, 255, 255, 110 if KOYU else 230)) if j > si else YAZI))
        yazi(img, "Kaynak: MGM · Harita © OpenStreetMap katkıda bulunanlar", font("Bold", 24), YAZI2, 1580)
        if GUV:  # il sayfası: Instagram tam ekranda kenarları kırpar; içerik güvenli alana küçülür, zemin ve kar tam ekran
            out = zem.copy(); out.alpha_composite(guvenli(img)); yagis_ciz(out, t, kar_i, yag_i); img = out
        if sadece_kare: img.convert("RGB").save(f"{yol}_{n}.jpg", quality=88)
        else: p.stdin.write(img.convert("RGB").tobytes())
    if not sadece_kare:
        p.stdin.close(); p.wait()
    return sure, sahne


def demo_veri(tarih):
    import random
    rnd = random.Random(3)
    from il_ozel import SIVAS_ILCELER
    def g(h):
        mx = rnd.randint(-3, 4)
        return {tarih.isoformat(): {"hadise": h, "max": mx, "min": mx - rnd.randint(5, 9), "ruzgar": rnd.randint(8, 30)}}
    kod = ["HKY", "K", "YKY", "KKY", "Y", "PB", "CB"]
    return {"merkez": g("HKY"), "ilceler": {a: g(rnd.choice(kod)) for a in SIVAS_ILCELER}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--il", default="Sivas"); ap.add_argument("--gun", type=int, default=1)
    ap.add_argument("--cikti", default="yayin/il_harita"); ap.add_argument("--demo", action="store_true")
    ap.add_argument("--veri", help="kaydedilmiş veri (json)"); ap.add_argument("--sessiz", action="store_true")
    ap.add_argument("--kare", help="yalnız bu kareleri jpg kaydet (virgülle)")
    ap.add_argument("--tema", default="", help="gece: koyu Kış gecesi görünümü"); ap.add_argument("--hesap", default="")
    ap.add_argument("--sarisiz", action="store_true", help="açık temada da sarı yerine açık mavi")
    ap.add_argument("--yayin", action="store_true", help="bot: caption.txt, reels_kapak.jpg, hikaye.jpg da yaz")
    ap.add_argument("--koyu-kart", action="store_true", help="Sivas sayfası akşam: koyu lacivert tasarım (sivas_yarin_kart.AksamVideo)")
    a = ap.parse_args()
    global GECE, HESAP_ETIKET
    GECE = a.tema == "gece"; HESAP_ETIKET = a.hesap or None
    if GECE or a.sarisiz:  # il sayfası: sarı yok, açık hava açık maviyle
        KAT2["a"] = ("AÇIK", ACIK_GECE[0], ACIK_GECE[1])
    os.makedirs(a.cikti, exist_ok=True)
    simdi = datetime.datetime.now(TR)
    tarih = simdi.date() + datetime.timedelta(days=a.gun - 1)
    if a.veri: iv = json.load(open(a.veri, encoding="utf-8")); tarih = datetime.date.fromisoformat(iv.get("tarih", tarih.isoformat()))
    elif a.demo: iv = demo_veri(tarih)
    else:
        from il_ozel import veri_cek
        m, ilc = veri_cek(a.il); iv = {"merkez": m, "ilceler": ilc}
    if a.yayin and tarih.isoformat() not in (iv.get("merkez") or {}):
        raise SystemExit(f"MGM'de {tarih} için {a.il} tahmini yok, paylaşım yapılmadı")
    iv["tarih"] = tarih.isoformat()
    json.dump(iv, open(os.path.join(a.cikti, "veri.json"), "w", encoding="utf-8"), ensure_ascii=False)
    geo, durum, merkez_ad = acil(a.il, iv, tarih)
    print("Veri:", {k: (v["hadise"], v["max"], v["min"]) for k, v in durum.items()})
    yarin = a.gun == 2
    mp4 = os.path.join(a.cikti, "reels.mp4")
    h = Harita(geo)
    grp = gruplar(h, [x for x in geo if x != merkez_ad], merkez_ad)
    print("Gruplar:", grp)
    ses_ = __import__("ses")
    mt = [ses_.okunur(x) for x in metinler(a.il, tarih, durum, merkez_ad, grp, yarin)]
    if a.koyu_kart:  # Sivas sayfası: karşılama ve takip cümlesi yalnız seste, açıklama metni değişmez
        mt[0] = f"{ses_.SIVAS_KARSILAMA} {mt[0]}"; mt[-1] = f"{mt[-1]} {ses_.SIVAS_KAPANIS}"
    for x in mt: print("Ses:", x)
    if a.kare:
        return print(video(a.il, tarih, geo, durum, merkez_ad, os.path.join(a.cikti, "kare"), yarin=yarin,
                           sadece_kare=[int(x) for x in a.kare.split(",")])[0])
    sureler, sesler = (None, []) if a.sessiz else bb.seslendir_ve_sureler(mt, a.cikti)
    if sureler:
        d = [x[1] if x else 0 for x in sesler]
        sureler = (max(4.2, .4 + d[0] + .5), [max(4.0, .4 + x + .5) for x in d[1:-1]], max(4.0, .4 + d[-1] + .8))
    if a.koyu_kart:  # merkez üstte sabit, bölgeler tek tek, ilçe kartları; süreler seslendirmeye göre
        from sivas_yarin_kart import AksamVideo
        av = AksamVideo(iv, tarih, grp=grp, duzgun=True)
        # seslendirme sırası: giriş, merkez, bölgeler, kapanış. Merkez ayrı sahne değil (kartı üstte sabit): girişle birlikte ilin tamamı
        # görünürken okunur; böylece her bölgenin sesi kendi haritasıyla aynı anda başlar
        sl = ([sureler[0] + sureler[1][0]] + list(sureler[1][1:]) + [sureler[2]]) if sureler else None
        av.video(mp4, sl); sure = sum(sl or [2.5] + [4.0] * len(grp) + [2.5])
    else:
        sure, _ = video(a.il, tarih, geo, durum, merkez_ad, mp4, sureler=sureler, yarin=yarin)
    if sureler:
        sesi_ekle(mp4, sureler, sesler); print("Seslendirme eklendi")
    try:
        muzik_ekle(mp4, a.cikti, tarih, sesli=bool(sureler))
    except Exception as e:
        print("Müzik eklenemedi, müziksiz devam:", e)
    print(f"Video hazır ({sure:.1f} sn)")
    if a.yayin:
        yayin_dosyalari(a.il, tarih, durum, merkez_ad, grp, yarin, a.cikti, mp4)
        if a.koyu_kart:  # Reels kapağı: o günün verisiyle, ilk bölgenin ilçe kartları dolu kare (hikâye görseli değişmez)
            try:
                AksamVideo(iv, tarih, grp=grp, duzgun=True, kapak=True).kapak(os.path.join(a.cikti, "reels_kapak.jpg"))
            except Exception as e:
                print("Yeni kapak üretilemedi, videodan alınan kare kullanılacak:", e)


def muzik_ekle(mp4, klasor, tarih, sesli=True):
    """Ana sayfadaki gibi arka plan müziği (muzik/ klasöründen, güne göre sırayla); ses varsa altında kısık çalar."""
    import glob
    parcalar = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "muzik", "*.mp3")))
    if not parcalar:
        return
    parca = parcalar[(tarih.toordinal() + 3) % len(parcalar)]
    sure = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp4], text=True))
    var = bool(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", mp4],
                              capture_output=True, text=True).stdout.strip())
    hacim = 0.16 if (sesli and var) else 0.8
    m = (f"[1:a]atrim=0:{sure:.2f},asetpts=PTS-STARTPTS,volume={hacim},afade=t=in:d=0.8,"
         f"afade=t=out:st={max(0, sure - 2.0):.2f}:d=2.0,aformat=channel_layouts=stereo[m]")
    af = f"{m};[0:a]aformat=channel_layouts=stereo[s];[s][m]amix=inputs=2:duration=first:normalize=0[a]" if var else m.replace("[m]", "[a]")
    gecici = mp4[:-4] + "_muzik.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp4, "-stream_loop", "-1", "-i", parca, "-filter_complex", af,
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", f"{sure:.2f}",
                    "-movflags", "+faststart", gecici], check=True)
    os.replace(gecici, mp4)
    dosya = os.path.basename(parca)[3:-4]
    sanatci = next((ad for on, ad in (("alex-morgan", "Alex Morgan"), ("atlasaudio", "AtlasAudio"), ("nastelbom", "Nastelbom"),
                                      ("velariomusic", "VelarioMusic"), ("andriig", "AndriiG")) if dosya.startswith(on)), dosya.split("-")[0])
    open(os.path.join(klasor, "muzik.txt"), "w", encoding="utf-8").write(sanatci)
    print("Müzik:", os.path.basename(parca))


def yayin_dosyalari(il, tarih, durum, merkez_ad, grp, yarin, klasor, mp4):
    """Bot için: kapak/hikâye karesi ve açıklama."""
    kapak = os.path.join(klasor, "reels_kapak.jpg")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "3", "-i", mp4, "-frames:v", "1", "-q:v", "2", kapak], check=True)
    Image.open(kapak).convert("RGB").save(os.path.join(klasor, "hikaye.jpg"), quality=92)
    satir = metinler(il, tarih, durum, merkez_ad, grp, yarin)
    kim = "Yarın" if yarin else "Bugün"
    cap = (f"🌙 {ekle_eki(il)} {kim.lower()} hava nasıl? {tarih.day} {AY_ADI[tarih.month]} {GUN_ADI[tarih.weekday()]}\n\n"
           + "\n".join(satir[1:-1]) + "\n\nHangi ilçedesin? Yorumlara yaz 👇 Takip et, sevdiklerinle paylaş!"
           "\n\nKaynak: Meteoroloji Genel Müdürlüğü (MGM)\n\n#Sivas #sivashava #sivashavadurumu #havadurumu #Sivasta")
    open(os.path.join(klasor, "caption.txt"), "w", encoding="utf-8").write(cap)
    print("Yayın dosyaları hazır:", klasor)


if __name__ == "__main__":
    main()
