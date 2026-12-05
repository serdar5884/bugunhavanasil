"""Reels için hareketli haber yazısı: sayaç, kelime kelime pop, daktilo, karaoke vurgusu, çarpma efekti."""
import math, random, subprocess, sys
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


def uret(sayi, baslik2, tarih_s, sahne, cumleler, vurgu, yol, kar=True):
    """sayi: büyük sayaç (örn. 46); baslik2: ['İLDE', 'KAR VAR!']; cumleler: [daktilo, karaoke, çarpma] metinleri;
    vurgu: sarı yazılacak kelimeler."""
    hava_bot.H = H
    zem = sahne_ciz(sahne, "Türkiye").convert("RGBA")
    zem.alpha_composite(Image.new("RGBA", zem.size, (5, 10, 25, 120)))
    PX0, PX1, PY0, PY1 = 50, 940, 1090, 1630
    bos = zem.copy()
    pan = zem.copy()
    cam_kart(pan, [PX0 - 20, PY0 - 40, PX1 + 20, PY1], 34, renk=((20, 40, 90), (10, 20, 60)), opak=225)
    d0 = ImageDraw.Draw(bos)
    fo = font("Bold", 58); LH = 80
    # --- metin yerleşimi (3 parça)
    seg = []; y = PY0
    for i, c in enumerate(cumleler):
        ks = c.split()
        yer, y2 = yerlestir(ks, fo, PX0 + 20, y, PX1 - PX0 - 40, LH, d0)
        seg.append(yer); y = y2 + 10
    yal = lambda k: any(k.strip(",.!").lower().startswith(v.lower()) for v in vurgu)
    # --- zamanlama (sn)
    T_BAND, T_SAYAC, T_H2, T_IKON, T_PAN = 0.1, 0.5, 1.5, 2.0, 2.3
    T_DAK = 2.6; dak_n = sum(len(k) + 1 for k, *_ in seg[0]); dak_s = dak_n / 17
    T_KAR = T_DAK + dak_s + .35; kar_s = len(seg[1]) / 3.6
    T_CARP = T_KAR + kar_s + .4
    T_CTA = T_CARP + .9
    SURE = T_CTA + 2.2
    rnd = random.Random(4)
    tane = [[rnd.random() * W, rnd.random() * H, rnd.uniform(3, 9), rnd.uniform(90, 230)] for _ in range(70)] if kar else []
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                           "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", yol],
                          stdin=subprocess.PIPE)
    fb = font("ExtraBold", 54); fb2 = font("Bold", 40); fs = font("ExtraBold", 330); fh = font("ExtraBold", 150)
    for n in range(int(SURE * FPS)):
        t = n / FPS
        pa = out_cubic((t - T_PAN) / .5)
        img = Image.blend(bos, pan, pa) if pa > 0 else bos.copy()
        d = ImageDraw.Draw(img, "RGBA")
        # kırmızı bant: soldan kayar
        k = out_cubic((t - T_BAND) / .5); bx = int(-W * (1 - k))
        d.rectangle([bx, 290, bx + W, 390], fill=(215, 25, 40))
        d.text((bx + 50, 340), "SON DAKİKA", font=fb, fill="white", anchor="lm")
        d.text((bx + W - 50, 340), f"{tarih_s.upper()} • HAVA", font=fb2, fill="white", anchor="rm")
        # sayaç: 0'dan sayıya, bitince hafif zıplama
        if t >= T_SAYAC:
            p = min(1, (t - T_SAYAC) / 0.9)
            v = int(round(sayi * out_cubic(p)))
            sc = 1 + (0.12 * math.sin((t - T_SAYAC - .9) * 14) * math.exp(-(t - T_SAYAC - .9) * 5) if t > T_SAYAC + .9 else 0)
            pop(img, str(v), fs, W / 2, 570, sc, Y)
        # başlık kelimeleri: sırayla zıplayarak gelir
        for i, kel in enumerate(baslik2):
            tt = (t - T_H2 - i * .35) / .45
            pop(img, kel, fh, W / 2, 775 + i * 135, out_back(tt), "white", alfa=min(1, tt * 3))
        # ikon
        if t >= T_IKON:
            e = out_back((t - T_IKON) / .5)
            ikon(d, SAHNE_IKON[sahne], 840, 765, int(130 * max(e, .01)))
        # 1) daktilo: harf harf + imleç
        if t >= T_DAK:
            kalan = int((t - T_DAK) * 17)
            for kel, x, yy, w in seg[0]:
                kes = kalan; kalan -= len(kel) + 1
                if kes <= 0: break
                d.text((x, yy), kel[:kes], font=fo, fill=Y if yal(kel) else "white")
                if kes < len(kel) + 1 and kes > 0:
                    cx = x + d.textlength(kel[:kes], font=fo)
                    if int(t * 3) % 2 == 0: d.rectangle([cx + 4, yy + 6, cx + 11, yy + 66], fill=Y)
        # 2) karaoke: okuma hızında kelime kelime parlar, güncel kelime sarı kutu içinde
        if t >= T_KAR - .2:
            ilk = (t - T_KAR) * 3.6
            for i, (kel, x, yy, w) in enumerate(seg[1]):
                if ilk >= i:
                    if int(ilk) == i:
                        d.rounded_rectangle([x - 10, yy - 2, x + w + 10, yy + 70], radius=16, fill=(255, 205, 0, 235))
                        d.text((x, yy), kel, font=fo, fill=(15, 25, 55))
                    else:
                        d.text((x, yy), kel, font=fo, fill=Y if yal(kel) else "white")
                else:
                    d.text((x, yy), kel, font=fo, fill=(255, 255, 255, 70))
        # 3) çarpma: büyükten gelip oturur, kırmızı uyarı rengi
        if t >= T_CARP:
            tt = (t - T_CARP) / .35
            c = " ".join(k for k, *_ in seg[2])
            ext = fo
            xs = seg[2][0][1]; ys = seg[2][0][2]
            f66 = font("ExtraBold", 66); tw = d.textlength(c, font=f66)
            sc = 1 + 1.2 * (1 - out_cubic(tt))
            col = (255, 90, 80) if int((t - T_CARP) * 6) % 2 == 0 or t > T_CARP + 1.0 else (255, 200, 190)
            pop(img, c, f66, (PX0 + 20) + tw / 2, ys + 36, sc, col, alfa=min(1, tt * 2.5))
        # CTA
        if t >= T_CTA:
            e = out_cubic((t - T_CTA) / .4)
            d.rounded_rectangle([60, 1660 + int(60 * (1 - e)), 940, 1735 + int(60 * (1 - e))], radius=36, fill=(255, 255, 255, int(240 * e)))
            d.text((500, 1698 + int(60 * (1 - e))), "Yoruma il ya da ilçe yaz, tahmini hemen al!", font=font("Bold", 36),
                   fill=(20, 30, 60, int(255 * e)), anchor="mm")
        # kar
        if kar:
            for p_ in tane:
                p_[1] = (p_[1] + p_[2] * .9) % H; p_[0] = (p_[0] + math.sin(p_[1] / 90) * 1.2) % W
                d.ellipse([p_[0], p_[1], p_[0] + p_[2], p_[1] + p_[2]], fill=(255, 255, 255, int(p_[3])))
        ff.stdin.write(img.convert("RGB").tobytes())
    ff.stdin.close(); ff.wait()
    return yol


if __name__ == "__main__":
    uret(46, ["İLDE", "KAR VAR!"], "6 Aralık", "karli",
         ["Yarın Türkiye'nin büyük bölümünde hava karlı.",
          "Ankara, Bursa ve Konya başta olmak üzere 46 ilde kar yağışı bekleniyor,",
          "yola çıkacaklar dikkat!"], ["Ankara", "Bursa", "Konya", "46"], sys.argv[1] if len(sys.argv) > 1 else "/tmp/anim.mp4")
