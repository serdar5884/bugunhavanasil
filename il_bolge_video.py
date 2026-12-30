"""Ortak sayfaya özel bölge bölge il videosu: Sivas akşam videosunun tasarımı (sivas_yarin_kart.AksamVideo), sayfanın logosuyla.
@kayseri38haber (Serdar, 25 Ara): merkez üstte sabit, harita ilçe gruplarını tek tek gezer, ilçe kartlarında en yüksek/en düşük.
il_ozel.py'nin o sayfa için ürettiği kartlı videonun üstüne yazar; bu video üretilemezse kartlı video olduğu gibi kalır.
  python il_bolge_video.py --il Kayseri --sayfa kayseri38haber --yol yayin/il_ozel/Kayseri/Kayseri_20261225_t4.mp4 [--gun 1] [--veri v.json] [--sessiz] [--kare 20,150]"""
import argparse, datetime, json, multiprocessing, os, shutil, subprocess
from PIL import Image, ImageDraw, ImageFilter
import hava_bot
from hava_bot import font, ikon, HADISE, metni_sigdir
from okul_anim import ease, buyuk
from sivas_yarin_kart import AksamVideo, Efekt, TEMA, AY, GUN, W, H, zemin, altin_rozet, cam_panel, tur_bul

KOK = os.path.dirname(os.path.abspath(__file__)); FPS = 24
# logo_yer: (sol, üst, boy). Küçük logo sol üstte tek başına durur, başlık altında tek satır olur
SAYFA = {"kayseri38haber": dict(il="Kayseri", logo="logolar/kayseri38haber.png"),
         "gastepress": dict(il="Kayseri", logo="logolar/gastepress.png", logo_yer=(50, 146, 80), renk="fume")}  # Serdar, 27 Ara: "Füme kırmızı"; logo kendi gönderilerindeki boyda
# renk: None = özgün lacivert-mavi. zemin (üst, orta, alt), isik (sağ üst, sol alt), harita dolgusu, rozet ve bant (üst, alt, yazı), vurgu (il adı), ikinci (küçük yazı), ad (haritadaki yazı)
RENK = {
    "fume": dict(zemin=((12, 12, 15), (36, 38, 45), (86, 90, 102)), isik=((190, 60, 70), (170, 176, 196)), harita=(206, 212, 224),
                 rozet=((232, 32, 48), (178, 8, 26), (255, 255, 255)), bant=((226, 26, 42), (178, 8, 26), (255, 255, 255)),
                 vurgu=(255, 132, 134), ikinci=(206, 211, 222), ad=(34, 34, 42)),
    "zumrut": dict(zemin=((2, 26, 22), (4, 70, 54), (22, 142, 100)), isik=((110, 200, 160), (60, 230, 160)), harita=(160, 226, 192),
                   rozet=None, bant=((255, 222, 90), (255, 190, 20), (8, 56, 42)), vurgu=(255, 214, 90), ikinci=(186, 240, 212), ad=(6, 52, 40)),
}
GRUP = {"Kayseri": [("Merkez ilçeler", ["Kocasinan", "Melikgazi", "Talas", "Hacılar", "İncesu"]),
                    ("Kuzey ilçeleri", ["Felahiye", "Özvatan", "Sarıoğlan", "Akkışla", "Bünyan"]),
                    ("Doğu ilçeleri", ["Pınarbaşı", "Sarız", "Tomarza"]),
                    ("Güney ilçeleri", ["Develi", "Yeşilhisar", "Yahyalı"])]}
M_ = "__merkez"  # il merkezinin tahmini (ilçe değil)
# Instagram'ın üstteki hesap satırı ~140 px yer kaplar: içerik 150'den başlar
KART_M, PY0, PY1, PY1_GENIS, Y_KART, Y_DUR, Y_BANT = (50, 444, W - 50, 656), 700, 1156, 1420, 1176, 1442, 1506


def renkli_zemin(R):
    from sivas_sayfa_gok import gradyan
    a, b, c = R["zemin"]; alt = gradyan(b, c); y = int(H * .42)
    img = Image.new("RGBA", (W, H)); img.paste(gradyan(a, b).resize((W, y)), (0, 0)); img.paste(alt.resize((W, H - y)), (0, y))
    g = Image.new("RGBA", img.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
    gd.ellipse([620, -380, 1500, 420], fill=R["isik"][0] + (46,)); gd.ellipse([-400, 1350, 700, 2300], fill=R["isik"][1] + (40,))
    img.alpha_composite(g.filter(ImageFilter.GaussianBlur(140)))
    return img


def rozet(img, cx, y, yazi, f, pad, h, R=None):
    if not (R and R["rozet"]): return altin_rozet(img, cx, y, yazi, f, pad=pad, h=h)
    from sivas_sayfa_gok import gradyan
    ust, alt, yz = R["rozet"]; w = int(ImageDraw.Draw(img).textlength(yazi, font=f)) + 2 * pad; k = (cx - w // 2, y, cx + w // 2, y + h)
    g = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(g).rounded_rectangle([k[0], y + 8, k[2], y + h + 8], radius=h // 2, fill=(0, 0, 0, 120))
    img.alpha_composite(g.filter(ImageFilter.GaussianBlur(12)))
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=h // 2, fill=255)
    img.paste(gradyan(ust, alt).resize((w, h)), k[:2], m); ImageDraw.Draw(img).text((cx, y + h // 2), yazi, font=f, fill=yz, anchor="mm")
    return w


class IlBolge(AksamVideo):
    def __init__(self, il, veri, tarih, logo, gun_ad="BUGÜN", kapak=False, logo_yer=None, renk=None):
        self.R = R = RENK.get(renk); self.ikinci = R["ikinci"] if R else (190, 210, 255); self.ad_renk = R["ad"] if R else (20, 34, 80)
        from il_harita import Harita, norm
        self.il, self.veri, self.tarih, self.t, self.grp = il, veri, tarih, tarih.isoformat(), GRUP[il]
        self.m = veri["merkez"][self.t]; self.tur = tur_bul(self.m.get("hadise")); self.efekt = Efekt(self.tur)
        self.h = Harita(json.load(open(os.path.join(KOK, "veri", "ilce_sinirlari", il + ".json"), encoding="utf-8")), MW=2400)
        ad = {norm(a): a for a in veri["ilceler"]}
        self.v = {a: veri["ilceler"].get(ad.get(norm(a)), {}).get(self.t) for _, L in self.grp for a in L}
        img = renkli_zemin(R) if R else zemin()
        if kapak: img = img.crop(self.KAPAK_YER).resize((W, H), Image.LANCZOS)
        d = ImageDraw.Draw(img)
        lx, ly, lb = logo_yer or (794, 148, 236); self.logo_xy = (lx, ly)
        lg = Image.open(os.path.join(KOK, logo)).convert("RGBA").resize((lb, lb), Image.LANCZOS)
        g = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(g).ellipse([lx, ly + lb // 23, lx + lb, ly + lb + lb // 23], fill=(0, 0, 20, 130))
        img.alpha_composite(g.filter(ImageFilter.GaussianBlur(12 if lb > 150 else 6))); img.alpha_composite(lg, (lx, ly)); self.logo = lg; d = ImageDraw.Draw(img)
        from il_harita import ekle_eki
        satir = [(buyuk(ekle_eki(il)) + " HAVA NASIL?", 92, W - 120, 284)] if logo_yer else [(buyuk(ekle_eki(il)), 92, 710, 196), ("HAVA NASIL?", 92, 710, 288)]
        for s, p, gen, y in satir:
            f = metni_sigdir(d, s, "Black", p, gen)
            d.text((63, y + 6), s, font=f, fill=(0, 0, 30), anchor="lm"); d.text((60, y), s, font=f, fill="white", anchor="lm")
        s = f"{gun_ad} • {tarih.day} {buyuk(AY[tarih.month])} {buyuk(GUN[tarih.weekday()])}"
        f = metni_sigdir(d, s, "Black", 44, 640); w = int(d.textlength(s, font=f)) + 72
        rozet(img, 60 + w // 2, 346, s, f, 36, 76, R)
        cam_panel(img, KART_M, r=36, alfa=56); d = ImageDraw.Draw(img)
        ad, self.merkez_tip = HADISE.get(self.m.get("hadise") or "", ("Değişken", "bulut")); y = KART_M[1]
        d.text((280, y + 22), f"{buyuk(il)} MERKEZ", font=font("Black", 34), fill=R["vurgu"] if R else (255, 214, 90))
        fs, fa = font("Black", 112), font("Black", 64); ust, alt = f"{self.m['max']}°", f" / {self.m['min']}°"
        sx = W - 80 - d.textlength(ust, font=fs) - d.textlength(alt, font=fa)
        d.text((280, y + 66), ad, font=metni_sigdir(d, ad, "ExtraBold", 44, min(440, sx - 300)), fill="white")
        d.text((sx, y + 44), ust, font=fs, fill="white"); d.text((sx + d.textlength(ust, font=fs), y + 86), alt, font=fa, fill=self.ikinci)
        d.text((280, y + 134), "en yüksek / en düşük", font=font("Bold", 30), fill=self.ikinci)
        kat = Image.new("RGBA", img.size, (0, 0, 0, 0)); kd = ImageDraw.Draw(kat); fd = font("ExtraBold", 32)
        dt = "Durdurmak için ekrana basılı tut"; dw = int(kd.textlength(dt, font=fd)) + 110
        kd.rounded_rectangle([W // 2 - dw // 2, Y_DUR, W // 2 + dw // 2, Y_DUR + 50], radius=25, fill=(255, 255, 255, 36), outline=(255, 255, 255, 120), width=2)
        bx = W // 2 - dw // 2 + 40
        for a, b in ((-10, -3), (3, 10)): kd.rectangle([bx + a, Y_DUR + 14, bx + b, Y_DUR + 36], fill="white")
        kd.text((W // 2 + 22, Y_DUR + 25), dt, font=fd, fill="white", anchor="mm")
        kd.text((W // 2, 1652), "Kaynak: MGM • Harita © OpenStreetMap katkıda bulunanlar", font=font("Regular", 26), fill=(255, 255, 255, 170), anchor="mm")
        img.alpha_composite(kat)
        import sivas_sayfa_gok as sg  # altın takip/paylaş bandı
        x0, y0, x1, y1 = 52, Y_BANT, W - 52, Y_BANT + 118
        g = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(g).rounded_rectangle([x0, y0 + 8, x1, y1 + 8], radius=30, fill=(0, 0, 20, 120))
        img.alpha_composite(g.filter(ImageFilter.GaussianBlur(10)))
        bn = (R and R["bant"]) or ((255, 222, 90), (255, 190, 20), (20, 40, 100)); bt = sg.gradyan(*bn[:2]).crop((0, 0, x1 - x0, y1 - y0)); m = Image.new("L", bt.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, bt.width - 1, bt.height - 1], radius=30, fill=255); img.paste(bt, (x0, y0), m)
        d = ImageDraw.Draw(img); bx, by, L = 112, (y0 + y1) / 2, bn[2]
        d.pieslice([bx - 32, by - 40, bx + 32, by + 30], 180, 360, fill=L); d.rectangle([bx - 32, by - 6, bx + 32, by + 18], fill=L)
        d.polygon([(bx - 40, by + 18), (bx + 40, by + 18), (bx + 32, by + 6), (bx - 32, by + 6)], fill=L)
        d.ellipse([bx - 9, by + 18, bx + 9, by + 34], fill=L); d.ellipse([bx - 6, by - 50, bx + 6, by - 38], fill=L)
        s = "Takip edip bildirimleri açarak destek ol!"
        d.text((176, y0 + 16), s, font=metni_sigdir(d, s, "Black", 40, x1 - 200), fill=L)
        d.text((176, y0 + 66), "Sevdiklerinle paylaş • @bugun.hava.nasil", font=font("Bold", 34), fill=L)
        self.arka = img
        self.hr = {None: self._harita(None), **{g: self._harita(set(a)) for g, a in self.grp}}

    def _harita(self, vurgu):
        if not self.R: return super()._harita(vurgu)
        eski = TEMA[self.tur]
        try:
            TEMA[self.tur] = (*eski[:2], self.R["harita"], *eski[3:]); return super()._harita(vurgu)
        finally: TEMA[self.tur] = eski

    def kapak(self, yol):
        if not self.R: return super().kapak(yol)
        x0, y0, x1, y1 = self.KAPAK_YER; out = renkli_zemin(self.R)
        out.paste(self.kare(9.0, self.plan([1.0, 10.0]), efekt=False).resize((x1 - x0, y1 - y0), Image.LANCZOS), (x0, y0))
        ef = Image.new("RGBA", out.size, (0, 0, 0, 0)); self.efekt.ciz(ef, 9.0); ef.putalpha(ef.getchannel("A").point(lambda a: int(a * .4)))
        out.alpha_composite(ef); out.convert("RGB").save(yol, quality=93)

    def plan(self, sureler):
        """sureler: [giriş, merkez, grup1, ..., kapanış] sn; girişte, merkezde ve kapanışta ilin tamamı görünür"""
        out, t = [], 0.0
        for (g, a), s in zip([(None, None)] * 2 + self.grp + [(None, None)], sureler):
            if out and g is None and out[-1][2] is None: out[-1] = (out[-1][0], t + s, None, None)
            else: out.append((t, t + s, g, a))
            t += s
        return out

    def kare(self, t, plan, efekt=True):
        i = max(j for j, p in enumerate(plan) if p[0] <= t + 1e-6); b, _, g, adlar = plan[i]; once = plan[i - 1] if i else plan[i]
        a = ease(min(1, (t - b) / .8)); cam = tuple(o + (q - o) * a for o, q in zip(self.kamera(once[3], .16), self.kamera(adlar, .16)))
        yuk = lambda g_: PY1 if g_ else PY1_GENIS  # ilçe kartı olmayan bölümlerde harita büyük durur
        x0, y0, x1, y1 = 50, PY0, W - 50, round(yuk(once[2]) + (yuk(g) - yuk(once[2])) * a)
        hava_bot.FAZ = (t / 3.0) % 1.0
        img = self.arka.copy(); cam_panel(img, (x0, y0, x1, y1), r=40, alfa=40)
        ikon(ImageDraw.Draw(img), self.merkez_tip, 165, KART_M[1] + 108, 165)
        pw, ph = x1 - x0 - 24, y1 - y0 - 24; cx, cy, cw, ch = cam; oran = pw / ph
        if cw / ch < oran: cw = ch * oran
        else: ch = cw / oran
        kutu = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
        hrt = self.hr[g].crop(tuple(int(v) for v in kutu)).resize((pw, ph), Image.BILINEAR)
        mk = Image.new("L", (pw, ph), 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, pw - 1, ph - 1], radius=30, fill=255)
        img.paste(hrt, (x0 + 12, y0 + 12), Image.composite(hrt.getchannel("A"), Image.new("L", (pw, ph), 0), mk))
        s = pw / cw; P = lambda q: (x0 + 12 + (q[0] - kutu[0]) * s, y0 + 12 + (q[1] - kutu[1]) * s)
        if g:
            self._adlar(img, g, adlar, P, t - b)
            rozet(img, W // 2, y0 - 32, buyuk(g), font("Black", 32), 30, 60, self.R)
            kol, kw, kh = 3, (W - 100 - 28) // 3, 122
            for k, ad in enumerate(adlar):
                gec = max(0.0, min(1.0, (t - b - .6 - .35 * k) / .3)); v = self.v.get(ad)
                if gec <= 0 or not v: continue
                sat = adlar[k // kol * kol:][:kol]; kay = (W - 100 - len(sat) * kw - (len(sat) - 1) * 14) // 2  # yarım satır ortalanır
                cx_ = 50 + kay + (k % kol) * (kw + 14); cy_ = Y_KART + (k // kol) * (kh + 10) + int(20 * (1 - gec))
                if len(adlar) <= 3: cy_ += 60
                cam_panel(img, (cx_, cy_, cx_ + kw, cy_ + kh), r=26, alfa=int(60 * gec)); d = ImageDraw.Draw(img)
                ikon(d, HADISE.get(v.get("hadise") or "", ("", "bulut"))[1], cx_ + 46, cy_ + kh // 2, 70); d = ImageDraw.Draw(img)
                d.text((cx_ + 90, cy_ + 12), ad, font=metni_sigdir(d, ad, "Black", 32, kw - 100), fill="white")
                fu, u = font("Black", 50), f"{v['max']}°"; d.text((cx_ + 90, cy_ + 48), u, font=fu, fill="white")
                d.text((cx_ + 92 + d.textlength(u, font=fu), cy_ + 66), f"/ {v['min']}°", font=font("Black", 32), fill=self.ikinci)
        else:
            yer = [(v, *P(self.h.merkez[ad])) for ad, v in self.v.items() if v]
            yer = [q for q in yer if x0 + 30 < q[1] < x1 - 30 and y0 + 30 < q[2] < y1 - 30]
            for v, x, y in yer: ikon(ImageDraw.Draw(img), HADISE.get(v.get("hadise") or "", ("", "bulut"))[1], x, y - 14, 48)
            d = ImageDraw.Draw(img)
            for v, x, y in yer: d.text((x, y + 20), f"{v['max']}°", font=font("Black", 26), fill=self.ad_renk, anchor="mm", stroke_width=4, stroke_fill="white")
        if efekt: self.efekt.ciz(img, t); img.alpha_composite(self.logo, self.logo_xy)  # kar/yağmur logonun üstünden geçmesin
        hava_bot.FAZ = None
        return img.convert("RGB")

    def _adlar(self, img, g, adlar, P, gecen, sz=78):
        """İkonlar ve ilçe adları; ad ikonun altında/üstünde/yanında, başka ikon ve adlarla en az çakışan yerde"""
        import itertools
        f = font("Black", 28); d = ImageDraw.Draw(img)
        var = [(ad, self.v[ad], *P(self.h.merkez[ad])) for ad in adlar if self.v.get(ad)]
        def yerler(ad, x, y):
            w, h, ym = d.textlength(ad, font=f) / 2 + 5, 19, y - sz * .33
            return [(cx - w, cy - h, cx + w, cy + h) for cx, cy in ((x, y + 30), (x, y - sz * .8 - 18), (x + sz * .52 + w, ym), (x - sz * .46 - w, ym))]
        ort = lambda p, q: max(0, min(p[2], q[2]) - max(p[0], q[0])) * max(0, min(p[3], q[3]) - max(p[1], q[1]))
        aday = [yerler(ad, x, y) for ad, _, x, y in var]
        if not hasattr(self, "_yer"): self._yer = {}
        if g not in self._yer:  # kameranın duracağı görünüme göre bir kez seçilir; adlar video boyunca yer değiştirmez
            cx, cy, cw, ch = self.kamera(adlar, .16); X0, Y0, X1, Y1 = 50, PY0, W - 50, PY1; s = min((X1 - X0 - 24) / cw, (Y1 - Y0 - 24) / ch)
            Q = lambda q: ((X0 + X1) / 2 + (q[0] - cx) * s, (Y0 + Y1) / 2 + (q[1] - cy) * s)
            son = [(ad, *Q(self.h.merkez[ad])) for ad, *_ in var]; ik = [(x - sz * .44, y - sz * .8, x + sz * .5, y + sz * .14) for _, x, y in son]
            sad = [yerler(*q) for q in son]
            def ceza(sec):
                q = [sad[i][j] for i, j in enumerate(sec)]
                return (sum((0, 60, 90, 90)[j] for j in sec) + sum(ort(m, n) for m in q for n in ik) + sum(ort(m, n) for m, n in itertools.combinations(q, 2))
                        + sum(9999 for m in q if m[0] < X0 + 14 or m[2] > X1 - 14 or m[1] < Y0 + 34 or m[3] > Y1 - 14))
            self._yer[g] = min(itertools.product(range(4), repeat=len(var)), key=ceza)
        gec = [max(0.0, min(1.0, (gecen - .8 - .35 * adlar.index(ad)) / .3)) for ad, *_ in var]
        for (_, v, x, y), k in zip(var, gec):
            if k > 0: s_ = int(sz * (.6 + .4 * k)); ikon(ImageDraw.Draw(img), HADISE.get(v.get("hadise") or "", ("", "bulut"))[1], x, y - s_ * .35, s_)
        d = ImageDraw.Draw(img)
        for (ad, *_), ye, j, k in zip(var, aday, self._yer[g], gec):
            if k > 0: q = ye[j]; d.text(((q[0] + q[2]) / 2, (q[1] + q[3]) / 2), ad, font=f, fill=self.ad_renk, anchor="mm", stroke_width=4, stroke_fill="white")

    def video(self, yol, sureler):
        global _AV, _PL
        _AV, _PL = self, self.plan(sureler); n = int(sum(sureler) * FPS)
        p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                              "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "veryfast", "-movflags", "+faststart", yol], stdin=subprocess.PIPE)
        with multiprocessing.get_context("fork").Pool(min(4, os.cpu_count() or 1)) as hv:
            for b in hv.imap(_kare_bayt, range(n), chunksize=4): p.stdin.write(b)
        p.stdin.close()
        if p.wait(): raise RuntimeError("video yazılamadı")


def _kare_bayt(k): return _AV.kare(k / FPS, _PL).tobytes()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--il", required=True); ap.add_argument("--sayfa", required=True); ap.add_argument("--yol", required=True)
    ap.add_argument("--gun", type=int, default=1); ap.add_argument("--veri"); ap.add_argument("--sessiz", action="store_true"); ap.add_argument("--kare"); ap.add_argument("--renk")
    a = ap.parse_args()
    import bolge_bot as bb, il_harita as ih
    from ses import okunur, karsilama, takip_sozu
    tarih = datetime.datetime.now(ih.TR).date() + datetime.timedelta(days=a.gun - 1); logo, yer = SAYFA[a.sayfa]["logo"], SAYFA[a.sayfa].get("logo_yer"); renk = a.renk or SAYFA[a.sayfa].get("renk")
    if a.veri: iv = json.load(open(a.veri, encoding="utf-8")); tarih = datetime.date.fromisoformat(iv.get("tarih") or tarih.isoformat())
    else:
        from il_ozel import veri_cek
        m, ilc = veri_cek(a.il); iv = {"merkez": m, "ilceler": ilc}
    gun_ad = {1: "BUGÜN", 2: "YARIN"}[a.gun]; av = IlBolge(a.il, iv, tarih, logo, gun_ad, logo_yer=yer, renk=renk); grp = av.grp
    eksik = [x for x, v in av.v.items() if not v]
    if eksik: raise SystemExit(f"tahmini olmayan ilçe: {eksik}")
    durum = {x: dict(v, kat=ih.kategori(v.get("hadise"))) for x, v in {M_: av.m, **av.v}.items()}
    mt = [okunur(x) for x in ih.metinler(a.il, tarih, durum, M_, grp, a.gun == 2)]
    mt[0] = karsilama(a.sayfa) + mt[0]
    mt[-1] = mt[-1] + takip_sozu(a.sayfa)
    for x in mt: print("Ses:", x)
    if a.kare:
        pl = av.plan([4.2, 4.0] + [5.0] * len(grp) + [4.0])
        IlBolge(a.il, iv, tarih, logo, gun_ad, kapak=True, logo_yer=yer, renk=renk).kapak(a.yol[:-4] + "_kapak.jpg")
        for t in a.kare.split(","): av.kare(float(t), pl).save(f"{a.yol[:-4]}_{t}.jpg", quality=92)
        return
    os.makedirs(os.path.dirname(a.yol) or ".", exist_ok=True); kok = a.yol[:-4]; gec = kok + "_bolge.mp4"
    tmp = kok + "_sesler"; os.makedirs(tmp, exist_ok=True)
    sur, sesler = (None, []) if a.sessiz else bb.seslendir_ve_sureler(mt, tmp)
    if not a.sessiz and not (sur and all(sesler)): raise SystemExit("seslendirme yapılamadı")
    if sur:
        s = [x[1] for x in sesler]
        sur = (max(3.4, .4 + s[0] + .4), [max(3.0, .4 + s[1] + .4)] + [max(.6 + .35 * len(g[1]) + 2, .4 + x + .5) for g, x in zip(grp, s[2:-1])], max(3.6, .4 + s[-1] + .8))
    sl = [sur[0], *sur[1], sur[2]] if sur else [3.4, 3.0] + [4.5] * len(grp) + [3.6]
    av.video(gec, sl)
    if sur: bb.sesi_ekle(gec, sur, sesler)
    IlBolge(a.il, iv, tarih, logo, gun_ad, kapak=True, logo_yer=yer, renk=renk).kapak(kok + "_kapak_yeni.jpg")
    if sur: shutil.copy(gec, kok + "_konusma_yeni.mp4")
    ih.muzik_ekle(gec, tmp, tarih, sesli=bool(sur))
    # hepsi hazır: kartlı videonun yerine geç
    if sur: os.replace(kok + "_konusma_yeni.mp4", kok + "_konusma.mp4")
    os.replace(kok + "_kapak_yeni.jpg", kok + "_kapak.jpg"); os.replace(gec, a.yol); shutil.rmtree(tmp, ignore_errors=True)
    if os.path.exists(kok + ".txt"):  # açıklama kartlı videoya göre yazılmıştı (merkezde yarın da vardı); bu videoda yalnız o gün var
        c = open(kok + ".txt", encoding="utf-8").read()
        open(kok + ".txt", "w", encoding="utf-8").write(c.replace("Merkezde bugün ve yarın, tüm ilçelerde bugün 👇", f"Merkez ve {len(av.v)} ilçe, bölge bölge 👇").replace("Merkezde yarın ve öbür gün, tüm ilçelerde yarın 👇", f"Merkez ve {len(av.v)} ilçe, bölge bölge 👇"))
    print(f"Bölge videosu hazır ({sum(sl):.1f} sn):", a.yol)


if __name__ == "__main__":
    main()
