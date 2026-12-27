#!/usr/bin/env python3
"""
Sabahki 7 bölge görselinden 9:16 Reels videosu üretir (ffmpeg).
- Açılış kartı + 7 bölge (her biri ~2.4 sn) + kapanış kartı, yumuşak geçişler
- Müzik: telif sorunu olmasın diye ffmpeg ile üretilen sakin bir ses (akor)

Kullanım: python reels_bot.py yayin/gunluk   -> yayin/gunluk/reels.mp4 + reels_kapak.jpg
"""
import glob, json, os, subprocess, sys, tempfile, datetime
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance
from hava_bot import font, destek_bandi, HESAP, HADISE, metni_sigdir

W, H = 1080, 1920
SARI = (255, 205, 0)
ACILIS, BOLGE, KAPANIS, GECIS = 1.6, 3.0, 1.0, 0.25  # saniye: bölge başına 3 sn (okunabilir), toplam ~22 sn


def dikey(src_yol, hedef):
    """1080x1350 görseli bulanık arka planlı 1080x1920 kareye yerleştirir."""
    src = Image.open(src_yol).convert("RGB")
    arka = src.resize((int(H * src.width / src.height), H)).crop((0, 0, W, H))
    arka = ImageEnhance.Brightness(arka.filter(ImageFilter.GaussianBlur(35))).enhance(0.5)
    arka.paste(src, (0, (H - src.height) // 2))
    d = ImageDraw.Draw(arka, "RGBA")
    d.text((W / 2 - d.textlength(HESAP, font=font("Bold", 40)) / 2, 180), HESAP, font=font("Bold", 40), fill=(255, 255, 255, 230))
    arka.save(hedef, quality=92)


def foto_zemin(foto):
    """arka_plan/<foto>/ klasöründen günün fotoğrafı, 9:16 kırpılmış ve yazı okunsun diye karartılmış."""
    from PIL import ImageEnhance, ImageFilter
    fotolar = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "arka_plan", foto, "*.jpg")))
    if not fotolar:
        return None
    src = Image.open(fotolar[datetime.date.today().toordinal() % len(fotolar)]).convert("RGB")
    oran = max(W / src.width, H / src.height)
    src = src.resize((int(src.width * oran + 1), int(src.height * oran + 1)))
    x, y = (src.width - W) // 2, (src.height - H) // 2
    return ImageEnhance.Brightness(src.crop((x, y, x + W, y + H)).filter(ImageFilter.GaussianBlur(2))).enhance(0.5)


def kart(hedef, ust, buyuk, alt, tarih, kapanis=False, foto=None):
    img = foto_zemin(foto) if foto else None
    if img is None:
        img = Image.new("RGB", (W, H))
        d = ImageDraw.Draw(img, "RGBA")
        for y in range(H):
            k = y / H
            d.line([(0, y), (W, y)], fill=(int(20 + 10 * k), int(70 - 30 * k), int(150 - 60 * k)))
    d = ImageDraw.Draw(img, "RGBA")
    f_u, f_b, f_a = font("ExtraBold", 110), font("ExtraBold", 150), font("Bold", 56)
    y = 560
    for metin, f, renk in ((ust, f_u, (255, 205, 0)), (buyuk, f_b, (255, 255, 255)), (alt, f_a, (255, 255, 255))):
        for s in metin.split("\n"):
            while d.textlength(s, font=f) > W - 90 and f.size > 60:  # uzun satır taşmasın
                f = font("ExtraBold", f.size - 6)
            d.text((W / 2 - d.textlength(s, font=f) / 2 + 4, y + 4), s, font=f, fill=(0, 0, 0, 150))  # gölge
            d.text((W / 2 - d.textlength(s, font=f) / 2, y), s, font=f, fill=renk)
            y += f.size + 30
        y += 30
    f_t = font("Medium", 46)
    d.text((W / 2 - d.textlength(tarih, font=f_t) / 2, y + 20), tarih, font=f_t, fill=(255, 255, 255, 210))
    if kapanis:
        destek_bandi(d, 80, 1380, W - 80, 1560)
    d.text((W / 2 - d.textlength(HESAP, font=font("Bold", 44)) / 2, H - 200), HESAP, font=font("Bold", 44), fill="white")
    img.save(hedef, quality=92)


KANCA_TUR = None
KANCA_ILLER = []  # açılıştaki haberin illeri (kar/yağmur/fırtına/rüzgar): 2. kartta listelenir
KANCA_LISTE_BASLIK = {"kar": "KAR YAĞIŞI OLAN İLLER", "firtina": "FIRTINA BEKLENEN İLLER", "yagmur": "YAĞMUR YAĞACAK İLLER",
                      "ruzgar": "KUVVETLİ RÜZGAR BEKLENEN İLLER"}
LISTE = 4.5  # saniye: il listesi kartı
KANCA_FOTO = {"kar": "karli", "firtina": "firtinali", "yagmur": "yagmurlu", "ruzgar": "ruzgarli", "soguk": "soguk", "sicak": "gunesli"}
KANCA_HAREKET = {"kar": "kar", "firtina": "firtina", "yagmur": "yagmur", "ruzgar": "ruzgar", "soguk": None, "sicak": None}


def kanca(klasor):
    """Reels açılışı için dikkat çeken başlık: ('YARIN', '12 İLDE\nKAR VAR!', alt yazı, caption satırı, tarih)"""
    aylar = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
    oz_yol, veri_yol = os.path.join(klasor, "ozet.json"), os.path.join(klasor, "veri.json")
    oz = json.load(open(oz_yol)) if os.path.exists(oz_yol) else {}
    gun = oz.get("gun", 1)
    t = datetime.date.fromisoformat(oz["tarih"]) if oz.get("tarih") else \
        datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).date()
    ust = {1: "BUGÜN", 2: "YARIN", "hs": "HAFTA SONU"}.get(gun, "BUGÜN")
    if gun == "hs":
        p = t + datetime.timedelta(days=1)
        tarih = f"{t.day}-{p.day} {aylar[p.month]} {p.year}" if t.month == p.month else f"{t.day} {aylar[t.month]} - {p.day} {aylar[p.month]}"
    else:
        tarih = f"{t.day} {aylar[t.month]} {t.year}"
    tipler = {"kar": set(), "firtina": set(), "yagmur": set()}
    sicak, soguk, ruzgarli, karma = [], [], set(), set()
    if os.path.exists(veri_yol):
        for vs in json.load(open(veri_yol, encoding="utf-8")).values():
            for v in vs:
                for x in (v, v.get("paz")):
                    if not x or not x.get("hadise"):
                        continue
                    tip = HADISE.get(x["hadise"], ("", ""))[1]
                    if tip == "karla_yagmur":  # ayrı sayılır (Serdar, 27 Ara 2026)
                        karma.add(v["il"])
                    if tip in tipler:
                        tipler[tip].add(v["il"])
                    if (x.get("ruzgar") or 0) >= 40:
                        ruzgarli.add(v["il"])
                    if x.get("max") is not None:
                        sicak.append((x["max"], v["il"]))
                    if x.get("min") is not None:
                        soguk.append((x["min"], v["il"]))
    global KANCA_TUR, KANCA_ILLER
    KANCA_TUR, KANCA_ILLER = None, []
    from ulke_bot import tr_sira
    sira = lambda xs: sorted(xs, key=tr_sira)
    import konu
    kim = {1: "Bugün", 2: "Yarın", "hs": "Hafta sonu"}.get(gun, "Bugün")
    n_kar, n_fir, n_yag = len(tipler["kar"]), len(tipler["firtina"]), len(tipler["yagmur"])
    karma -= tipler["kar"]; kk = f", {len(karma)} ilde karla karışık yağmur" if karma else ""
    if n_kar >= 3 and not konu.dolu_mu("kar"):  # aynı konu gün içinde en fazla 2 kez
        KANCA_TUR, KANCA_ILLER = "kar", sira(tipler["kar"])
        return ust, f"{n_kar} İLDE\nKAR VAR!", "Senin ilin\nlistede mi?", f"❄️ {kim} {n_kar} ilde kar{kk or ' yağışı'} var! Senin ilin listede mi?", tarih
    if n_fir >= 3 and not konu.dolu_mu("firtina"):  # aynı konu gün içinde en fazla 2 kez
        KANCA_TUR, KANCA_ILLER = "firtina", sira(tipler["firtina"])
        return ust, f"{n_fir} İLDE\nFIRTINA!", "Gök gürültülü sağanak\nbekleniyor", f"⛈️ {kim} {n_fir} ilde gök gürültülü sağanak bekleniyor!", tarih
    n_yag = len(tipler["yagmur"] | karma)
    if n_yag + n_fir >= 10 and not konu.dolu_mu("yagmur"):  # aynı konu gün içinde en fazla 2 kez
        n = len(tipler["yagmur"] | tipler["firtina"] | karma)
        KANCA_TUR, KANCA_ILLER = "yagmur", sira(tipler["yagmur"] | tipler["firtina"] | karma)
        return ust, f"{n} İLDE\nYAĞMUR VAR!", "Şemsiyeni\nunutma!", f"☔ {kim} {n} ilde yağmur var! Şemsiyeni unutma.", tarih
    if len(ruzgarli) >= 8 and not konu.dolu_mu("ruzgar"):  # aynı konu gün içinde en fazla 2 kez
        KANCA_TUR, KANCA_ILLER = "ruzgar", sira(ruzgarli)
        n = len(ruzgarli)
        return ust, f"{n} İLDE\nKUVVETLİ RÜZGAR!", "Çatı uçmalarına\ndikkat!", f"💨 {kim} {n} ilde kuvvetli rüzgar bekleniyor! Çatı uçmalarına dikkat.", tarih
    if soguk and min(soguk)[0] <= -5 and not konu.dolu_mu("soguk"):  # aynı konu gün içinde en fazla 2 kez
        KANCA_TUR = "soguk"
        d, il = min(soguk)
        return ust, f"{il.upper()}\n{d}°C!", "Türkiye'nin\nen soğuk ili", f"🥶 {kim} en soğuk il {il}: {d}°C! Senin ilinde hava nasıl?", tarih
    if sicak and max(sicak)[0] >= 33 and not konu.dolu_mu("sicak"):  # aynı konu gün içinde en fazla 2 kez
        KANCA_TUR = "sicak"
        d, il = max(sicak)
        return ust, f"{il.upper()}\n{d}°C!", "Türkiye'nin\nen sıcak ili", f"🔥 {kim} en sıcak il {il}: {d}°C! Senin ilinde hava nasıl?", tarih
    return ust, "HAVA\nNASIL?", "7 bölge · 81 il", None, tarih


def liste_karti(hedef, ust, baslik, iller, foto=None):
    """Açılıştaki haberin illeri: büyük çipler halinde (en fazla ~40 il, fazlası '+N il daha')."""
    img = foto_zemin(foto) if foto else None
    if img is None:
        img = Image.new("RGB", (W, H), (25, 45, 85))
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, 0, W, H], fill=(0, 0, 0, 70))
    ust_y = max(300, (H - 1000) / 2)
    d.text((W / 2, ust_y), ust, font=font("ExtraBold", 64), fill=SARI, anchor="mm")
    fb = metni_sigdir(d, baslik, "ExtraBold", 66, W - 120)
    d.text((W / 2 + 3, ust_y + 93), baslik, font=fb, fill=(0, 0, 0, 150), anchor="mm")
    d.text((W / 2, ust_y + 90), baslik, font=fb, fill="white", anchor="mm")
    n = len(iller)
    fs = 60 if n <= 8 else 48 if n <= 15 else 42 if n <= 28 else 36
    f = font("Bold", fs)
    ch, ara = fs + 34, 14
    satirlar, sat, x = [], [], 0
    for il in iller:
        w = d.textlength(il, font=f) + 44
        if x + w > W - 140 and sat:
            satirlar.append(sat); sat, x = [], 0
        sat.append((il, w)); x += w + ara
    if sat:
        satirlar.append(sat)
    sigan = int((H - 520 - 560) / (ch + ara))
    fazla = sum(len(r) for r in satirlar[sigan:]) if len(satirlar) > sigan else 0
    satirlar = satirlar[:sigan]
    y = max(480, (H - len(satirlar) * (ch + ara)) / 2 - 80)  # çipler dikeyde ortalı
    for sat in satirlar:
        tw = sum(w for _, w in sat) + ara * (len(sat) - 1)
        x = (W - tw) / 2
        for il, w in sat:
            d.rounded_rectangle([x, y, x + w, y + ch], radius=ch // 2, fill=(255, 255, 255, 235))
            d.text((x + w / 2, y + ch / 2), il, font=f, fill=(20, 35, 60), anchor="mm")
            x += w + ara
        y += ch + ara
    if fazla:
        d.text((W / 2, y + 30), f"+ {fazla} il daha", font=font("Bold", 40), fill=(255, 255, 255, 230), anchor="mm")
    d.text((W / 2, max(y + 110, H - 520)), "Senin ilin listede mi? Yorumlara yaz", font=font("Bold", 44),
           fill=SARI, anchor="mm")
    img.save(hedef, quality=92)
    return hedef


def main(klasor):
    bolgeler = sorted(g for g in glob.glob(os.path.join(klasor, "[0-9][0-9]_*.jpg")) if "_gonderi" not in g and "00_Genel" not in g)
    if len(bolgeler) < 2:
        sys.exit("Bölge görseli yok")
    tmp = tempfile.mkdtemp()
    aylar = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
    bugun = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).date()
    tarih = f"{bugun.day} {aylar[bugun.month]} {bugun.year}"
    kareler = [os.path.join(tmp, "00.jpg")]
    ust, buyuk, alt, satir, tarih = kanca(klasor)
    import konu
    konu.kaydet(KANCA_TUR)
    kart(kareler[0], ust, buyuk, alt, tarih, foto=KANCA_FOTO.get(KANCA_TUR))
    if KANCA_TUR:  # habere uygun hareket: yağmur, kar, şimşek, rüzgar (yoksa hafif yakınlaşma)
        try:
            from hareket import hareketlendir
            hareketlendir(kareler[0], KANCA_HAREKET.get(KANCA_TUR), kareler[0][:-4] + ".mp4", sure=3)
        except Exception as e:
            print("Açılış hareketlendirilemedi:", e)
    open(os.path.join(klasor, "kanca.txt"), "w", encoding="utf-8").write(satir or "")
    if KANCA_TUR == "soguk":  # en soğuk il: kırmızı siyah "SON DAKİKA" tasarımı (Serdar, 27 Ara 2026); olmazsa önceki tasarım
        try:
            import haber_kirmizi
            oz = json.load(open(os.path.join(klasor, "ozet.json"), encoding="utf-8")); tum = [v for vs in json.load(open(os.path.join(klasor, "veri.json"), encoding="utf-8")).values() for v in vs]
            if oz.get("gun", 1) in (1, 2):
                haber_kirmizi.uret(haber_kirmizi.soguk_haber(tum, datetime.date.fromisoformat(oz["tarih"]), oz.get("gun", 1)), os.path.join(klasor, "reels.mp4"), kapak=os.path.join(klasor, "reels_kapak.jpg"))
                if os.path.exists(os.path.join(klasor, "muzik.txt")): os.remove(os.path.join(klasor, "muzik.txt"))
                return print("Reels hazır (en soğuk il, kırmızı siyah)")
        except Exception as e:
            print("::warning::Kırmızı siyah en soğuk il Reels'i üretilemedi, önceki tasarım kullanılıyor:", e)
    hareketli_kare = {}  # kare sırası -> hareketli mp4 (tam ekran ya da bölge kartı)
    if os.path.exists(kareler[0][:-4] + ".mp4"):
        hareketli_kare[0] = ("tam", kareler[0][:-4] + ".mp4")
    if KANCA_TUR in KANCA_LISTE_BASLIK and KANCA_ILLER:  # 2. kart: haberin illeri, sonra bölgeler
        lk = os.path.join(tmp, "01_liste.jpg")
        liste_karti(lk, ust, KANCA_LISTE_BASLIK[KANCA_TUR], KANCA_ILLER, foto=KANCA_FOTO.get(KANCA_TUR))
        try:
            from hareket import hareketlendir
            hareketlendir(lk, KANCA_HAREKET.get(KANCA_TUR), lk[:-4] + ".mp4", sure=3)
            hareketli_kare[len(kareler)] = ("tam", lk[:-4] + ".mp4")
        except Exception as e:
            print("Liste kartı hareketlendirilemedi:", e)
        kareler.append(lk)
    gr = os.path.join(klasor, "genel_reels.jpg")
    if os.path.exists(gr):  # Türkiye geneli yorum kartı: açılıştan sonra, bölgelerden önce
        gk = os.path.join(tmp, "02_genel.jpg")
        Image.open(gr).convert("RGB").save(gk, quality=92)
        if os.path.exists(gr[:-4] + ".mp4"):
            hareketli_kare[len(kareler)] = ("tam", gr[:-4] + ".mp4")
        kareler.append(gk)
    ilk_bolge = len(kareler)
    for i, b in enumerate(bolgeler):
        k = os.path.join(tmp, f"{i + 10:02d}.jpg")
        dikey(b, k)
        if os.path.exists(b[:-4] + ".mp4"):
            hareketli_kare[len(kareler)] = ("bolge", b[:-4] + ".mp4")
        kareler.append(k)
    son = os.path.join(tmp, "99.jpg")
    kart(son, "", "İYİ GÜNLER!", "Hava durumunu\nkaçırmamak için", "", kapanis=True)
    kareler.append(son)

    n = len(kareler)
    sureler = [ACILIS] + [LISTE] * (ilk_bolge - 1) + [BOLGE] * (n - ilk_bolge - 1) + [KAPANIS]
    toplam = sum(sureler) - (n - 1) * GECIS
    girdiler, filtre = [], []
    gi = 0  # ffmpeg girdi sırası
    for i, k in enumerate(kareler):
        SURE = sureler[i]
        girdiler += ["-loop", "1", "-t", str(SURE), "-i", k]
        tur_h, mp4_h = hareketli_kare.get(i, (None, None))
        if tur_h == "tam":  # hareketli açılış kapağı / il listesi (tam ekran)
            girdiler += ["-stream_loop", "-1", "-t", str(SURE), "-i", mp4_h]
            filtre.append(f"[{gi + 1}:v]fps=30,scale={W}:{H},setsar=1,trim=duration={SURE},setpts=PTS-STARTPTS,format=yuv420p[v{i}]")
            gi += 2
            continue
        hareketli = mp4_h if tur_h == "bolge" else None
        if hareketli:
            # hareketli bölge kartı (yağmur/kar/bulut akar), bulanık arka planın ortasına
            girdiler += ["-stream_loop", "-1", "-t", str(SURE), "-i", hareketli]
            filtre.append(f"[{gi}:v]fps=30,setsar=1[a{i}];[{gi + 1}:v]fps=30,setsar=1[h{i}];"
                          f"[a{i}][h{i}]overlay=0:{(H - 1350) // 2}:shortest=1,trim=duration={SURE},setpts=PTS-STARTPTS,"
                          f"format=yuv420p[v{i}]")
            gi += 2
            continue
        # çok hafif yakınlaşma (bölgelerde daha yavaş, yazı rahat okunsun)
        hiz = 0.0009 if i == 0 else 0.0003
        filtre.append(f"[{gi}:v]scale=1188:2112,zoompan=z='min(zoom+{hiz},1.06)':d={int(SURE * 30)}:"
                      f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps=30,setsar=1,format=yuv420p[v{i}]")
        gi += 1
    son_et = "v0"
    ofset = 0.0
    for i in range(1, n):
        ofset += sureler[i - 1] - GECIS
        filtre.append(f"[{son_et}][v{i}]xfade=transition=fade:duration={GECIS}:offset={ofset:.2f}[x{i}]")
        son_et = f"x{i}"
    # Müzik: muzik/ klasöründeki parçalar her gün sırayla kullanılır (Pixabay lisansı); yoksa üretilen sakin akor
    parcalar = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "muzik", "*.mp3")))
    if parcalar:
        parca = parcalar[bugun.toordinal() % len(parcalar)]
        girdiler += ["-stream_loop", "-1", "-i", parca]
        filtre.append(f"[{gi}:a]atrim=0:{toplam:.2f},asetpts=PTS-STARTPTS,volume=0.85,afade=t=in:d=0.8,"
                      f"afade=t=out:st={toplam - 2.5:.2f}:d=2.5,aformat=channel_layouts=stereo[a]")
        dosya = os.path.basename(parca)[3:-4]
        sanatci = next((ad for on, ad in (("alex-morgan", "Alex Morgan"), ("atlasaudio", "AtlasAudio"), ("nastelbom", "Nastelbom"),
                                          ("velariomusic", "VelarioMusic"), ("andriig", "AndriiG")) if dosya.startswith(on)),
                       dosya.split("-")[0])
        open(os.path.join(klasor, "muzik.txt"), "w", encoding="utf-8").write(sanatci)
        print("Müzik:", os.path.basename(parca))
    else:
        akorlar = [(261.6, 329.6, 392.0), (220.0, 261.6, 329.6), (174.6, 220.0, 261.6), (196.0, 246.9, 293.7)]
        parca_s = toplam / 4
        ifade = "+".join(
            f"if(between(t,{j * parca_s:.2f},{(j + 1) * parca_s:.2f}),"
            + "+".join(f"0.06*sin(2*PI*{f}*t)+0.02*sin(2*PI*{f * 2}*t)" for f in a) + ",0)"
            for j, a in enumerate(akorlar))
        filtre.append(f"aevalsrc='{ifade}':s=44100:d={toplam:.2f},lowpass=f=1800,"
                      f"afade=t=in:d=1.2,afade=t=out:st={toplam - 1.8:.2f}:d=1.8,aformat=channel_layouts=stereo[a]")
    cikti = os.path.join(klasor, "reels.mp4")
    komut = ["ffmpeg", "-y", "-loglevel", "error", *girdiler, "-filter_complex", ";".join(filtre),
             "-map", f"[{son_et}]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "27",
             "-profile:v", "high", "-pix_fmt", "yuv420p", "-r", "30", "-c:a", "aac", "-b:a", "128k",
             "-movflags", "+faststart", "-t", f"{toplam:.2f}", cikti]
    subprocess.run(komut, check=True)
    from hareket import guvenli_alan
    guvenli_alan(cikti)  # tam ekranda kırpılmasın
    if satir:  # açılış başlığı sayfanın sesiyle okunur; müzik konuşma boyunca kısılır
        try:
            import re
            from ses import oku, okunur
            sy, d = oku(okunur(re.sub(r"^[^\wÇĞİÖŞÜçğıöşü]+", "", satir)), os.path.join(tmp, "kanca.mp3"))
            if d < toplam - 1.5:
                son_t = 0.4 + d + 0.3
                af = (f"[0:a]volume='0.25+0.75*clip((t-{son_t:.2f})/0.6,0,1)':eval=frame[m];"
                      "[1:a]adelay=400:all=1,apad[s];[m][s]amix=inputs=2:duration=first:normalize=0[a]")
                yeni = cikti[:-4] + "_sesli.mp4"
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", cikti, "-i", sy, "-filter_complex", af,
                                "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                                "-movflags", "+faststart", yeni], check=True)
                os.replace(yeni, cikti)
                print(f"Açılış sesli okundu ({d:.1f} sn)")
                from ses import kapanis_ekle
                kapanis_ekle(cikti)  # sonda takip çağrısı
        except Exception as e:
            print("Açılış seslendirilemedi, müzikli devam:", e)
    Image.open(kareler[0]).save(os.path.join(klasor, "reels_kapak.jpg"), quality=90)
    print(f"Reels hazır: {cikti} ({toplam:.1f} sn, {os.path.getsize(cikti) // 1024} KB)")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "yayin/gunluk")
