"""Sivas sayfasına özel tasarım önizlemesi: 1080x1920 kart + ilçeler sırayla beliren kısa video."""
import sys, os, json, datetime, math, subprocess
REPO = os.environ.get("REPO") or os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, REPO); os.chdir(REPO)
from PIL import Image, ImageDraw, ImageFilter
from hava_bot import font, ikon, HADISE, metni_sigdir

W, H = 1080, 1920
AY = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
GUN = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
GK = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]
TEMA = {
  "kis": dict(ust=(14, 30, 62), alt=(40, 78, 130), kart=(28, 54, 96), cizgi=(84, 124, 176), yazi=(255, 255, 255),
              ikinci=(190, 210, 235), vurgu=(255, 214, 90), soguk=(140, 210, 255), ad="Kış gecesi"),
  "cini": dict(ust=(250, 245, 234), alt=(236, 226, 206), kart=(255, 255, 255, 210), cizgi=(20, 120, 130, 90), yazi=(16, 48, 74),
               ikinci=(90, 110, 125), vurgu=(18, 140, 150), soguk=(30, 100, 190), ad="Çini"),
}

def grad(t):
    img = Image.new("RGB", (W, H)); d = ImageDraw.Draw(img)
    for y in range(H):
        k = y / H; d.line([(0, y), (W, y)], fill=tuple(int(t["ust"][i] * (1 - k) + t["alt"][i] * k) for i in range(3)))
    return img.convert("RGBA")

def daglar(img, t):
    kat_ = Image.new("RGBA", img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(kat_)
    for kat, (yb, renk) in enumerate([(1560, (255, 255, 255, 18)), (1640, (255, 255, 255, 28))]):
        pts = [(0, H)]
        for x in range(0, W + 60, 60):
            pts.append((x, yb - 120 * abs(math.sin(x / (170 + 60 * kat) + kat)) - 40 * math.sin(x / 47)))
        pts.append((W, H)); d.polygon(pts, fill=renk)
    img.alpha_composite(kat_)

def cini_serit(img, t, y0, h=70):
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, y0, W, y0 + h], fill=(16, 96, 112))
    for i in range(-1, W // h + 2):
        cx, cy, r = i * h + h / 2, y0 + h / 2, h * .42
        pts = []
        for k in range(16):
            a = math.pi * k / 8; rr = r if k % 2 == 0 else r * .55
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        d.polygon(pts, fill=(250, 245, 234)); d.ellipse([cx - r * .22, cy - r * .22, cx + r * .22, cy + r * .22], fill=(212, 160, 60))

def kar_tanesi(img, t, n=70, faz=0):
    import random; rnd = random.Random(5); d = ImageDraw.Draw(img, "RGBA")
    for _ in range(n):
        x = rnd.uniform(0, W); y = (rnd.uniform(0, H) + faz * rnd.uniform(40, 110)) % H; r = rnd.uniform(2, 6)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 150))

def ilce_kart(t, a, v, soguk):
    tile = Image.new("RGBA", (470, 84), (0, 0, 0, 0)); d = ImageDraw.Draw(tile)
    kenar = (t["soguk"] + (255,)) if soguk else t["cizgi"]
    d.rounded_rectangle([0, 0, 469, 83], radius=24, fill=t["kart"], outline=kenar, width=4 if soguk else 2)
    ikon(d, HADISE.get(v.get("hadise") or "", ("", "bulut"))[1], 50, 42, 62)
    d = ImageDraw.Draw(tile)
    fa = metni_sigdir(d, a, "Black", 36, 200); d.text((94, 42 - fa.size * .62), a, font=fa, fill=t["yazi"])
    s1 = drc(v.get("max")); s2 = drc(v.get("min")); f3 = font("Black", 38); f4 = font("Bold", 32)
    w2 = d.textlength(" / " + s2, font=f4); w1 = d.textlength(s1, font=f3)
    d.text((450 - w2 - w1, 42 - f3.size * .62), s1, font=f3, fill=t["yazi"])
    d.text((450 - w2, 42 - f4.size * .6), " / " + s2, font=f4, fill=t["soguk"])
    return tile


def drc(v): return "–" if v is None else f"{v}°"

def sar(d, metin, f, gen):
    sat, cur = [], ""
    for k in metin.split():
        dene = (cur + " " + k).strip()
        if d.textlength(dene, font=f) <= gen: cur = dene
        else: sat.append(cur); cur = k
    if cur: sat.append(cur)
    return sat

def yorum_kutusu(img, t, metin, alfa=1.0, y=272, h=196):
    """Üst ortada genel hava yorumu (ortak sayfalardaki kısa yorum gibi); sesli okunan metin."""
    if not metin: return
    d = ImageDraw.Draw(img, "RGBA")
    for bo in (34, 31, 28, 26):
        f = font("Bold", bo); sat = sar(d, metin, f, W - 200); lh = int(bo * 1.32)
        if len(sat) * lh + 30 <= h: break
    kat_ = Image.new("RGBA", img.size, (0, 0, 0, 0)); kd = ImageDraw.Draw(kat_)
    kd.rounded_rectangle([60, y, W - 60, y + h], radius=34, fill=t["kart"][:3] + (int(240 * alfa),),
                         outline=t["soguk"][:3] + (int(255 * alfa),), width=3)
    y0 = y + h / 2 - len(sat) * lh / 2
    for j, s_ in enumerate(sat):
        kd.text((W / 2 - kd.textlength(s_, font=f) / 2, y0 + j * lh + lh * .1), s_, font=f, fill=t["yazi"][:3] + (int(255 * alfa),))
    img.alpha_composite(kat_)

def ciz(veri, tarih, tema, aktif=-1, buyut=1.0, faz=0, baslik="BUGÜN", yorum=None, yorum_alfa=1.0):
    t = TEMA[tema]; img = grad(t)
    if tema == "kis": daglar(img, t); kar_tanesi(img, t, faz=faz)
    else: cini_serit(img, t, 0, 56); cini_serit(img, t, H - 56, 56)
    d = ImageDraw.Draw(img, "RGBA"); ts = tarih.isoformat()
    m = veri["merkez"].get(ts, {})
    # başlık
    y = 64
    f1 = font("Black", 40); txt = f"{baslik} · {tarih.day} {AY[tarih.month]} {GUN[tarih.weekday()]}".upper()
    d.text((W / 2 - d.textlength(txt, font=f1) / 2, y), txt, font=f1, fill=t["vurgu"])
    f2 = font("Black", 112); txt = "SİVAS'TA HAVA"
    d.text((W / 2 - d.textlength(txt, font=f2) / 2, y + 48), txt, font=f2, fill=t["yazi"])
    yorum_kutusu(img, t, yorum, yorum_alfa)
    d = ImageDraw.Draw(img, "RGBA")
    # merkez kutusu
    y = 488; d.rounded_rectangle([60, y, W - 60, y + 230], radius=42, fill=t["kart"], outline=t["cizgi"], width=3)
    ad, tip = HADISE.get(m.get("hadise") or "", ("Değişken", "bulut"))
    ikon(d, tip, 190, y + 115, 170)
    d.text((340, y + 26), "MERKEZ", font=font("Black", 34), fill=t["ikinci"])
    fh = metni_sigdir(d, ad, "Black", 54, W - 120 - 340); d.text((340, y + 64), ad, font=fh, fill=t["yazi"])
    d.text((340, y + 128), drc(m.get("max")), font=font("Black", 80), fill=t["yazi"])
    xx = 340 + d.textlength(drc(m.get("max")), font=font("Black", 80)) + 22
    d.text((xx, y + 160), f"/ {drc(m.get('min'))}", font=font("Bold", 50), fill=t["soguk"])
    if m.get("ruzgar") is not None:
        rt = f"Rüzgâr {m['ruzgar']} km/sa"; fr = font("Bold", 32)
        d.text((W - 100 - d.textlength(rt, font=fr), y + 172), rt, font=fr, fill=t["ikinci"])
    # ilçeler: 2 sütun x 8
    y0 = 742; d.text((70, y0 - 6), "İLÇELER", font=font("Black", 36), fill=t["vurgu"])
    d.text((W - 70 - d.textlength("en yüksek / en düşük", font=font("Bold", 28)), y0 + 2), "en yüksek / en düşük",
           font=font("Bold", 28), fill=t["ikinci"])
    il = sorted(veri["ilceler"].items(), key=lambda x: x[0].replace("Ş", "Sz").replace("İ", "Iz").replace("Ç", "Cz").replace("Ö", "Oz").replace("Ü", "Uz").replace("Ğ", "Gz"))
    il = [(a, v[ts]) for a, v in il if ts in v]
    tmin = min((v["min"], a) for a, v in il if v.get("min") is not None) if il else None
    aktif_kutu = None
    for i, (a, v) in enumerate(il[:16]):
        c, r = i % 2, i // 2; x = 60 + c * 490; yy = y0 + 52 + r * 88
        soguk = bool(tmin and a == tmin[1])
        tile = ilce_kart(t, a, v, soguk)
        if i == aktif and buyut > 1.001:
            aktif_kutu = (tile, x, yy)
            continue
        img.alpha_composite(tile, (x, yy))
    if aktif_kutu:
        tile, x, yy = aktif_kutu
        tw, th = int(tile.width * buyut), int(tile.height * buyut)
        gl = Image.new("RGBA", img.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
        gd.rounded_rectangle([x + 235 - tw / 2, yy + 42 - th / 2 + 10, x + 235 + tw / 2, yy + 42 + th / 2 + 10], radius=26, fill=(0, 0, 0, 110))
        img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(12)))
        img.alpha_composite(tile.resize((tw, th), Image.LANCZOS), (int(x + 235 - tw / 2), int(yy + 42 - th / 2)))
    d = ImageDraw.Draw(img, "RGBA")
    if tmin:
        nt = f"❄ En soğuk: {tmin[1]} {tmin[0]}°C".replace("❄ ", "")
        f5 = font("Black", 34); d.text((W / 2 - d.textlength(nt, font=f5) / 2, y0 + 52 + 8 * 88 + 6), nt, font=f5, fill=t["soguk"])
    # 5 gün
    y = 1618; gunler = [g for g in sorted(veri["merkez"]) if g >= ts][:5]
    d.text((70, y - 46), "MERKEZ 5 GÜN", font=font("Black", 32), fill=t["vurgu"])
    for j, g in enumerate(gunler):
        v = veri["merkez"][g]; gt = datetime.date.fromisoformat(g); x = 60 + j * 196
        d.rounded_rectangle([x, y, x + 180, y + 178], radius=26, fill=t["kart"], outline=t["cizgi"], width=2)
        e = "Bugün" if gt == tarih else ("Yarın" if gt == tarih + datetime.timedelta(days=1) else GK[gt.weekday()])
        d.text((x + 90 - d.textlength(e, font=font("Black", 30)) / 2, y + 12), e, font=font("Black", 30), fill=t["ikinci"])
        ikon(d, HADISE.get(v.get("hadise") or "", ("", "bulut"))[1], x + 90, y + 88, 70)
        s = f"{drc(v.get('max'))} / {drc(v.get('min'))}"; fs = font("Black", 30)
        d.text((x + 90 - d.textlength(s, font=fs) / 2, y + 132), s, font=fs, fill=t["yazi"])
    alt = "@sivasta.hava.nasil  ·  Kaynak: MGM"; fa = font("Bold", 30)
    d.text((W / 2 - d.textlength(alt, font=fa) / 2, H - 100), alt, font=fa, fill=t["ikinci"] if tema == "cini" else t["yazi"])
    return img.convert("RGB")

def video(veri, tarih, tema, yol, fps=24, sure=16, baslik="BUGÜN", yorum=None):
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
                          "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22", "-preset", "veryfast", yol], stdin=subprocess.PIPE)
    BAS, ADIM = 1.2, .8   # her ilçe 0,8 sn: büyür, sonra küçülür
    for k in range(fps * sure):
        tt = k / fps; i = int((tt - BAS) // ADIM) if tt >= BAS else -1
        u = ((tt - BAS) % ADIM) / ADIM if i >= 0 else 0
        buyut = 1 + .16 * math.sin(math.pi * u) if 0 <= i < 16 else 1.0
        img = ciz(veri, tarih, tema, aktif=i, buyut=buyut, faz=tt / 4, baslik=baslik, yorum=yorum, yorum_alfa=min(1, tt / .5))
        p.stdin.write(img.tobytes())
    p.stdin.close(); p.wait()

def yorum_metni(veri, tarih):
    from il_ozel import hava_yorumu, emojisiz
    ts = tarih.isoformat()
    ilce_v = [{"il": a, **v[ts]} for a, v in veri["ilceler"].items() if ts in v]
    return emojisiz(hava_yorumu("Sivas", veri["merkez"], ilce_v, tarih)).strip()


if __name__ == "__main__":
    # kullanım: sivas_kart.py veri.json klasor [video] [ses]   (tema kis; ses için GOOGLE_TTS_API_KEY, yoksa Edge)
    veri = json.load(open(sys.argv[1], encoding="utf-8")); out = os.path.abspath(sys.argv[2]); os.makedirs(out, exist_ok=True)
    tarih = datetime.date.fromisoformat(veri.get("tarih"))
    yorum = yorum_metni(veri, tarih); print("Yorum:", yorum)
    ciz(veri, tarih, "kis", yorum=yorum).save(f"{out}/sivas_kart.jpg", quality=90)
    if "video" in sys.argv[3:]:
        sure, hazir = 16, None
        okunacak = yorum + " Takip etmeyi ve paylaşmayı unutmayın."
        if "ses" in sys.argv[3:]:
            from ses import ses_hazirla, gerekli_sure, sesli_ekle
            hazir = ses_hazirla(okunacak, f"{out}/sivas_kart_yorum.mp3")
            if hazir: sure = max(16, gerekli_sure(hazir[1]))
        mp4 = f"{out}/sivas_kart.mp4"
        video(veri, tarih, "kis", mp4, sure=sure, yorum=yorum)
        if hazir: print("Ses:", sesli_ekle(mp4, okunacak, sure=sure, hazir=hazir))
    print("ok")
