"""@bugun.hava.nasil akşam 20:13 bölge videosu - koyu tasarım (Sivas akşam tasarımının Türkiye hali, 21 Ara örnek):
koyu lacivert->mavi zemin, altın hesap rozeti, büyük başlık, büyük altın "YARIN • tarih gün" rozeti,
üstte sabit "TÜRKİYE GENELİ" özet kartı (kaç ilde kar/yağmur, en soğuk / en sıcak il),
cam panelde gerçek sınırlı Türkiye haritası; 7 bölgeye sırayla yakınlaşır, bölgenin illeri altta tek tek
kartlarda (ikon + en yüksek / en düşük) gelir; ikonlarda kar/yağmur hareketli, ekranda bölgenin havasına göre kar/yağmur.
Kullanım (örnek): python bolge_koyu.py veri.json tarih cikti.mp4 [--kare kareler.jpg] [--kar]"""
import sys, os, json, math, datetime, subprocess
from PIL import Image, ImageDraw, ImageFilter
import hava_bot
from hava_bot import font, ikon, HADISE, metni_sigdir, BOLGELER
import bolge_bot as bb
from sivas_yarin_kart import zemin, altin_rozet, cam_panel, Efekt, AY, GUN, W, H
from okul_anim import ease

HESAP = "@bugun.hava.nasil"
BASLIK = "BUGÜN HAVA NASIL?"
OZET = (50, 400, W - 50, 622)          # sabit Türkiye geneli kartı
PANEL = (50, 652, W - 50, 1112)        # harita paneli
KART_Y, KOL, KW, KH, ARA = 1132, 4, (W - 100 - 3 * 12) // 4, 96, 12
Y_DUR, Y_BANT = 1460, 1524
DOLGU = (150, 205, 245)
KAR_TIP, KARMA_TIP, YAG_TIP = ("kar",), ("karla_yagmur",), ("yagmur", "firtina")  # karla karışık yağmur ayrı sayılır (Serdar, 27 Ara 2026)


def tip(v):
    return HADISE.get((v or {}).get("hadise") or "", ("", "bulut"))[1]


def sahne_turu(veri, iller):
    t = [tip(veri.get(i)) for i in iller if veri.get(i)]
    if not t: return "gunes"
    k = sum(x in KAR_TIP for x in t) / len(t); y = sum(x in YAG_TIP + KARMA_TIP for x in t) / len(t)
    if k >= .25: return "kar"
    if y >= .25 or k + y >= .35: return "yagmur"
    return "gunes"


def bolge_adi(b):
    return (b + (" BÖLGESİ" if "Anadolu" not in b else "")).upper().replace("I", "I")


class KoyuBolgeVideo:
    def __init__(self, veri, tarih, yarin=True):
        self.v, self.tarih = veri, tarih
        self.bol = list(BOLGELER); self.yarin = yarin
        tum = [i for b in self.bol for i in BOLGELER[b]]
        say = lambda tips: sum(1 for i in tum if tip(veri.get(i)) in tips)
        n_kar, n_karma, n_yag = say(KAR_TIP), say(KARMA_TIP), say(YAG_TIP)
        sic = [(veri[i]["max"], veri[i]["min"], i) for i in tum if veri.get(i) and veri[i].get("max") is not None]
        soguk = min(sic, key=lambda x: x[1]); sicak = max(sic, key=lambda x: x[0])
        self.efekt = {k: Efekt(k) for k in ("kar", "yagmur", "gunes")}
        self.tur = {None: sahne_turu(veri, tum), **{b: sahne_turu(veri, BOLGELER[b]) for b in self.bol}}
        # baskın ikon (özet kartı)
        if n_kar >= 8: self.ozet_tip = "kar"
        elif n_yag + n_karma + n_kar >= 15: self.ozet_tip = "yagmur"
        else:
            sayim = {}
            for i in tum: sayim[tip(veri.get(i))] = sayim.get(tip(veri.get(i)), 0) + 1
            self.ozet_tip = max(sayim, key=sayim.get)
        parca = [f"{n} ilde {ad}" for n, ad in ((n_kar, "kar"), (n_karma, "karla karışık"), (n_yag, "yağmur")) if n]
        self.ozet_metin = (", ".join(parca) if parca else "Yağış beklenmiyor")
        self.ozet_metin = self.ozet_metin[0].upper() + self.ozet_metin[1:]

        img = zemin(); d = ImageDraw.Draw(img); f = font("ExtraBold", 32)
        w = int(d.textlength(HESAP, font=f)) + 66
        altin_rozet(img, 70 + w // 2, 120, HESAP, f, pad=33, h=64)
        fb = metni_sigdir(d, BASLIK, "Black", 92, W - 120)
        d.text((W // 2 + 3, 240), BASLIK, font=fb, fill=(0, 0, 30), anchor="mm")
        d.text((W // 2, 235), BASLIK, font=fb, fill="white", anchor="mm")
        altin_rozet(img, W // 2, 288, f"{'YARIN' if yarin else 'BUGÜN'} • {tarih.day} {AY[tarih.month].upper()} {GUN[tarih.weekday()].upper()}",
                    font("Black", 50), pad=44, h=88)
        # Türkiye geneli kartı
        cam_panel(img, OZET, r=36, alfa=56); d = ImageDraw.Draw(img)
        d.text((290, 424), "TÜRKİYE GENELİ", font=font("Black", 34), fill=(255, 214, 90))
        d.text((290, 468), self.ozet_metin, font=metni_sigdir(d, self.ozet_metin, "Black", 54, W - 360), fill="white")
        kat = Image.new("RGBA", img.size, (0, 0, 0, 0)); kd = ImageDraw.Draw(kat)
        hap = (("EN SOĞUK", soguk[2], soguk[1]), ("EN SICAK", sicak[2], sicak[0]))
        for bo in range(27, 17, -1):  # iki hap kartın içine sığsın
            fp, fd = font("ExtraBold", bo), font("Black", bo + 3)
            top = sum(kd.textlength(f"{e} ", font=fp) + kd.textlength(f"{i} {x}°", font=fd) + 32 for e, i, x in hap) + 12
            if top <= OZET[2] - 24 - 290: break
        x = 290
        for etk, il, der, renk in (("EN SOĞUK", soguk[2], soguk[1], (120, 190, 255)), ("EN SICAK", sicak[2], sicak[0], (255, 170, 70))):
            t1, t2 = f"{etk} ", f"{il} {der}°"
            pw = kd.textlength(t1, font=fp) + kd.textlength(t2, font=fd) + 32
            kd.rounded_rectangle([x, 552, x + pw, 600], radius=24, fill=renk + (60,), outline=renk + (220,), width=2)
            kd.text((x + 18, 576), t1, font=fp, fill=renk, anchor="lm")
            kd.text((x + 18 + kd.textlength(t1, font=fp), 576), t2, font=fd, fill="white", anchor="lm")
            x += pw + 12
        img.alpha_composite(kat)
        cam_panel(img, PANEL, r=40, alfa=40)
        # durdurmak için basılı tut + kaynak
        kat = Image.new("RGBA", img.size, (0, 0, 0, 0)); kd = ImageDraw.Draw(kat); fd = font("ExtraBold", 32)
        dt = "Durdurmak için ekrana basılı tut"; dw = int(kd.textlength(dt, font=fd)) + 110
        kd.rounded_rectangle([W // 2 - dw // 2, Y_DUR, W // 2 + dw // 2, Y_DUR + 50], radius=25, fill=(255, 255, 255, 36), outline=(255, 255, 255, 120), width=2)
        bx = W // 2 - dw // 2 + 40; kd.rectangle([bx - 10, Y_DUR + 14, bx - 3, Y_DUR + 36], fill="white"); kd.rectangle([bx + 3, Y_DUR + 14, bx + 10, Y_DUR + 36], fill="white")
        kd.text((W // 2 + 22, Y_DUR + 25), dt, font=fd, fill="white", anchor="mm")
        kd.text((W // 2, 1676), "Kaynak: MGM", font=font("Regular", 28), fill=(255, 255, 255, 170), anchor="mm")
        img.alpha_composite(kat)
        # takip et / paylaş bandı
        import sivas_sayfa_gok as sg
        x0, y0, x1, y1 = 52, Y_BANT, W - 52, Y_BANT + 118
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
        d.text((176, y0 + 66), f"Sevdiklerinle paylaş • {HESAP}", font=font("Bold", 34), fill=L)
        self.arka = img
        self.hr = {None: self._harita(None), **{b: self._harita(set(BOLGELER[b])) for b in self.bol}}

    def _harita(self, vurgu):
        M = Image.new("RGBA", (bb.MW, bb.MH + 40), (0, 0, 0, 0))
        g = Image.new("RGBA", M.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
        for hs in bb.POLI.values():
            for p in hs: gd.polygon([(x + 18, y + 32) for x, y in p], fill=(5, 10, 40, 170))
        M.alpha_composite(g.filter(ImageFilter.GaussianBlur(20))); d = ImageDraw.Draw(M)
        for a, hs in bb.POLI.items():
            c = DOLGU if (vurgu is None or a in vurgu) else tuple(int(v * .5) for v in DOLGU)
            for p in hs: d.polygon([(x, y + 16) for x, y in p], fill=tuple(int(v * .68) for v in c))
        for a, hs in bb.POLI.items():
            c = DOLGU if (vurgu is None or a in vurgu) else tuple(int(v * .5) for v in DOLGU)
            for p in hs: d.polygon(p, fill=c)
        for hs in bb.POLI.values():
            for p in hs: d.line(p + [p[0]], fill=(255, 255, 255), width=6)
        return M

    def kamera(self, b):
        if b is None: return (bb.MW / 2, bb.MH / 2 + 10, bb.MW * 1.04, bb.MH * 1.08)
        return bb.bolge_kutusu(b, .2)

    def plan(self, sureler):
        out, t = [], 0.0
        for b, s in zip([None] + self.bol + [None], sureler):
            out.append((t, t + s, b)); t += s
        return out

    def kare(self, t, plan, tek_sayfa=False):
        i = max(j for j, p in enumerate(plan) if p[0] <= t); bas, son, b = plan[i]
        hedef = self.kamera(b); once = self.kamera(plan[i - 1][2]) if i else hedef
        a = ease(min(1, (t - bas) / .8)); cx, cy, cw, ch = (o + (q - o) * a for o, q in zip(once, hedef))
        x0, y0, x1, y1 = PANEL; pw, ph = x1 - x0 - 24, y1 - y0 - 24
        if cw / ch < pw / ph: cw = ch * pw / ph
        else: ch = cw * ph / pw
        kutu = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
        harita = self.hr[b].crop(tuple(int(v) for v in kutu)).resize((pw, ph), Image.BILINEAR)
        hava_bot.FAZ = (t / 3.0) % 1.0
        img = self.arka.copy(); d = ImageDraw.Draw(img)
        ikon(d, self.ozet_tip, 170, 512, 175)
        mk = Image.new("L", (pw, ph), 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, pw - 1, ph - 1], radius=30, fill=255)
        img.paste(harita, (x0 + 12, y0 + 12), Image.composite(harita.getchannel("A"), Image.new("L", (pw, ph), 0), mk))
        s = pw / cw; P = lambda q: (x0 + 12 + (q[0] - kutu[0]) * s, y0 + 12 + (q[1] - kutu[1]) * s)
        d = ImageDraw.Draw(img)
        iller = BOLGELER[b] if b else [x for bb_ in self.bol for x in BOLGELER[bb_]]
        sira = {il: k for k, il in enumerate(iller)}; adlar = []
        for il in iller:
            v = self.v.get(il)
            if not v: continue
            x, y = P(bb.MERKEZ[il])
            if not (x0 + 24 < x < x1 - 24 and y0 + 24 < y < y1 - 24): continue
            if b:
                gec = max(0.0, min(1.0, (t - bas - .6 - .12 * sira[il]) / .3))
                if gec <= 0: continue
                sz = int(min(74, 40 + s * 70) * (0.6 + 0.4 * gec))
            else:
                sz = 32
            ikon(d, tip(v), x, y - (sz * .28 if b else 0), sz); d = ImageDraw.Draw(img)
            if b:  # il adı: başka bir adla çakışmıyorsa (sıkışık bölgelerde ad yalnız kartta)
                fa = font("Black", 21); aw = d.textlength(il, font=fa) / 2 + 4; ay = y + sz * .42
                q = (x - aw, ay - 14, x + aw, ay + 14)
                if q[0] > x0 + 14 and q[2] < x1 - 14 and not any(q[0] < z[2] and q[2] > z[0] and q[1] < z[3] and q[3] > z[1] for z in adlar):
                    adlar.append(q)
                    d.text((x, ay), il, font=fa, fill=(20, 34, 80), anchor="mm", stroke_width=4, stroke_fill="white")
        if b:  # bölge rozeti + il kartları (en fazla 12 kart aynı anda; çok ilde iki sayfa)
            altin_rozet(img, W // 2, y0 - 34, bolge_adi(b) + f"  {self.bol.index(b) + 1}/7", font("Black", 32), pad=30, h=60)
            n = len(iller); sayfa = 1 if (n <= 12 or tek_sayfa) else 2; per = math.ceil(n / sayfa)
            kol, kw, kh, ara, olc = (KOL, KW, KH, ARA, 1.0) if n <= 12 else (5, (W - 100 - 4 * 8) // 5, 72, 8, .8) if tek_sayfa else (KOL, KW, KH, ARA, 1.0)
            tt = t - bas; yarim = (son - bas) / sayfa
            sy = min(sayfa - 1, int(tt // yarim)) if sayfa > 1 else 0
            parca = iller[sy * per:(sy + 1) * per]; t0 = sy * yarim
            for k, il in enumerate(parca):
                gec = max(0.0, min(1.0, (tt - t0 - (.6 if sy == 0 else .15) - .12 * k) / .3))
                if sayfa > 1 and sy == 0: gec *= max(0.0, min(1.0, (yarim - tt) / .2))
                if gec <= 0: continue
                v = self.v.get(il)
                if not v: continue
                cx_ = 50 + (k % kol) * (kw + ara); cy_ = KART_Y + (k // kol) * (kh + ara) + int(18 * (1 - gec))
                cam_panel(img, (cx_, cy_, cx_ + kw, cy_ + kh), r=int(24 * olc), alfa=int(60 * gec)); d = ImageDraw.Draw(img)
                ix = int(78 * olc)
                ikon(d, tip(v), cx_ + int(40 * olc), cy_ + kh // 2 + 4, int(62 * olc)); d = ImageDraw.Draw(img)
                d.text((cx_ + ix, cy_ + int(10 * olc)), il, font=metni_sigdir(d, il, "Black", int(25 * olc), kw - ix - 6), fill="white")
                fu = font("Black", int(42 * olc)); u = f"{v['max']}°"
                d.text((cx_ + ix, cy_ + int(40 * olc)), u, font=fu, fill="white")
                d.text((cx_ + ix + 2 + d.textlength(u, font=fu), cy_ + int(54 * olc)), f"/ {v['min']}°", font=font("Black", int(26 * olc)), fill=(190, 210, 255))
            if sayfa > 1:  # sayfa noktaları
                for j in range(sayfa):
                    xx = W // 2 + (j - .5) * 30
                    d.ellipse([xx - 7, 1440 - 7, xx + 7, 1440 + 7], fill=(255, 214, 90) if j == sy else (255, 255, 255, 90))
        else:  # giriş / kapanış yazısı kart alanında
            kat = Image.new("RGBA", img.size, (0, 0, 0, 0)); kd = ImageDraw.Draw(kat)
            al = ease(min(1, (t - bas - .3) / .5))
            if i == 0:
                l1, l2 = ("Yarın" if self.yarin else "Bugün") + " bölge bölge hava", "Her ilin en yüksek / en düşük sıcaklığı"
            else:
                l1, l2 = "Senin ilinde hava nasıl?", "İlini yorumlara yaz, birlikte bakalım!"
            kd.text((W // 2, 1240), l1, font=font("Black", 58), fill=(255, 255, 255, int(255 * al)), anchor="mm")
            kd.text((W // 2, 1320), l2, font=font("Bold", 36), fill=(190, 210, 255, int(255 * al)), anchor="mm")
            img.alpha_composite(kat)
        # ekranda kar / yağmur: sahnenin havası, geçişte yumuşak
        tur = self.tur[b]; tur0 = self.tur[plan[i - 1][2]] if i else tur
        ge = min(1, (t - bas) / .7)
        if tur == tur0 or ge >= 1:
            self.efekt[tur].ciz(img, t)
        else:
            for tr, al in ((tur0, 1 - ge), (tur, ge)):
                kat = Image.new("RGBA", img.size, (0, 0, 0, 0)); self.efekt[tr].ciz(kat, t)
                kat.putalpha(kat.getchannel("A").point(lambda v, al=al: int(v * al))); img.alpha_composite(kat)
        hava_bot.FAZ = None
        return img.convert("RGB")

    def sureler(self, giris=2.5, bolge=4.0, kapanis=2.5):
        return [giris] + [bolge + (2.0 if len(BOLGELER[b]) > 12 else 0) for b in self.bol] + [kapanis]

    def video(self, yol, sureler=None, fps=24, aralik=None, isci=None):
        sureler = sureler or self.sureler(); pl = self.plan(sureler); sure = sum(sureler)
        isci = isci or min(4, os.cpu_count() or 1)
        if aralik is None and isci > 1:  # kareleri çekirdeklere böl, parçaları birleştir
            import multiprocessing as mp, tempfile
            global _VID
            _VID = self; N = int(sure * fps); adim = math.ceil(N / isci); tmp = tempfile.mkdtemp()
            is_ = [(os.path.join(tmp, f"p{j}.mp4"), list(sureler), fps, (j * adim, min(N, (j + 1) * adim))) for j in range(isci)]
            with mp.get_context("fork").Pool(isci) as havuz:
                havuz.map(_parca, is_)
            liste = os.path.join(tmp, "l.txt")
            open(liste, "w").write("".join(f"file '{x[0]}'\n" for x in is_))
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", liste, "-c", "copy",
                            "-movflags", "+faststart", yol], check=True)
            return sure
        n0, n1 = aralik or (0, int(sure * fps))
        p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
                              "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22", "-preset", "veryfast", yol], stdin=subprocess.PIPE)
        for k in range(n0, n1):
            p.stdin.write(self.kare(k / fps, pl).tobytes())
        p.stdin.close(); p.wait()
        return sure

    def karusel(self, klasor, sureler=None):
        """Kaydırmalı gönderi (4:5): giriş + 7 bölge; çok ilde bütün kartlar tek karede (küçük)."""
        sureler = sureler or self.sureler(); pl = self.plan(sureler)
        anlar = [pl[0][1] - .3] + [pl[j][1] - .4 for j in range(1, len(pl) - 1)]
        out = []
        for j, t in enumerate(anlar):
            k = self.kare(t, pl, tek_sayfa=True)
            ic = k.crop((0, 80, W, 1700)); ic = ic.resize((int(W * 1350 / ic.height), 1350), Image.LANCZOS)
            z = k.resize((1080, 1920)).crop((0, 285, 1080, 1635)).filter(ImageFilter.GaussianBlur(18))
            z.paste(ic, ((1080 - ic.width) // 2, 0)); f = os.path.join(klasor, f"{j + 1:02d}.jpg"); z.save(f, quality=90); out.append(f)
        return out


_VID = None


def _parca(a):
    yol, sureler, fps, aralik = a
    _VID.video(yol, sureler, fps, aralik=aralik)


def ham_veri(kat_gun, sicak, gok):
    """bolge_bot'un kategori/sıcaklık verisinden hadise sözlüğü (demo için)."""
    kod = {"yk": "YKY", "k": "K", "kk": "KKY", "y": "Y"}
    return {il: {"hadise": kod.get(k) or ("A" if gok.get(il) == "g" else "PB"), "max": sicak.get(il, (0, 0))[0],
                 "min": sicak.get(il, (0, 0))[1]} for il, k in kat_gun.items()}


def veri_oku(yol):
    v = json.load(open(yol, encoding="utf-8"))
    if isinstance(v, dict) and all(isinstance(x, list) for x in v.values()):
        return {x["il"]: x for xs in v.values() for x in xs}
    return v


def kara_cevir(v):
    """Örnek için: soğuk illerde kar, ılık yerlerde karla karışık / yağmur, sıcaklıklar 7 derece düşük."""
    out = {}
    for il, x in v.items():
        y = dict(x); y["max"] = x["max"] - 7; y["min"] = x["min"] - 7
        y["hadise"] = "YKY" if y["max"] <= 0 else "K" if y["max"] <= 5 else "KKY" if y["max"] <= 8 else "Y"
        out[il] = y
    return out
