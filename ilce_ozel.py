#!/usr/bin/env python3
"""Tek ilçeyi anlatan ortak Reels (ör. @bizimelbistan: içerik yalnız Elbistan olsun istedi).
Bugünün büyük kartı, kısa yorum ve önümüzdeki günler; başka ilçe ya da il geçmez. Veri: MGM ilçe tahmini.
Kullanım: python ilce_ozel.py --sayfa bizimelbistan [--tarih YYYY-MM-DD] --cikti <klasör>"""
import argparse, datetime, json, multiprocessing, os, shutil, subprocess, tempfile, urllib.parse
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, ImageDraw
import hava_bot, il_ozel as I, renk_sirasi, yumusak_zemin
from hava_bot import HADISE, mgm_get, baskin_sahne, font, ikon, metni_sigdir, destek_bandi, yorum_cagrisi
from tasarim import cam_kart, takvim_ikon

SAYFALAR = {"bizimelbistan": dict(il="Kahramanmaraş", ilce="Elbistan", tema="elbistan", vurgu=(255, 234, 60),
                                  kart=((88, 28, 160), (46, 12, 96)), logo="logolar/bizimelbistan.png"),  # logosunun moru ve sarısı
            # belde sayfası: başlık belde, tahmin bağlı olduğu ilçenin (iki ilde Ortaköy var, üstte il ve ilçe yazar);
            # "tam" ses/yorum/açıklamada, "cagri" yorum botunun tanıdığı ad
            "asdagulbeldesi19": dict(il="Çorum", ilce="Ortaköy", belde="Aşdağul", tam="Çorum Ortaköy Aşdağul", cagri="Çorum Ortaköy", tema="lacivert", vurgu=(255, 214, 64),
                                     kart=((30, 62, 128), (14, 28, 68)), logo="logolar/asdagulbeldesi19.png"),
            "ornek_imranli": dict(il="Sivas", ilce="İmranlı", tema="lacivert", vurgu=(255, 214, 64),
                                  kart=((30, 62, 128), (14, 28, 68)), logo="", yarin=True)}  # teklif örneği: logosuz, yarının tahmini
ASCII = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")  # dosya adı ortak_sabah.gorsel ile aynı olmalı (adres olarak da kullanılır)
W, H, M = 1080, 1920, 75
YAGIS = {"yagmur": "yağmur", "firtina": "gök gürültülü sağanak", "kar": "kar", "karla_yagmur": "karla karışık yağmur"}


def veri(il, ilce):
    """MGM ilçe tahmini {tarih: {hadise, max, min}}; Gun0 (gün içinde bugün) dahil, boş günler (-9999) atılır"""
    m = mgm_get(f"/merkezler?il={urllib.parse.quote(il)}&ilce={urllib.parse.quote(ilce)}")[0]
    t = mgm_get(f"/tahminler/gunluk?istno={m['gunlukTahminIstNo']}")
    if m.get("il") != il or m.get("ilce") != ilce: raise RuntimeError(f"MGM başka yer döndürdü: {m.get('il')} {m.get('ilce')}")
    t = t[0] if isinstance(t, list) else t
    out = {}
    for i in range(6):
        ts, mx, mn, hd = str(t.get(f"tarihGun{i}") or "")[:10], t.get(f"enYuksekGun{i}"), t.get(f"enDusukGun{i}"), t.get(f"hadiseGun{i}")
        if ts and hd and hd != "-9999" and None not in (mx, mn) and min(mx, mn) > -100: out[ts] = {"hadise": hd, "max": mx, "min": mn}
    return out


def tip(v): return HADISE.get(v["hadise"], (v["hadise"], "bulut"))


def yorum(ilce, g, tarih, yarin=False):
    """Kısa yorum + önümüzdeki günlerin ilk yağışı; yalnız bu ilçe"""
    s = I.hava_yorumu(ilce, g, [], tarih)
    for z in ["yarın"] + [x.lower() for x in I.GUNLER]: s = s.replace(f" {z} ", " yarın " if yarin else " bugün ", 1) if s.split()[len(ilce.split())] == z else s
    son = [(d, v) for d, v in sonraki(g, tarih)]
    for d, v in son:
        if tip(v)[1] in YAGIS:
            ne = "dolu" if v["hadise"] == "DY" else YAGIS[tip(v)[1]]; ne_z = "Yarın" if (d - tarih).days == 1 and not yarin else f"{I.GUNLER[d.weekday()]} günü"
            return f"{s} {ne_z} {ne} bekleniyor."
    return s + (" Sonraki günlerde yağış görünmüyor." if son else "")


def sonraki(g, tarih):
    return [(d, g[d.isoformat()]) for d in (tarih + datetime.timedelta(days=i) for i in range(1, 5)) if d.isoformat() in g]


def ciz(S, g, tarih, yol, faz=0.0):
    """1080x1920 kare; öteki ortak Reels'lerle aynı zemin, ölçek ve alt bantlar"""
    b, ilce, vurgu = g[tarih.isoformat()], S["ilce"], S["vurgu"]; tam, cagri = S.get("tam", ilce), S.get("cagri", ilce); mt, tp = tip(b); hava_bot.FAZ = faz
    eski_h, hava_bot.H = hava_bot.H, H
    try: sahne = baskin_sahne([{"hadise": b["hadise"]}] * 3)
    finally: hava_bot.H = eski_h
    zemin = yumusak_zemin.zemin(S["tema"], sahne, faz, W, H, ek_yagmur=tp in ("yagmur", "firtina", "karla_yagmur"), ek_kar=tp in ("kar", "karla_yagmur"))
    O, KAY = I.OLCEK, I.UST_KAY; x0 = (W - W * O) / 2
    img = zemin.resize((round(W / O), round(H / O)), Image.LANCZOS).crop((round(x0 / O), round(KAY / O), round(x0 / O) + W, round(KAY / O) + H))
    cam = lambda k, r=24: cam_kart(img, k, r, renk=S["kart"], opak=185); d = ImageDraw.Draw(img, "RGBA")

    def yaz(xy, s, f, renk, o=4, **kw):
        d.text((xy[0] + o // 2, xy[1] + o), s, font=f, fill=(0, 0, 0, 110), **kw); d.text(xy, s, font=f, fill=renk, **kw)
    bx, en = W / 2, W - 2 * M
    if os.path.exists(S["logo"]):
        lg = Image.open(S["logo"]).convert("RGBA"); lg = lg.resize((210, round(lg.height * 210 / lg.width)), Image.LANCZOS)
        img.paste(lg, (W - M - 210, 74), lg); d = ImageDraw.Draw(img, "RGBA"); en -= 230; bx = M + en / 2
    buyuk = lambda x: x.replace("i", "İ").replace("ı", "I").upper()
    ad, ust = buyuk(S.get("belde", ilce)), "YARIN HAVA NASIL?" if S.get("yarin") else "BUGÜN HAVA NASIL?"
    if "belde" in S:  # il · ilçe satırı da var: başlık biraz küçülür
        yaz((bx, 48), ust, font("ExtraBold", 40), vurgu, 3, anchor="mt")
        yer = buyuk(f"{S['il']} · {ilce}"); yaz((bx, 95), yer, metni_sigdir(d, yer, "ExtraBold", 46, en), "white", 3, anchor="mt")
        yaz((bx, 146), ad, metni_sigdir(d, ad, "ExtraBold", 112, en), "white", 6, anchor="mt")
    else:
        yaz((bx, 70), ust, font("ExtraBold", 48), vurgu, 3, anchor="mt")
        yaz((bx, 134), ad, metni_sigdir(d, ad, "ExtraBold", 150, en), "white", 6, anchor="mt")
    tr = f"{tarih.day} {I.AYLAR[tarih.month]} {tarih.year}, {I.GUNLER[tarih.weekday()]}"
    ft = metni_sigdir(d, tr, "ExtraBold", 46, en - 116); w1 = d.textlength(tr, font=ft) + 116; x, y = bx - w1 / 2, 302 if "belde" in S else 292
    kat = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(kat).rounded_rectangle([x, y, x + w1, y + 70], radius=35, fill=(14, 26, 52, 225), outline=vurgu, width=3)
    img.paste(kat, (0, 0), kat); d = ImageDraw.Draw(img, "RGBA")
    takvim_ikon(d, x + 30, y + 17, 38, renk=vurgu + (255,)); d.text((x + 84, y + 35), tr, font=ft, fill="white", anchor="lm")
    # bugün: tam genişlikte büyük kart
    y, kh = 384, 292; cam([M, y, W - M, y + kh], 28); ikon(d, tp, M + 150, y + 150, 230)
    d.text((M + 300, y + 24), f"{'YARIN' if S.get('yarin') else 'BUGÜN'} · {I.GUNLER[tarih.weekday()]}", font=font("ExtraBold", 40), fill=vurgu)
    fb = font("ExtraBold", 140); d.text((M + 294, y + 142), f"{b['max']}°", font=fb, fill="white", anchor="lm")
    xg = W - M - 34; d.text((xg, y + 112), "Gece en düşük", font=font("Bold", 32), fill=(255, 255, 255, 215), anchor="rm")
    d.text((xg, y + 168), f"{b['min']}°", font=font("ExtraBold", 72), fill="white", anchor="rm")
    d.text((M + 300, y + 248), mt, font=metni_sigdir(d, mt, "ExtraBold", 42, W - 2 * M - 334), fill="white", anchor="lm")
    y += kh + 20
    # yorum
    metin = I.emojisiz(yorum(tam, g, tarih, S.get("yarin")))
    for boy in (39, 37, 35, 33):
        f, sat, s = font("Bold", boy), [], ""
        for k in metin.split():
            if s and d.textlength(s + " " + k, font=f) > W - 2 * M - 74: sat.append(s); s = k
            else: s = (s + " " + k).strip()
        sat.append(s)
        if len(sat) <= 4: break
    sa = int(boy * 1.33); bh = 34 + len(sat) * sa; cam([M, y, W - M, y + bh], 22)
    d.rounded_rectangle([M + 16, y + 20, M + 24, y + bh - 20], radius=4, fill=vurgu)
    for i, s in enumerate(sat): d.text((M + 44, y + 16 + i * sa), s, font=f, fill="white")
    y += bh + 20
    # önümüzdeki günler: gün · simge · hava · en yüksek/en düşük
    gun = sonraki(g, tarih); yaz((M, y), "Önümüzdeki günler", font("ExtraBold", 38), vurgu, 2); y += 60
    sh = min(172, (1618 - y) / max(1, len(gun)) - 14)
    for i, (t, v) in enumerate(gun):
        yy = y + i * (sh + 14); c = yy + sh / 2; cam([M, yy, W - M, yy + sh], 20); mt, tp2 = tip(v)
        d.text((M + 32, c - sh * .17), "Yarın" if i == 0 and not S.get("yarin") and (t - tarih).days == 1 else I.GUNLER[t.weekday()], font=font("ExtraBold", 40), fill="white", anchor="lm")
        d.text((M + 32, c + sh * .20), f"{t.day} {I.AYLAR[t.month]}", font=font("Bold", 30), fill=vurgu, anchor="lm")
        ikon(d, tp2, M + 326, c, int(min(104, sh * .8)))
        fm = font("Bold", 38); wn = d.textlength(f"/{v['min']}°", font=fm); d.text((W - M - 30, c + 8), f"/{v['min']}°", font=fm, fill=(255, 255, 255, 210), anchor="rm")
        fx = font("ExtraBold", 64); d.text((W - M - 38 - wn, c), f"{v['max']}°", font=fx, fill="white", anchor="rm")
        bos = W - M - 60 - wn - d.textlength(f"{v['max']}°", font=fx) - (M + 400)
        fh = metni_sigdir(d, mt, "Bold", 36, bos)
        if fh.size < 30 and " " in mt:  # uzun ad iki satıra iner, küçülmez
            o = mt.rfind(" "); fh = metni_sigdir(d, mt[:o], "Bold", 34, bos)
            d.text((M + 400, c - 21), mt[:o], font=fh, fill="white", anchor="lm"); d.text((M + 400, c + 21), mt[o + 1:], font=fh, fill="white", anchor="lm")
        else: d.text((M + 400, c), mt, font=fh, fill="white", anchor="lm")
    eski, hava_bot.YORUM_METIN = hava_bot.YORUM_METIN, f"Yoruma \"{cagri}\" yaz, tahmini hemen al!"
    try: yorum_cagrisi(d, M + 30, 1632, W - M - 30, 1688)
    finally: hava_bot.YORUM_METIN = eski
    destek_bandi(d, M, 1700, W - M, 1800); s = f"Kaynak: Meteoroloji Genel Müdürlüğü (MGM) · {cagri} tahmini"
    d.text((M + 1, 1814), s, font=font("Regular", 24), fill=(0, 0, 0, 120)); d.text((M, 1812), s, font=font("Regular", 24), fill=(255, 255, 255, 235))
    son = zemin.convert("RGB"); son.paste(img.convert("RGB").resize((round(W * O), round(H * O)), Image.LANCZOS), (round(x0), KAY))
    son.save(yol, quality=93)


def _kare(a): ciz(*a)


def uret(sayfa, g, tarih, cikti, sure=6, fps=30):
    """<Sayfa ilçesi>_<tarih>.mp4/.txt/_kapak.jpg (sesli, müzikli); döner: mp4 yolu"""
    from ses import ses_hazirla, gerekli_sure, sesli_ekle, karsilama, takip_sozu
    S = SAYFALAR[sayfa]; ort = json.load(open("ortaklar.json", encoding="utf-8")).get(S["ilce"], [])
    r = renk_sirasi.renk(sayfa, ort, tarih)  # renk her gün sırayla döner; sırada olmayan (teklif örneği) kendi renginde kalır
    if r: S = renk_sirasi.ilce_tema(S, r); print(f"@{sayfa}: {r}")
    os.makedirs(cikti, exist_ok=True); yol = os.path.join(cikti, f"{S['ilce'].translate(ASCII)}_{tarih:%Y%m%d}.jpg")
    tmp = tempfile.mkdtemp(); n = sure * fps; isler = [(S, g, tarih, f"{tmp}/k{i:03d}.jpg", i / n) for i in range(n)]
    with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1), mp_context=multiprocessing.get_context("fork")) as ex: list(ex.map(_kare, isler, chunksize=6))
    shutil.copy(isler[0][3], yol); shutil.copy(isler[0][3], yol[:-4] + "_kapak.jpg")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", f"{tmp}/k%03d.jpg", "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "21", "-pix_fmt", "yuv420p", yol[:-4] + "_hareketli.mp4"], check=True); shutil.rmtree(tmp)
    metin = yorum(S.get("tam", S["ilce"]), g, tarih, S.get("yarin")); okunan = karsilama(sayfa) + I.emojisiz(metin) + takip_sozu(sayfa); ses, vs = None, 12
    print("Ses:", okunan)
    try:
        ses = ses_hazirla(okunan, yol[:-4] + "_yorum.mp3"); vs = gerekli_sure(ses[1]) if ses else 12
    except Exception as e: print("Sesli yorum hazırlanamadı:", e)
    mp4, _, sanatci = I.video(yol, sure=vs, buyuk=True)
    if ses: print(f"Sesli yorum ({ses[1]:.1f} sn konuşma, {vs} sn video):", sesli_ekle(mp4, okunan, hazir=ses))
    ilce = S["ilce"]; tam, cagri, yer = S.get("tam", ilce), S.get("cagri", ilce), S.get("belde", ilce)
    et = I.il_etiketleri(yer, g[tarih.isoformat()]["hadise"])
    if yer != ilce: et = f"#{yer}havadurumu #havadurumu #{yer} #{ilce} #{S['il']}"
    lu = {"a": "lı", "ı": "lı", "e": "li", "i": "li", "o": "lu", "u": "lu", "ö": "lü", "ü": "lü"}[next(c for c in reversed(yer.lower()) if c in "aeıioöuü")]
    cap = (f"📍 {tam} – {'yarın' if S.get('yarin') else 'bugün'} hava nasıl? {'Yarın' if S.get('yarin') else 'Bugün'} ve önümüzdeki günler 👇\n\n🗣️ {metin}\n\n💬 Yorumlara \"{cagri}\" yaz, tahmini hemen gönderelim!\n"
           f"📤 {yer}{lu} hemşehrilerine gönder, hazırlıklı olsunlar!\n\nKaynak: Meteoroloji Genel Müdürlüğü (MGM)\n\n" + et)
    open(yol[:-4] + ".txt", "w", encoding="utf-8").write(cap + (f"\n\n🎵 Müzik: {sanatci} (Pixabay)" if sanatci else "")); return mp4


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--sayfa", required=True); ap.add_argument("--tarih"); ap.add_argument("--cikti", default="yayin/ilce_ozel")
    ap.add_argument("--yarin", action="store_true", help="kart yarın için (akşam paylaşımı)"); a = ap.parse_args()
    t = datetime.date.fromisoformat(a.tarih) if a.tarih else datetime.datetime.now(I.TR).date(); S = SAYFALAR[a.sayfa]
    if a.yarin: S = dict(S, yarin=True)
    if S.get("yarin") and not a.tarih: t += datetime.timedelta(days=1)
    g = veri(S["il"], S["ilce"]); print("MGM", t, json.dumps(g, ensure_ascii=False)); print("Video:", uret(a.sayfa, g, t, a.cikti))
