#!/usr/bin/env python3
"""@sivasta.hava.nasil profilinde sabitlenecek tanıtım: animasyonlu sesli Reels + 4 kartlı gönderi.
Ana sayfanın tanitim_reels.py tasarımını kullanır, metinler Sivas'a göre.
Kullanım: python sivas_tanitim.py [klasör] [--sessiz] [--video-yok]   (varsayılan: yayin/sivas_tanitim)"""
import math, os, sys
from PIL import ImageDraw
import hava_bot
import tanitim_reels as tr
from tanitim_reels import W, SARI, LACI, BEYAZ, M, kis, out_cubic, out_back, yazi, ikon, panel, balon
from hava_bot import font

HESAP = "@sivasta.hava.nasil"
tr.HESAP = HESAP
hava_bot.HESAP = HESAP  # kapaktaki sarı destek bandı

tr.SES_METNI = ("Sivas'ta hava nasıl? Sayfamıza hoş geldin! "
                "Her sabah bugünün, her akşam yarının havası, merkez ve on altı ilçe için burada. "
                "Sivas'ta okul tatili kararları ile turuncu ve kırmızı meteoroloji uyarıları anında. "
                "Yorumlara ilçeni yaz, hemen cevaplayalım. "
                "Takip et, bildirimleri aç; hiçbir uyarıyı kaçırma!")


def ust_serit(img, H, alfa=1.0):
    f1, f2 = font("ExtraBold", 40), font("Bold", 30)
    d = ImageDraw.Draw(img, "RGBA")
    a1, a2 = "SİVAS'TA", "HAVA NASIL?"
    g = d.textlength(a1, font=f1) + 12 + d.textlength(a2, font=f2)
    x, y = W / 2 - g / 2, 70 if H > 1500 else 44
    a = int(255 * alfa)
    d.text((x, y), a1, font=f1, fill=SARI + (a,))
    d.text((x + d.textlength(a1, font=f1) + 12, y + 11), a2, font=f2, fill=BEYAZ + (a,))


def s_giris(img, t, H):
    cy = M(H, 0.42, 0.5)
    for i, (tip, dx, dy, s) in enumerate([("gunes", -170, -330, 300), ("bulut", 150, -300, 280), ("kar", 300, -470, 150)]):
        p = out_back(kis(t, .05 + i * .14, .65 + i * .14))
        ikon(img, tip, s, W / 2 + dx, cy + dy + math.sin(t * 2.2 + i) * 10, olcek=p, alfa=min(1, p * 1.4))
    p1 = out_back(kis(t, .45, .95), 2.2)
    yazi(img, "Sivas'ta", "Black", 120, BEYAZ, W / 2, cy - 15, olcek=.6 + .4 * p1, alfa=kis(t, .45, .7))
    p2 = kis(t, .85, 1.3)
    yazi(img, "hava nasıl?", "Black", 150, SARI, W / 2, cy + 125, olcek=2.2 - 1.2 * out_cubic(p2), alfa=p2,
         aci=(1 - out_cubic(p2)) * -6)
    p3 = out_cubic(kis(t, 1.5, 2.1))
    yazi(img, "Sivas'ın havası, her gün", "Regular", 50, BEYAZ, W / 2, cy + 280 + 40 * (1 - p3), alfa=p3)
    yazi(img, "tek sayfada.", "Bold", 50, BEYAZ, W / 2, cy + 345 + 40 * (1 - p3), alfa=p3)


def s_sayilar(img, t, H):
    cy = M(H, 0.44, 0.5)
    p0 = out_cubic(kis(t, 0, .4))
    yazi(img, "Bir bakışta Sivas", "Black", 78, BEYAZ, W / 2, cy - 420 + 30 * (1 - p0), alfa=p0)
    kutular = [("17", "ilçe", 17), ("2", "kez / gün", 2), ("24", "saat uyarı", 24)]
    gen, ara = 300, 30
    x0 = W / 2 - (3 * gen + 2 * ara) / 2
    for i, (son, etiket, n) in enumerate(kutular):
        p = out_back(kis(t, .2 + i * .22, .75 + i * .22))
        if p <= 0:
            continue
        x = x0 + i * (gen + ara)
        y = cy - 190 + 80 * (1 - min(1, p))
        panel(img, [x, y, x + gen, y + 330], 44, (255, 255, 255, 34), (255, 255, 255, 90), alfa=min(1, p))
        sayi = str(int(round(n * out_cubic(kis(t, .3 + i * .22, 1.4 + i * .22)))))
        yazi(img, sayi, "Black", 150, SARI, x + gen / 2, y + 130, alfa=min(1, p))
        yazi(img, etiket, "Bold", 46, BEYAZ, x + gen / 2, y + 255, alfa=min(1, p))
    p4 = out_cubic(kis(t, 1.5, 2.1))
    panel(img, [W / 2 - 400, cy + 230, W / 2 + 400, cy + 350], 60, SARI + (255,), alfa=p4)
    yazi(img, "Sabah 06:50 • Akşam 20:20", "Black", 52, LACI, W / 2, cy + 290, olcek=.85 + .15 * p4, alfa=p4)
    yazi(img, "Merkez ve ilçeler, bugün + yarın", "Regular", 46, BEYAZ, W / 2, cy + 420, alfa=out_cubic(kis(t, 1.9, 2.5)))


MADDELER = [("kar", "Sivas'ta okul tatili", "Valilik kararları, anında"),
            ("firtina", "Turuncu ve kırmızı uyarılar", "Meteoroloji Genel Müdürlüğü"),
            ("gunes", "Sabah: bugün hava nasıl?", "Merkez ve 16 ilçe, sesli"),
            ("bulut", "Akşam: yarın Sivas'ta", "İlçe ilçe haritalı video")]


def s_neler(img, t, H):
    cy = M(H, 0.45, 0.52)
    p0 = out_cubic(kis(t, 0, .45))
    yazi(img, "Bu sayfada", "Regular", 60, BEYAZ, W / 2, cy - 470 + 30 * (1 - p0), alfa=p0)
    yazi(img, "neler var?", "Black", 100, SARI, W / 2, cy - 385 + 30 * (1 - p0), alfa=p0)
    y = cy - 270
    for i, (tip, ust, alt) in enumerate(MADDELER):
        p = out_cubic(kis(t, .35 + i * .38, .95 + i * .38))
        if p > 0:
            dx = (1 - p) * 700
            panel(img, [70 + dx, y, W - 70 + dx, y + 150], 40, (255, 255, 255, 40), (255, 255, 255, 80), alfa=p)
            vur = 1 + .18 * math.sin(math.pi * kis(t, .8 + i * .38, 1.3 + i * .38))
            ikon(img, tip, 110, 160 + dx, y + 75, olcek=vur, alfa=p)
            d = ImageDraw.Draw(img, "RGBA")
            d.text((250 + dx, y + 26), ust, font=font("Black", 46), fill=BEYAZ + (int(255 * p),))
            d.text((250 + dx, y + 86), alt, font=font("Regular", 36), fill=(205, 225, 255, int(255 * p)))
        y += 172


def s_yorum(img, t, H):
    cy = M(H, 0.44, 0.52)
    p0 = out_cubic(kis(t, 0, .45))
    yazi(img, "Yorumlara", "Regular", 64, BEYAZ, W / 2, cy - 450 + 30 * (1 - p0), alfa=p0)
    yazi(img, "ilçeni yaz!", "Black", 110, SARI, W / 2, cy - 360 + 30 * (1 - p0), alfa=p0)
    soru = "İmranlı yarın nasıl?"
    n = int(len(soru) * kis(t, .5, 1.5))
    p1 = out_back(kis(t, .3, .7))
    if p1 > 0:
        imlec = "|" if (n < len(soru) and int(t * 4) % 2 == 0) else ""
        balon(img, 90, cy - 230, 760, "sen", [soru[:n] + imlec], (255, 255, 255, 240), LACI, alfa=min(1, p1))
    if 1.7 < t < 2.4:
        panel(img, [W - 330, cy - 40, W - 90, cy + 50], 45, (30, 60, 120, 235))
        d = ImageDraw.Draw(img, "RGBA")
        for i in range(3):
            zipla = max(0, math.sin((t * 7) - i * .9)) * 12
            d.ellipse([W - 270 + i * 55 - 12, cy + 5 - zipla - 12, W - 270 + i * 55 + 12, cy + 5 - zipla + 12], fill=(255, 255, 255, 230))
    p2 = out_back(kis(t, 2.4, 2.85))
    if p2 > 0:
        satirlar = ["İmranlı, yarın: Kar yağışlı", "En yüksek -1°, en düşük -9°", "Rüzgâr kuzeyden, 15 km/sa"]
        balon(img, 210, cy - 60 + 40 * (1 - min(1, p2)), W - 70, HESAP, satirlar, (22, 52, 110, 240), BEYAZ, alfa=min(1, p2),
              f=font("Bold", 42))
        ikon(img, "kar", 110, W - 140, cy - 40, olcek=min(1, p2), aci=math.sin(t * 2) * 8)
    p3 = out_cubic(kis(t, 3.1, 3.6))
    yazi(img, "Merkez, ilçe ya da gün yazabilirsin", "Bold", 44, BEYAZ, W / 2, cy + 330, alfa=p3)
    yazi(img, "örnek cevaptır", "Regular", 30, (190, 210, 240), W / 2, cy + 390, alfa=p3 * .8)


tr.ust_serit = ust_serit
tr.SAHNE_F.update(giris=s_giris, sayilar=s_sayilar, neler=s_neler, yorum=s_yorum)  # takip sahnesi HESAP ile aynı kalır

CAPTION = ("🌤 Sivas'ta hava nasıl?\n\n"
           "Sayfamıza hoş geldin! Her sabah bugünün, her akşam yarının hava durumu; Sivas merkez ve 16 ilçe için burada.\n\n"
           "📍 Bu sayfada:\n"
           "🏫 Sivas'ta okul tatili kararları\n"
           "⚠️ Sivas için turuncu ve kırmızı kodlu meteorolojik uyarılar\n"
           "☀️ Sabah 06:50: bugün merkez ve ilçelerde hava\n"
           "🌙 Akşam 20:20: yarın Sivas'ta hava, ilçe ilçe harita\n\n"
           "💬 Yorumlara ilçeni ya da günü yaz; Meteoroloji Genel Müdürlüğü verisiyle cevaplayalım!\n\n"
           "🔔 Takip et, bildirimleri aç, hiçbir uyarıyı kaçırma.\n"
           f"📤 Sivaslı sevdiklerinle paylaş 👉 {HESAP}\n\n"
           "#Sivas #sivashava #sivashavadurumu #sivasokultatili #havadurumu")

if __name__ == "__main__":
    k = next((a for a in sys.argv[1:] if not a.startswith("--")), "yayin/sivas_tanitim")
    os.makedirs(k, exist_ok=True)
    if "--video-yok" not in sys.argv:
        out, sesli = tr.video(k, sessiz="--sessiz" in sys.argv)
        print("Reels:", out, "(sesli)" if sesli else "(müzikli, sessiz)")
    print("Kartlar:", tr.kartlar(k))
    open(os.path.join(k, "caption.txt"), "w", encoding="utf-8").write(CAPTION)
