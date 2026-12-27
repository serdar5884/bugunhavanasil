"""Yılbaşı hava haberi (27 Ara 2026, tek seferlik): kırmızı siyah haber tasarımı, ortada gün gün renk değiştiren Türkiye haritası.
Kullanım: python yilbasi_video.py KLASOR CIKTI.mp4 [--kare t1,t2 ONIZLEME_KLASORU]   (KLASOR: veri.json, ses.json, s*_*.mp3)"""
import json, math, os, random, re, subprocess, sys
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFilter
import bolge_bot as bb, son_dakika as sd, yumusak_zemin
from haber_kirmizi import Haber, X0, X1, UST, LOGO_W, SARI, KART, KOK, W, H
from hava_bot import font, metni_sigdir, yorum_cagrisi, destek_bandi
from tasarim import cam_kart, ikon3d
from yilbasi_metin import hazirla, GUN

FPS = 30
PANEL = (84, 730, 996, 1142); PW, PH = PANEL[2] - PANEL[0], PANEL[3] - PANEL[1]
RENK = {"kar": (236, 244, 255), "karma": (172, 154, 248), "yagmur": (44, 128, 240), "kuru": (186, 142, 112), None: (92, 32, 40)}
AD = {"kar": "Kar", "karma": "Karla karışık", "yagmur": "Yağmur", "kuru": "Yağışsız"}
CIP = ["27 Paz", "28 Pzt", "29 Sal", "30 Çar", "31 Per"]
ease = lambda p: (lambda q: q * q * (3 - 2 * q))(max(0., min(1., p)))
kar_ = lambda a, b, p: tuple(int(x + (y - x) * p) for x, y in zip(a, b))
KX = {i: bb.MERKEZ[i] for i in bb.MERKEZ}


class Video:
    def __init__(self, klasor):
        self.k = klasor; v = json.load(open(os.path.join(klasor, "veri.json"), encoding="utf-8")); self.S, self.G, self.say = hazirla(v)
        p = os.path.join(klasor, "ses.json"); ses = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
        t = .35; self.ses = []
        for i, s in enumerate(self.S):
            s["t0"] = 0 if i == 0 else t - .22; s["cum"] = []
            for j, c in enumerate(s["cumle"]):
                m, sure = ses.get(f"{i}_{j}", (c, len(c) / 14.5)); assert m == c, "ses metinle aynı değil"
                s["cum"].append((t, sure)); self.ses.append((os.path.join(klasor, f"s{i}_{j}.mp3"), t)); t += sure + .22
            t += .28
        self.toplam = t + .7
        for i, s in enumerate(self.S): s["t1"] = self.S[i + 1]["t0"] if i + 1 < len(self.S) else self.toplam + 1
        for s in self.S: self.sabit(s)
        r = random.Random(5); self.bos = Image.new("RGBa", (W, H))
        k = self.S[0]["kat"]; self.kalan = Image.new("RGBA", (W, H))  # sahne değişirken sabit duran parçalar
        for b in ((X1 - LOGO_W, UST + 140, X1, UST + 140 + LOGO_W), (60, 725, 1020, 1198), (60, 1445, 1020, 1660)): self.kalan.paste(k.crop(b), b[:2])
        d = ImageDraw.Draw(self.kalan); cam_kart(self.kalan, (X0, 1204, X1, 1438), 24, renk=KART, opak=232); self.duran = self.kalan
        self.tane = [(r.random(), r.random(), r.uniform(5, 10), r.uniform(38, 70), r.random()) for _ in range(150)]
        self.damla = [(r.random(), r.random(), r.uniform(12, 22), r.uniform(230, 330)) for _ in range(170)]
        self.maske = Image.new("L", (PW, PH)); ImageDraw.Draw(self.maske).rounded_rectangle([3, 3, PW - 4, PH - 4], radius=24, fill=255)

    # --- sahnenin hareketsiz katı
    def sabit(self, s):
        kat = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(kat); sag = X1 - LOGO_W - 24
        logo = Image.open(os.path.join(KOK, "logolar", "bugun.hava.nasil.png")).convert("RGBA").resize((LOGO_W, LOGO_W), Image.LANCZOS); kat.alpha_composite(logo, (X1 - LOGO_W, UST + 140))
        for metin, renk, enb, alt in ((s["baslik"][0], (255, 255, 255, 255), 92, 470), (s["baslik"][1], SARI + (255,), 122, 582)):
            boy = enb
            while Haber._en(metin, boy) > sag - X0: boy -= 2
            yz, P = sd.egik_yazi(metin, "ExtraBold", boy, renk); f = font("ExtraBold", boy); a, b = d.textbbox((0, 0), "H", font=f), d.textbbox((0, 0), metin, font=f)
            kat.alpha_composite(yz, (X0 - P, int(alt - P - (a[3] - b[1]))))  # H harfinin tabanı alt çizgisinde
        sh, y = 54, 602
        def serit(dd, S, k):
            for q in range(3): dd.polygon(S(sd._egik(q * 22, 0, q * 22 + 13, sh)), fill=(240, 20, 34, 255))
            dd.polygon(S(sd._egik(70, 0, sag - X0 - 10, sh)), fill=((196, 140, 0) if s.get("sari") else sd.KOYU) + (240,)); dd.line(S([(70, sh - 1), (sag - X0 - 10, sh - 1)]), fill=(240, 20, 34, 255), width=3 * k)
        kat.alpha_composite(sd._katla(sag - X0 + 12, sh + 2, serit), (X0, y)); st, _ = sd.egik_yazi(s["serit"], "ExtraBold", 38, (255,) * 4, en=sag - X0 - 110, golge=None)
        kat.alpha_composite(st, (int(X0 + 70 + (sag - X0 - 70 - st.width) / 2), int(y + (sh - st.height) / 2)))
        w = (X1 - X0 - 40) / 5  # gün şeridi
        for i, c in enumerate(CIP):
            x = X0 + i * (w + 10); on = s["gun"] == GUN[i]
            d.rounded_rectangle([x, 668, x + w, 718], radius=14, fill=SARI + (255,) if on else (16, 8, 10, 215), outline=SARI + (255,) if on or (s["gun"] is None and i == 4) else (255, 255, 255, 70), width=3 if on or i == 4 and s["gun"] is None else 2)
            d.text((x + w / 2, 692), c, font=font("ExtraBold", 31), fill=(24, 6, 8) if on else SARI if s["gun"] is None and i == 4 else (255, 255, 255), anchor="mm")
        cam_kart(kat, PANEL, 26, renk=((30, 10, 14), (12, 6, 8)), opak=205)
        d.rounded_rectangle([X0 - 12, 1150, X1 + 12, 1196], radius=14, fill=(14, 6, 9, 200))
        cam_kart(kat, (X0, 1204, X1, 1438), 24, renk=KART, opak=232); d = ImageDraw.Draw(kat); d.rounded_rectangle([X0 + 16, 1222, X0 + 25, 1420], radius=4, fill=SARI)
        for fs in range(54, 28, -1):
            fo = font("Bold", fs); lh = int(fs * 1.32); yer = Haber._diz(d, s["cumle"], fo, X1 - X0 - 74, lh); th = yer[-1][-1][2] + lh
            if th <= 210: break
        s["fo"], s["lh"] = fo, lh; ty = 1204 + (234 - th) / 2; s["yer"] = [[(k, X0 + 46 + x, ty + yy, w_) for k, x, yy, w_ in c] for c in yer]
        for c in s["yer"]:
            for k, x, yy, _ in c:
                on = any(re.split(r"['’]", k.strip(",.!()?:"))[0] == v for v in s["vurgu"]); d.text((x, yy), k, font=fo, fill=SARI if on else "white")
        yorum_cagrisi(d, X0 + 20, 1450, X1 - 20, 1502)
        d.text((X0, 1618), "Kaynak: MGM il merkezi tahmini, 27 Aralık · Tahmin değişebilir", font=font("SemiBold", 25), fill=(255, 255, 255, 220)); s["kat"] = kat

    # --- harita
    def kutu(self, ad, s):
        if ad == "tr": x0, y0, x1, y1 = 60, 60, bb.MW - 60, bb.MH - 30
        else:
            l = s["ad"]; xs = [KX[i][0] for i in l]; ys = [KX[i][1] for i in l]; p = 420 if ad == "sari" else 200
            x0, x1, y0, y1 = min(xs) - p, max(xs) + p, min(ys) - p * .75, max(ys) + p * .6
            if ad == "sari": y0 = min(y0, 700)
        cx, cy, w = (x0 + x1) / 2, (y0 + y1) / 2, max(x1 - x0, (y1 - y0) * PW / PH) * 1.02
        if ad != "tr":  # denizin ötesindeki boşluk görünmesin
            cx = min(cx, bb.MW - 60 - w / 2 + 60) if ad != "sari" else max(cx, w / 2 + 40)
            cx = min(cx, max(x for il in bb.POLI for q in bb.POLI[il] for x, _ in q) + 90 - w / 2)
        return cx, cy, w

    def kamera(self, i, t):
        """Harita penceresi: sahnenin ikinci cümlesinde yakınlaşır (tek cümlede hemen)"""
        kf = [(0, self.kutu("tr", self.S[0]))]
        for j, s in enumerate(self.S[:i + 1]):
            if s["kam"] == "tr" or s["kam"] == "dogu": kf.append((s["t0"], self.kutu(s["kam"], s)))
            else: kf += [(s["t0"], self.kutu("tr", s)), (s["cum"][1][0] - .35, self.kutu(s["kam"], s))]
        c = kf[0][1]
        for a, b in zip(kf, kf[1:]):
            if t >= b[0]: q = ease((t - b[0]) / .95); c = tuple(u + (v - u) * q for u, v in zip(a[1], b[1]))
        return c

    def tur(self, i, il): g = self.S[i]["gun"]; return self.G[g][il]["tur"] if g else None

    def harita(self, i, t):
        s = self.S[i]; cx, cy, w = self.kamera(i, t); SS = 2; o = PW * SS / w; x0, y0 = cx - w / 2, cy - w * PH / PW / 2
        im = Image.new("RGBA", (PW * SS, PH * SS), (26, 8, 12, 0)); d = ImageDraw.Draw(im); m = {k: Image.new("L", im.size) for k in ("kar", "yagmur")}; md = {k: ImageDraw.Draw(x) for k, x in m.items()}
        P = lambda q, dy=0: [((x - x0) * o, (y - y0) * o + dy) for x, y in q]; dt = t - s["t0"]; renk = {}; ap = {}
        for il in bb.POLI:
            b = self.tur(i, il); a = self.tur(i - 1, il) if i else b
            sira = 1 - KX[il][0] / bb.MW if s["sahne"] == "karli" else KX[il][0] / bb.MW  # kar doğudan, yağmur batıdan yayılır
            p = ease((dt - .15 - .75 * sira) / .35); c = kar_(RENK[a], RENK[b], p)
            if a != b: c = kar_(c, (255, 236, 150), math.sin(math.pi * p) * .75)
            if s.get("son"):  # kapanış: haritada gezen ışık
                c = kar_(c, SARI, .55 * max(0, 1 - abs(((dt * .42) % 1.35) - .15 - KX[il][0] / bb.MW) / .12))
            renk[il] = c; ap[il] = (a, b, p)
        for il, hs in bb.POLI.items():
            for q in hs: d.polygon(P(q, 11 * SS), fill=kar_(renk[il], (0, 0, 0), .55) + (255,))
        for il, hs in bb.POLI.items():
            a, b, p = ap[il]
            for q in hs:
                q = P(q); d.polygon(q, fill=renk[il] + (255,)); d.line(q + q[:1], fill=(28, 8, 12, 255), width=3)
                for k in md:
                    v = (p if b in ((k,) if k == "kar" else (k, "karma")) else 0) + (1 - p if a in ((k,) if k == "kar" else (k, "karma")) else 0)
                    if v > .02 and i: md[k].polygon(q, fill=int(255 * min(1, v)))
        if s.get("sari"):
            al = ease((t - s["cum"][1][0] + .3) / .4) * (.72 + .28 * math.sin(t * 7))
            if al > 0:
                k = Image.new("RGBA", im.size); kd = ImageDraw.Draw(k)
                for il in s["sari"]:
                    for q in bb.POLI[il]: kd.line(P(q) + P(q)[:1], fill=SARI + (int(255 * al),), width=13, joint="curve")
                im.alpha_composite(k)
        im = im.resize((PW, PH), Image.LANCZOS)
        # yağış yalnız yağış beklenen illerin üstünde
        y = Image.new("RGBA", (PW, PH)); yd = ImageDraw.Draw(y)
        for fx, fy, b, hz in self.damla:
            yy = (fy * PH + hz * t) % (PH + 40) - 20; xx = fx * PW - .16 * yy; yd.line([(xx % PW, yy), (xx % PW - b * .16, yy + b)], fill=(214, 234, 255, 235), width=3)
        im.paste(y.convert("RGB"), (0, 0), Image.composite(y.getchannel("A"), Image.new("L", (PW, PH)), m["yagmur"].resize((PW, PH))))
        y = Image.new("RGBA", (PW, PH)); yd = ImageDraw.Draw(y)
        for fx, fy, b, hz, f in self.tane:
            yy = (fy * PH + hz * t) % (PH + 20) - 10; xx = (fx * PW + 8 * math.sin(t * 1.4 + f * 6.3)) % PW
            for k in range(3):
                u = math.radians(60 * k + 90 * f + 25 * t); yd.line([(xx - b * math.cos(u), yy - b * math.sin(u)), (xx + b * math.cos(u), yy + b * math.sin(u))], fill=(64, 124, 214, 255), width=2)
        im.paste(y.convert("RGB"), (0, 0), Image.composite(y.getchannel("A"), Image.new("L", (PW, PH)), m["kar"].resize((PW, PH))))
        e = lambda il: ((KX[il][0] - x0) * PW / w, (KX[il][1] - y0) * PW / w)
        self.simge(im, i, t, e, w); return im

    def simge(self, im, i, t, e, w):
        s = self.S[i]; dt = t - s["t0"]; d = ImageDraw.Draw(im); faz = (t / 3) % 1; yakin = s["kam"] != "tr" and (s["kam"] == "dogu" or t >= s["cum"][1][0] - .35)
        if i == 0:
            b = 1 + .05 * math.sin(t * 5); f = font("ExtraBold", int(300 * b)); d.text((PW / 2 + 5, PH / 2 + 2), "?", font=f, fill=(0, 0, 0, 130), anchor="mm"); d.text((PW / 2, PH / 2 - 6), "?", font=f, fill=SARI, anchor="mm", stroke_width=8, stroke_fill=(60, 8, 14)); return
        def koy(tip, x, y, b, p):
            if p <= 0: return
            b = int(b * (.55 + .45 * ease(p) + .12 * math.sin(math.pi * min(1, p)))); n = int(b * 1.5); k = Image.new("RGBA", (n, n)); ikon3d(k, tip, n / 2, n / 2, b, faz)
            g = Image.new("RGBA", (n, n)); g.putalpha(k.getchannel("A").filter(ImageFilter.GaussianBlur(5)).point(lambda v: int(v * .55))); X, Y = int(x - n / 2), int(y - n / 2)
            for q, dy in ((g, 4), (k, 0)): im.alpha_composite(q.crop((max(0, -X), max(0, -Y - dy), n, n)), (max(0, X), max(0, Y + dy))) if X < PW and Y + dy < PH and X + n > 0 and Y + dy + n > 0 else None
        if not yakin:  # bütün harita: birbirine uzak illerde simge
            sec = []
            for tip, ara in (("kar", 300), ("yagmur", 430), ("karma", 430)):
                for il in sorted((x for x in bb.POLI if self.tur(i, x) == tip), key=lambda x: -KX[x][0] if tip == "kar" else KX[x][0]):
                    if all(math.dist(KX[il], KX[q]) > ara for q, _ in sec): sec.append((il, tip))
            etk = s["ad"] if s.get("derece") else []
            for n, (il, tip) in enumerate(sec):
                if all(math.dist(KX[il], KX[q]) > 260 for q in etk) or tip == "kar": koy({"karma": "karla_yagmur"}.get(tip, tip), e(il)[0], e(il)[1] - 4, 62, (dt - .75 - .05 * n) / .3)
            if s.get("derece"):
                for n, il in enumerate(etk):
                    p = ease((dt - 1.5 - .25 * n) / .3)
                    if p <= 0: continue
                    x, y = e(il); f = font("ExtraBold", 27); m = f"{il} {self.G[s['gun']][il]['max']}°"; g = d.textlength(m, font=f) / 2 + 12; x = min(max(x, g + 8), PW - g - 8); y += (1 - p) * 14
                    k = Image.new("RGBA", im.size); kd = ImageDraw.Draw(k); kd.rounded_rectangle([x - g, y - 20, x + g, y + 20], radius=12, fill=(16, 6, 9, int(225 * p)), outline=SARI + (int(230 * p),), width=2); kd.text((x, y - 1), m, font=f, fill=(255, 255, 255, int(255 * p)), anchor="mm"); im.alpha_composite(k)
                if dt > 1.5: d.text((18, PH - 38), "Gündüz en yüksek", font=font("Bold", 23), fill=(255, 240, 240))
            return
        t0 = s["cum"][1][0] - .1 if s["kam"] != "dogu" else s["t0"] + .55; dolu = []; yaz = []
        genis = w > 1900
        for n, il in enumerate(sorted(s["ad"], key=lambda x: KX[x][1])):
            x, y = e(il); p = (t - t0 - .09 * n) / .3
            if p <= 0: continue
            v = self.G[s["gun"]][il]; b = 54 if genis else 78; tip = "firtina" if v["hadise"] in ("KGY", "GSY") else "yagmur" if v["tur"] == "yagmur" else "kar"
            f = font("ExtraBold", 24 if genis else 31); g = d.textlength(il, font=f) / 2; sat = 28 if genis else 34; ust = y + b * .12
            for dy in (0, 8, -8, 16, -16, 24, -24, 34, -34):
                q = (x - g - 3, ust + dy, x + g + 3, ust + dy + sat + (0 if genis else 32))
                if not any(q[0] < z[2] and q[2] > z[0] and q[1] < z[3] and q[3] > z[1] for z in dolu): break
            dolu.append(q); koy(tip, x, q[1] - b * .30, b, p); yaz.append((x, q[1], il, v, f))
        for x, yy0, il, v, f in yaz:  # adlar simgelerin üstünde kalsın
            ya = lambda yy, m, ff, r: d.text((x, yy), m, font=ff, fill=r, anchor="mt", stroke_width=5, stroke_fill=(22, 6, 10))
            ya(yy0, il, f, "white")
            if not genis: ya(yy0 + 33, f"{v['max']}° / {v['min']}°", font("ExtraBold", 27), SARI)

    # --- kare
    def kare(self, t):
        i = max(j for j, s in enumerate(self.S) if s["t0"] <= t); s = self.S[i]; faz = (t % 6) / 6; z = lambda sh: yumusak_zemin.zemin("sondakika38", sh, faz, W, H, ara=lambda q: sd.zemin_dokusu(q, faz)).convert("RGBA")
        p = ease((t - s["t0"]) / .3) if i else 1; img = z(s["sahne"]); kat = s["kat"]
        if p < 1:
            o = self.S[i - 1]
            if o["sahne"] != s["sahne"]: img = Image.blend(z(o["sahne"]), img, p)
            q = (t - s["t0"]) / .3  # yazılar üst üste binmesin: eski söner, yeni belirir
            kat = Image.blend(self.bos, o["kat"].convert("RGBa"), 1 - ease(q / .45)) if q < .45 else Image.blend(self.bos, kat.convert("RGBa"), ease((q - .45) / .55))
            kat = Image.alpha_composite(self.kalan, kat.convert("RGBA"))
        sd.bant_ciz(img, faz, X0, X1, UST); img.alpha_composite(kat)
        h = self.harita(i, t); h.putalpha(Image.composite(h.getchannel("A"), Image.new("L", h.size), self.maske)); img.alpha_composite(h, PANEL[:2]); d = ImageDraw.Draw(img)
        # renk açıklaması, il sayılarıyla
        if s["gun"]:
            a = self.say[self.S[i - 1]["gun"]] if self.S[i - 1]["gun"] else {k: 0 for k in AD}; q = ease((t - s["t0"] - .15) / .9); f, fk = font("ExtraBold", 31), font("Bold", 28)
            par = [(k, AD[k] + " ", str(round(a[k] + (self.say[s["gun"]][k] - a[k]) * q))) for k in AD]; en = [36 + d.textlength(m, font=fk) + max(d.textlength(n, font=f), 34) for _, m, n in par]; ara = (X1 - X0 - sum(en)) / 3; x = X0
            for (k, m, n), e in zip(par, en):
                d.rounded_rectangle([x, 1160, x + 27, 1187], radius=7, fill=RENK[k], outline=(255, 255, 255), width=2); d.text((x + 36, 1173), m, font=fk, fill="white", anchor="lm"); d.text((x + 36 + d.textlength(m, font=fk), 1172), n, font=f, fill=SARI, anchor="lm"); x += e + ara
        else: d.text(((X0 + X1) / 2, 1173), "27-31 Aralık, gün gün", font=font("ExtraBold", 32), fill=SARI, anchor="mm")
        for c, (b, su) in zip(s["yer"], s["cum"]):  # okunan kelime
            if not b <= t < b + su: continue
            g = (t - b) / su * sum(len(k) + 1 for k, *_ in c)
            for k, x, y, w in c:
                g -= len(k) + 1
                if g < 0: d.rounded_rectangle([x - 5, y, x + w + 5, y + s["lh"] - 3], radius=12, fill=SARI); d.text((x, y), k, font=s["fo"], fill=(24, 6, 8)); break
        o = 1 + (.035 * math.sin((t - s["t0"]) * 5) ** 2 if s.get("son") else 0); b = Image.new("RGBA", (X1 - X0, 94)); destek_bandi(ImageDraw.Draw(b), 0, 0, X1 - X0 - 1, 93)
        if o > 1.001: b = b.resize((int(b.width * o), int(b.height * o)), Image.BICUBIC)
        img.alpha_composite(b, (int((X0 + X1 - b.width) / 2), int(1559 - b.height / 2))); return img.convert("RGB")


V = None
def _ac(k):
    global V; V = Video(k)
def _kare(i): return V.kare(i / FPS).tobytes()


def main():
    k, cikti = sys.argv[1:3]; v = Video(k)
    for s in v.S: print(f"{s['t0']:.2f}", s["baslik"])
    print("toplam", round(v.toplam, 2))
    if "--kare" in sys.argv:
        a = sys.argv.index("--kare"); tl = [float(x) for x in sys.argv[a + 1].split(",")]
        with Pool(4, _ac, (k,)) as p: kr = [Image.frombytes("RGB", (W, H), b) for b in p.map(_kare, [round(t * FPS) for t in tl])]
        for j, im in enumerate(kr): im.save(os.path.join(sys.argv[a + 2], f"kare_{j}.jpg"), quality=92)
        return
    n = int(v.toplam * FPS); g = sum((["-i", y] for y, _ in v.ses), []); fc = "".join(f"[{j + 1}:a]adelay={int(b * 1000)}|{int(b * 1000)}[s{j}];" for j, (_, b) in enumerate(v.ses)) + "".join(f"[s{j}]" for j in range(len(v.ses))) + f"amix=inputs={len(v.ses)}:normalize=0,apad[a]"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", *g, "-filter_complex", fc, "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-t", f"{n / FPS:.3f}", "-movflags", "+faststart", cikti], stdin=subprocess.PIPE)
    with Pool(4, _ac, (k,)) as p:
        for j, b in enumerate(p.imap(_kare, range(n), chunksize=4)):
            if j == 0: Image.frombytes("RGB", (W, H), b).save(cikti[:-4] + "_kapak.jpg", quality=93)
            ff.stdin.write(b)
    ff.stdin.close(); assert ff.wait() == 0


if __name__ == "__main__": main()
