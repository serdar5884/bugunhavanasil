"""@bugun.hava.nasil kar / yağmur haber Reels'i, kırmızı siyah "SON DAKİKA" düzeni (Serdar, 27 Ara 2026):
@kayseri.guncelhaber38 tasarımının (son_dakika.py) sayfanın kendi haberlerine uyarlanmışı. İlk kare (kapak) dolu gelir,
seslendirilen kelime sarı kutuyla ilerler, sonda takip bandı büyüyüp küçülür."""
import datetime, io, math, os, re, subprocess, sys
from multiprocessing import Pool
from PIL import Image, ImageDraw
import hava_bot, son_dakika as sd, yumusak_zemin
from hava_bot import font, metni_sigdir, baskin_sahne, yorum_cagrisi, destek_bandi, HADISE
from genel_yorum import SAHNE_IKON, turkiye_yorumu, _bulunma
from tasarim import cam_kart, ikon3d, takvim_ikon

KOK = os.path.dirname(os.path.abspath(__file__))
W, H, FPS, DONGU = 1080, 1920, 24, 6
X0, X1, UST = 100, 930, 252  # telefonda yanlar ~75 px kırpılır; profil ızgarası (3:4) y 240-1680 arasını gösterir
LOGO_W = 196
SARI, KART = (255, 200, 0), ((38, 14, 17), (12, 8, 10))
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
AYLAR = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
buyuk = lambda s: s.replace("i", "İ").replace("ı", "I").upper()


class Haber:
    """o: baslik [satır, satır], serit, tarih (date), sahne, cumleler [..], vurgu [..], kutu_baslik,
    kutular [dict(ad, ikon, alt)]; alt: '19° /6°' gibi iki parçalı ya da tek yazı.
    İsteğe bağlı (il sayfası için): logo, hesap, yorum, kapanis, yapi (kutuların altında ilin yapıları görünür)"""

    def __init__(self, o):
        self.o = o; self.im0 = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(self.im0); kat = self.im0
        logo = Image.open(os.path.join(KOK, "logolar", o.get("logo", "bugun.hava.nasil.png"))).convert("RGBA").resize((LOGO_W, LOGO_W), Image.LANCZOS)
        sag = X1 - LOGO_W - 24; y = UST + 118 + 16
        kat.alpha_composite(logo, (X1 - LOGO_W, y + 6))
        # başlık: iki satır aynı boyda, ilk satır beyaz, ikincisi sarı
        boy = 118
        while boy > 50 and max(self._en(s, boy) for s in o["baslik"]) > sag - X0: boy -= 2
        for i, s in enumerate(o["baslik"]):
            renk = SARI + (255,) if i == len(o["baslik"]) - 1 else (255, 255, 255, 255)
            yz, P = sd.egik_yazi(s, "ExtraBold", boy, renk)
            asc = d.textbbox((0, 0), "H", font=font("ExtraBold", boy)); ust = d.textbbox((0, 0), s, font=font("ExtraBold", boy))
            kat.alpha_composite(yz, (X0 - P, int(y - P + (ust[1] - asc[1]) + boy * .20)))  # H harfi hizası: İ noktası satırı kaydırmasın
            y += int(boy * .95)
        y = max(y + int(boy * .20), UST + 118 + 16 + LOGO_W - 66)
        sh = 56
        def serit(dd, S, s):
            for k in range(3): dd.polygon(S(sd._egik(k * 22, 0, k * 22 + 13, sh)), fill=(240, 20, 34, 255))
            dd.polygon(S(sd._egik(70, 0, sag - X0 - 10, sh)), fill=sd.KOYU + (240,)); dd.line(S([(70, sh - 1), (sag - X0 - 10, sh - 1)]), fill=(240, 20, 34, 255), width=3 * s)
        kat.alpha_composite(sd._katla(sag - X0 + 12, sh + 2, serit), (X0, y))
        st, _ = sd.egik_yazi(o["serit"], "ExtraBold", 38, (255, 255, 255, 255), en=sag - X0 - 110, golge=None)
        kat.alpha_composite(st, (int(X0 + 70 + (sag - X0 - 70 - st.width) / 2), int(y + (sh - st.height) / 2)))
        y += sh + 14
        t = o["tarih"]; tr = f"{t.day} {AYLAR[t.month]} {t.year}, {GUNLER[t.weekday()]}"
        takvim_ikon(d, X0 + 4, y + 4, 38, renk=SARI + (255,)); f = metni_sigdir(d, tr, "ExtraBold", 42, sag - X0 - 60)
        d.text((X0 + 62, y + 28), tr, font=f, fill=(0, 0, 0, 150), anchor="lm"); d.text((X0 + 60, y + 25), tr, font=f, fill="white", anchor="lm")
        y += 62
        # alttan yukarı: kaynak, takip bandı, yorum çağrısı, kutular; kalan yer haber metnine
        self.bant = (X0, 1512, X1, 1606); self.kaynak_y = 1618
        ku = o["kutular"]; alt_y, yer_h = 1436, 400
        if o.get("yapi"):
            import il_ozel
            b = il_ozel.il_binalari(o["yapi"], X1 - X0); b = b.crop(b.getbbox()); bh = 190; b = b.resize((int(b.width * bh / b.height), bh), Image.LANCZOS)
            kat.alpha_composite(yumusak_zemin.yapi_uyumu("sondakika38", o["sahne"], b), (int((X0 + X1 - b.width) / 2), 1474 - bh)); alt_y, yer_h = 1474 - bh - 4, 350
        yorum_cagrisi(d, X0 + 20, 1450, X1 - 20, 1502, *([o["yorum"]] if o.get("yorum") else []))
        d.text((X0, self.kaynak_y), o.get("kaynak", "Kaynak: Meteoroloji Genel Müdürlüğü (MGM) · il merkezi tahminleri"), font=font("SemiBold", 23), fill=(255, 255, 255, 210))
        sut = 2 if len(ku) <= 8 else 3 if len(ku) <= 12 else 4; sat = (len(ku) + sut - 1) // sut; gap = 12
        kh = min(98, (yer_h - gap * (sat - 1)) / sat if sat > 3 else 98); gy = alt_y - sat * kh - (sat - 1) * gap
        fk = metni_sigdir(d, o["kutu_baslik"], "ExtraBold", 33, X1 - X0 - 60); ew = int(d.textlength(o["kutu_baslik"], font=fk)) + 48  # koyu eğik etiket: arkadan geçen damla yazıyı bozmaz
        kat.alpha_composite(sd._katla(ew + 10, 48, lambda dd, S, s: dd.polygon(S(sd._egik(0, 0, ew, 48)), fill=sd.KOYU + (240,))), (X0, int(gy - 58)))
        d.text((X0 + 26, gy - 34), o["kutu_baslik"], font=fk, fill=SARI, anchor="lm")
        kw = (X1 - X0 - gap * (sut - 1)) / sut; self.kutu = []
        for i, k in enumerate(ku):
            x = X0 + (i % sut) * (kw + gap); yy = gy + (i // sut) * (kh + gap); self.kutu.append((x, yy, x + kw, yy + kh))
            cam_kart(kat, self.kutu[-1], 20, renk=KART, opak=228)
        d = ImageDraw.Draw(kat)
        self.ikonlar = []
        for k, (x, yy, x1, y1) in zip(ku, self.kutu):
            s = kh * .86; tx = x + s + (14 if sut < 4 else 8) if k.get("ikon") else x + 18; en = x1 - (12 if sut < 4 else 8) - tx
            if k.get("ikon"): self.ikonlar.append((k["ikon"], x + 8 + s / 2, yy + kh / 2, s))
            if sut == 2:  # bölge: solda ad, sağda derece
                p = k["alt"].split(" /"); a, b = p[0], (" /" + p[1] if len(p) > 1 else "")
                fa, fb = font("ExtraBold", 40), font("Bold", 27); wa, wb = d.textlength(a, font=fa), d.textlength(b, font=fb)
                d.text((x1 - 16 - wb - wa, yy + kh / 2 + 15), a, font=fa, fill="white", anchor="ls"); d.text((x1 - 16 - wb, yy + kh / 2 + 15), b, font=fb, fill=(255, 226, 226), anchor="ls")
                d.text((tx, yy + kh / 2), k["ad"], font=metni_sigdir(d, k["ad"], "ExtraBold", 31, en - wa - wb - 10), fill="white" if not k.get("one") else SARI, anchor="lm")
            else:
                p = k["alt"].split(" /"); a, b = p[0], (" /" + p[1] if len(p) > 1 else "")
                d.text((tx, yy + kh * .31), k["ad"], font=metni_sigdir(d, k["ad"], "ExtraBold", 31 if sut < 4 else 27, en), fill="white" if not k.get("one") else SARI, anchor="lm")
                fa = metni_sigdir(d, a, "ExtraBold", 36 if sut < 4 else 32, en); d.text((tx, yy + kh * .84), a, font=fa, fill="white", anchor="ls")
                d.text((tx + d.textlength(a, font=fa), yy + kh * .84), b, font=font("Bold", 26 if sut < 4 else 22), fill=(255, 226, 226), anchor="ls")
        # haber metni kartı
        ky0, ky1 = y, gy - 70
        for fs in range(50, 25, -1):
            fo = font("Bold", fs); lh = int(fs * 1.34); yer = self._diz(d, o["cumleler"], fo, X1 - X0 - 74, lh)
            th = yer[-1][-1][2] + lh
            if th <= ky1 - ky0 - 34: break
        self.fo, self.lh = fo, lh; ty = ky0 + (ky1 - ky0 - th) / 2
        cam_kart(kat, (X0, ky0, X1, ky1), 24, renk=KART, opak=228); d = ImageDraw.Draw(kat)
        d.rounded_rectangle([X0 + 16, ky0 + 18, X0 + 25, ky1 - 18], radius=4, fill=SARI)
        self.yer = [[(k, X0 + 46 + x, ty + yy, w) for k, x, yy, w in c] for c in yer]
        yal = lambda k: any(k.strip(",.!()").lower().startswith(v.lower()) for v in o["vurgu"])
        for c in self.yer:
            for k, x, yy, w in c: d.text((x, yy), k, font=fo, fill=SARI if yal(k) else "white")

    @staticmethod
    def _en(s, boy):
        f = font("ExtraBold", boy); b = f.getbbox(s); return b[2] - b[0] + sd.EGIM * (b[3] - b[1]) + 8

    @staticmethod
    def _diz(d, cumleler, fo, en, lh):
        sp = d.textlength(" ", font=fo); x = y = 0; out = []
        for c in cumleler:  # cümleler aralıksız akar
            s = []
            for k in c.split():
                w = d.textlength(k, font=fo)
                if x and x + w > en: x, y = 0, y + lh
                s.append((k, x, y, w)); x += w + sp
            out.append(s)
        return out

    def dongu(self, faz):
        """Tekrarlanan 6 saniyelik kat: zemin, yağış, siren, kartlar, hareketli simgeler"""
        s = self.o["sahne"]
        img = yumusak_zemin.zemin("sondakika38", s, faz, W, H, ek_yagmur=self.o.get("ek_yagmur", False), ek_kar=self.o.get("ek_kar", False),
                                  ara=lambda z: sd.zemin_dokusu(z, faz)).convert("RGBA")
        sd.bant_ciz(img, faz, X0, X1, UST)
        img.alpha_composite(self.im0)
        for tip, cx, cy, b in self.ikonlar:
            n = int(b * 1.5); t = Image.new("RGBA", (n, n)); ikon3d(t, tip, n / 2, n / 2, b, faz); img.alpha_composite(t, (int(cx - n / 2), int(cy - n / 2)))
        return img.convert("RGB")

    def ust_kat(self, img, t, zaman):
        """Zamana bağlı kat: okunan kelime, sırayla parlayan kutular, takip bandı"""
        d = ImageDraw.Draw(img, "RGBA")
        for c, (b, s) in zip(self.yer, zaman["cumle"]):
            if not b <= t < b + s: continue
            top = sum(len(k) + 1 for k, *_ in c); g = (t - b) / s * top
            for k, x, y, w in c:
                g -= len(k) + 1
                if g < 0:
                    d.rounded_rectangle([x - 5, y, x + w + 5, y + self.lh - 3], radius=12, fill=SARI); d.text((x, y), k, font=self.fo, fill=(24, 6, 8)); break
        n = len(self.kutu); p = (t - .3) / .42  # kutular sırayla parlar
        for tur in range(8):
            i = p - tur * (n + 6)
            if 0 <= i < n + 1:
                for j in (int(i), int(i) - 1):
                    if 0 <= j < n:
                        a = max(0, 1 - abs(i - j - .5) / 1.1); d.rounded_rectangle(self.kutu[j], radius=20, outline=SARI + (int(255 * a),), width=4)
        x0, y0, x1, y1 = self.bant; o = 1
        if t >= zaman["kapanis"]: o = 1 + .035 * math.sin((t - zaman["kapanis"]) * 7) ** 2
        b = Image.new("RGBA", (x1 - x0, y1 - y0)); destek_bandi(ImageDraw.Draw(b), 0, 0, x1 - x0 - 1, y1 - y0 - 1, **({"hesap": self.o["hesap"]} if self.o.get("hesap") else {}))
        if o > 1.001: b = b.resize((int(b.width * o), int(b.height * o)), Image.BICUBIC)
        img.paste(b, (int((x0 + x1 - b.width) / 2), int((y0 + y1 - b.height) / 2)), b)
        return img


_H = None
def _bas(o):
    global _H; _H = Haber(o)
def _dongu_kare(i):
    b = io.BytesIO(); _H.dongu(i / (FPS * DONGU)).save(b, "JPEG", quality=96, subsampling=0); return b.getvalue()
def _son_kare(a):
    ham, t, z = a; return _H.ust_kat(Image.open(io.BytesIO(ham)).convert("RGB"), t, z).tobytes()


def zamanla(sureler):
    """sureler: [anons, cümle..., kapanış] saniye -> başlangıçlar"""
    t = .35; bas = []
    for i, s in enumerate(sureler):
        bas.append(t); t += s + (.30 if i == 0 else .22 if i < len(sureler) - 2 else .45)
    return {"bas": bas, "cumle": list(zip(bas[1:-1], sureler[1:-1])), "kapanis": bas[-1], "toplam": bas[-1] + sureler[-1] + .9}


def uret(o, yol, seslendir=True, kapak=None):
    if isinstance(o["tarih"], str): o = dict(o, tarih=datetime.date.fromisoformat(o["tarih"]))  # kuyruktan gelen kayıt
    from ses import KAPANIS, oku, okunur
    metin = [o["anons"]] + o["cumleler"] + [o.get("kapanis", KAPANIS)]; yollar = []
    if seslendir:
        try: r = [oku(okunur(m), f"{yol[:-4]}_ses{i}.mp3") for i, m in enumerate(metin)]; yollar, sureler = [x[0] for x in r], [x[1] for x in r]
        except Exception as e: print("Sesli okuma yapılamadı, sessiz devam:", e, flush=True)
    if not yollar: sureler = [len(m) / 15 for m in metin]
    z = zamanla(sureler); n = int(z["toplam"] * FPS); sessiz = yol[:-4] + "_sessiz.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", sessiz], stdin=subprocess.PIPE)
    with Pool(os.cpu_count(), _bas, (o,)) as p:
        kare = p.map(_dongu_kare, range(FPS * DONGU))
        for i, b in enumerate(p.imap(_son_kare, ((kare[i % len(kare)], i / FPS, z) for i in range(n)), chunksize=2)):
            if i == 0 and kapak: Image.frombytes("RGB", (W, H), b).save(kapak, quality=93)
            ff.stdin.write(b)
    ff.stdin.close()
    if ff.wait(): raise RuntimeError("video kodlanamadı")
    if yollar:
        g = sum((["-i", y] for y in yollar), [])
        fc = "".join(f"[{i + 1}:a]adelay={int(b * 1000)}|{int(b * 1000)}[s{i}];" for i, b in enumerate(z["bas"])) + "".join(f"[s{i}]" for i in range(len(yollar))) + f"amix=inputs={len(yollar)}:normalize=0,apad[a]"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", sessiz, *g, "-filter_complex", fc, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac",
                        "-b:a", "160k", "-t", f"{n / FPS:.2f}", "-movflags", "+faststart", yol], check=True); os.remove(sessiz)
    else: os.replace(sessiz, yol)
    return yol


def genel_video(klasor, mp4):
    """Günlük çıktı klasöründen (veri.json + ozet.json) sabah / akşam Türkiye yorumu Reels'i; hafta sonu özeti eski tasarımda kalır"""
    import json
    oku_ = lambda ad: json.load(open(os.path.join(klasor, ad), encoding="utf-8")); oz = oku_("ozet.json")
    if oz.get("gun", 1) not in (1, 2): return None
    return uret(genel_haber(oku_("veri.json"), datetime.date.fromisoformat(oz["tarih"]), oz.get("gun", 1)), mp4)


# --- haberler -------------------------------------------------------------------------------------------------------
def _tip(v): return HADISE.get(v.get("hadise") or "", ("", ""))[1]


def bol(baslik):
    """Başlığı iki dengeli satıra böler"""
    k = baslik.split()
    if len(k) == 1: return k
    return min(([" ".join(k[:i]), " ".join(k[i:])] for i in range(1, len(k))), key=lambda s: max(len(s[0]), len(s[1])))


def genel_haber(tum, tarih, gun):
    """Sabah / akşam Türkiye geneli yorumu (bugün 'HANGİ BÖLGEDE HAVA NASIL?' Reels'i); başlık ve metin aynı kuraldan"""
    from okul_tatil import NUFUS
    baslik, c = turkiye_yorumu(tum, gun); c = [x for x in c if not x.startswith(("Günün en sıcak", "Senin bölgende"))]
    hepsi = [v for vs in tum.values() for v in vs if v.get("max") is not None]; kim = "BUGÜN" if gun == 1 else "YARIN"
    kar = [v for v in hepsi if _tip(v) in ("kar", "karla_yagmur")]; yag = [v for v in hepsi if _tip(v) in ("yagmur", "firtina")]
    kutu = []
    for b, vs in tum.items():
        vs = [v for v in vs if v.get("max") is not None]
        if vs: kutu.append(dict(ad="Güneydoğu" if b.startswith("Güneydoğu") else b, ikon=SAHNE_IKON[baskin_sahne(vs)], alt=f"{max(v['max'] for v in vs)}° /{min(v['min'] for v in vs)}°"))
    s = min(hepsi, key=lambda v: v["min"]); kutu.append(dict(ad=f"En soğuk {s['il']}", alt=f"{s['min']}°", one=True))
    sahne = baskin_sahne(hepsi); g = " ".join(c)
    return dict(baslik=bol(baslik), serit=f"{kim} TÜRKİYE'DE HAVA NASIL?" if re.search(r"\d", baslik) else f"{kim} {len(kar)} İLDE KAR VAR" if len(kar) >= 3 else f"{kim} {len(yag)} İLDE YAĞMUR VAR" if len(yag) >= 3 else f"{kim} TÜRKİYE'DE HAVA",
                anons=re.sub(r"\s+", " ", baslik.replace("İ", "i").replace("I", "ı").lower()), tarih=tarih, sahne=sahne, ek_kar=bool(kar) and sahne != "karli", ek_yagmur=False,
                cumleler=c, vurgu=[i for i in NUFUS if i in g] + re.findall(r"\d+", g), kutu_baslik=f"Bölgeler · {"Bugün" if gun == 1 else "Yarın"} (en yüksek / en düşük)", kutular=kutu)


def ulke_haber(o, veri):
    """ulke_bot.tespit olayı (KAR GELİYOR!, YAĞMUR DEVAM EDİYOR! ...) -> haber"""
    import ulke_bot as ub
    from okul_tatil import NUFUS
    g = ub.gun_adi(o["tarih"]); n = len(o["iller"]); ne = {"KAR": "KAR", "YAGMUR": "YAĞMUR", "YAGIS": "KUVVETLİ YAĞIŞ"}[o["tur"]]
    c = [x.strip() for x in re.split(r"(?<=[.!])\s+(?=[A-ZÇĞİÖŞÜ])", ub.paragraf(o)) if x.strip()]
    sira = sorted(o["iller"], key=lambda i: (NUFUS.index(i) if i in NUFUS else 99, ub.tr_sira(i))); gun = o["tarih"].isoformat()
    ks = [dict(ad=i, ikon=_tip(veri[i][gun]) or "bulut", alt=f"{veri[i][gun]['max']}° /{veri[i][gun]['min']}°") for i in sira[:12 if n <= 12 else 11]]
    if n > 12: ks.append(dict(ad="ve", alt=f"{n - 11} il daha", one=True))
    metin = " ".join(c)
    return dict(baslik=bol(o["baslik"]), serit=f"{buyuk(g)} {n} İLDE {ne}" + (" BEKLENİYOR" if g == "Yarın" and o["tur"] != "YAGIS" else ""), anons=f"{g} {n} ilde {o['baslik'].replace('İ', 'i').replace('I', 'ı').lower()}", tarih=o["tarih"], sahne=o["sahne"],
                cumleler=c, vurgu=[i for i in ub.IL_BOLGE if i in metin] + [str(n)], kutu_baslik=f"{ {'KAR': 'Kar', 'YAGMUR': 'Yağmur', 'YAGIS': 'Kuvvetli yağış'}[o['tur']] } beklenen iller · {g}", kutular=ks)
