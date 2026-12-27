#!/usr/bin/env python3
"""
Yurt geneli önemli hava gelişmeleri – MGM'nin 81 il tahmininden otomatik tespit:
  KAR GELİYOR!            yarın/öbür gün en az 8 ilde kar
  KUVVETLİ YAĞIŞ GELİYOR! en az 8 ilde MGM "kuvvetli" yağış kodu
  YAĞMURLU HAVA GELİYOR!  bir önceki gün ≤20 ilde yağış varken en az 40 ilde yağış
  SOĞUK HAVA DALGASI!     en az 30 ilde en yüksek sıcaklık bir önceki güne göre 6°C+ düşüyor
  SICAKLIKLAR X DERECE YÜKSELİYOR/DÜŞÜYOR!  20+ ilde 5°C ya da 8+ ilde 8°C değişim (bir önceki güne göre)
  KUVVETLİ RÜZGAR!        en az 8 ilde kuvvetli rüzgar
Her gelişme (tür + tarih) bir kez paylaşılır: 4:5 gönderi + hikâye.

Kullanım: python ulke_bot.py --cikti yayin/ulke      (--demo: örnek veri)
"""
import argparse, datetime, json, os, random
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageEnhance
from hava_bot import (BOLGELER, HADISE, mgm_get, merkezleri_yukle, sahne_ciz, font, destek_bandi, yorum_cagrisi,
                      metni_sigdir, W, H, HESAP)
from haber_bot import bulunma
from reels_bot import dikey

TR = datetime.timezone(datetime.timedelta(hours=3))
DURUM = "ulke_durum.json"
SARI = (255, 205, 0)
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
AYLAR = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
IL_BOLGE = {il: b for b, iller in BOLGELER.items() for il in iller}
KAR, KARMA = {"K", "HKY", "YKY"}, {"KKY"}  # karla karışık yağmur ayrı sayılır, kar diye geçmez (Serdar, 27 Ara 2026)
KUVVETLI_YAGIS = {"KY", "KSY", "KGY"}  # sadece MGM'nin "kuvvetli" kodları
YAGISLI = {"HY", "Y", "KY", "HSY", "SY", "KSY", "MSY", "GSY", "KGY", "KKY", "HHY"}
RUZGAR = {"GKR", "KKR", "R"}


def tum_tahminler():
    merkez = merkezleri_yukle()

    def al(il):
        t = mgm_get(f"/tahminler/gunluk?istno={merkez[il]}")
        t = t[0] if isinstance(t, list) else t
        g = {}
        for i in range(1, 6):
            tarih = str(t.get(f"tarihGun{i}", ""))[:10]
            if tarih:
                g[tarih] = {"hadise": t.get(f"hadiseGun{i}"), "max": t.get(f"enYuksekGun{i}"), "min": t.get(f"enDusukGun{i}")}
        return il, g

    with ThreadPoolExecutor(max_workers=6) as ex:
        return dict(ex.map(al, IL_BOLGE))


def demo_tahminler():
    rnd = random.Random(3)
    bugun = datetime.datetime.now(TR).date()
    v = {}
    for il, b in IL_BOLGE.items():
        g = {}
        for k in range(4):
            tr = (bugun + datetime.timedelta(days=k)).isoformat()
            soguk = b in ("Doğu Anadolu", "Karadeniz", "İç Anadolu") and k >= 1
            h = rnd.choice(["K", "HKY", "YKY"]) if soguk and rnd.random() < .6 else rnd.choice(["PB", "CB", "Y", "A"])
            mx = rnd.randint(14, 20) - (9 if k >= 1 else 0)
            g[tr] = {"hadise": h, "max": mx, "min": mx - rnd.randint(5, 9)}
        v[il] = g
    return v


def gun_adi(tarih):
    bugun = datetime.datetime.now(TR).date()
    return "Yarın" if tarih == bugun + datetime.timedelta(days=1) else GUNLER[tarih.weekday()]


def tespit(veri):
    bugun = datetime.datetime.now(TR).date()
    olaylar = []
    for k in (1, 2):  # yarın ve öbür gün
        tarih = bugun + datetime.timedelta(days=k)
        t, onceki = tarih.isoformat(), (tarih - datetime.timedelta(days=1)).isoformat()
        g = {il: d[t] for il, d in veri.items() if t in d}
        if len(g) < 60:
            continue

        def say(kodlar):
            return sorted([il for il, x in g.items() if x["hadise"] in kodlar], key=lambda il: list(IL_BOLGE).index(il))

        kar = say(KAR)
        if len(kar) >= 5:
            en_soguk = min(kar, key=lambda il: g[il]["min"] if g[il]["min"] is not None else 99)
            karma = say(KARMA)
            olaylar.append({"tur": "KAR", "baslik": "KAR GELİYOR!", "sahne": "karli", "iller": kar, "karma": karma, "tarih": tarih,
                            "ek": (f"Ayrıca {len(karma)} ilde karla karışık yağmur bekleniyor. " if karma else "") + f"En düşük sıcaklık {bulunma(en_soguk)} {g[en_soguk]['min']}°C olacak."})
        yagis = say(KUVVETLI_YAGIS)
        if len(yagis) >= 8:
            olaylar.append({"tur": "YAGIS", "baslik": "KUVVETLİ YAĞIŞ GELİYOR!", "sahne": "firtinali", "iller": yagis, "tarih": tarih,
                            "ek": "Sel ve su baskınlarına karşı dikkatli olun."})
        # Yağışlı havaya geçiş: bir önceki gün az ilde yağış varken bu gün çok ilde
        yagisli, onceki_yagisli = say(YAGISLI), [il for il, d in veri.items() if onceki in d and d[onceki]["hadise"] in YAGISLI]
        karma_not = f"Bunların {len(say(KARMA))} ilinde yağmur karla karışık olacak. " if say(KARMA) else ""
        if len(yagisli) >= 40 and len(onceki_yagisli) <= 20:
            olaylar.append({"tur": "YAGMUR", "baslik": "YAĞMURLU HAVA GELİYOR!", "sahne": "yagmurlu", "iller": yagisli, "tarih": tarih,
                            "ek": karma_not + "Şemsiyenizi yanınıza almayı unutmayın."})
        elif len(yagisli) >= 25:  # yağışlı hava sürüyor: yine de çok ili ilgilendiren gün
            olaylar.append({"tur": "YAGMUR", "baslik": "YAĞMUR DEVAM EDİYOR!", "sahne": "yagmurlu", "iller": yagisli, "tarih": tarih,
                            "ek": karma_not + "Şemsiyenizi yanınıza almayı unutmayın."})
        # Güneşli havaya dönüş: önceki gün çok ilde yağış, bu gün çok ilde açık/az bulutlu
        acik = say({"A", "AB"})
        if len(acik) >= 40 and len(onceki_yagisli) >= 20:
            olaylar.append({"tur": "GUNES", "baslik": "GÜNEŞ GERİ DÖNÜYOR!", "sahne": "gunesli", "iller": acik, "tarih": tarih,
                            "fiil": "yağışlı havanın ardından açık ve az bulutlu hava bekleniyor",
                            "ek": "Çamaşır ve dışarıdaki işler için güzel bir gün."})
        # Ayaz / don: gece sıcaklığı -3°C ve altına inen il sayısı
        ayaz = sorted([il for il, x in g.items() if x["min"] is not None and x["min"] <= -3], key=lambda il: g[il]["min"])
        if len(ayaz) >= 12:
            e = ayaz[0]
            olaylar.append({"tur": "AYAZ", "baslik": "AYAZ VE DON GELİYOR!", "sahne": "bulutlu", "foto": "soguk", "iller": ayaz,
                            "tarih": tarih, "fiil": "gece sıcaklıkların sıfırın altına düşmesi bekleniyor",
                            "ek": f"En soğuk il {e}: {g[e]['min']}°C. Buzlanma ve don olaylarına karşı dikkatli olun."})
        sis = say({"SIS", "PUS"})
        if len(sis) >= 8:
            olaylar.append({"tur": "SIS", "baslik": "SİS UYARISI!", "sahne": "sisli", "iller": sis, "tarih": tarih,
                            "fiil": "sis ve pus bekleniyor",
                            "ek": "Sürücüler görüş mesafesine karşı dikkatli olmalı, takip mesafesini artırın."})
        ruzgar = say(RUZGAR)
        if len(ruzgar) >= 8:
            olaylar.append({"tur": "RUZGAR", "baslik": "KUVVETLİ RÜZGAR!", "sahne": "bulutlu", "foto": "ruzgarli", "iller": ruzgar, "tarih": tarih,
                            "ek": "Çatı uçması ve devrilmelere karşı tedbirli olun."})
        farklar = {il: g[il]["max"] - veri[il][onceki]["max"] for il in g
                   if onceki in veri[il] and g[il]["max"] is not None and veri[il][onceki]["max"] is not None}
        def ilk3(iller, isaret):
            sec = sorted(iller, key=lambda il: farklar[il] * isaret, reverse=True)[:3]
            return ", ".join(f"{il} {abs(farklar[il])} derece ({veri[il][onceki]['max']}°C'den {g[il]['max']}°C'ye)" for il in sec[:2]) + \
                (f", {sec[2]} {abs(farklar[sec[2]])} derece" if len(sec) > 2 else "")
        # Ani sıcaklık değişimi: geniş alanda (20+ il 5°C) ya da sert (8+ il 8°C) düşüş/artış
        dusen = sorted([il for il, f in farklar.items() if f <= -5], key=lambda il: farklar[il])
        sert_d = [il for il in dusen if farklar[il] <= -8]
        if len(dusen) >= 20 or len(sert_d) >= 8:
            en = -farklar[dusen[0]]
            soguk_dalga = len(dusen) >= 30
            olaylar.append({"tur": "SOGUK", "baslik": f"SICAKLIKLAR {en} DERECE DÜŞÜYOR!",
                            "sahne": "bulutlu", "foto": "soguk", "iller": dusen, "tarih": tarih,
                            "fiil": f"sıcaklıkların {en} dereceye kadar düşmesi bekleniyor" + (", soğuk hava dalgası geliyor" if soguk_dalga else ""),
                            "ek": f"En büyük düşüşler: {ilk3(dusen, -1)}. Kalın giyinmeyi unutmayın."})
        artan = sorted([il for il, f in farklar.items() if f >= 5], key=lambda il: -farklar[il])
        sert_a = [il for il in artan if farklar[il] >= 8]
        if len(artan) >= 20 or len(sert_a) >= 8:
            en = farklar[artan[0]]
            olaylar.append({"tur": "SICAK", "baslik": f"SICAKLIKLAR {en} DERECE YÜKSELİYOR!", "sahne": "gunesli",
                            "iller": artan, "tarih": tarih,
                            "fiil": f"sıcaklıkların {en} dereceye kadar yükselmesi bekleniyor",
                            "ek": f"En büyük artışlar: {ilk3(artan, 1)}."})
    # Aynı gün hem "yağmurlu hava" hem "kuvvetli yağış" varsa tek gönderide birleştir
    birlesik = []
    for o in olaylar:
        if o["tur"] == "YAGIS":
            ym = next((x for x in olaylar if x["tur"] == "YAGMUR" and x["tarih"] == o["tarih"]), None)
            if ym:
                bolge = {}
                for il in o["iller"]:
                    bolge[IL_BOLGE[il]] = bolge.get(IL_BOLGE[il], 0) + 1
                b = max(bolge, key=bolge.get)
                ym["ek"] = (f"{len(o['iller'])} ilde kuvvetli yağış bekleniyor ({', '.join(o['iller'][:6])}"
                            f"{'...' if len(o['iller']) > 6 else ''}); sel ve su baskınlarına dikkat.")
                continue
        birlesik.append(o)
    return birlesik


FIIL = {"KAR": "kar yağışı bekleniyor", "YAGIS": "kuvvetli yağış bekleniyor", "YAGMUR": "yağmur ve sağanak bekleniyor", "RUZGAR": "kuvvetli rüzgar bekleniyor"}


def paragraf(o):
    if o.get("paragraf"):  # özel kartlar (ölçüm, haftalık, tatil) kendi metnini getirir
        return o["paragraf"]
    t = o["tarih"]
    bolge = {}
    for il in o["iller"]:
        bolge[IL_BOLGE[il]] = bolge.get(IL_BOLGE[il], 0) + 1
    ilk = sorted(bolge.items(), key=lambda x: -x[1])[:2]
    bolge_metin = " ve ".join(f"{b} ({n} il)" for b, n in ilk)
    fiil = o.get("fiil") or FIIL[o["tur"]]
    return (f"MGM tahminlerine göre {gun_adi(t).lower() if gun_adi(t) == 'Yarın' else gun_adi(t)} ({t.day} {AYLAR[t.month]}) "
            f"{len(o['iller'])} il merkezinde {fiil}. En çok etkilenecek bölgeler: {bolge_metin}. {o['ek']}").strip()


def fotograf(sahne, tarih):
    """arka_plan/<sahne>/ klasöründe fotoğraf varsa sıradakini 1080x1350 kırparak döndürür."""
    import glob
    klasor = os.path.join(os.path.dirname(os.path.abspath(__file__)), "arka_plan", sahne)
    fotolar = sorted(glob.glob(os.path.join(klasor, "*.jpg")) + glob.glob(os.path.join(klasor, "*.jpeg")) +
                     glob.glob(os.path.join(klasor, "*.png")) + glob.glob(os.path.join(klasor, "*.webp")))
    if not fotolar:
        return None
    src = Image.open(fotolar[tarih.toordinal() % len(fotolar)]).convert("RGB")
    oran = max(W / src.width, H / src.height)
    src = src.resize((int(src.width * oran + 1), int(src.height * oran + 1)))
    x, y = (src.width - W) // 2, (src.height - H) // 2
    return src.crop((x, y, x + W, y + H))


def renkli_zemin(tarih):
    """Okul tatili zemini (sade, "buz mavisi"): gece mavisinden petrole koyu gradyan + birkaç küçük net kar tanesi.
    (Tema adı geriye uyumluluk için "renkli" kaldı; Aralık 2026'da çok renkli tasarımdan sade tasarıma geçildi.)"""
    import random, math
    from PIL import ImageFilter
    img = Image.new("RGB", (W, H))
    d0 = ImageDraw.Draw(img)
    stops = [(0.0, (12, 52, 86)), (0.6, (10, 34, 60)), (1.0, (6, 18, 34))]
    for y in range(H):
        t = y / (H - 1)
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t0 <= t <= t1:
                k = (t - t0) / (t1 - t0)
                d0.line([(0, y), (W, y)], fill=tuple(int(c0[i] + (c1[i] - c0[i]) * k) for i in range(3)))
                break
    rng = random.Random(tarih.toordinal())
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dv = ImageDraw.Draw(ov, "RGBA")
    for _ in range(7):  # küçük, silik kar kristalleri (üst yarıda)
        cx, cy, R = rng.randint(60, W - 60), rng.randint(120, H // 2), rng.randint(18, 34)
        for k in range(6):
            t = math.radians(60 * k + 30)
            dv.line([(cx, cy), (cx + R * math.cos(t), cy + R * math.sin(t))], fill=(255, 255, 255, 70), width=3)
            for f in (0.45, 0.7):
                mx, my = cx + R * f * math.cos(t), cy + R * f * math.sin(t)
                for sg in (-1, 1):
                    bt = t + sg * math.radians(45)
                    dv.line([(mx, my), (mx + R * .25 * math.cos(bt), my + R * .25 * math.sin(bt))], fill=(255, 255, 255, 70), width=3)
    return Image.alpha_composite(img.convert("RGBA"), ov.filter(ImageFilter.GaussianBlur(1))).convert("RGB")


TARIH_ROZET_H = 170


def tarih_rozeti(d, x, y, t):
    """Okul tatili kartında büyük, net tarih: sarı kutuda gün sayısı, yanında AY ve GÜN ADI (yarın/bugün etiketiyle)."""
    bugun = datetime.datetime.now(TR).date()
    h = TARIH_ROZET_H
    f_no, f_ay, f_gun = font("ExtraBold", 128), font("ExtraBold", 72), font("Bold", 46)
    no = str(t.day)
    kw = max(h, d.textlength(no, font=f_no) + 50)
    d.rounded_rectangle([x, y, x + kw, y + h], radius=26, fill=SARI)
    d.text((x + kw / 2, y + h / 2 + 4), no, font=f_no, fill=(10, 28, 52), anchor="mm")
    ay = AYLAR[t.month].upper()
    gun = GUNLER[t.weekday()].upper()
    ek = " · YARIN" if (t - bugun).days == 1 else " · BUGÜN" if t == bugun else ""
    d.text((x + kw + 28, y + 8), ay, font=f_ay, fill="white")
    d.text((x + kw + 30, y + 100), gun + ek, font=f_gun, fill=SARI)


def anons(o):
    """Reels'te sesli okunan metin: kartın başlığı, açıklaması ve liste ipucu (kartta yazanlar)."""
    from ses import kucuk
    alt_baslik = o.get("alt_baslik") or (f"{gun_adi(o['tarih'])} {len(o['iller'])} ilde" if o.get("iller") else "")
    ipucu = o.get("ipucu") or (f"{len(o['iller'])} ilin listesi sonraki sayfada." if o.get("iller") else "")
    return " ".join(x for x in (f"{alt_baslik} {kucuk(o['baslik'])}".strip(), paragraf(o), ipucu.replace("»", "").strip()) if x)


def _ikon(d, k, x, y, r=36):
    """Bilgi satırı simgesi: sarı daire içinde takvim / konum / uyarı."""
    LAC = (14, 24, 46)
    d.ellipse([x - r, y - r, x + r, y + r], fill=SARI)
    if k == "takvim":
        d.rounded_rectangle([x - 17, y - 13, x + 17, y + 17], radius=4, outline=LAC, width=4)
        d.rectangle([x - 17, y - 13, x + 17, y - 4], fill=LAC)
        for dx in (-9, 9): d.line([x + dx, y - 20, x + dx, y - 9], fill=LAC, width=4)
        for dx in (-8, 0, 8): d.rectangle([x + dx - 2, y + 3, x + dx + 2, y + 7], fill=LAC)
    elif k == "konum":
        d.ellipse([x - 14, y - 20, x + 14, y + 8], fill=LAC)
        d.polygon([(x - 12, y - 2), (x + 12, y - 2), (x, y + 20)], fill=LAC)
        d.ellipse([x - 5, y - 11, x + 5, y - 1], fill=SARI)
    else:  # uyarı
        d.polygon([(x, y - 20), (x + 21, y + 16), (x - 21, y + 16)], fill=LAC)
        d.rectangle([x - 2, y - 7, x + 2, y + 5], fill=SARI)
        d.ellipse([x - 3, y + 8, x + 3, y + 13], fill=SARI)


def _sar_gen(d, metin, f, genis):
    sat, s_ = [], ""
    for k_ in metin.split(" "):
        if d.textlength((s_ + " " + k_).strip(), font=f) <= genis:
            s_ = (s_ + " " + k_).strip()
        else:
            sat.append(s_); s_ = k_
    if s_: sat.append(s_)
    return sat


def kart_haber(o, img, yol):
    """Yurt geneli haber kartı (Aralık 2026): uzun paragraf yerine büyük başlık, tek satırlık öz ve
    simgeli bilgi satırları (ne zaman / nerede / dikkat). Sesli okuma metni (anons) değişmedi."""
    d = ImageDraw.Draw(img, "RGBA")
    for y in range(H // 4, H):  # alttan koyulaşan perde
        a = int(240 * max(0, (y - H / 4) / (H * 3 / 4)) ** 0.55)
        d.line([(0, y), (W, y)], fill=(6, 12, 26, a))
    M = 64
    f1, f2 = font("ExtraBold", 40), font("Bold", 26)
    d.text((M, 46), "BUGÜN", font=f1, fill=SARI)
    d.text((M + d.textlength("BUGÜN", font=f1) + 10, 58), "HAVA NASIL?", font=f2, fill="white")
    fr = font("ExtraBold", 28); rozet = "YURT GENELİ"; rw = d.textlength(rozet, font=fr)
    d.rounded_rectangle([W - M - rw - 36, 46, W - M, 96], radius=25, fill=(215, 30, 40))
    d.text((W - M - rw - 18, 55), rozet, font=fr, fill="white")

    t = o["tarih"]; n = len(o["iller"])
    bolge = {}
    for il in o["iller"]:
        bolge[IL_BOLGE[il]] = bolge.get(IL_BOLGE[il], 0) + 1
    ilk = sorted(bolge.items(), key=lambda x: -x[1])[:2]
    fiil = o.get("fiil") or FIIL[o["tur"]]
    yarin = gun_adi(t) == "Yarın"
    satirlar = [("takvim", "NE ZAMAN", f"{GUNLER[t.weekday()]}, {t.day} {AYLAR[t.month]}" + (" · Yarın" if yarin else "")),
                ("konum", "EN ÇOK ETKİLENECEK", " ve ".join(f"{b} ({k} il)" for b, k in ilk))]
    if o.get("ek"):
        satirlar.append(("uyari", "DİKKAT", o["ek"]))
    alt = H - 250
    genis = W - 2 * M
    ipucu = o.get("ipucu") or (f"{n} ilin listesi sonraki sayfada »" if o.get("iller") else "")
    f_i = font("Bold", 40)
    for vb in (40, 37, 34, 31):
        f_v, f_l = font("SemiBold", vb), font("ExtraBold", 24)
        f_b = metni_sigdir(d, o["baslik"], "ExtraBold", 124, genis)
        f_oz = font("Bold", 46)
        oz = _sar_gen(d, f"{n} il merkezinde {fiil}.", f_oz, genis)
        sat_v = [_sar_gen(d, v, f_v, genis - 150) for _, _, v in satirlar]
        h_satir = [max(84, 34 + len(v) * (vb + 10) + 14) for v in sat_v]
        panel_h = sum(h_satir) + 28
        toplam = 74 + 22 + f_b.size + 18 + len(oz) * 58 + 26 + panel_h + (84 if ipucu else 0)
        y0 = alt - toplam
        if y0 >= 140:
            break
    # gün rozeti (sarı hap)
    ab = (o.get("alt_baslik") or f"{gun_adi(t)} {n} ilde").replace("i", "İ").replace("ı", "I").upper()
    fa = font("ExtraBold", 40); aw = d.textlength(ab, font=fa)
    d.rounded_rectangle([M, y0, M + aw + 48, y0 + 74], radius=37, fill=SARI)
    d.text((M + 24, y0 + 37), ab, font=fa, fill=(14, 24, 46), anchor="lm")
    y = y0 + 74 + 22
    d.text((M + 4, y + 5), o["baslik"], font=f_b, fill=(0, 0, 0, 150))
    d.text((M, y), o["baslik"], font=f_b, fill="white")
    y += f_b.size + 18
    for j, s in enumerate(oz):  # öz cümle: sayı sarı
        x = M
        for k_, kel in enumerate(s.split(" ")):
            renk_ = SARI if j == 0 and k_ < 2 else (255, 255, 255)
            d.text((x, y), kel, font=f_oz, fill=renk_)
            x += d.textlength(kel + " ", font=f_oz)
        y += 58
    y += 26
    # bilgi paneli
    pnl = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(pnl).rounded_rectangle([M - 10, y, W - M + 10, y + panel_h], radius=28, fill=(255, 255, 255, 34),
                                          outline=(255, 255, 255, 70), width=2)
    img.paste(pnl, (0, 0), pnl)
    d = ImageDraw.Draw(img, "RGBA")
    yy = y + 14
    for (ik, et, _), sv, hh in zip(satirlar, sat_v, h_satir):
        _ikon(d, ik, M + 50, yy + hh / 2)
        tx = M + 110
        ty = yy + (hh - (30 + len(sv) * (vb + 10))) / 2
        d.text((tx, ty), et, font=f_l, fill=(255, 226, 120))
        ty += 32
        for s in sv:
            d.text((tx, ty), s, font=f_v, fill="white"); ty += vb + 10
        yy += hh
    y += panel_h + 18
    if ipucu:
        d.rounded_rectangle([M, y, M + d.textlength(ipucu, font=f_i) + 44, y + 62], radius=31, fill=(255, 255, 255))
        d.text((M + 22, y + 31), ipucu, font=f_i, fill=(14, 24, 46), anchor="lm")
    yorum_cagrisi(d, M + 40, H - 212, W - M - 40, H - 160)
    destek_bandi(d, M, H - 150, W - M, H - 55)
    d.text((M, H - 44), o.get("kaynak", "Kaynak: MGM il merkezi tahminleri"), font=font("Regular", 22), fill=(255, 255, 255, 170))
    img.convert("RGB").save(yol, quality=93)


def kart(o, yol):
    renk = o.get("tema") == "renkli"
    if not renk and not o.get("paragraf") and o.get("iller") and o.get("tur") in set(FIIL) | {"GUNES", "AYAZ", "SIS", "SOGUK", "SICAK"} \
            and not o.get("kurumsal"):
        img = fotograf(o.get("foto", o["sahne"]), o["tarih"]) or sahne_ciz(o["sahne"], o["tur"]).convert("RGB")
        return kart_haber(o, ImageEnhance.Brightness(img).enhance(0.85), yol)
    if renk:
        img = renkli_zemin(o["tarih"])
    else:
        img = fotograf(o.get("foto", o["sahne"]), o["tarih"]) or sahne_ciz(o["sahne"], o["tur"]).convert("RGB")
        img = ImageEnhance.Brightness(img).enhance(0.8)  # RGB kalmalı: RGBA çizim üstüne karışsın
    d = ImageDraw.Draw(img, "RGBA")
    if not renk:  # alttan koyulaşan perde (yazı okunsun)
        for y in range(H // 3, H):
            a = int(235 * ((y - H / 3) / (H * 2 / 3)) ** 0.6)
            d.line([(0, y), (W, y)], fill=(8, 14, 28, a))
    M = 64
    f1, f2 = font("ExtraBold", 40), font("Bold", 26)
    d.text((M, 46), "BUGÜN", font=f1, fill=SARI)
    d.text((M + d.textlength("BUGÜN", font=f1) + 10, 58), "HAVA NASIL?", font=f2, fill="white")
    rozet = "YURT GENELİ"
    fr = font("ExtraBold", 28)
    rw = d.textlength(rozet, font=fr)
    d.rounded_rectangle([W - M - rw - 36, 46, W - M, 96], radius=25, fill=(215, 30, 40))
    d.text((W - M - rw - 18, 55), rozet, font=fr, fill="white")

    # iller artık 2. sayfada (il_listesi_karti); bu kartta büyük başlık + büyük açıklama
    alt = H - 250
    metin = paragraf(o)
    il_metin = " · ".join(o.get("il_satir") or [])
    alt_baslik = o.get("alt_baslik") or f"{gun_adi(o['tarih'])} {len(o['iller'])} ilde"
    f_ab = font("ExtraBold", 58)
    ipucu = o.get("ipucu") or (f"{len(o['iller'])} ilin listesi sonraki sayfada »" if o.get("iller") else "")
    f_i = font("Bold", 44)
    i_h = 70 if ipucu else 0

    def _sar(metin_, f_, genis):
        satirlar, s_ = [], ""
        for k_ in metin_.split(" "):  # boşluk ile böl: 'il\u00a0geneli' gibi bağlı ifadeler bölünmez
            if d.textlength((s_ + " " + k_).strip(), font=f_) <= genis:
                s_ = (s_ + " " + k_).strip()
            else:
                satirlar.append(s_); s_ = k_
        if s_:
            satirlar.append(s_)
        return satirlar

    genis = W - 2 * M - 40
    boyutlar = ((56, 46), (50, 42), (46, 38), (42, 36), (40, 34), (38, 32), (36, 30)) if il_metin else ((56, 46),)  # çok il varsa küçülür
    for pb, lb in boyutlar:
        f_p, f_l = font("SemiBold", pb), font("Bold", lb)
        sat_p = _sar(metin, f_p, genis)
        sat_l = _sar(il_metin, f_l, genis) if il_metin else []
        p_h = len(sat_p) * (pb + 16)
        l_h = len(sat_l) * (lb + 14) + 30 if sat_l else 0
        f_b = metni_sigdir(d, o["baslik"], "ExtraBold", 120, genis)
        y0 = alt - 30 - i_h - p_h - l_h - 30 - f_b.size - 20 - (TARIH_ROZET_H if renk else f_ab.size) - 10
        if y0 >= 150:
            break
    d.rectangle([M, y0 + 8, M + 10, alt - 30 - i_h], fill=SARI)
    tx = M + 34
    if renk:  # okul tatili: tarih büyük rozet (gün sayısı + ay + gün adı)
        tarih_rozeti(d, tx, y0, o["tarih"])
        y = y0 + TARIH_ROZET_H + 18
    else:
        d.text((tx, y0), alt_baslik, font=f_ab, fill=SARI)
        y = y0 + f_ab.size + 18
    d.text((tx + 4, y + 4), o["baslik"], font=f_b, fill=(0, 0, 0, 140))  # sade: beyaz başlık + hafif gölge
    d.text((tx, y), o["baslik"], font=f_b, fill="white")
    y += f_b.size + 30
    for s in sat_p:
        d.text((tx, y), s, font=f_p, fill=(255, 255, 255, 245))
        y += pb + 16
    if sat_l:
        y += 18
        for s in sat_l:
            d.text((tx, y), s, font=f_l, fill=SARI); y += lb + 14
        y += 12
    if ipucu:
        d.rounded_rectangle([tx - 6, y + 14, tx + d.textlength(ipucu, font=f_i) + 30, y + 74], radius=30, fill=SARI)
        d.text((tx + 12, y + 20), ipucu, font=f_i, fill=(14, 24, 46))
    yorum_cagrisi(d, M + 40, H - 212, W - M - 40, H - 160)
    destek_bandi(d, M, H - 150, W - M, H - 55)
    d.text((M, H - 44), o.get("kaynak", "Kaynak: MGM il merkezi tahminleri"), font=font("Regular", 22),
           fill=(14, 40, 82, 220) if o.get("kurumsal") else (255, 255, 255, 170))
    img.convert("RGB").save(yol, quality=93)


ALFABE = "abcçdefgğhıijklmnoöprsştuüvyz"


def tr_sira(ad):
    """Türkçe alfabetik sıralama anahtarı (Ağrı, Aksaray'dan önce; Çorum C'den sonra)."""
    k = ad.replace("İ", "i").replace("I", "ı").lower()
    return [ALFABE.index(c) if c in ALFABE else 99 for c in k]


def _liste_zemin_kurumsal(o, devam=False):
    """Okul tatili liste sayfaları: ilk sayfadaki kurumsal (açık buz mavisi) tasarımla aynı zemin, başlık bandı, beyaz panel."""
    import kurumsal_kart as kk
    img = kk.zemin(W, H, o["tarih"].toordinal() % 97 if o.get("tarih") else 1)
    d = ImageDraw.Draw(img, "RGBA")
    M = 64
    d.text((M, 40), "BUGÜN", font=font("ExtraBold", 38), fill=(255, 205, 0), stroke_width=2, stroke_fill=kk.LACI)
    d.text((M + d.textlength("BUGÜN", font=font("ExtraBold", 38)) + 10, 52), "HAVA NASIL?", font=font("Bold", 24), fill=(235, 245, 255))
    alt = (o.get("liste_alt_baslik") or o.get("alt_baslik") or "") + (" (devam)" if devam else "")
    lb = o.get("liste_baslik") or o["baslik"]
    f1 = metni_sigdir(d, lb, "ExtraBold", 66, W - 2 * M - 80)
    f2 = font("ExtraBold", 38)
    y, bh = 110, 170
    for i in range(bh):
        t = i / bh
        c = tuple(int(a + (b - a) * t) for a, b in zip((52, 140, 232), (14, 70, 160)))
        d.line([(M + 4, y + i), (W - M - 4, y + i)], fill=c)
    d.rounded_rectangle([M, y, W - M, y + bh], radius=26, outline=(200, 228, 255), width=5)
    kk.kar_kapagi(d, M + 30, y + 2, M + 260, 18)
    kk.kar_kapagi(d, W - M - 240, y + 2, W - M - 30, 18)
    d.text((W / 2, y + 62), lb, font=f1, fill="white", anchor="mm")
    d.text((W / 2, y + 128), alt, font=f2, fill=(255, 240, 160), anchor="mm")
    g = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).rounded_rectangle([M - 14, 310, W - M + 14, H - 235], radius=30, fill=(250, 252, 255, 225),
                                        outline=(255, 255, 255, 255), width=4)
    img.alpha_composite(g)
    d = ImageDraw.Draw(img, "RGBA")
    kk.kar_kapagi(d, M + 6, 312, W - M - 6, 16)
    return img, d, M


def _liste_zemin(o, devam=False):
    if o.get("kurumsal"):
        return _liste_zemin_kurumsal(o, devam)
    renk = o.get("tema") == "renkli"
    if renk:
        img = renkli_zemin(o["tarih"])
    else:
        img = fotograf(o.get("foto", o["sahne"]), o["tarih"]) or sahne_ciz(o["sahne"], o["tur"]).convert("RGB")
        img = ImageEnhance.Brightness(img).enhance(0.55)
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, 0, W, H], fill=(8, 14, 28, 50 if renk else 120))
    M = 64
    f1, f2 = font("ExtraBold", 40), font("Bold", 26)
    d.text((M, 46), "BUGÜN", font=f1, fill=SARI)
    d.text((M + d.textlength("BUGÜN", font=f1) + 10, 58), "HAVA NASIL?", font=f2, fill="white")
    alt_baslik = o.get("liste_alt_baslik") or o.get("alt_baslik") or f"{gun_adi(o['tarih'])} {len(o['iller'])} ilde"
    d.text((M, 140), alt_baslik + (" (devam)" if devam else ""), font=font("ExtraBold", 50), fill=SARI)
    lb = o.get("liste_baslik") or o["baslik"]
    fb = metni_sigdir(d, lb, "ExtraBold", 80, W - 2 * M)
    d.text((M, 200), lb, font=fb, fill="white")
    return img, d, M


def _liste_bitir(img, d, M, o, yol):
    yorum_cagrisi(d, M + 40, H - 212, W - M - 40, H - 160)
    destek_bandi(d, M, H - 150, W - M, H - 55)
    d.text((M, H - 44), o.get("kaynak", "Kaynak: MGM il merkezi tahminleri"), font=font("Regular", 22),
           fill=(14, 40, 82, 220) if o.get("kurumsal") else (255, 255, 255, 170))
    img.convert("RGB").save(yol, quality=93)
    return yol


def il_listesi_karti(o, yol):
    """2. (ve gerekirse 3., 4.) sayfa: haberin illerinin tamamı. İlçe bazlı olanlarda il adının altında ilçelerin adları
    tek tek yazılır; sayfaya sığmazsa yeni sayfa eklenir. Döner: sayfa yollarının listesi."""
    iller = list(o["liste"]) if o.get("liste") else sorted(o["iller"], key=tr_sira)  # alfabetik: kendi ilini kolay bulsun
    if any("(" in x for x in iller):
        return _detayli_liste(o, yol, iller)
    img, d, M = _liste_zemin(o)
    n = len(iller)
    sut = 2 if n <= 16 else 3 if n <= 39 else 4
    if o.get("liste") and n <= 6:  # az ilçe: tek sütun
        sut = 1
    ust, alt = 330, H - 250
    satir = (n + sut - 1) // sut
    sh = min(130 if n <= 10 else 104, (alt - ust) / max(1, satir))
    fs = int(min(66 if n <= 10 else 58 if sut == 2 else 44 if sut == 3 else 34, sh * .6))
    ust += max(0, ((alt - ust) - satir * sh) / 2 - 20)  # az ilde liste dikeyde ortalı
    gw = (W - 2 * M - (sut - 1) * 14) / sut
    for i, il in enumerate(iller):
        c, r = i // satir, i % satir  # sütun sütun (alfabetik okunur)
        x, y = M + c * (gw + 14), ust + r * sh
        kur = o.get("kurumsal")
        d.rounded_rectangle([x, y + 4, x + gw, y + sh - 6], radius=int((sh - 10) / 2),
                            fill=(30, 100, 190, 255) if kur else (255, 255, 255, 40),
                            outline=(180, 215, 255) if kur else (255, 255, 255, 90))
        ff = metni_sigdir(d, il, "Bold", fs, gw - 30)
        if n <= 16 or sut == 2:  # ilin tamamı: adın altında küçük 'il geneli' (ilçe listesinde 'ilçe')
            d.text((x + 20, y + sh * 0.36), il, font=ff, fill="white", anchor="lm")
            d.text((x + 20, y + sh * 0.76), "ilçe" if o.get("liste") else "il geneli", font=font("SemiBold", max(22, int(fs * 0.5))), fill=(255, 240, 160) if kur else SARI, anchor="lm")
        else:
            d.text((x + 20, y + sh / 2 - 1), il, font=ff, fill="white", anchor="lm")
    return [_liste_bitir(img, d, M, o, yol)]


def _detayli_liste(o, yol, iller):
    """İl başlığı + altında ilçe çipleri. İlin tamamı tatilse sadece il adı (yanında 'il geneli' yazmadan)."""
    ust, alt = 330, H - 250
    f_il, f_ic = font("ExtraBold", 50), font("Bold", 38)
    ch, ara = 58, 12
    bloklar = []  # (il, [ilçeler])
    for x in iller:
        il, ilc = (x.split(" (")[0], sorted(x.split(" (")[1].rstrip(")").split(", "), key=tr_sira)) if " (" in x else (x, [])
        bloklar.append((il, ilc))
    sayfalar, sayfa, y = [], [], ust
    olcu = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    for il, ilc in bloklar:
        satirlar, x = 1 if ilc else 0, 64
        for c in ilc:
            w = olcu.textlength(c, font=f_ic) + 40
            if x + w > W - 64:
                satirlar += 1; x = 64
            x += w + ara
        h = 66 + satirlar * (ch + ara) + 18
        if sayfa and y + h > alt:
            sayfalar.append(sayfa); sayfa, y = [], ust
        sayfa.append((il, ilc)); y += h
    if sayfa:
        sayfalar.append(sayfa)
    yollar = []
    for si, sf in enumerate(sayfalar):
        img, d, M = _liste_zemin(o, devam=si > 0)
        y = ust
        for il, ilc in sf:
            kur = o.get("kurumsal")
            d.text((M, y), il, font=f_il, fill=((14, 40, 82) if kur else SARI) if ilc else ((14, 40, 82) if kur else "white"))
            if not ilc:  # ilin tamamı
                d.text((M + d.textlength(il, font=f_il) + 28, y + 14), "il geneli", font=font("Bold", 34), fill=(176, 28, 36) if kur else SARI)
            y += 66
            x = M
            for c in ilc:
                w = d.textlength(c, font=f_ic) + 40
                if x + w > W - M:
                    y += ch + ara; x = M
                d.rounded_rectangle([x, y, x + w, y + ch], radius=ch // 2, fill=(30, 100, 190, 255) if kur else (255, 255, 255, 45),
                                    outline=(180, 215, 255) if kur else (255, 255, 255, 110))
                d.text((x + 20, y + ch / 2), c, font=f_ic, fill="white", anchor="lm")
                x += w + ara
            y += (ch + ara if ilc else 0) + 18
        p = yol if si == 0 else yol.replace(".jpg", f"_{si + 1}.jpg")
        yollar.append(_liste_bitir(img, d, M, o, p))
    return yollar


def karar_karti(o, yol, kararlar):
    """Son sayfa(lar): VALİLİK KARARLARI — her il için il adı + karar özeti. Sığmazsa yeni sayfa. Döner: yollar."""
    ust, alt = 330, H - 250
    f_il, f_m = font("ExtraBold", 48), font("Bold", 38)
    olcu = ImageDraw.Draw(Image.new("RGB", (10, 10)))

    if max(len(m) for _, m in kararlar) > 260:  # valiliğin tam metni: daha küçük yazı
        f_m = font("SemiBold", 32)

    def sar(metin, gen):
        satirlar = []
        for par in metin.split("\n"):
            s = ""
            for k in par.split():
                if s and olcu.textlength(s + " " + k, font=f_m) > gen:
                    satirlar.append(s); s = k
                else:
                    s = (s + " " + k).strip()
            if s:
                satirlar.append(s)
        return satirlar

    LH = int(f_m.size * 1.3)
    sigan = int((alt - ust - 100) / LH)  # bir sayfaya sığan satır
    bloklar = []
    for b, m in kararlar:
        sat = sar(m, W - 2 * 64 - 40)
        for i in range(0, len(sat), sigan):  # tek başına sığmayan metin sonraki sayfada sürer
            bloklar.append((b if i == 0 else b + " (devam)", sat[i:i + sigan]))
    sayfalar, sayfa, y = [], [], ust
    for b, sat in bloklar:
        h = 60 + len(sat) * LH + 40
        if sayfa and y + h > alt:
            sayfalar.append(sayfa); sayfa, y = [], ust
        sayfa.append((b, sat)); y += h
    if sayfa:
        sayfalar.append(sayfa)
    oo = dict(o, liste_baslik="VALİLİK KARARLARI")
    yollar = []
    for si, sf in enumerate(sayfalar):
        img, d, M = _liste_zemin(oo, devam=si > 0)
        y = ust
        for b, sat in sf:
            h = 60 + len(sat) * LH + 14
            kur = o.get("kurumsal")
            d.rounded_rectangle([M, y, W - M, y + h], radius=24, fill=(30, 100, 190, 255) if kur else (255, 255, 255, 38),
                                outline=(180, 215, 255) if kur else (255, 255, 255, 100))
            d.text((M + 20, y + 10), b, font=f_il, fill=(255, 240, 160) if kur else SARI)
            for i, t in enumerate(sat):
                d.text((M + 20, y + 66 + i * LH), t, font=f_m, fill="white")
            y += h + 26
        p = yol if si == 0 else yol.replace(".jpg", f"_{si + 1}.jpg")
        yollar.append(_liste_bitir(img, d, M, oo, p))
    return yollar


def caption(o):
    if o.get("caption"):
        return o["caption"]
    t = o["tarih"]
    et = {"KAR": "#kar #karyağışı #kargeliyor", "YAGIS": "#sağanak #yağmur #kuvvetliyağış", "YAGMUR": "#yağmur #sağanak", "RUZGAR": "#fırtına #rüzgar",
          "SOGUK": "#soğukhava #soğukhavadalgası", "SICAK": "#sıcakhava #havaısınıyor",
          "GUNES": "#güneşlihava #havaaçıyor", "AYAZ": "#ayaz #don #buzlanma", "SIS": "#sis #trafik"}[o["tur"]]
    return (f"⚠️ {o['baslik']}\n\n{paragraf(o)}\n\n"
            f"📍 {'Kar beklenen ' if o.get('karma') else ''}{len(o['iller'])} il: {', '.join(o['iller'])}\n\n"
            + (f"🌨️ Karla karışık yağmur beklenen {len(o['karma'])} il: {', '.join(o['karma'])}\n\n" if o.get("karma") else "") +
            "💬 Kendi ilinin tahmini için yorumlara ilini yaz, hemen cevaplayalım!\n"
            "🔔 Takip edip bildirimleri açarak destek olun · 📤 Sevdiklerinle paylaş\n"
            f"👉 {HESAP}\n\nKaynak: Meteoroloji Genel Müdürlüğü (MGM)\n\n#havadurumu #meteoroloji #mgm {et}")


def sezon(t):
    return f"{t.year}-{t.year + 1}" if t.month >= 7 else f"{t.year - 1}-{t.year}"


def ilk_kar(veri, durum):
    """Bu kış ilk kez kar yağışı tahmin edilen iller (yarın/öbür gün). Kar görmüş iller durum["kar_gordu"][sezon]."""
    bugun = datetime.datetime.now(TR).date()
    sz = sezon(bugun)
    kg = durum.setdefault("kar_gordu", {})
    if sz not in kg:
        # İlk çalışma (sezon ortası): geçmişi bilemediğimiz için şu an kar beklenen iller ve kışı erken başlayan
        # Doğu Anadolu "görmüş" sayılır; yanlışlıkla "ilk kar" denmesin. Yeni sezonda (Temmuz) liste sıfırlanır.
        # Takip sezon başında (Temmuz–Ekim) başlamadıysa geçmiş kar bilinmez: o sezon "ilk kar" kartı hiç yapılmaz
        kg[sz] = sorted(IL_BOLGE) if bugun.month not in (7, 8, 9, 10) else []
        return []
    gordu = set(kg[sz])
    olaylar = []
    for k in (1, 2):
        tarih = bugun + datetime.timedelta(days=k)
        yeni = sorted(il for il, g in veri.items() if g.get(tarih.isoformat(), {}).get("hadise") in KAR and il not in gordu)
        if yeni:
            gordu |= set(yeni)
            ad = ", ".join(yeni[:3]) + (f" ve {len(yeni) - 3} il daha" if len(yeni) > 3 else "")
            olaylar.append({"tur": "KAR", "anahtar": f"ILKKAR|{tarih.isoformat()}", "baslik": "BU KIŞIN İLK KARI!", "sahne": "karli",
                            "iller": yeni, "tarih": tarih,
                            "fiil": "bu kışın ilk kar yağışı bekleniyor",
                            "ek": f"Kış lastiği ve zincirinizi hazırlayın. {ad} için beyaz manzara kapıda!",
                            "caption": None})
    kg[sz] = sorted(gordu)
    return olaylar


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--cikti", default="yayin/ulke")
    a = ap.parse_args()
    os.makedirs(a.cikti, exist_ok=True)
    durum = json.load(open(DURUM, encoding="utf-8")) if os.path.exists(DURUM) and not a.demo else {}
    gorulen = set(durum.get("paylasilan", []))
    veri = demo_tahminler() if a.demo else tum_tahminler()
    olaylar = ilk_kar(veri, durum) + tespit(veri)
    paylasim = []
    for o in olaylar:
        anahtar = o.get("anahtar") or f"{o['tur']}|{o['tarih'].isoformat()}"
        print("Tespit:", anahtar, len(o["iller"]), "il")
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        import konu
        if konu.dolu_mu(o["tur"]) or konu.dolu_mu("ulke_" + o["tur"], 1):
            # liste/akşam kancasında zaten 2 kez işlendi ya da aynı tür kart (ör. bugün ve yarın için iki ayrı
            # SİS UYARISI) bugün zaten paylaşıldı: aynı gün aynı türden tek yurt geneli kartı
            print("Konu bugün yeterince paylaşıldı, atlandı:", anahtar)
            continue
        konu.kaydet(o["tur"])
        konu.kaydet("ulke_" + o["tur"])
        g = os.path.join(a.cikti, f"{o['tarih']:%Y%m%d}_{o['tur'].lower()}.jpg")
        kart(o, g)
        h = g.replace(".jpg", "_hikaye.jpg")
        dikey(g, h)
        kayit = {}
        if o.get("iller"):  # 2. sayfa: illerin listesi (Reels'te kartın ardından gelir)
            g2 = g.replace(".jpg", "_iller.jpg")
            ekler = []
            for p in il_listesi_karti(o, g2):
                h2 = p.replace(".jpg", "_hikaye.jpg")
                dikey(p, h2)
                ekler.append(h2)
            kayit["ek"] = ekler
        if o["tur"] in ("KAR", "YAGMUR", "YAGIS", "AYAZ", "SOGUK", "SICAK", "SIS", "RUZGAR", "GUNES"):  # Reels'i kırmızı siyah "SON DAKİKA" tasarımıyla çıkar (haber_kirmizi.py)
            try:
                import haber_kirmizi
                kayit["haber"] = dict(haber_kirmizi.ulke_haber(o, veri), tarih=o["tarih"].isoformat())
            except Exception as e:
                print("Kırmızı siyah haber hazırlanamadı, önceki tasarım:", e)
        paylasim.append({**kayit, "gorsel": h, "gonderi_gorsel": g, "tur": "hikaye+gonderi", "caption": caption(o), "anons": anons(o),
                         "hareket": {"karli": "kar", "yagmurlu": "yagmur", "firtinali": "firtina", "ruzgarli": "ruzgar", "sisli": "sis"}.get(o["sahne"])})
        if len(paylasim) >= 3:  # bir seferde en fazla 3 gelişme
            break
    json.dump(paylasim, open(os.path.join(a.cikti, "paylasim.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if not a.demo:
        durum["paylasilan"] = sorted(gorulen)[-200:]
        json.dump(durum, open(DURUM, "w", encoding="utf-8"), ensure_ascii=False)
    print(len(paylasim), "yurt geneli paylaşım hazır")


if __name__ == "__main__":
    main()
