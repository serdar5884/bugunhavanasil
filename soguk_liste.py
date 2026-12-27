#!/usr/bin/env python3
"""Bu gece sıfır ve sıfırın altına inecek iller: sıralı liste kartları (1080x1350, 2 sütun x 8 satır / sayfa; büyük, okunur yazı).
Veri: MGM il merkezi günlük tahmini (yarının en düşüğü = bu gecenin / sabahın en düşüğü).
Kullanım: python soguk_liste.py [klasör] [--demo]"""
import datetime, math, os, random, sys
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFilter

import hava_bot as hb
from hava_bot import font, destek_bandi, yorum_cagrisi, BOLGELER

W, H = 1080, 1350
SATIR, SUTUN = 8, 2   # sayfa başına 16 il: telefonda okunur büyüklük (32 il sığdırınca yazı çok küçüktü)
EN_FAZLA_SAYFA = 6  # 81 ilin tamamı sığar; kaydırmalı gönderi en fazla 10 görsel
TR = datetime.timezone(datetime.timedelta(hours=3))
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
SARI = (255, 205, 0)
LAC = (10, 24, 52)


def veri_al(demo=False, gun=2):
    iller = [il for v in BOLGELER.values() for il in v]
    if demo:
        rnd = random.Random(11)
        sogukluk = {"Ardahan": -21, "Erzurum": -18, "Kars": -16, "Ağrı": -13, "Sivas": -10, "Bolu": -10, "Van": -11}
        return [{"il": il, "min": sogukluk.get(il, rnd.randint(-9, 6))} for il in iller]

    def al(il):
        try:
            return hb.il_tahmin(il, gun)
        except Exception as e:
            print("Veri alınamadı:", il, e)
            return None
    with ThreadPoolExecutor(max_workers=6) as ex:
        return [v for v in ex.map(al, iller) if v and v.get("min") is not None]


def zemin():
    ust, alt = (6, 18, 44), (30, 96, 170)
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(H):
        k = (y / H) ** 1.1
        d.line([(0, y), (W, y)], fill=tuple(int(ust[i] * (1 - k) + alt[i] * k) for i in range(3)))
    im = im.convert("RGBA")
    buz = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(buz)
    bd.ellipse([-W * .2, -H * .25, W * 1.2, H * .22], fill=(150, 215, 255, 70))   # üstte buzlu parıltı
    bd.ellipse([W * .2, H * .8, W * 1.3, H * 1.3], fill=(120, 200, 255, 60))
    im.alpha_composite(buz.filter(ImageFilter.GaussianBlur(110)))
    rnd = random.Random(5)
    kd = ImageDraw.Draw(im, "RGBA")
    for _ in range(70):  # sabit kar taneleri
        x, y, r = rnd.random() * W, rnd.random() * H, rnd.uniform(1.5, 5)
        if 20 < y < 300:  # başlık yazısının arkasında kalmasın
            continue
        kd.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, rnd.randint(70, 190)))
    return im


def renk(sic):
    """Sıcaklığa göre hap rengi: ne kadar soğuksa o kadar koyu/doygun mavi."""
    if sic <= -10:
        return (37, 99, 235, 245), (255, 255, 255)
    if sic <= -5:
        return (56, 150, 245, 235), (255, 255, 255)
    if sic <= -1:
        return (147, 205, 252, 235), LAC
    return (214, 236, 252, 235), LAC


def sayfa(satirlar, ilk_no, toplam, tarih, no, n_sayfa, yol):
    img = zemin().convert("RGB")  # RGB üzerine RGBA çizim: saydamlık karışır
    d = ImageDraw.Draw(img, "RGBA")
    d.text((50, 46), "BUGÜN", font=font("ExtraBold", 36), fill=SARI)
    d.text((50 + d.textlength("BUGÜN", font=font("ExtraBold", 36)) + 10, 54), "HAVA NASIL?", font=font("Bold", 28), fill="white")
    # başlık
    f1 = hb.metni_sigdir(d, "BU GECE DONACAK İLLER", "Black", 82, W - 100)
    d.text((50, 100), "BU GECE DONACAK İLLER", font=f1, fill="white")
    alt = f"{GUNLER[tarih.weekday()]} gecesi · sıfır ve altına inecek {toplam} il"
    d.text((50, 196), alt, font=font("Bold", 36), fill=SARI)
    d.text((50, 244), "Gece en düşük sıcaklık tahmini", font=font("Regular", 28), fill=(215, 232, 255, 220))
    top, alt_y = 300, H - 250
    sh = (alt_y - top) / SATIR
    gen = (W - 100 - 30) / 2
    for j, (il, sic) in enumerate(satirlar):
        s, r = divmod(j, SATIR)
        x0 = 50 + s * (gen + 30)
        y0 = top + r * sh
        kutu = [x0, y0 + 4, x0 + gen, y0 + sh - 4]
        h = kutu[3] - kutu[1]
        d.rounded_rectangle(kutu, radius=int(h * .42), fill=(8, 28, 66, 215), outline=(255, 255, 255, 60), width=2)
        orta = (kutu[1] + kutu[3]) / 2
        no_s = f"{ilk_no + j}"
        fn = font("ExtraBold", int(h * .40))
        d.text((x0 + 22, orta - fn.size * .62), no_s, font=fn, fill=SARI)
        no_w = d.textlength("88", font=fn) + 18          # numara sütunu genişliği (iki haneli numaralar dahil)
        ft = font("Black", int(h * .40))
        pill_w = d.textlength("-18°C", font=ft) + 44      # sıcaklık hapı için ayrılan yer
        fi = hb.metni_sigdir(d, il, "ExtraBold", int(h * .46), gen - 22 - no_w - pill_w - 16)
        d.text((x0 + 22 + no_w, orta - fi.size * .62), il, font=fi, fill="white")
        dolgu, yazi = renk(sic)
        t = f"{sic}°C"
        tw = d.textlength(t, font=ft)
        px0, px1 = x0 + gen - tw - 40, x0 + gen - 8
        d.rounded_rectangle([px0, kutu[1] + 5, px1, kutu[3] - 5], radius=int(h * .35), fill=dolgu)
        d.text(((px0 + px1) / 2 - tw / 2, orta - ft.size * .6), t, font=ft, fill=yazi)
    # alt bilgi
    if n_sayfa > 1:
        for i in range(n_sayfa):
            r = 8
            x = W / 2 - (n_sayfa - 1) * 15 + i * 30
            d.ellipse([x - r, alt_y + 6 - r, x + r, alt_y + 6 + r], fill=(255, 255, 255, 245 if i == no - 1 else 90))
        if no < n_sayfa:
            s = "Devamı sonraki sayfada  >>"
            d.text((W - 50 - d.textlength(s, font=font("Bold", 30)), alt_y - 4), s, font=font("Bold", 30), fill=SARI)
    yorum_cagrisi(d, 50, H - 205, W - 50, H - 148)
    destek_bandi(d, 50, H - 135, W - 50, H - 45)
    d.text((50, H - 36), "Kaynak: Meteoroloji Genel Müdürlüğü (il merkezi tahminleri)", font=font("Regular", 22), fill=(255, 255, 255, 190))
    img.convert("RGB").save(yol, quality=93)
    return yol


DURUM = "soguk_durum.json"
EN_AZ_IL = 20          # liste bundan kısaysa paylaşılmaz (az il = ilgi çekmez)
ARA_GUN = 2            # iki paylaşım arası en az gün: sürekli aynı içerik olmasın


def aciklama(donan, tarih):
    ilk3 = ", ".join(v["il"] for v in donan[:3])
    return (f"🥶 Bu gece {len(donan)} ilde termometre sıfıra ve altına iniyor!\n\n"
            f"En soğuk 3 il: {ilk3}. En düşük sıcaklık {donan[0]['min']}°C ({donan[0]['il']}).\n\n"
            f"👉 Senin ilin kaçıncı sırada? Kaydırıp bak, yorumlara ilini yaz, sana özel tahmini hemen verelim.\n\n"
            f"❄️ Musluklar, kombi ve arabalar için önlem al; sevdiklerine haber ver.\n"
            f"📤 Sevdiklerinle paylaş, bildirimleri aç 👉 @bugun.hava.nasil\n\n"
            f"Kaynak: Meteoroloji Genel Müdürlüğü il merkezi tahminleri\n"
            f"#havadurumu #soğukhava #meteoroloji #don #kış")


def eski_kartlar(donan, tarih, klasor):
    ks = SATIR * SUTUN
    for f in os.listdir(klasor):  # yarım kalan yeni sayfalar karışmasın
        if f.endswith(".jpg"): os.remove(os.path.join(klasor, f))
    sayfalar = [donan[i:i + ks] for i in range(0, len(donan), ks)][:EN_FAZLA_SAYFA]
    return [sayfa([(v["il"], v["min"]) for v in sy], i * ks + 1, len(donan), tarih, i + 1, len(sayfalar),
                  os.path.join(klasor, f"soguk_{i + 1}.jpg")) for i, sy in enumerate(sayfalar)]


def uret(klasor, demo=False):
    import json
    os.makedirs(klasor, exist_ok=True)
    for f in os.listdir(klasor):
        os.remove(os.path.join(klasor, f))
    simdi = datetime.datetime.now(TR)
    if not demo:
        if simdi.month not in (11, 12, 1, 2, 3):
            print("Kış ayı değil, atlandı"); return []
        try:
            son = datetime.date.fromisoformat(json.load(open(DURUM)).get("son", "2000-01-01"))
        except Exception:
            son = datetime.date(2000, 1, 1)
        if (simdi.date() - son).days < ARA_GUN:
            print(f"Son paylaşım {son}, {ARA_GUN} gün dolmadı, atlandı"); return []
    gun = 2 if simdi.hour >= 14 else 1   # akşam: yarının en düşüğü = bu gece/şafak
    tarih = simdi.date()                 # "X gecesi": akşam paylaşımı için bugünün gecesi
    veri = veri_al(demo, gun)
    if len(veri) < 70:
        print(f"Yeterli veri yok ({len(veri)} il), atlandı"); return []
    donan = sorted([v for v in veri if v["min"] <= 0], key=lambda v: (v["min"], v["il"]))
    print(f"{len(veri)} il verisi, sıfır ve altı: {len(donan)} il")
    if len(donan) < EN_AZ_IL and not demo:
        print("Donacak il sayısı az, kart üretilmedi"); return []
    yeni = False
    try:  # kırmızı siyah "SON DAKİKA" tasarımı (Serdar, 27 Ara 2026); olmazsa önceki mavi kartlar
        import haber_kirmizi
        yollar = haber_kirmizi.don_listesi(donan, tarih, klasor); yeni = True
    except Exception as e:
        print("::warning::Kırmızı siyah liste üretilemedi, önceki tasarım kullanılıyor:", e)
        yollar = eski_kartlar(donan, tarih, klasor)
    open(os.path.join(klasor, "caption.txt"), "w", encoding="utf-8").write(aciklama(donan, tarih))
    try:  # hikâye: ilk sayfa dikey
        if not yeni:
            import ulke_bot as ub
            ub.dikey(yollar[0], os.path.join(klasor, "hikaye.jpg"))
    except Exception as e:
        print("Hikâye görseli üretilemedi:", e)
    if not demo:
        json.dump({"son": simdi.date().isoformat(), "il": len(donan)}, open(DURUM, "w"))
    return yollar


if __name__ == "__main__":
    k = next((a for a in sys.argv[1:] if not a.startswith("--")), "yayin/soguk")
    print(uret(k, "--demo" in sys.argv))
