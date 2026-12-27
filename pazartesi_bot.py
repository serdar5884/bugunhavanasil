"""'Pazartesi okul tatili olur mu?' Reels'i: MGM tahmininde o gün kar beklenen iller (iller tek tek belirir).
Kullanım: python pazartesi_bot.py --cikti yayin/pazartesi [--gun 2026-12-14] [--sadece 2026-12-12] [--demo]
Kar beklenen il yoksa video üretilmez (paylaşım olmaz). Tatil kararını valilikler verir; videoda tahmin olduğu açıkça yazar."""
import argparse, datetime, math, os, random, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw
import hava_bot as hb
from hava_bot import font, metni_sigdir, zil_ikon
from il_ozel import OLAY_ETIKET
from uyari_bot import PLAKA
from okul_anim import zemin, ease, yazi, buyuk, W, H, FPS, SARI, BEYAZ, KIRMIZI, AYLAR, GUNLER

TR = datetime.timezone(datetime.timedelta(hours=3))
AY_ADI = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
GUN_ADI = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
KAR = {k for k, v in OLAY_ETIKET.items() if v == "kar"} - {"KKY"}  # karla karışık yağmur kar sayılmaz
EKRAN = 7


def katman(img):
    k = Image.new("RGBA", img.size, (0, 0, 0, 0))
    return k, ImageDraw.Draw(k)


def pop(t, t0):
    a = ease((t - t0) / .35)
    return a, 1 + .25 * (1 - a)


def kar_illeri(gun, simdi):
    """MGM günlük tahmininde 'gun' tarihinde kar (hafif/yoğun) beklenen iller, en soğuktan."""
    no = (gun - simdi.date()).days + 1
    def al(il):
        for i in range(3):
            try:
                return hb.il_tahmin(il, no)
            except Exception as e:
                if i == 2:
                    print("MGM verisi alınamadı:", il, e)
                time.sleep(5 * (i + 1))
    v = list(ThreadPoolExecutor(10).map(al, PLAKA[1:]))
    eksik = [il for il, x in zip(PLAKA[1:], v) if not x]
    if len(eksik) > 8:
        sys.exit(f"HATA: {len(eksik)} ilin MGM verisi yok, paylaşılmadı")
    return sorted([x for x in v if x and x.get("hadise") in KAR], key=lambda x: (x["min"] if x["min"] is not None else 99))


def ekranlar(iller):
    k = -(-len(iller) // EKRAN)
    boy = -(-len(iller) // k)
    return [iller[i:i + boy] for i in range(0, len(iller), boy)]


def video(iller, gun, yol):
    gun_buyuk = GUNLER[gun.weekday()]
    tarih = f"{gun.day} {AYLAR[gun.month]} {gun_buyuk}"
    ekr = ekranlar(iller)
    A = 3.8
    sureler = [.6 + .4 * len(e) + 2.4 for e in ekr]
    B = A + sum(sureler)
    sure = B + 4.2
    taban = zemin()
    rnd = random.Random(5)
    kar = [(rnd.random() * W, rnd.random() * H, rnd.uniform(2, 6), rnd.uniform(60, 170)) for _ in range(110)]

    def kare(t):
        img = taban.copy()
        d = ImageDraw.Draw(img, "RGBA")
        for x, y, r, v in kar:
            yy = (y + v * t) % H
            xx = x + 18 * math.sin(t * 1.3 + y)
            d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=(255, 255, 255, 160))
        f1, f2 = font("ExtraBold", 44), font("Bold", 34)
        w = d.textlength("BUGÜN", font=f1) + 12 + d.textlength("HAVA NASIL?", font=f2)
        x = W / 2 - w / 2
        d.text((x, 250), "BUGÜN", font=f1, fill=SARI)
        d.text((x + d.textlength("BUGÜN", font=f1) + 12, 258), "HAVA NASIL?", font=f2, fill=BEYAZ)
        if t < A:  # 1. ekran: soru
            cik = ease((A - t) / .35)
            for s, boy, renk, cy, t0 in ((gun_buyuk, 150, SARI, 720, .0), ("OKUL TATİLİ", 118, BEYAZ, 880, .35)):
                a, k = pop(t, t0)
                yazi(img, s, metni_sigdir(d, s, "Black", int(boy * k), W - 120), renk, cy, alfa=a * cik)
            a, k = pop(t, .75)
            if a > 0:
                kk, ov = katman(img)
                fr = font("Black", int(110 * k))
                rw = ov.textlength("OLUR MU?", font=fr)
                ov.rounded_rectangle([W / 2 - rw / 2 - 50, 1040 - 80 * k, W / 2 + rw / 2 + 50, 1040 + 80 * k], radius=40,
                                     fill=KIRMIZI + (int(255 * a * cik),))
                img.alpha_composite(kk)
                yazi(img, "OLUR MU?", fr, BEYAZ, 1048, alfa=a * cik)
            yazi(img, tarih, font("ExtraBold", 44), SARI, 1210, alfa=ease((t - 1.2) / .4) * cik)
        elif t < B:  # 2. ekran(lar): kar beklenen iller
            bas = A
            for i, (e, sn) in enumerate(zip(ekr, sureler)):
                if bas <= t < bas + sn:
                    t2, cik = t - bas, ease((bas + sn - t) / .35)
                    bas_y = f"{gun_buyuk} KAR BEKLENEN İLLER" + (" (DEVAM)" if i else "")
                    yazi(img, bas_y, metni_sigdir(d, bas_y, "Black", 50, W - 120), BEYAZ, 420, alfa=ease(t2 / .3) * cik)
                    yazi(img, "MGM tahmini · en düşük / en yüksek", font("SemiBold", 32), (190, 210, 255), 478,
                         alfa=ease(t2 / .3) * cik)
                    y = 560
                    for j, r in enumerate(e):
                        a = ease((t2 - .5 - j * .4) / .35)
                        al = a * cik
                        if al > 0:
                            dx = (1 - a) * 120
                            kk, ov = katman(img)
                            ov.rounded_rectangle([110 + dx, y, W - 110 + dx, y + 104], radius=26, fill=(255, 255, 255, int(28 * al)))
                            s = f"{r['min']}° / {r['max']}°"
                            fs = font("ExtraBold", 54)
                            sw = ov.textlength(s, font=fs)
                            fi = metni_sigdir(ov, buyuk(r["il"]), "Black", 64, W - 300 - sw)
                            ov.text((150 + dx, y + 52 - fi.size * .62), buyuk(r["il"]), font=fi,
                                    fill=(SARI if j % 2 == 0 else BEYAZ) + (int(255 * al),))
                            ov.text((W - 150 - sw + dx, y + 52 - fs.size * .62), s, font=fs, fill=(150, 205, 255, int(255 * al)))
                            img.alpha_composite(kk)
                        y += 122
                bas += sn
        else:  # son ekran: karar valiliklerin + çağrı
            t3 = t - B
            yazi(img, "TATİL KARARINI", font("Black", 80), BEYAZ, 640, alfa=ease(t3 / .35))
            yazi(img, "VALİLİKLER VERİR", font("Black", 92), SARI, 750, alfa=ease((t3 - .3) / .35))
            yazi(img, "Açıklanınca ilk biz paylaşacağız.", font("Bold", 46), BEYAZ, 880, alfa=ease((t3 - .8) / .35))
            a, k = pop(t3, 1.4)
            if a > 0:
                kk, ov = katman(img)
                fy = font("Black", int(58 * k))
                s = "İLİNİ YORUMLARA YAZ!"
                sw = ov.textlength(s, font=fy)
                ov.rounded_rectangle([W / 2 - sw / 2 - 40, 1030 - 56 * k, W / 2 + sw / 2 + 40, 1030 + 56 * k], radius=28, fill=SARI + (int(255 * a),))
                ov.text((W / 2 - sw / 2, 1030 - fy.size * .62), s, font=fy, fill=(4, 12, 40, int(255 * a)))
                img.alpha_composite(kk)
            a = ease((t3 - 2.0) / .4)
            if a > 0:
                s = "Takip et, bildirimleri aç"
                fz = font("Bold", 40)
                sw = d.textlength(s, font=fz)
                kk, ov = katman(img)
                zil_ikon(ov, W / 2 - sw / 2 - 40, 1168, 34, (255, 205, 0, int(255 * a)))
                img.alpha_composite(kk)
                yazi(img, s, fz, BEYAZ, 1190, alfa=a)
        d = ImageDraw.Draw(img, "RGBA")
        d.rounded_rectangle([140, 1485, W - 140, 1493], radius=4, fill=(255, 255, 255, 60))
        d.rounded_rectangle([140, 1485, 140 + (W - 280) * min(1, t / sure), 1493], radius=4, fill=SARI)
        return img.convert("RGB")

    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-crf", "20",
                          "-movflags", "+faststart", yol], stdin=subprocess.PIPE)
    for k in range(int(sure * FPS)):
        p.stdin.write(kare(k / FPS).tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg video yazamadı")
    return yol


def aciklama(iller, gun):
    ad = GUN_ADI[gun.weekday()]
    adlar = [x["il"] for x in iller]
    liste = ", ".join(adlar[:-1]) + " ve " + adlar[-1] if len(adlar) > 1 else adlar[0]
    return (f"❄️🏫 {buyuk(ad)} OKUL TATİLİ OLUR MU?\n\n"
            f"MGM tahminlerine göre {gun.day} {AY_ADI[gun.month]} {ad} günü {len(adlar)} ilde kar yağışı bekleniyor: {liste}.\n\n"
            "Okul tatili kararını valilikler verir; bu paylaşım bir tahmindir. Karar açıklanınca ilk biz paylaşacağız.\n\n"
            "İlinde tatil olur mu? Yorumlara ilini yaz! 👇\n\n"
            "Kaynak: MGM\n\n#okultatili #kar #havadurumu #bugunhavanasil")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--cikti", default="yayin/pazartesi")
    a.add_argument("--gun", help="tatil sorulan gün (varsayılan: gelecek Pazartesi)")
    a.add_argument("--sadece", help="yalnızca bu tarihte (TR) çalış; yıllık zamanlamada tekrar paylaşılmasın")
    a.add_argument("--demo", action="store_true")
    a = a.parse_args()
    simdi = datetime.datetime.now(TR)
    if a.sadece and simdi.date().isoformat() != a.sadece:
        return print(f"Bugün {simdi.date()}, yalnızca {a.sadece} tarihinde çalışır")
    gun = datetime.date.fromisoformat(a.gun) if a.gun else simdi.date() + datetime.timedelta(days=(7 - simdi.weekday()) % 7 or 7)
    if a.demo:
        iller = [dict(il=il, min=mn, max=mx) for il, mn, mx in (("Erzurum", -14, -3), ("Kars", -15, -4), ("Ardahan", -16, -5),
                 ("Ağrı", -13, -2), ("Bayburt", -12, -3), ("Sivas", -8, 0), ("Van", -9, 0), ("Kastamonu", -6, 1))]
    else:
        iller = kar_illeri(gun, simdi)
    if not iller:
        return print(f"{gun}: kar beklenen il yok, paylaşılmadı")
    os.makedirs(a.cikti, exist_ok=True)
    for f in ("reels.mp4", "caption.txt"):
        if os.path.exists(os.path.join(a.cikti, f)):
            os.remove(os.path.join(a.cikti, f))
    video(iller, gun, os.path.join(a.cikti, "reels.mp4"))
    open(os.path.join(a.cikti, "caption.txt"), "w", encoding="utf-8").write(aciklama(iller, gun))
    print(f"{gun}: {len(iller)} ilde kar bekleniyor -> video hazır:", ", ".join(x["il"] for x in iller))


if __name__ == "__main__":
    main()
