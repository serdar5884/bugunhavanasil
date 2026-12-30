"""@bugun.hava.nasil haber Reels'leri (kar, yağmur, ayaz, sis, rüzgar, MGM uyarısı; okul tatili okul_kirmizi.py), kırmızı siyah "SON DAKİKA" düzeni (Serdar, 27 Ara 2026):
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
kucuk = lambda s: s.replace("İ", "i").replace("I", "ı").lower()


class Haber:
    """o: baslik [satır, satır], serit, tarih (date), sahne, cumleler [..], vurgu [..], kutu_baslik,
    kutular [dict(ad, ikon, alt)]; alt: '19° /6°' gibi iki parçalı ya da tek yazı; alt yoksa yalnız ad yazar (kutu_sut: sütun sayısı).
    İsteğe bağlı (il sayfası için): logo, hesap, yorum, karsilama, kapanis, yapi (kutuların altında ilin yapıları görünür)"""

    def __init__(self, o):
        self.o = o; self.im0 = Image.new("RGBA", (W, H)); self.ikonlar, self.kutu, self.yer = [], [], []
        self.govde(self.ust_alt())

    def ust_alt(self):
        """Başlık, şerit, tarih ve alttaki bantlar; döner: gövdenin başladığı y"""
        o, kat = self.o, self.im0; d = ImageDraw.Draw(kat)
        logo = Image.open(os.path.join(KOK, "logolar", o.get("logo", "bugun.hava.nasil.png"))).convert("RGBA").resize((LOGO_W, LOGO_W), Image.LANCZOS)
        sag = X1 - LOGO_W - 24; y = UST + 118 + 16
        kat.alpha_composite(logo, (X1 - LOGO_W, y + 6))
        # başlık: iki satır aynı boyda, ilk satır beyaz, ikincisi sarı
        boy = 118
        while boy > 40 and max(self._en(s, boy) for s in o["baslik"]) > sag - X0: boy -= 2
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
            dd.polygon(S(sd._egik(70, 0, sag - X0 - 10, sh)), fill=tuple(o.get("serit_renk") or sd.KOYU) + (240,)); dd.line(S([(70, sh - 1), (sag - X0 - 10, sh - 1)]), fill=(240, 20, 34, 255), width=3 * s)
        kat.alpha_composite(sd._katla(sag - X0 + 12, sh + 2, serit), (X0, y))
        st, _ = sd.egik_yazi(o["serit"], "ExtraBold", 38, (255, 255, 255, 255), en=sag - X0 - 110, golge=None)
        kat.alpha_composite(st, (int(X0 + 70 + (sag - X0 - 70 - st.width) / 2), int(y + (sh - st.height) / 2)))
        y += sh + 14
        t = o["tarih"]; tr = f"{t.day} {AYLAR[t.month]} {t.year}, {GUNLER[t.weekday()]}"
        takvim_ikon(d, X0 + 4, y + 4, 38, renk=SARI + (255,)); f = metni_sigdir(d, tr, "ExtraBold", 42, sag - X0 - 60)
        d.text((X0 + 62, y + 28), tr, font=f, fill=(0, 0, 0, 150), anchor="lm"); d.text((X0 + 60, y + 25), tr, font=f, fill="white", anchor="lm")
        y += 62
        # alttan yukarı: kaynak, takip bandı, yorum çağrısı
        self.bant = (X0, 1512, X1, 1606); self.kaynak_y = 1618
        self.alt_y, self.yer_h = 1436, 400
        if o.get("yapi"):
            import il_ozel
            b = il_ozel.il_binalari(o["yapi"], X1 - X0); b = b.crop(b.getbbox()); bh = 190; b = b.resize((int(b.width * bh / b.height), bh), Image.LANCZOS)
            kat.alpha_composite(yumusak_zemin.yapi_uyumu("sondakika38", o["sahne"], b), (int((X0 + X1 - b.width) / 2), 1474 - bh)); self.alt_y, self.yer_h = 1474 - bh - 4, 350
        yorum_cagrisi(d, X0 + 20, 1450, X1 - 20, 1502, *([o["yorum"]] if o.get("yorum") else []))
        d.text((X0, self.kaynak_y), o.get("kaynak", "Kaynak: Meteoroloji Genel Müdürlüğü (MGM) · il merkezi tahminleri"), font=font("SemiBold", 23), fill=(255, 255, 255, 210))
        return y

    def govde(self, y):
        """Haber metni kartı ve altında il / bölge kutuları (kutu yoksa büyük hareketli simge)"""
        o, kat = self.o, self.im0; d = ImageDraw.Draw(kat); ku = o["kutular"]
        if not ku:
            self.ikonlar.append((o["ikon"], (X0 + X1) / 2, 1245, 330)); return self.metin_karti(y, 1060)
        if all(not k.get("alt") for k in ku): return self.metin_karti(y, self.ad_kutulari(ku) - 70)
        sut = o.get("kutu_sut") or 2 if len(ku) <= 8 or o.get("kutu_sut") else 3 if len(ku) <= 12 else 4; sat = (len(ku) + sut - 1) // sut; gap = 12
        kh = min(98, (self.yer_h - gap * (sat - 1)) / sat if sat > 3 else 98); gy = self.alt_y - sat * kh - (sat - 1) * gap
        self.etiket(d, gy, o["kutu_baslik"])
        kw = (X1 - X0 - gap * (sut - 1)) / sut
        for i, k in enumerate(ku):
            x = X0 + (i % sut) * (kw + gap); yy = gy + (i // sut) * (kh + gap); self.kutu.append((x, yy, x + kw, yy + kh))
            cam_kart(kat, self.kutu[-1], 20, renk=KART, opak=228)
        d = ImageDraw.Draw(kat)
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
        self.metin_karti(y, gy - 70)

    def etiket(self, d, gy, metin):
        """Kutuların üstündeki koyu eğik etiket (arkadan geçen damla yazıyı bozmaz)"""
        fk = metni_sigdir(d, metin, "ExtraBold", 33, X1 - X0 - 60); ew = int(d.textlength(metin, font=fk)) + 48
        self.im0.alpha_composite(sd._katla(ew + 10, 48, lambda dd, S, s: dd.polygon(S(sd._egik(0, 0, ew, 48)), fill=sd.KOYU + (240,))), (X0, int(gy - 58)))
        d.text((X0 + 26, gy - 34), metin, font=fk, fill=SARI, anchor="lm")

    def ad_kutulari(self, ku):
        """Yalnız il adı yazan kutular (uyarılar): 24 ile kadar hepsi görünür; döner: ilk satırın y'si"""
        d = ImageDraw.Draw(self.im0); n = len(ku); sut = self.o.get("kutu_sut") or 1 if n == 1 or self.o.get("kutu_sut") else 2 if n <= 6 else 3 if n <= 15 else 4; sat = -(-n // sut); gap = 12; kh = 74 if sat <= 5 else 62
        gy = self.alt_y - sat * kh - (sat - 1) * gap; kw = (X1 - X0 - gap * (sut - 1)) / sut; self.etiket(d, gy, self.o["kutu_baslik"])
        for i, k in enumerate(ku):
            x, yy = X0 + (i % sut) * (kw + gap), gy + (i // sut) * (kh + gap); self.kutu.append((x, yy, x + kw, yy + kh)); cam_kart(self.im0, self.kutu[-1], 18, renk=KART, opak=228)
            d = ImageDraw.Draw(self.im0); d.text((x + kw / 2, yy + kh / 2), k["ad"], font=metni_sigdir(d, k["ad"], "ExtraBold", 40 if sut < 4 else 32, kw - 24), fill=SARI if k.get("one") else "white", anchor="mm")
        return gy

    def metin_karti(self, ky0, ky1):
        o, kat = self.o, self.im0; d = ImageDraw.Draw(kat)
        for fs in range(50, 25, -1):
            fo = font("Bold", fs); lh = int(fs * 1.34); yer = self._diz(d, o["cumleler"], fo, X1 - X0 - 74, lh)
            th = yer[-1][-1][2] + lh
            if th <= ky1 - ky0 - 34: break
        self.fo, self.lh = fo, lh; ty = ky0 + (ky1 - ky0 - th) / 2
        cam_kart(kat, (X0, ky0, X1, ky1), 24, renk=KART, opak=228); d = ImageDraw.Draw(kat)
        d.rounded_rectangle([X0 + 16, ky0 + 18, X0 + 25, ky1 - 18], radius=4, fill=SARI)
        self.yer = [[(k, X0 + 46 + x, ty + yy, w) for k, x, yy, w in c] for c in yer]
        yal = lambda k: any(k.strip(",.!()").lower().startswith(v.lower()) and not (v.isdigit() and re.match(v + r"\d", k)) for v in o["vurgu"])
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

    toplam = None  # video süresi konuşmadan uzun olacaksa (okul tatili sayfaları)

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
        n = len(self.kutu) or 99; p = (t - .3) / .42  # kutular sırayla parlar
        for tur in range(8):
            i = p - tur * (n + 6)
            if 0 <= i < n + 1:
                for j in (int(i), int(i) - 1):
                    if 0 <= j < len(self.kutu):
                        a = max(0, 1 - abs(i - j - .5) / 1.1); d.rounded_rectangle(self.kutu[j], radius=20, outline=SARI + (int(255 * a),), width=4)
        x0, y0, x1, y1 = self.bant; o = 1
        if t >= zaman["kapanis"]: o = 1 + .035 * math.sin((t - zaman["kapanis"]) * 7) ** 2
        b = Image.new("RGBA", (x1 - x0, y1 - y0)); destek_bandi(ImageDraw.Draw(b), 0, 0, x1 - x0 - 1, y1 - y0 - 1, **({"hesap": self.o["hesap"]} if self.o.get("hesap") else {}))
        if o > 1.001: b = b.resize((int(b.width * o), int(b.height * o)), Image.BICUBIC)
        img.paste(b, (int((x0 + x1 - b.width) / 2), int((y0 + y1 - b.height) / 2)), b)
        return img


_H = None
def _bas(o):
    global _H
    if o.get("okul"):
        from okul_kirmizi import Okul; _H = Okul(o)
    else: _H = Haber(o)
def _dongu_kare(i):
    b = io.BytesIO(); _H.dongu(i / (FPS * DONGU)).save(b, "JPEG", quality=96, subsampling=0); return b.getvalue()
def _son_kare(a):
    ham, t, z = a; return _H.ust_kat(Image.open(io.BytesIO(ham)).convert("RGB"), t, z).tobytes()


def kaydir(z, sure):
    """Başa karşılama eklenince bütün zamanlar onun süresi kadar ileri alınır."""
    g = sure + .30
    return {"bas": [.35] + [b + g for b in z["bas"]], "cumle": [(b + g, s) for b, s in z["cumle"]], "kapanis": z["kapanis"] + g, "toplam": z["toplam"] + g}


def zamanla(sureler):
    """sureler: [anons, cümle..., kapanış] saniye -> başlangıçlar"""
    t = .35; bas = []
    for i, s in enumerate(sureler):
        bas.append(t); t += s + (.30 if i == 0 else .22 if i < len(sureler) - 2 else .45)
    return {"bas": bas, "cumle": list(zip(bas[1:-1], sureler[1:-1])), "kapanis": bas[-1], "toplam": bas[-1] + sureler[-1] + .9}


def uret(o, yol, seslendir=True, kapak=None):
    if isinstance(o["tarih"], str): o = dict(o, tarih=datetime.date.fromisoformat(o["tarih"]))  # kuyruktan gelen kayıt
    from ses import KAPANIS, oku, okunur
    kar = o.get("karsilama")  # il sayfası: anonstan önce karşılama
    metin = ([kar] if kar else []) + [o["anons"]] + ([] if o.get("okul") else o["cumleler"]) + [o.get("kapanis", KAPANIS)]; yollar = []  # okul tatilinde anons bütün metni okur
    if seslendir:
        try: r = [oku(okunur(m), f"{yol[:-4]}_ses{i}.mp3") for i, m in enumerate(metin)]; yollar, sureler = [x[0] for x in r], [x[1] for x in r]
        except Exception as e: print("Sesli okuma yapılamadı, sessiz devam:", e, flush=True)
    if not yollar: sureler = [len(m) / 15 for m in metin]
    z = zamanla(sureler[1:] if kar else sureler)
    if kar: z = kaydir(z, sureler[0])
    if o.get("okul"):
        from okul_kirmizi import zamanla as okul_zaman; z = okul_zaman(o, sureler)
    n = int(z["toplam"] * FPS); sessiz = yol[:-4] + "_sessiz.mp4"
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
        for y in yollar:  # ara sesler depoya girmesin
            if os.path.exists(y): os.remove(y)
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
    kar = [v for v in hepsi if _tip(v) == "kar"]; yag = [v for v in hepsi if _tip(v) in ("yagmur", "firtina")]
    kutu = []
    for b, vs in tum.items():
        vs = [v for v in vs if v.get("max") is not None]
        if vs: kutu.append(dict(ad="Güneydoğu" if b.startswith("Güneydoğu") else b, ikon=SAHNE_IKON[baskin_sahne(vs, False)], alt=f"{max(v['max'] for v in vs)}° /{min(v['min'] for v in vs)}°"))
    s = min(hepsi, key=lambda v: v["min"]); kutu.append(dict(ad=f"En soğuk {s['il']}", alt=f"{s['min']}°", one=True))
    sahne = baskin_sahne(hepsi, False); g = " ".join(c)
    return dict(baslik=bol(baslik), serit=f"{kim} TÜRKİYE'DE HAVA NASIL?" if re.search(r"\d", baslik) else f"{kim} {len(kar)} İLDE KAR VAR" if len(kar) >= 3 else f"{kim} {len(yag)} İLDE YAĞMUR VAR" if len(yag) >= 3 else f"{kim} TÜRKİYE'DE HAVA",
                anons=re.sub(r"\s+", " ", baslik.replace("İ", "i").replace("I", "ı").lower()), tarih=tarih, sahne=sahne, ek_kar=bool(kar) and sahne != "karli", ek_yagmur=False,
                cumleler=c, vurgu=[i for i in NUFUS if i in g] + re.findall(r"\d+", g), kutu_baslik=f"Bölgeler · {"Bugün" if gun == 1 else "Yarın"} (en yüksek / en düşük)", kutular=kutu)


ULKE = {  # tür: (şeritteki ad, kutu başlığı)
    "KAR": ("KAR", "Kar beklenen iller"), "YAGMUR": ("YAĞMUR", "Yağmur beklenen iller"), "YAGIS": ("KUVVETLİ YAĞIŞ", "Kuvvetli yağış beklenen iller"),
    "AYAZ": ("AYAZ VE DON", "En soğuk iller"), "SIS": ("SİS", "Sis beklenen iller"), "RUZGAR": ("KUVVETLİ RÜZGAR", "Kuvvetli rüzgar beklenen iller"),
    "SOGUK": ("SOĞUK HAVA", "En çok soğuyacak iller"), "SICAK": ("ISINMA", "En çok ısınacak iller"), "GUNES": ("GÜNEŞ", "Güneşli iller")}


def ulke_haber(o, veri):
    """ulke_bot.tespit olayı (KAR GELİYOR!, AYAZ VE DON GELİYOR! ...) -> haber"""
    import ulke_bot as ub
    from okul_tatil import NUFUS
    g = ub.gun_adi(o["tarih"]); n = len(o["iller"]); ne, kb = ULKE[o["tur"]]; gun = o["tarih"].isoformat(); v = lambda i: veri[i][gun]
    c = [x.strip() for x in re.split(r"(?<=[.!])\s+(?=[A-ZÇĞİÖŞÜ])", ub.paragraf(o)) if x.strip()]
    if o["tur"] in ("AYAZ", "SOGUK", "SICAK"): sira = list(o["iller"])  # en şiddetliden başlar
    else: sira = sorted(o["iller"], key=lambda i: (NUFUS.index(i) if i in NUFUS else 99, ub.tr_sira(i)))
    alt = (lambda i: f"{v(i)['min']}°") if o["tur"] == "AYAZ" else (lambda i: f"{v(i)['max']}° /{v(i)['min']}°")
    ks = [dict(ad=i, ikon=_tip(v(i)) or "bulut", alt=alt(i)) for i in sira[:12 if n <= 12 else 11]]
    if n > 12: ks.append(dict(ad="ve", alt=f"{n - 11} il daha", one=True))
    metin = " ".join(c)
    return dict(baslik=bol(o["baslik"]), serit=f"{buyuk(g)} {n} İLDE {ne}" + (" BEKLENİYOR" if g == "Yarın" and o["tur"] in ("KAR", "YAGMUR") else ""),
                anons=f"{g} {n} ilde {kucuk(o['baslik'])}", tarih=o["tarih"], sahne=o["sahne"], cumleler=c, vurgu=[i for i in ub.IL_BOLGE if i in metin] + [str(n)],
                kutu_baslik=f"{kb} · {g}" + (" gecesi" if o["tur"] == "AYAZ" else ""), kutular=ks)


SAHNE = {"kar": "karli", "yagmur": "yagmurlu", "firtina": "firtinali", "ruzgar": "bulutlu", "sis": "sisli", None: "bulutlu"}


def uyari_haber(u, hareket):
    """MGM turuncu / kırmızı uyarısı -> haber"""
    import kurumsal_uyari as ku
    from ulke_bot import tr_sira
    k, _ = ku.bilgi(u); iller = sorted(u.get("iller") or [], key=tr_sira); n = len(iller); had = u["hadise"]; kod = ku.SEVIYE_AD.get(u["seviye"], "")
    ek = [x.strip() for x in re.split(r"(?<=[.!])\s+", k["paragraflar"][0].replace("*", "")) if x.strip()][1:]
    olay = " ve ".join([", ".join(kucuk(h) for h in had[:-1]), kucuk(had[-1])]) if len(had) > 1 else kucuk(had[0])
    c = [f"MGM {ku.tarih_yazi(u)} {n} ilde {olay} bekliyor."] + ek[:1] + [x.strip() for x in re.split(r"(?<=[.!])\s+", k["paragraflar"][1].replace("*", "")) if x.strip()][:2]
    ks = [dict(ad=i) for i in iller[:24 if n <= 24 else 23]] + ([dict(ad=f"+{n - 23} il", one=True)] if n > 24 else [])
    return dict(baslik=[buyuk(had[0]), "UYARISI!"] if len(had[0]) <= 16 else bol(buyuk(had[0]) + " UYARISI!"), serit=f"{kod} KODLU UYARI", serit_renk={"red": (200, 0, 16), "orange": (226, 104, 0)}.get(u["seviye"]),
                anons=f"{kucuk(kod).capitalize() if kod != 'KIRMIZI' else 'Kırmızı'} kodlu uyarı! {kucuk(had[0])} geliyor.", tarih=ku._gun(u.get("baslangic")) or datetime.datetime.now(ku.TR).date() + datetime.timedelta(days=u.get("gun") == "tomorrow"),
                sahne=SAHNE.get(hareket, "bulutlu"), cumleler=c, vurgu=[str(n)], kutu_baslik="Uyarı verilen iller", kutular=ks, kaynak="Kaynak: Meteoroloji Genel Müdürlüğü (MGM) · MeteoUyarı")


def olay_haberi(x, cumle, hareket, simdi):
    """Haber sitelerinden gelen tek ilin hava haberi (haber_bot) -> haber; can kaybı haberlerinde kullanılmaz"""
    from haber_bot import bulunma
    t = (x.get("tarih") or simdi).astimezone(simdi.tzinfo); tah = x.get("tahmin")
    return dict(baslik=[buyuk(bulunma(x["il"])), f"{x['olay']} {'BEKLENİYOR!' if tah else 'HABERİ!'}"], serit="HAVA UYARISI" if tah else "HAVA HABERİ", anons="Hava uyarısı!" if tah else "Son dakika!",
                tarih=t.date(), sahne=SAHNE.get(hareket, "bulutlu"), cumleler=[cumle, "Bölgedeyseniz resmi kurumların uyarılarını takip edin."], vurgu=[x["il"]], kutu_baslik="", kutular=[],
                ikon={"kar": "kar", "yagmur": "yagmur", "firtina": "firtina", "sis": "sis"}.get(hareket, "bulut"), kaynak=f"Haber kaynağı: {x['kaynak']} · {t:%d.%m.%Y %H:%M}")


def soguk_haber(tum, tarih, gun=1):
    """08:30 Reels'i "en soğuk il" konulu olduğunda -> haber. tum: [{il, hadise, max, min}]"""
    from ulke_bot import tr_sira
    kim = "Bugün" if gun == 1 else "Yarın"; s = sorted((v for v in tum if v.get("min") is not None and v.get("max") is not None), key=lambda v: (v["min"], tr_sira(v["il"])))
    ilk, iki, uc = s[:3]; n = sum(v["min"] < 0 for v in s)
    c = [f"{kim} Türkiye'nin en soğuk ili {ilk['min']}° ile {ilk['il']}.",
         f"Ardından {iki['min']}° ile {iki['il']} ve {uc['il']} geliyor." if iki["min"] == uc["min"] else f"Ardından {iki['min']}° ile {iki['il']}, {uc['min']}° ile {uc['il']} geliyor.",
         f"{n} ilde gece sıcaklığı sıfırın altında, buzlanmaya ve dona dikkat!"]
    return dict(baslik=[f"{buyuk(ilk['il'])} {ilk['min']}°", "EN SOĞUK İL!"], serit=f"{buyuk(kim)} TÜRKİYE'NİN EN SOĞUK İLLERİ", anons=f"{kim} en soğuk il {ilk['il']}!", tarih=tarih, sahne="bulutlu", cumleler=c,
                vurgu=[ilk["il"], iki["il"], uc["il"], str(n)], kutu_baslik=f"En soğuk 8 il · {kim} (gece en düşük)", kutular=[dict(ad=v["il"], ikon=_tip(v) or "bulut", alt=f"{v['min']}°") for v in s[:8]])


def soguk_10(veri, tarih):
    """17:00 listesi yağışsız kış gününde: yarının en soğuk 10 ili -> haber (liste_bot.py)"""
    from ulke_bot import tr_sira
    o = soguk_haber(veri, tarih, 2); s = sorted((v for v in veri if v.get("min") is not None and v.get("max") is not None), key=lambda v: (v["min"], tr_sira(v["il"])))[:10]
    return dict(o, baslik=["EN SOĞUK", "10 İL!"], serit="YARIN SENİN İLİN KAÇINCI?", anons="Yarının en soğuk 10 ili! Senin ilin kaçıncı sırada?", kutu_sut=2, kutu_baslik="Yarın gece en düşük sıcaklık",
                kutular=[dict(ad=f"{i}. {v['il']}", ikon=_tip(v) or "bulut", alt=f"{v['min']}°") for i, v in enumerate(s, 1)])


def olcum_haberi(sirali, bugun):
    """Kış sabahı MGM istasyonlarında ölçülen en düşük sıcaklıklar (ozel_bot.olcum) -> haber. sirali: [{il, ilce, deger}] en soğuktan"""
    der = lambda x: f"{x['deger']:.1f}".replace(".", ",") + "°"; yer = lambda x: x.get("ilce") if x.get("ilce") and x["ilce"] != x["il"] else x["il"]
    tam = lambda x: x["il"] if yer(x) == x["il"] else f"{x['il']} {yer(x)}"; ilk = sirali[0]; n = sum(x["deger"] < 0 for x in sirali)
    c = [f"Bu sabah Türkiye'nin en soğuk yeri {der(ilk)} ile {tam(ilk)} oldu."]
    if len(sirali) > 2: c.append(f"Ardından {der(sirali[1])} ile {tam(sirali[1])}, {der(sirali[2])} ile {tam(sirali[2])} geldi.")
    c.append(f"{n} ilde sıcaklık sıfırın altına düştü, buzlanmaya ve dona dikkat!")
    return dict(baslik=[f"{buyuk(ilk['il'])} {der(ilk)}", "ÖLÇÜLDÜ!"], serit="BU SABAH EN SOĞUK YERLER", anons=f"Bu sabah {ilk['il']} {der(ilk)} ölçüldü!", tarih=bugun, sahne="bulutlu", cumleler=c,
                vurgu=[x["il"] for x in sirali[:3]] + [str(n)], kutu_baslik="Bu sabah ölçülen en düşük sıcaklıklar", kutular=[dict(ad=x["il"], alt=der(x)) for x in sirali[:8]],
                kaynak="Kaynak: Meteoroloji Genel Müdürlüğü (MGM) · istasyon ölçümleri")


class DonListesi(Haber):
    """"Bu gece donacak iller" sayfası (soguk_liste.py): iki sütunda sıralı iller. o["satirlar"]: [(no, il, derece)]; hareketsiz görsel"""
    SATIR = 7

    def govde(self, y):
        o = self.o; d = ImageDraw.Draw(self.im0); gap = 12; y += 62; self.etiket(d, y, o["kutu_baslik"]); kw = (X1 - X0 - gap) / 2; kh = (1436 - y - gap * (self.SATIR - 1)) / self.SATIR
        for i, (no, il, der) in enumerate(o["satirlar"]):
            x, yy = X0 + (i // self.SATIR) * (kw + gap), y + (i % self.SATIR) * (kh + gap); cam_kart(self.im0, (x, yy, x + kw, yy + kh), 20, renk=KART, opak=228)
            d = ImageDraw.Draw(self.im0); m = yy + kh / 2; fd = font("ExtraBold", 44); s = f"{der}°"; w = d.textlength(s, font=fd)
            d.text((x + 38, m), str(no), font=font("ExtraBold", 34), fill=SARI, anchor="mm"); d.text((x + kw - 18, m), s, font=fd, fill="white", anchor="rm")
            d.text((x + 70, m), il, font=metni_sigdir(d, il, "ExtraBold", 38, kw - 70 - 18 - w - 14), fill="white", anchor="lm")

    def gorsel(self, yol, dikey=False):
        """dikey: 1080x1920 hikâye; değilse 1080x1350 kaydırmalı gönderi sayfası (yazılar aynı, zemin kırpılır)"""
        z = yumusak_zemin.zemin("sondakika38", self.o["sahne"], .3, W, H, ara=lambda i: sd.zemin_dokusu(i, .3)).convert("RGBA"); kat = Image.new("RGBA", (W, H)); sd.bant_ciz(kat, .02, X0, X1, UST); kat.alpha_composite(self.im0)
        destek_bandi(ImageDraw.Draw(kat), *self.bant)
        if not dikey:
            z = z.crop((0, 0, W, 1350)); k = kat.crop((X0 - 40, UST - 22, X1 + 40, 1656)); o = 1330 / k.height; k = k.resize((int(k.width * o), 1330), Image.LANCZOS); kat = Image.new("RGBA", z.size); kat.alpha_composite(k, ((W - k.width) // 2, 12))
        z.alpha_composite(kat); z.convert("RGB").save(yol, quality=93); return yol


def don_listesi(donan, tarih, klasor):
    """donan: [{il, min}] en soğuktan; döner: sayfa yolları (soguk_1.jpg ...) ve hikaye.jpg"""
    b = 2 * DonListesi.SATIR; sf = [donan[i:i + b] for i in range(0, len(donan), b)][:9]; yollar = []
    for i, s in enumerate(sf):
        h = DonListesi(dict(baslik=["BU GECE", "DONACAK İLLER!"], serit=f"{len(donan)} İLDE SIFIR VE ALTI", tarih=tarih, sahne="bulutlu", kutular=[], cumleler=[], vurgu=[], satirlar=[(i * b + j + 1, v["il"], v["min"]) for j, v in enumerate(s)],
                            kutu_baslik="Gece en düşük sıcaklık" + (f" · {i + 1}/{len(sf)}" if len(sf) > 1 else "") + (" · devamı sonraki sayfada »" if i < len(sf) - 1 else "")))
        yollar.append(h.gorsel(os.path.join(klasor, f"soguk_{i + 1}.jpg")))
        if i == 0: h.gorsel(os.path.join(klasor, "hikaye.jpg"), dikey=True)
    return yollar
