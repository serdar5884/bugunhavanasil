"""Okul tatili Reels/hikâyesinin 2., 3. ... sayfaları: iller tek tek belirir (önce il geneli, sonra ilçe bazında).
İlk sayfa kurumsal kart olarak kalır (kullanıcı isteği, Aralık 2026). Çok il varsa liste birkaç ekrana bölünür."""
import datetime, math, random, subprocess
from PIL import Image, ImageDraw, ImageFilter
from hava_bot import font, metni_sigdir

W, H, FPS = 1080, 1920, 30
SARI, BEYAZ, KIRMIZI = (255, 205, 0), (255, 255, 255), (226, 38, 52)
AYLAR = ["", "OCAK", "ŞUBAT", "MART", "NİSAN", "MAYIS", "HAZİRAN", "TEMMUZ", "AĞUSTOS", "EYLÜL", "EKİM", "KASIM", "ARALIK"]
GUNLER = ["PAZARTESİ", "SALI", "ÇARŞAMBA", "PERŞEMBE", "CUMA", "CUMARTESİ", "PAZAR"]
IL_EKRAN, ILCE_EKRAN = 5, 4   # bir ekranda en fazla il geneli satırı / ilçe bazında il
YER = 760                     # ilçe bazında ekranda satırlara ayrılan yükseklik (px)
ARALIK = 0.42                 # satırların arka arkaya gelme aralığı (sn)


def buyuk(s):
    return s.replace("i", "İ").replace("ı", "I").upper()


def zemin():
    im = Image.new("RGB", (W, H), (4, 12, 40)).convert("RGBA")
    p = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(p).ellipse([-300, 300, W + 300, 1700], fill=(30, 70, 170, 150))
    im.alpha_composite(p.filter(ImageFilter.GaussianBlur(220)))
    return im


def ease(t):
    t = max(0, min(1, t))
    return 1 - (1 - t) ** 3


def yazi(img, s, f, renk, cy, alfa=1.0, dy=0):
    if alfa <= 0:
        return
    k = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(k)
    d.text((W / 2 - d.textlength(s, font=f) / 2, cy - f.size * .6 + dy), s, font=f, fill=renk + (int(255 * alfa),))
    img.alpha_composite(k)


def satirlar(iller):
    """okul_tatil etiketleri ('Kars', 'Bolu (Gerede, Mengen)', 'Sakarya (yalnızca taşımalı eğitim)') ->
    (il geneli satırları, ilçe bazında satırlar)."""
    ig, ic = [], []
    for x in iller:
        il = x.split(" (")[0]
        if " (" not in x:
            ig.append((buyuk(il), "İL GENELİ", SARI if len(ig) % 2 == 0 else BEYAZ))
            continue
        ic_ = x.split(" (", 1)[1].rstrip(")")
        if "taşımalı" in ic_:
            alt = "YALNIZCA TAŞIMALI EĞİTİM"
        elif "bazı ilçeler" in ic_:
            alt = "BAZI İLÇELER"
        else:
            adlar = ic_.split(", ")
            alt = " • ".join(buyuk(a) for a in adlar)  # tüm ilçe adları (kullanıcı isteği); bolum() satırlara böler
        ic.append((buyuk(il), alt, SARI))
    return ig, ic


def ekranlar(iller):
    """[(başlık, satırlar), ...]; uzun listeler parçalara bölünür."""
    ig, ic = satirlar(iller)
    out = []
    k = -(-len(ig) // IL_EKRAN)               # ekran sayısı; iller ekranlara eşit dağıtılır (8 il -> 4 + 4)
    boy = -(-len(ig) // k) if k else 0
    for i in range(0, len(ig), boy or 1):
        out.append(("İL GENELİNDE TATİL" + (" (DEVAM)" if i else ""), ig[i:i + boy]))
    # ilçe bazında: ilçe adları uzun olabilir, ekranlar yüksekliğe göre doldurulur
    grup, h = [], 0
    for x in ic:
        hx = yukseklik([x])
        if grup and (h + hx > YER or len(grup) >= ILCE_EKRAN):
            out.append(("İLÇE BAZINDA TATİL" + (" (DEVAM)" if any(b.startswith("İLÇE") for b, _ in out) else ""), grup))
            grup, h = [], 0
        grup.append(x); h += hx
    if grup:
        out.append(("İLÇE BAZINDA TATİL" + (" (DEVAM)" if any(b.startswith("İLÇE") for b, _ in out) else ""), grup))
    return out


_OLC = ImageDraw.Draw(Image.new("RGB", (1, 1)))


def alt_satirlar(alt, boy):
    """Alt yazıyı (ilçe adları ' • ' ile) ekrana sığacak satırlara böler. Döner: (font, [satır, ...])."""
    for b in (int(boy * .48), int(boy * .44), int(boy * .40), int(boy * .36)):
        f = font("ExtraBold", b)
        out, s = [], ""
        for p in alt.split(" • "):
            aday = (s + " • " + p) if s else p
            if s and _OLC.textlength(aday, font=f) > W - 180:
                out.append(s); s = p
            else:
                s = aday
        out.append(s)
        if len(out) <= 3:
            break
    return f, out


def yukseklik(sat, boy=104):
    h = 0
    for ust, alt, _ in sat:
        h += boy * 1.02
        if alt:
            f, ss = alt_satirlar(alt, boy)
            h += f.size * 1.2 * len(ss) + f.size * .15
    return h


def bolum(img, t, baslik, sat, t_bas, t_son):
    if not (t_bas <= t < t_son):
        return
    cik = ease((t_son - t) / 0.35)
    yazi(img, baslik, font("Bold", 46), (190, 210, 255), 560, alfa=ease((t - t_bas) / .3) * cik)
    boy = 104 if len(sat) <= 6 and yukseklik(sat) <= YER else 92
    y = 650
    d = ImageDraw.Draw(img)
    for i, (ust, alt, renk) in enumerate(sat):
        a = ease((t - t_bas - .35 - i * ARALIK) / .35)
        f = metni_sigdir(d, ust, "Black", boy, W - 220)
        yazi(img, ust, f, renk, y + f.size * .5, alfa=a * cik, dy=(1 - a) * 40)
        y += f.size * 1.02
        if alt:
            fa, ss = alt_satirlar(alt, boy)
            if alt == "İL GENELİ":
                fa = font("ExtraBold", int(boy * .36))
            for s_ in ss:
                yazi(img, s_, fa, BEYAZ, y + fa.size * .4, alfa=a * cik, dy=(1 - a) * 40)
                y += fa.size * 1.2
            y += fa.size * .15


def ekran_suresi(sat):
    return .2 + .35 + ARALIK * len(sat) + (1.8 if any(s[1] for s in sat) else 1.5)


def uret(iller, gun, simdi, yol):
    """iller: okul_tatil'deki yeni il etiketleri; gun: tatil günü (date); simdi: datetime. Döner: (mp4 yolu, süre)."""
    ekr = ekranlar(iller)
    if not ekr:
        raise ValueError("il yok")
    sureler = [ekran_suresi(s) for _, s in ekr]
    sure = sum(sureler) + .3
    yakin = {0: " · BUGÜN", 1: " · YARIN"}.get((gun - simdi.date()).days, "")
    tarih = f"{gun.day} {AYLAR[gun.month]} {GUNLER[gun.weekday()]}{yakin}"
    taban = zemin()
    rnd = random.Random(3)
    kar = [(rnd.random() * W, rnd.random() * H, rnd.uniform(2, 5), rnd.uniform(40, 110)) for _ in range(70)]
    f1, f2, ft, fk = font("ExtraBold", 44), font("Bold", 34), font("ExtraBold", 38), font("SemiBold", 30)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                          "-crf", "20", "-movflags", "+faststart", yol], stdin=subprocess.PIPE)
    for k in range(int(sure * FPS)):
        t = k / FPS
        img = taban.copy()
        d = ImageDraw.Draw(img, "RGBA")
        for x, y, r, v in kar:  # kar taneleri yavaşça düşer
            yy = (y + v * t) % H
            d.ellipse([x - r, yy - r, x + r, yy + r], fill=(255, 255, 255, 150))
        w = d.textlength("BUGÜN", font=f1) + 12 + d.textlength("HAVA NASIL?", font=f2)
        x = W / 2 - w / 2
        d.text((x, 250), "BUGÜN", font=f1, fill=SARI)
        d.text((x + d.textlength("BUGÜN", font=f1) + 12, 258), "HAVA NASIL?", font=f2, fill=BEYAZ)
        nab = 1 + 0.04 * math.sin(t * 6)  # rozet hafif nabız atar
        fr = font("Black", int(40 * nab))
        rw = d.textlength("OKUL TATİLİ", font=fr)
        d.rounded_rectangle([W / 2 - rw / 2 - 34, 350 - 34 * nab, W / 2 + rw / 2 + 34, 350 + 34 * nab], radius=34, fill=KIRMIZI)
        d.text((W / 2 - rw / 2, 350 - fr.size * .62), "OKUL TATİLİ", font=fr, fill=BEYAZ)
        d.text((W / 2 - d.textlength(tarih, font=ft) / 2, 420), tarih, font=ft, fill=SARI)
        bas = 0.0
        for i, ((baslik, sat), sn) in enumerate(zip(ekr, sureler)):
            son = bas + sn if i < len(ekr) - 1 else sure + 1  # son ekran solmadan biter
            bolum(img, t, baslik, sat, bas, son)
            bas += sn
        s = "Kaynak: Valilik açıklamaları"
        d.text((W / 2 - d.textlength(s, font=fk) / 2, 1430), s, font=fk, fill=(200, 215, 255))
        d.rounded_rectangle([140, 1485, W - 140, 1493], radius=4, fill=(255, 255, 255, 60))
        d.rounded_rectangle([140, 1485, 140 + (W - 280) * min(1, t / sure), 1493], radius=4, fill=SARI)
        p.stdin.write(img.convert("RGB").tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg animasyonu yazamadı")
    return yol, sure


if __name__ == "__main__":  # örnek: python okul_anim.py ornek.mp4
    import sys
    ornek = ["Erzurum", "Kars", "Ardahan", "Ağrı", "Sivas", "Yozgat", "Kastamonu (A, B, C, D, E)", "Bolu (Gerede, Mengen)"]
    simdi = datetime.datetime.now()
    print(uret(ornek, simdi.date() + datetime.timedelta(days=1), simdi, sys.argv[1] if len(sys.argv) > 1 else "okul_anim.mp4"))
