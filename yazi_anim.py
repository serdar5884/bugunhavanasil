"""Reels için hareketli haber yazısı: sayaç, kelime kelime pop, daktilo, karaoke vurgusu, çarpma efekti."""
import math, os, random, subprocess, sys
from PIL import Image, ImageDraw, ImageFilter
import hava_bot
from hava_bot import sahne_ciz, font, ikon, W
from genel_yorum import SAHNE_IKON
from tasarim import cam_kart

H = 1920
Y = (255, 205, 0)
FPS = 24


def out_back(t, s=1.9):
    t = min(max(t, 0), 1) - 1
    return 1 + t * t * ((s + 1) * t + s)


def out_cubic(t):
    t = min(max(t, 0), 1)
    return 1 - (1 - t) ** 3


def yerlestir(kelimeler, fo, x0, y, maxw, satir_h, d):
    """kelimeleri satırlara dizer: [(kelime, x, y, w)]"""
    sp = d.textlength(" ", font=fo)
    x, out = x0, []
    for k in kelimeler:
        w = d.textlength(k, font=fo)
        if x > x0 and x + w > x0 + maxw:
            x, y = x0, y + satir_h
        out.append((k, x, y, w)); x += w + sp
    return out, y + satir_h


def katman_metin(t, fo, fill):
    d0 = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    l, tp, r, b = d0.textbbox((0, 0), t, font=fo)
    im = Image.new("RGBA", (r - l + 40, b - tp + 40), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((20 - l, 20 - tp), t, font=fo, fill=fill)
    return im


def pop(img, t, fo, cx, cy, olcek, fill, alfa=1.0, aci=0):
    if olcek <= 0.02 or alfa <= 0: return
    im = katman_metin(t, fo, fill)
    im = im.resize((max(1, int(im.width * olcek)), max(1, int(im.height * olcek))), Image.LANCZOS)
    if aci: im = im.rotate(aci, expand=True, resample=Image.BICUBIC)
    if alfa < 1:
        a = im.getchannel("A").point(lambda v: int(v * alfa)); im.putalpha(a)
    img.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))


def uret(sayi, baslik2, tarih_s, sahne, cumleler, vurgu, yol, kar=True, yagmur=False, ses=None):
    """sayi: büyük sayaç (örn. 46); baslik2: ['İLDE', 'KAR VAR!']; cumleler: [daktilo, karaoke, çarpma] metinleri;
    vurgu: sarı yazılacak kelimeler."""
    hava_bot.H = H
    zem = sahne_ciz(sahne, "Türkiye").convert("RGBA")
    zem.alpha_composite(Image.new("RGBA", zem.size, (5, 10, 25, 120)))
    CX = 505  # telefonda yanlar ~75 px kırpılır, sağda düğme sütunu var: içerik 105-890 arası
    PX0, PX1, PY0, PY1 = 105, 890, 1075, 1565
    bos = zem.copy()
    pan = zem.copy()
    cam_kart(pan, [PX0 - 25, PY0 - 40, PX1 + 20, PY1], 34, renk=((20, 40, 90), (10, 20, 60)), opak=225)
    d0 = ImageDraw.Draw(bos)
    fo = font("Bold", 52); LH = 72
    # --- metin yerleşimi (3 parça)
    seg = []; y = PY0
    for i, c in enumerate(cumleler):
        ks = c.split()
        yer, y2 = yerlestir(ks, fo, PX0 + 20, y, PX1 - PX0 - 40, LH, d0)
        if y2 > PY1 - 8 and seg: break  # panele sığmıyorsa kalanı at
        seg.append(yer); y = y2 + 10
    yal = lambda k: any(k.strip(",.!").lower().startswith(v.lower()) for v in vurgu)
    # --- zamanlama (sn)
    T_BAND, T_SAYAC, T_H2, T_IKON, T_PAN = 0.1, 0.6, 2.0, 2.6, 3.0
    T_DAK = 3.3; dak_n = sum(len(k) + 1 for k, *_ in seg[0]); dak_s = dak_n / max(13, dak_n / 4.5)
    kar_s = len(seg[1]) / 2.8 if len(seg) > 1 else 0
    T_KAR = T_DAK + dak_s + .5
    DAK_HIZ = max(13, dak_n / 4.5); KAR_HIZ = 2.8; carp_s = 1.2; ANONS = None
    if ses:  # sesli okuma: animasyon konuşma süresine göre kurulur [başlık, 1. cümle, 2. cümle, 3. cümle]
        ds = ses["sure"] + [0] * 4
        ANONS = 0.9
        T_H2, T_IKON, T_SAYAC = 1.0, 1.9, 0.5
        T_DAK = ANONS + ds[0] + .3; dak_s = ds[1]; DAK_HIZ = dak_n / max(dak_s, .5)
        T_PAN = max(1.8, T_DAK - .5)
        kar_s = ds[2]; T_KAR = T_DAK + ds[1] + .25; KAR_HIZ = len(seg[1]) / max(kar_s, .5) if len(seg) > 1 else 2.8
        carp_s = ds[3] or 1.2
        T_CARP = T_KAR + kar_s + .2
    else:
        T_CARP = T_KAR + kar_s + .5
    T_CTA = T_CARP + (carp_s + .4 if ses else 1.2)
    SURE = T_CTA + (1.8 if ses else 2.6)
    rnd = random.Random(4)
    tane = [[rnd.random() * W, rnd.random() * H, rnd.uniform(3, 9), rnd.uniform(90, 230)] for _ in range(70)] if (kar or yagmur) else []
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                           "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", yol],
                          stdin=subprocess.PIPE)
    fb = font("ExtraBold", 54); fb2 = font("Bold", 40); fs = font("ExtraBold", 330)
    boy = 150 if sayi is not None else 135
    while boy > 70 and max(d0.textlength(x, font=font("ExtraBold", boy)) for x in baslik2) > 900: boy -= 5
    fh = font("ExtraBold", boy)
    for n in range(int(SURE * FPS)):
        t = n / FPS
        pa = out_cubic((t - T_PAN) / .5)
        img = Image.blend(bos, pan, pa) if pa > 0 else bos.copy()
        d = ImageDraw.Draw(img, "RGBA")
        # kırmızı bant: soldan kayar
        k = out_cubic((t - T_BAND) / .5); bx = int(-W * (1 - k))
        d.rectangle([bx, 290, bx + W, 390], fill=(215, 25, 40))
        d.text((bx + 105, 340), "SON DAKİKA", font=fb, fill="white", anchor="lm")
        d.text((bx + 890, 340), f"{tarih_s.upper()} • HAVA", font=fb2, fill="white", anchor="rm")
        # sayaç: 0'dan sayıya, bitince hafif zıplama
        if t >= T_SAYAC and sayi is not None:
            p = min(1, (t - T_SAYAC) / 1.2)
            v = int(round(sayi * out_cubic(p)))
            sc = 1 + (0.12 * math.sin((t - T_SAYAC - 1.2) * 14) * math.exp(-(t - T_SAYAC - 1.2) * 5) if t > T_SAYAC + 1.2 else 0)
            pop(img, str(v), fs, CX, 570, sc, Y)
        # başlık kelimeleri: sırayla zıplayarak gelir
        for i, kel in enumerate(baslik2):
            tt = (t - T_H2 - i * .5) / .55
            yb = (775 + i * 135) if sayi is not None else (570 + i * 140)
            pop(img, kel, fh, CX, yb, out_back(tt), Y if (sayi is None and i == len(baslik2) - 1) else "white", alfa=min(1, tt * 3))
        # ikon
        if t >= T_IKON:
            e = out_back((t - T_IKON) / .5)
            ikon(d, SAHNE_IKON[sahne], *((CX + 285, 765) if sayi is not None else (CX, 990)), int((130 if sayi is not None else 110) * max(e, .01)))
        # 1) daktilo: harf harf + imleç
        if t >= T_DAK:
            kalan = int((t - T_DAK) * DAK_HIZ)
            for kel, x, yy, w in seg[0]:
                kes = kalan; kalan -= len(kel) + 1
                if kes <= 0: break
                d.text((x, yy), kel[:kes], font=fo, fill=Y if yal(kel) else "white")
                if kes < len(kel) + 1 and kes > 0:
                    cx = x + d.textlength(kel[:kes], font=fo)
                    if int(t * 3) % 2 == 0: d.rectangle([cx + 4, yy + 6, cx + 11, yy + 66], fill=Y)
        # 2) karaoke: okuma hızında kelime kelime parlar, güncel kelime sarı kutu içinde
        if len(seg) > 1 and t >= T_KAR - .2:
            ilk = (t - T_KAR) * KAR_HIZ
            for i, (kel, x, yy, w) in enumerate(seg[1] if len(seg) > 1 else []):
                if ilk >= i:
                    if int(ilk) == i:
                        d.rounded_rectangle([x - 10, yy - 2, x + w + 10, yy + 70], radius=16, fill=(255, 205, 0, 235))
                        d.text((x, yy), kel, font=fo, fill=(15, 25, 55))
                    else:
                        d.text((x, yy), kel, font=fo, fill=Y if yal(kel) else "white")
                else:
                    d.text((x, yy), kel, font=fo, fill=(255, 255, 255, 70))
        # 3) çarpma: büyükten gelip oturur, kırmızı uyarı rengi
        if len(seg) > 2 and t >= T_CARP:
            tt = (t - T_CARP) / .35
            c = " ".join(k for k, *_ in seg[2])
            ext = fo
            xs = seg[2][0][1]; ys = seg[2][0][2]
            b66 = 66
            while b66 > 40 and d.textlength(c, font=font("ExtraBold", b66)) > PX1 - PX0 - 20: b66 -= 4
            f66 = font("ExtraBold", b66); tw = d.textlength(c, font=f66)
            sc = 1 + 1.2 * (1 - out_cubic(tt))
            col = (255, 90, 80) if int((t - T_CARP) * 6) % 2 == 0 or t > T_CARP + 1.0 else (255, 200, 190)
            pop(img, c, f66, (PX0 + 20) + tw / 2, ys + 36, sc, col, alfa=min(1, tt * 2.5))
        # CTA
        if t >= T_CTA:
            e = out_cubic((t - T_CTA) / .4)
            d.rounded_rectangle([90, 1580 + int(60 * (1 - e)), 900, 1640 + int(60 * (1 - e))], radius=36, fill=(255, 255, 255, int(240 * e)))
            d.text((495, 1610 + int(60 * (1 - e))), "Yoruma il ya da ilçe yaz, tahmini hemen al!", font=font("Bold", 33),
                   fill=(20, 30, 60, int(255 * e)), anchor="mm")
        # kar
        if yagmur:
            for p_ in tane:
                p_[1] = (p_[1] + 38) % H
                d.line([p_[0], p_[1], p_[0] - 6, p_[1] + 34], fill=(200, 225, 255, 150), width=3)
        if kar:
            for p_ in tane:
                p_[1] = (p_[1] + p_[2] * .9) % H; p_[0] = (p_[0] + math.sin(p_[1] / 90) * 1.2) % W
                d.ellipse([p_[0], p_[1], p_[0] + p_[2], p_[1] + p_[2]], fill=(255, 255, 255, int(p_[3])))
        ff.stdin.write(img.convert("RGB").tobytes())
    ff.stdin.close(); ff.wait()
    if ses:  # konuşma parçalarını zamanlarına yerleştirip videoya ekle
        basla = [ANONS, T_DAK, T_KAR, T_CARP]
        girdi, fc, etik = [], [], []
        for i, (p, b) in enumerate(zip(ses["yollar"], basla)):
            if p is None: continue
            girdi += ["-i", p]; ms = int(b * 1000)
            fc.append(f"[{len(etik) + 1}:a]adelay={ms}|{ms}[s{len(etik)}]"); etik.append(f"[s{len(etik)}]")
        fc.append("".join(etik) + f"amix=inputs={len(etik)}:normalize=0,apad[a]")
        gecici = yol[:-4] + "_ses.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", yol, *girdi, "-filter_complex", ";".join(fc), "-map", "0:v", "-map", "[a]",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", f"{SURE:.2f}", "-movflags", "+faststart", gecici], check=True)
        import os as _os
        _os.replace(gecici, yol)
    return yol


def genel_video(klasor, mp4, sesli=None):
    """Günlük çıktı klasöründeki veri.json + ozet.json'dan Türkiye geneli hareketli yazılı Reels (9:16) üretir."""
    import json, os, re, datetime
    from genel_yorum import turkiye_yorumu
    from hava_bot import baskin_sahne
    from genel_tasarim import AYLAR
    tum = json.load(open(os.path.join(klasor, "veri.json"), encoding="utf-8"))
    oz = json.load(open(os.path.join(klasor, "ozet.json"), encoding="utf-8"))
    tarih = datetime.date.fromisoformat(oz["tarih"]); gun = oz.get("gun", 1)
    baslik, cumle = turkiye_yorumu(tum, gun)
    cumle = [c for c in cumle if not c.startswith("Günün en sıcak") and not c.startswith("Senin bölgende")]
    metin = []
    for c in cumle:  # "..., yola çıkacaklar dikkat!" son bölüm olarak ayrılır
        m = re.match(r"(.+?),\s*(yola çıkacaklar dikkat!)$", c)
        metin += [m.group(1) + ",", m.group(2)] if m else [c]
    if len(metin) > 3:
        metin = metin[:1] + [" ".join(metin[1:-1])] + metin[-1:]
    sahne = baskin_sahne([v for vs in tum.values() for v in vs if v.get("hadise")], False)
    from okul_tatil import NUFUS
    govde = " ".join(metin)
    vurgu = [il for il in NUFUS if il in govde] + re.findall(r"\d+", govde)
    m = re.match(r"(\d+)\s+(.*)", baslik)
    if m:
        sayi, kalan = int(m.group(1)), m.group(2).split()
        b2 = [kalan[0], " ".join(kalan[1:])] if len(kalan) > 1 else kalan
    else:
        sayi, b2 = None, _satirla(baslik)
    ses = None
    if sesli is None:
        sesli = os.environ.get("SESLI_OKUMA", "1") == "1"
    if sesli:
        try:
            from ses import oku, okunur, kucuk
            anons = (f"{sayi} " + kucuk(" ".join(b2)) if sayi is not None else kucuk(baslik))
            parcalar = [anons] + metin[:3]
            yollar, sureler = [], []
            for i, p in enumerate(parcalar):  # sayfanın sesi (WaveNet E, olmazsa Edge)
                y_, d_ = oku(okunur(p), mp4[:-4] + f"_ses{i}.mp3"); yollar.append(y_); sureler.append(d_)
            ses = {"yollar": yollar + [None] * (4 - len(yollar)), "sure": sureler}
        except Exception as e:
            print("Sesli okuma yapılamadı, sessiz devam:", e, flush=True)
    yol = uret(sayi, b2, f"{tarih.day} {AYLAR[tarih.month]}", sahne, metin, vurgu, mp4,
               kar=(sahne == "karli"), yagmur=(sahne in ("yagmurlu", "firtinali")), ses=ses)
    if ses:  # sonda takip çağrısı
        from ses import kapanis_ekle
        kapanis_ekle(yol)
    return yol


def _satirla(baslik):
    """Sayısız başlığı en çok 3 satıra böler (kelime bütünlüğü korunur)."""
    sat, cur = [], ""
    for w in baslik.split():
        if cur and len(cur) + 1 + len(w) > 15:
            sat.append(cur); cur = w
        else:
            cur = (cur + " " + w).strip()
    return (sat + [cur])[:3]


if __name__ == "__main__":
    uret(46, ["İLDE", "KAR VAR!"], "6 Aralık", "karli",
         ["Yarın Türkiye'nin büyük bölümünde hava karlı.",
          "Ankara, Bursa ve Konya başta olmak üzere 46 ilde kar yağışı bekleniyor,",
          "yola çıkacaklar dikkat!"], ["Ankara", "Bursa", "Konya", "46"], sys.argv[1] if len(sys.argv) > 1 else "/tmp/anim.mp4")
