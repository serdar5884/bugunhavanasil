#!/usr/bin/env python3
"""
Tek bir ile özel günlük hava durumu görseli (1080x1350): il merkezi + tüm ilçeler + 5 günlük tahmin.
Yerel sayfalarla ortak gönderi (Collab) veya hikâye için.

Kullanım: python il_ozel.py --il Sivas --cikti yayin/il_ozel      (--demo: örnek veri, --gun 2: yarın)
"""
import json
import re
import argparse, datetime, os, random, urllib.parse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from PIL import Image, ImageDraw
from hava_bot import (HADISE, mgm_get, merkezleri_yukle, sahne_ciz, baskin_sahne, font, ikon, metni_sigdir,
                      destek_bandi, yorum_cagrisi, W, H, HESAP)

TR = datetime.timezone(datetime.timedelta(hours=3))
SARI = (255, 205, 0)
# Ortak sayfalara aynı içerik farklı görünümle gitsin (Instagram kopya saymasın): renk tonu, kart rengi, düzen
TEMALAR = [
    dict(ad="klasik"),
    dict(ad="gokyuzu", ton=((135, 205, 255), (45, 135, 225)), oran=.6, vurgu=(255, 236, 110),
         kart=((80, 160, 235), (45, 115, 205))),
    dict(ad="gunbatimi", ton=((250, 130, 60), (130, 25, 85)), vurgu=(255, 240, 160), kart=((170, 60, 80), (95, 20, 65)),
         duzen="liste"),
    dict(ad="acik", ton=((236, 241, 248), (205, 214, 228)), oran=.2, kart=((104, 122, 156), (66, 82, 114)), simge="alt"),
    dict(ad="lacivert", ton=((60, 110, 175), (12, 30, 70)), oran=.6, vurgu=(255, 215, 90), kart=((35, 75, 135), (14, 36, 84)),
         logo="logolar/adana.haberi.png"),  # @adana.haberi: kendi logosu sağ üstte
    dict(ad="turuncu", ton=((255, 176, 72), (196, 64, 36)), oran=.62, vurgu=(255, 244, 170), kart=((200, 86, 40), (140, 42, 28)),
         duzen="liste", baslik="orta"),  # @adanahabersondakika: sıcak turuncu, ortalı başlık, liste düzeni
    dict(ad="radar", ton=((22, 52, 58), (6, 16, 22)), oran=.6, vurgu=(90, 255, 180), kart=((24, 78, 78), (10, 38, 44))),
    # @adana.radar: koyu gece mavisi-yeşil, radar ekranı hissi
    dict(ad="zumrut", ton=((20, 160, 135), (10, 45, 80)), vurgu=(170, 255, 205), kart=((25, 120, 115), (10, 60, 85)),
         baslik="orta"),
    dict(ad="elektrik", ton=((30, 140, 255), (8, 24, 110)), oran=.62, vurgu=(0, 235, 255), kart=((20, 95, 225), (8, 40, 150)),
         baslik="orta"),  # @sivashaberajansi: parlak kraliyet mavisi, turkuaz vurgu
    dict(ad="gokyuzu_sablon", ton=((25, 135, 240), (140, 205, 250)), oran=.85, vurgu=(20, 90, 200),
         kart=((255, 255, 255), (232, 242, 253)), opak=225, koyu_kart=True, baslik_vurgu=(255, 236, 110)),  # Sivas eski gökyüzü şablonunun renkleri
    dict(ad="krem_sablon", ton=((250, 241, 225), (238, 222, 198)), oran=.92, vurgu=(195, 95, 50),
         kart=((247, 238, 224), (234, 221, 200)), opak=235, koyu_kart=True, baslik_renk=(200, 100, 60)),  # eski krem şablonu
    dict(ad="bordo_kart", ton=((252, 240, 242), (240, 212, 218)), oran=.88, vurgu=(255, 226, 150),
         kart=((196, 58, 88), (160, 38, 68)), opak=225, baslik_renk=(170, 34, 66), baslik_vurgu=(170, 34, 66)),  # @sivaskulishaberr: açık zemin, canlı bordo kartlar
    dict(ad="turuncu38", ton=((255, 176, 72), (196, 64, 36)), oran=.62, vurgu=(255, 244, 170), kart=((200, 86, 40), (140, 42, 28)),
         baslik="orta", logo="logolar/kayseri_guncelhaber38.png", logo_orta=240, ilk=["Yeşilhisar", "Yahyalı", "Develi"]),
    # @kayseri.guncelhaber38: turuncu, sayfanın logosu başlığın sağında, istedikleri üç ilçe başta
    dict(ad="sondakika38", ton=((120, 8, 16), (8, 5, 7)), oran=.62, vurgu=(255, 200, 0), kart=((38, 14, 17), (12, 8, 10)), opak=228,
         son_dakika=True, logo="logolar/kayseri_guncelhaber38.png", ilk=["Yeşilhisar", "Yahyalı", "Develi"]),
    # @kayseri.guncelhaber38 için kırmızı siyah "Son Dakika" düzeni (son_dakika.py)
    dict(ad="fisilti", ton=((90, 220, 235), (0, 80, 108)), oran=.62, vurgu=(255, 236, 110), kart=((0, 132, 158), (0, 80, 108)),
         baslik="orta", logo="logolar/kayseri_fisilti.png", logo_orta=240),  # @kayseri_fisilti: turkuaz (Serdar seçti), logosu başlığın sağında
    dict(ad="adanahaberi", ton=((170, 40, 56), (14, 30, 74)), oran=.62, vurgu=(255, 220, 110), kart=((30, 62, 128), (14, 32, 80)),
         logo="logolar/adana.haberi.png", logo_orta=240),  # @adana.haberi ortak Reels'i: logosunun laciverti ve kırmızısı
    dict(ad="kayseri38", ton=((20, 60, 110), (4, 20, 42)), oran=.62, vurgu=(255, 214, 90), kart=((12, 56, 104), (5, 32, 64)),
         baslik="orta", logo="logolar/kayseri38haber.png", logo_orta=240),  # @kayseri38haber: logosunun laciverti ve kırmızısı
    dict(ad="telgraf", ton=((135, 205, 255), (45, 135, 225)), oran=.6, vurgu=(255, 236, 110),
         kart=((80, 160, 235), (45, 115, 205)), logo="logolar/kayseritelgraf.png", logo_orta=300),
    # @kayseritelgraf: gökyüzü düzeni, sayfanın logosu başlığın sağında (Serdar, 27 Ara); renk her gün döner
]
# ile göre ortak sayfaların sabit temaları (ortaklar.json sırasıyla); yoksa sıra numarası kadar tema
IL_TEMA = {"Adana": ["gokyuzu", "radar", "adanahaberi", "lacivert"], "Adıyaman": ["gunbatimi"], "Kayseri": ["telgraf", "zumrut", "sondakika38", "fisilti", "kayseri38"]}  # Adana'nın sonuncusu: @adana.haberi'nin günlük hikâyesi
# 25 Ara'da listeden çıkanlar (Serdar: daveti kabul etmiyorlar; geri eklerken ortaklar.json'daki sırasına temasını da ekle):
# Adana @saricam_burada_0101 zumrut, @adanahabersondakika turuncu; Adıyaman @adiyamanhaberinolsun gunbatimi; Sivas @sivashaberajansi (4. tasarım, elektrik)
AYLAR = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
GUN_KISA = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]
SIVAS_ILCELER = ["Akıncılar", "Altınyayla", "Divriği", "Doğanşar", "Gemerek", "Gölova", "Gürün", "Hafik", "İmranlı",
                 "Kangal", "Koyulhisar", "Suşehri", "Şarkışla", "Ulaş", "Yıldızeli", "Zara"]


HIKAYE_AYRI = ("adana.haberi",)  # hem ortak Reels'i hem kendi 9:16 hikâye tasarımı olan sayfalar
YORUM = True  # tüm ile özel kartlarda kısa hava yorumu (ortak sayfa isteği)


def ilce_sirasi(T):
    """İlçe sırası: alfabetik; temada "ilk" varsa o ilçeler başa gelir (ortak sayfanın isteği)"""
    ilk = T.get("ilk") or []
    return lambda x: (ilk.index(x[0]) if x[0] in ilk else len(ilk), x[0].replace("Ş", "Sz").replace("İ", "Iz"))


def hava_yorumu(il, merkez, ilce_v, tarih, kisa=True):
    """MGM tahmininden kural tabanlı, samimi kısa yorum (tahmin uydurmaz, sadece veriyi cümleye çevirir)."""
    t = tarih.isoformat()
    y = (tarih + datetime.timedelta(days=1)).isoformat()
    m = merkez.get(t) or {}
    mt, tp = HADISE.get(m.get("hadise") or "", ("değişken", "bulut"))
    mx, mn = m.get("max"), m.get("min")
    yagis = [v["il"] for v in ilce_v if HADISE.get(v.get("hadise") or "", ("", ""))[1] in ("yagmur", "firtina", "karla_yagmur")]
    kar = [v["il"] for v in ilce_v if HADISE.get(v.get("hadise") or "", ("", ""))[1] == "kar"]
    sis = [v["il"] for v in ilce_v if HADISE.get(v.get("hadise") or "", ("", ""))[1] == "sis"]
    hava = {"gunes": "güneşli ve açık", "az_bulut": "parçalı bulutlu", "bulut": "bulutlu", "yagmur": "yağmurlu",
            "firtina": "gök gürültülü sağanaklı", "kar": "karlı", "karla_yagmur": "karla karışık yağmurlu",
            "sis": "sisli"}.get(tp, mt.lower())
    his = "ılık" if mx is not None and mx >= 18 else "serin" if mx is not None and mx >= 10 else "soğuk"
    son_u = next(ch for ch in reversed(il.lower()) if ch in "aeıioöuü")
    ek = ("t" if il[-1].lower() in "çfhkpsşt" else "d") + ("a" if son_u in "aıou" else "e")
    fark_g = (tarih - datetime.datetime.now(TR).date()).days
    ne_zaman = {0: "bugün", 1: "yarın"}.get(fark_g, GUNLER[tarih.weekday()].lower())
    c = [f"{il}'{ek} {ne_zaman} {hava}, {his} bir gün var ({mx}°/{mn}°)."]

    def liste(x):
        x = x[:3]
        return ", ".join(x[:-1]) + " ve " + x[-1] if len(x) > 1 else x[0]
    if kar:
        c.append(f"{liste(kar)} {'ilçelerinde' if len(kar) > 1 else 'ilçesinde'} kar yağışı bekleniyor, yollarda dikkatli olun. ❄️")
    if yagis and tp not in ("yagmur", "firtina"):
        c.append(f"{liste(yagis)} {'ilçelerinde' if len(yagis) > 1 else 'ilçesinde'} yağış bekleniyor, şemsiyenizi unutmayın. ☔")
    elif tp in ("yagmur", "firtina"):
        c.append("Gün boyu yağış var, şemsiyesiz çıkmayın. ☔")
    if sis:
        c.append(f"Sabah saatlerinde {liste(sis)} çevresinde sis var, sürücüler dikkat. 🌫️")
    if mn is not None and mn <= 2:
        c.append("Gece don riski var, sıkı giyinin. 🧣")
    elif mx is not None and mn is not None and mx - mn >= 10:
        c.append("Akşam serinliyor, yanınıza ince bir mont alın. 🧥")
    ym = merkez.get(y)
    if ym and mx is not None and ym.get("max") is not None and not kisa:
        fark = ym["max"] - mx
        sonra = "Yarın" if fark_g <= 0 else "Öbür gün" if fark_g == 1 else GUNLER[(tarih + datetime.timedelta(days=1)).weekday()]
        if fark >= 3:
            c.append(f"{sonra} hava ısınıyor ({ym['max']}°).")
        elif fark <= -3:
            c.append(f"{sonra} sıcaklık düşüyor ({ym['max']}°).")
    return " ".join(c[:3] if kisa else c)


def emojisiz(s):
    return re.sub(r"\s*[^\w\s.,;:!?°/()'’%-]+", "", s)  # kart yazı tipinde emoji yok


def gunluk(istno):
    t = mgm_get(f"/tahminler/gunluk?istno={istno}")
    t = t[0] if isinstance(t, list) else t
    out = {}
    for i in range(1, 6):
        ts = str(t.get(f"tarihGun{i}", ""))[:10]
        if ts:
            out[ts] = {"hadise": t.get(f"hadiseGun{i}"), "max": t.get(f"enYuksekGun{i}"), "min": t.get(f"enDusukGun{i}"),
                       "ruzgar": t.get(f"ruzgarHizGun{i}")}
    return out


def veri_cek(il):
    merkez = gunluk(merkezleri_yukle()[il])
    ilceler = mgm_get("/merkezler/ililcesi?il=" + urllib.parse.quote(il))
    haric = ("havaliman", "kayak", "merkezi", "baraj", "liman", "istasyon", "üniversite", "tesis", "dağı", "gölü", "geçidi")
    ilceler = [x for x in ilceler if x.get("ilce") and x.get("ilce") not in (il, "Merkez")
               and not any(h in x["ilce"].lower() for h in haric)]

    def al(x):
        try:
            return x["ilce"], gunluk(x["gunlukTahminIstNo"])
        except Exception:
            return x["ilce"], {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        return merkez, dict(ex.map(al, ilceler))


# MGM hadise kodu -> etiketteki olay adı (#Sivaskar, #Sivasyağmur)
OLAY_ETIKET = {"HKY": "kar", "K": "kar", "YKY": "kar", "KKY": "kar", "HY": "yağmur", "Y": "yağmur", "KY": "yağmur",
               "HSY": "yağmur", "SY": "yağmur", "KSY": "yağmur", "MSY": "yağmur", "HHY": "yağmur", "GSY": "fırtına",
               "KGY": "fırtına", "DY": "dolu", "SIS": "sis", "PUS": "sis"}


def il_etiketleri(il, hadise):
    """İle özel paylaşım etiketleri: il adı + olay (#Sivaskar), il hava durumu; en fazla 5 etiket."""
    ad = il.replace(" ", "")
    olay = OLAY_ETIKET.get(hadise or "")
    et = ([f"#{ad}{olay}"] if olay else []) + [f"#{ad}havadurumu", "#havadurumu", f"#{ad}", "#bugunhavanasil"]
    return " ".join(et[:5])


def demo_veri():
    rnd = random.Random(5)
    bugun = datetime.datetime.now(TR).date()
    def g():
        out = {}
        for k in range(5):
            mx = rnd.randint(6, 16)
            out[(bugun + datetime.timedelta(days=k)).isoformat()] = {"hadise": rnd.choice(["PB", "CB", "Y", "A", "HKY", "SIS"]),
                                                                    "max": mx, "min": mx - rnd.randint(5, 10), "ruzgar": rnd.randint(5, 30)}
        return out
    return g(), {ilce: g() for ilce in SIVAS_ILCELER}


OY, OB, KH = 0, 0, 1.0  # hikâye düzeni: üst/alt boşluk (Instagram arayüzü) ve büyük ilçe kartları


def gorsel_hikaye(il, merkez, ilceler, tarih, yol, gun_no=1, tema=0):
    """9:16 (1080x1920) hikâyeye özel düzen: üstte/altta Instagram arayüzüne pay, kartlar büyük."""
    import hava_bot
    global H, OY, OB, KH
    eski = (H, hava_bot.H, OY, OB, KH)
    H = hava_bot.H = 1920
    OY, OB, KH = 150, 110, 1.45
    try:
        return gorsel(il, merkez, ilceler, tarih, yol, gun_no, tema)
    finally:
        H, hava_bot.H, OY, OB, KH = eski


def gorsel(il, merkez, ilceler, tarih, yol, gun_no=1, tema=0):
    t = tarih.isoformat()
    m = merkez.get(t)
    if not m:
        raise RuntimeError(f"{il} için {t} tahmini yok")
    ilce_v = [{"il": ad, **d[t]} for ad, d in sorted(ilceler.items(), key=lambda x: x[0].replace("Ş", "Sz").replace("İ", "Iz"))
              if t in d]
    sahne = baskin_sahne([{"hadise": m["hadise"]}] * 3 + [{"hadise": v["hadise"]} for v in ilce_v])
    img = sahne_ciz(sahne, il)
    T = TEMALAR[tema % len(TEMALAR)]
    SARI = T.get("vurgu", (255, 205, 0))
    if T.get("ton"):  # sahne (yağmur/kar efekti) korunur, üstüne renk tonu
        from tasarim import _dikey_degrade
        ton = _dikey_degrade(img.width, img.height, *T["ton"]).convert(img.mode)
        img = Image.blend(img, ton, T.get("oran", .5))
    kr = T.get("kart")
    from tasarim import cam_kart as _ck
    cam_kart = lambda im, box, r=26: _ck(im, box, r, renk=kr, opak=175 if kr else 150)
    d = ImageDraw.Draw(img, "RGBA")
    M = 50
    orta = T.get("baslik") == "orta"
    # --- ile özel simgeler (sade beyaz silüet, sağ üstte, soluk)
    from sehir_simge import SIMGELER
    renkli = os.path.join(os.path.dirname(os.path.abspath(__file__)), "simgeler", f"{il}_renkli.png")
    if T.get("simge") == "alt" and os.path.exists(renkli):  # altta renkli bina şeridi (hazır tasarımlardaki gibi)
        sm = Image.open(renkli).convert("RGBA")
        sm = sm.resize((W, int(sm.height * W / sm.width)), Image.LANCZOS)
        katman = Image.new("RGBA", img.size, (0, 0, 0, 0))
        katman.alpha_composite(sm, (0, H - OB - 312))  # ilçe kartlarının altı ile yorum bandı arası
        if img.mode == "RGBA":
            img.alpha_composite(katman)
        else:
            img.paste(katman, (0, 0), katman)
        d = ImageDraw.Draw(img, "RGBA")
    elif il in SIMGELER and T.get("simge", True):
        sm = SIMGELER[il]()
        alt = T.get("simge") == "alt"  # altta, bantların arkasında geniş silüet
        sg = W - 2 * M if alt else 760 if orta else 520  # ortalı başlıkta: başlığın arkasında, geniş ve daha soluk
        sm = sm.resize((sg, int(sm.height * sg / sm.width)), Image.LANCZOS)
        sm.putalpha(sm.getchannel("A").point(lambda v: v * (150 if alt else 60 if orta else 185) // 255))
        katman = Image.new("RGBA", img.size, (0, 0, 0, 0))
        katman.alpha_composite(sm, (M if alt else (W - sg) // 2 if orta else W - M - sm.width,
                                    H - OB - 120 - sm.height if alt else 272 + OY - sm.height))
        if img.mode == "RGBA":
            img.alpha_composite(katman)
        else:
            img.paste(katman, (0, 0), katman)
        d = ImageDraw.Draw(img, "RGBA")
    # --- başlık
    from tasarim import takvim_ikon
    gun_k = {1: "BUGÜN", 2: "YARIN"}.get(gun_no) or GUNLER[tarih.weekday()].replace("i", "İ").upper()
    f1 = font("ExtraBold", 40)
    orta = T.get("baslik") == "orta"
    def X(metin, f, x=M):  # ortalı başlık temasında yatay konum
        return (W - d.textlength(metin, font=f)) / 2 if orta else x
    d.text((X(f"{gun_k} HAVA NASIL?", f1) + 2, 38 + OY), f"{gun_k} HAVA NASIL?", font=f1, fill=(0, 0, 0, 100))
    d.text((X(f"{gun_k} HAVA NASIL?", f1), 36 + OY), f"{gun_k} HAVA NASIL?", font=f1, fill=SARI)
    il_b = il.replace("i", "İ").replace("ı", "I").upper()
    f_il = metni_sigdir(d, il_b, "ExtraBold", 120, W - 2 * M)
    d.text((X(il_b, f_il) + 4, 84 + OY), il_b, font=f_il, fill=(0, 0, 0, 120))
    d.text((X(il_b, f_il), 80 + OY), il_b, font=f_il, fill="white")
    tr = f"{tarih.day} {AYLAR[tarih.month]} {tarih.year}, {GUNLER[tarih.weekday()]}"
    tx = X(tr, font("Medium", 30)) + (22 if orta else 0)
    takvim_ikon(d, tx - 44 if orta else M, 232 + OY, 30)
    if T.get("logo") and os.path.exists(T["logo"]):  # ortak sayfanın kendi logosu (isteğiyle), sağ üst
        lg = Image.open(T["logo"]).convert("RGBA")
        lw = 300
        lg = lg.resize((lw, int(lg.height * lw / lg.width)), Image.LANCZOS)
        if img.mode == "RGBA":
            img.alpha_composite(lg, (W - M - lw, 34 + OY))
        else:
            img.paste(lg, (W - M - lw, 34 + OY), lg)
        d = ImageDraw.Draw(img, "RGBA")
    d.text((tx if orta else M + 44, 228 + OY), tr, font=font("Medium", 30), fill=(255, 255, 255, 220))
    # --- merkez: bugün ve yarın (yan yana iki cam kart)
    yarin = (tarih + datetime.timedelta(days=1)).isoformat()
    gunler2 = [(t, {1: "BUGÜN", 2: "YARIN"}.get(gun_no, "BUGÜN"), tarih)]
    if merkez.get(yarin):
        gunler2.append((yarin, {1: "YARIN", 2: "ÖBÜR GÜN"}.get(gun_no, "YARIN"), tarih + datetime.timedelta(days=1)))
    yk, kh2, gap2 = 285 + OY, 170, 20
    kw2 = (W - 2 * M - gap2 * (len(gunler2) - 1)) / len(gunler2)
    for i, (k, etk, dt) in enumerate(gunler2):
        v = merkez[k]
        x = M + i * (kw2 + gap2)
        cam_kart(img, [x, yk, x + kw2, yk + kh2], r=24)
        mt, tp = HADISE.get(v["hadise"] or "", (v["hadise"] or "-", "bulut"))
        ikon(d, tp, x + 85, yk + kh2 / 2 + 6, 120)
        d.text((x + 170, yk + 16), f"{il.upper().replace('I', 'I')} · {etk}" if False else f"{etk} · {GUN_KISA[dt.weekday()]}",
               font=font("ExtraBold", 28), fill=SARI)
        fs = font("ExtraBold", 72)
        d.text((x + 168, yk + 48), f"{v['max']}°", font=fs, fill="white")
        d.text((x + 172 + d.textlength(f"{v['max']}°", font=fs), yk + 80), f"/ {v['min']}°", font=font("Medium", 32),
               fill=(255, 255, 255, 200))
        fm = metni_sigdir(d, mt, "SemiBold", 26, kw2 - 185)
        d.text((x + 170, yk + 128), mt, font=fm, fill=(255, 255, 255, 230))
    # --- kısa hava yorumu (ortak sayfa isteği): merkez kartlarının altında
    ek_y = 0
    if YORUM:
        metin = emojisiz(hava_yorumu(il, merkez, ilce_v, tarih))
        fy = font("SemiBold", 29)
        sat, s = [], ""
        for k_ in metin.split():
            if s and d.textlength(s + " " + k_, font=fy) > W - 2 * M - 70:
                sat.append(s); s = k_
            else:
                s = (s + " " + k_).strip()
        sat = (sat + [s])[:4]
        bh = 30 + len(sat) * 38
        by = yk + kh2 + 16
        cam_kart(img, [M, by, W - M, by + bh], r=22)
        d.rounded_rectangle([M + 14, by + 16, M + 20, by + bh - 16], radius=3, fill=SARI)
        for i_, s_ in enumerate(sat):
            d.text((M + 38, by + 14 + i_ * 38), s_, font=fy, fill="white")
        ek_y = bh + 16
    # --- ilçeler (bugün, 4 sütun)
    y0 = yk + kh2 + 62 + ek_y
    sut = 4 if len(ilce_v) > 9 else 3 if len(ilce_v) > 4 else 2  # az ilçeli illerde kartlar büyür, boşluk kalmaz
    etk = {"BUGÜN": "Bugün", "YARIN": "Yarın", "ÖBÜR GÜN": "Öbür gün"}.get(gunler2[0][1], gunler2[0][1].title())
    d.text((M, y0 - 44), f"İlçeler · {etk}", font=font("Bold", 28), fill=SARI)
    alt_sinir = H - OB - 230  # yorum çağrısı + destek bandı
    if T.get("duzen") == "liste":  # 2 sütunlu satır listesi: ikon · ilçe · sıcaklık (sağa yaslı)
        sut = 2
    satir_n = (min(len(ilce_v), 24) + sut - 1) // sut
    gap = 12
    kh = min((118 if sut == 4 else 150) * KH, (alt_sinir - y0) / max(1, satir_n) - gap)
    kw = (W - 2 * M - gap_x(sut - 1)) / sut
    for i, v in enumerate(ilce_v[:24]):
        c, r = i % sut, i // sut
        x, y = M + c * (kw + gap_x(1)), y0 + r * (kh + gap)
        cam_kart(img, [x, y, x + kw, y + kh], r=18)
        mt, tp = HADISE.get(v["hadise"] or "", (v["hadise"] or "-", "bulut"))
        if sut == 2:
            ikon(d, tp, x + 44, y + kh / 2, min(70, kh * .9))
            d.text((x + 90, y + kh / 2), v["il"], font=metni_sigdir(d, v["il"], "Bold", 30, kw - 250), fill="white", anchor="lm")
            fb, fk = font("ExtraBold", 36), font("Medium", 24)
            mn = f" / {v['min']}°"
            sx = x + kw - 20 - d.textlength(mn, font=fk)
            d.text((sx, y + kh / 2 + 4), mn, font=fk, fill=(255, 255, 255, 190), anchor="lm")
            d.text((sx, y + kh / 2), f"{v['max']}°", font=fb, fill="white", anchor="rm")
            continue
        k = max(1.0, min(1.35 if KH == 1 else 1.12, kh / 112))  # büyük kartlarda içerik de büyür
        ikon(d, tp, x + 40 * k, y + kh / 2, int(66 * k))
        fa = metni_sigdir(d, v["il"], "Bold", int(27 * k), kw - 84 * k)
        d.text((x + 76 * k, y + kh / 2 - 40 * k), v["il"], font=fa, fill="white")
        fb = font("ExtraBold", int(38 * k))
        d.text((x + 76 * k, y + kh / 2 - 2 * k), f"{v['max']}°", font=fb, fill="white")
        d.text((x + 76 * k + d.textlength(f"{v['max']}°", font=fb) + 6, y + kh / 2 + 12 * k), f"/{v['min']}°",
               font=font("Medium", int(22 * k)), fill=(255, 255, 255, 190))
    yorum_cagrisi(d, M + 40, H - OB - 212, W - M - 40, H - OB - 160)
    destek_bandi(d, M, H - OB - 150, W - M, H - OB - 50)
    d.text((M, H - OB - 40), "Kaynak: Meteoroloji Genel Müdürlüğü (MGM) · ilçe tahminleri", font=font("Regular", 22),
           fill=(255, 255, 255, 170))
    img.save(yol, quality=93)


def gorsel_buyuk(il, merkez, ilceler, tarih, yol, gun_no=1, tema=0):
    """Reels için 1080x1920 doğrudan çizilen büyük yazılı düzen (kullanıcının seçtiği A tasarımı).
    Eski kart 1080x1350 çizilip dikeye uzatılıyor ve küçültülüyordu; burada yazılar tam boyutta.
    Ortak sayfanın tema renkleri (ton, kart, vurgu, logo) korunur."""
    import hava_bot
    from tasarim import cam_kart as _ck, _dikey_degrade, takvim_ikon
    W2, H2, M2, UST2, ALT2 = 1080, 1920, 75, 70, 1810
    t = tarih.isoformat()
    m = merkez.get(t)
    if not m:
        raise RuntimeError(f"{il} için {t} tahmini yok")
    T = TEMALAR[tema % len(TEMALAR)]
    ilce_v = [{"il": ad, **d[t]} for ad, d in sorted(ilceler.items(), key=ilce_sirasi(T)) if t in d]
    if T.get("son_dakika"): import son_dakika
    eski_h = hava_bot.H
    hava_bot.H = H2
    try:
        sahne = baskin_sahne([{"hadise": m["hadise"]}])  # arka plan yalnız merkezin havası (Serdar, 25 Ara); ilçeler kendi kartında
        if YUMUSAK_ZEMIN:  # yumuşak renk geçişli hareketli zemin
            import yumusak_zemin
            tipler = [HADISE.get(v["hadise"] or "", ("", ""))[1] for v in [m]]
            img = yumusak_zemin.zemin(T["ad"], sahne, hava_bot_faz(), W2, H2,
                                      ek_yagmur=any(x in ("yagmur", "firtina", "karla_yagmur") for x in tipler),
                                      ek_kar=any(x in ("kar", "karla_yagmur") for x in tipler),
                                      ara=(lambda z: son_dakika.zemin_dokusu(z, hava_bot_faz())) if T.get("son_dakika") else None)
        else:
            img = foto_sahne(sahne, tarih, W2, H2, m.get("max")) if FOTO_ZEMIN else sahne_ciz(sahne, il)
    finally:
        hava_bot.H = eski_h
    vurgu = T.get("vurgu", (255, 205, 0))
    if T.get("ton") and not YUMUSAK_ZEMIN:  # fotoğraflı zeminde tema rengi hafif tül olarak kalır (ortak sayfanın rengi korunsun, fotoğraf görünsün)
        ton = _dikey_degrade(W2, H2, *T["ton"]).convert(img.mode)
        img = Image.blend(img, ton, T.get("oran", .5) * (FOTO_TUL if FOTO_ZEMIN else 1))
    # açık zeminli temada başlık koyu yazılır. Karar zeminin geniş bir şeridinin ortalamasıyla ve tema başına bir kez
    # verilir: tek piksele bakınca düşen kar/yağmur damlası denk geldiği karelerde renkler değişip yazı yanıp sönüyordu.
    from PIL import ImageStat
    ak = (il, tema % len(TEMALAR), sahne)
    if ak not in _ACIK:
        _ACIK[ak] = sum(ImageStat.Stat(img.convert("RGB").crop((0, 140, W2, 300))).mean) / 3 > 170
    acik = _ACIK[ak]
    # tasarım hafif küçültülür (OLCEK) ve yukarı alınır: alttaki tanıtım bantları Instagram'ın açıklama yazısının
    # üstünde kalsın. Zemin büyütülmüş kopyasından kesilir, küçültülünce asıl zeminle birebir örtüşür (dikiş olmaz).
    zemin = img
    x0 = (W2 - W2 * OLCEK) / 2
    img = zemin.resize((round(W2 / OLCEK), round(H2 / OLCEK)), Image.LANCZOS).crop(
        (round(x0 / OLCEK), round(UST_KAY / OLCEK), round(x0 / OLCEK) + W2, round(UST_KAY / OLCEK) + H2))
    kr = T.get("kart")
    cam = lambda box, r=24: _ck(img, box, r, renk=kr, opak=T.get("opak", 185 if kr else 165))
    koyu = T.get("koyu_kart")  # açık renkli kartlarda koyu yazı (eski hazır şablonların renkleri)
    yazi, yazi2 = ((18, 30, 55), (80, 92, 115)) if koyu else ("white", (255, 255, 255, 210))
    d = ImageDraw.Draw(img, "RGBA")
    bas_renk = T.get("baslik_renk") or ((18, 30, 55) if acik else "white")
    bas_vurgu = T.get("baslik_vurgu") or ((18, 30, 55) if acik else vurgu)
    if YUMUSAK_ZEMIN:  # zemin her sayfada koyu: başlık beyaz, vurgu sayfanın açık tonu (video boyunca sabit)
        acik, bas_renk, bas_vurgu = False, "white", yumusak_zemin.RENK.get(T["ad"], yumusak_zemin.RENK["gunbatimi"])[4]
    golge = (0, 0, 0, 0) if acik else (0, 0, 0, 110)

    def yaz(xy, s_, f, fill, o=4, **kw):
        d.text((xy[0] + o // 2, xy[1] + o), s_, font=f, fill=golge, **kw)
        d.text(xy, s_, font=f, fill=fill, **kw)
    if T.get("logo") and os.path.exists(T["logo"]) and not T.get("son_dakika"):  # ortak sayfanın kendi logosu (isteğiyle), sağ üst
        lg = Image.open(T["logo"]).convert("RGBA")
        lw = T.get("logo_orta") or 190
        lg = lg.resize((lw, int(lg.height * lw / lg.width)), Image.LANCZOS)
        # logo_orta: logo başlıkla tarihin sağında, kartların sağ kenarına hizalı; başlık ve tarih sola kayar (bx)
        lx, ly = (W2 - M2 - lw, UST2 + 6) if T.get("logo_orta") else (W2 - M2 + 40 - lw, 20)
        img.alpha_composite(lg, (lx, ly)) if img.mode == "RGBA" else img.paste(lg, (lx, ly), lg)
        d = ImageDraw.Draw(img, "RGBA")
    bx, bas_en = W2 / 2, W2 - 2 * M2  # başlığın ortası ve en fazla genişliği
    if T.get("logo_orta") and os.path.exists(T["logo"]):
        bas_en -= T["logo_orta"] + 20; bx = M2 + bas_en / 2
    gun_k = {1: "BUGÜN", 2: "YARIN"}.get(gun_no) or GUNLER[tarih.weekday()].replace("i", "İ").upper()
    il_b = il.replace("i", "İ").replace("ı", "I").upper()
    tr = f"{tarih.day} {AYLAR[tarih.month]} {tarih.year}, {GUNLER[tarih.weekday()]}"
    if T.get("son_dakika"):
        son_dakika.baslik(img, il_b, f"{gun_k} HAVA NASIL?", tr, Image.open(T["logo"]).convert("RGBA") if os.path.exists(T["logo"]) else None,
                          hava_bot_faz(), M2, W2 - M2, UST2 - 8)
        d = ImageDraw.Draw(img, "RGBA")
    else:
        yaz((bx, UST2), f"{gun_k} HAVA NASIL?", font("ExtraBold", 48), bas_vurgu, o=3, anchor="mt")
        yaz((bx, UST2 + 64), il_b, metni_sigdir(d, il_b, "ExtraBold", 150, bas_en), bas_renk, o=6, anchor="mt")
        rozet = bas_vurgu if YUMUSAK_ZEMIN else vurgu
        # tarih: koyu rozet içinde büyük ve kalın (Serdar, 22 Ara: üstteki tarih belirgin ve büyük olsun)
        fd = metni_sigdir(d, tr, "ExtraBold", 46, bas_en - 116)
        tw = d.textlength(tr, font=fd); rw = tw + 52 + 64; rx = bx - rw / 2; ry, rh = UST2 + 222, 70
        kat = Image.new("RGBA", (W2, H2), (0, 0, 0, 0)); kd = ImageDraw.Draw(kat)
        kd.rounded_rectangle([rx, ry + 5, rx + rw, ry + rh + 5], radius=rh // 2, fill=(0, 0, 0, 70))
        kd.rounded_rectangle([rx, ry, rx + rw, ry + rh], radius=rh // 2, fill=(14, 26, 52, 225), outline=rozet, width=3)
        if img.mode == "RGBA": img.alpha_composite(kat)
        else: img.paste(kat, (0, 0), kat)
        d = ImageDraw.Draw(img, "RGBA")
        takvim_ikon(d, rx + 30, ry + rh / 2 - 18, 38, renk=tuple(rozet[:3]) + (255,))
        d.text((rx + 84, ry + rh / 2), tr, font=fd, fill="white", anchor="lm")
    # merkez: iki gün yan yana
    yarin = tarih + datetime.timedelta(days=1)
    gunler2 = [(tarih, {1: "BUGÜN", 2: "YARIN"}.get(gun_no, GUN_KISA[tarih.weekday()].upper()))]
    if merkez.get(yarin.isoformat()):
        gunler2.append((yarin, {1: "YARIN", 2: "ÖBÜR GÜN"}.get(gun_no, GUN_KISA[yarin.weekday()].upper())))
    yk, kh = UST2 + (son_dakika.BASLIK_ALT if T.get("son_dakika") else 300), 230
    kw = (W2 - 2 * M2 - 20 * (len(gunler2) - 1)) / len(gunler2)
    for i, (dt, etk) in enumerate(gunler2):
        v = merkez[dt.isoformat()]
        x = M2 + i * (kw + 20)
        cam([x, yk, x + kw, yk + kh])
        mt, tp = HADISE.get(v["hadise"] or "", (v["hadise"] or "-", "bulut"))
        ikon(d, tp, x + 82, yk + 122, 140)
        gt = f"{etk} · {GUN_KISA[dt.weekday()]}"
        d.text((x + 160, yk + 18), gt, font=metni_sigdir(d, gt, "ExtraBold", 34, kw - 184), fill=vurgu)
        for o_ in (1, .95, .9, .85, .8, .75, .7):  # "-12° /-22°" de karta sığsın
            fs, fm = font("ExtraBold", int(96 * o_)), font("Bold", int(42 * o_))
            if 164 + d.textlength(f"{v['max']}°", font=fs) + d.textlength(f"/{v['min']}°", font=fm) <= kw - 14:
                break
        yo = 96 * (1 - o_) * .6  # küçülünce satır yerinde kalsın
        d.text((x + 156, yk + 54 + yo), f"{v['max']}°", font=fs, fill=yazi)
        d.text((x + 164 + d.textlength(f"{v['max']}°", font=fs), yk + 98 + yo * .55), f"/{v['min']}°", font=fm, fill=yazi2)
        d.text((x + 160, yk + 170), mt, font=metni_sigdir(d, mt, "Bold", 32, kw - 175), fill=yazi)
    # kısa hava yorumu
    by = yk + kh + 22
    if YORUM:
        metin = emojisiz(hava_yorumu(il, merkez, ilce_v, tarih))
        for boy in (39, 36, 33, 30):
            fy = font("Bold", boy)
            sat, s_ = [], ""
            for k_ in metin.split():
                if s_ and d.textlength(s_ + " " + k_, font=fy) > W2 - 2 * M2 - 70:
                    sat.append(s_); s_ = k_
                else:
                    s_ = (s_ + " " + k_).strip()
            sat.append(s_)
            if len(sat) <= (3 if T.get("son_dakika") else 4):
                break
        sat = sat[:4]
        sa = int(boy * 1.33)
        bh = 34 + len(sat) * sa
        cam([M2, by, W2 - M2, by + bh], r=22)
        d.rounded_rectangle([M2 + 16, by + 20, M2 + 24, by + bh - 20], radius=4, fill=vurgu)
        for i, s_ in enumerate(sat):
            d.text((M2 + 44, by + 16 + i * sa), s_, font=fy, fill=yazi)
        by += bh
    # ilçeler
    y0 = by + 70
    etk = {"BUGÜN": "Bugün", "YARIN": "Yarın", "ÖBÜR GÜN": "Öbür gün"}.get(gunler2[0][1], gunler2[0][1].title())
    yaz((M2, y0 - 52), f"İlçeler · {etk}", font("ExtraBold", 36), bas_vurgu, o=2)
    n = min(len(ilce_v), 24)
    bina = il_binalari(il, W2)  # ile özgü yapılar (varsa) alttaki bantların arkasında görünür
    if bina and T.get("son_dakika"):  # başlık yüksek: yapılar biraz küçülür, ilçe kartlarına yer kalır
        if ("kucuk", il) not in _BINA:
            kb = bina.resize((int(bina.width * .8), int(bina.height * .8)), Image.LANCZOS)
            _BINA["kucuk", il] = Image.new("RGBA", (W2, kb.height), (0, 0, 0, 0)); _BINA["kucuk", il].paste(kb, ((W2 - kb.width) // 2, 0))
        bina = _BINA["kucuk", il]
    sut = 4 if n > 18 or (bina and n > 6) else 3 if n > 4 else 2
    gap = 14
    satir = max(1, (n + sut - 1) // sut)
    alt_s = ALT2 - 190 - ((int(bina.height * YAPI_AYAR.get(il, (1, .5))[1]) if bina.height > 200 else BINA_PAY) if bina else 0)
    ch = min(150, (alt_s - y0) / satir - gap)
    cw = (W2 - 2 * M2 - gap * (sut - 1)) / sut
    if bina:  # yapılar ilçe kartlarının arkasında, alttaki bantların üstünde
        by_ = ALT2 - 150 - bina.height
        if YUMUSAK_ZEMIN: bina = yumusak_zemin.yapi_uyumu(T["ad"], sahne, bina)
        img.alpha_composite(bina, (0, by_)) if img.mode == "RGBA" else img.paste(bina, (0, by_), bina)
        d = ImageDraw.Draw(img, "RGBA")
    for i, v in enumerate(ilce_v[:n]):
        x, y = M2 + (i % sut) * (cw + gap), y0 + (i // sut) * (ch + gap)
        cam([x, y, x + cw, y + ch], r=18)
        mt, tp = HADISE.get(v["hadise"] or "", (v["hadise"] or "-", "bulut"))
        ikon(d, tp, x + 50, y + ch / 2, int(min(84, ch * .66, cw * .3)))
        d.text((x + 98, y + ch * .30), v["il"], font=metni_sigdir(d, v["il"], "ExtraBold", 33, cw - 112), fill=yazi, anchor="lm")
        mx_, mn_ = f"{v['max']}°", f"/{v['min']}°"
        for o_ in [1 - i_ * .03 for i_ in range(14)]:  # "21° /10°", "-12° /-22°" dar kartta kenara taşmasın: sığana kadar küçülür
            fb, fk, ara = font("ExtraBold", int(min(48, ch * .4) * o_)), font("Bold", int(28 * o_)), 6 if o_ > .85 else 4
            if 98 + ara + d.textlength(mx_, font=fb) + d.textlength(mn_, font=fk) <= cw - 9:
                break
        d.text((x + 98, y + ch * .68), mx_, font=fb, fill=yazi, anchor="lm")
        d.text((x + 98 + ara + d.textlength(mx_, font=fb), y + ch * .72), mn_, font=fk, fill=yazi2, anchor="lm")
    yorum_cagrisi(d, M2 + 30, ALT2 - 178, W2 - M2 - 30, ALT2 - 122)
    destek_bandi(d, M2, ALT2 - 110, W2 - M2, ALT2 - 10)
    if YUMUSAK_ZEMIN: d.text((M2 + 1, ALT2 + 4), "Kaynak: Meteoroloji Genel Müdürlüğü (MGM) · ilçe tahminleri", font=font("Regular", 24), fill=(0, 0, 0, 120))
    d.text((M2, ALT2 + 2), "Kaynak: Meteoroloji Genel Müdürlüğü (MGM) · ilçe tahminleri", font=font("Regular", 24),
           fill=(18, 30, 55) if acik else (255, 255, 255, 235 if YUMUSAK_ZEMIN else 190))
    kucuk = img.convert("RGB").resize((round(W2 * OLCEK), round(H2 * OLCEK)), Image.LANCZOS)
    son = zemin.convert("RGB")
    son.paste(kucuk, (round(x0), UST_KAY))
    son.save(yol, quality=93)


_ACIK = {}
YUMUSAK_ZEMIN = True  # Serdar (24 Ara): örnek görseldeki gibi yumuşak renk geçişli, havaya göre hareketli zemin; False: fotoğraflı zemin
FOTO_ZEMIN, FOTO_TUL, FOTO_BULANIK = True, .35, 3.5  # Serdar (21 Ara): ortak Reels arka planı havaya göre gerçek fotoğraf (arka_plan/)
_FOTO = {}


def foto_sahne(sahne, tarih, W2, H2, en_yuksek=None):
    """Havaya göre arka_plan/ fotoğrafı + kar/yağmur efekti. Soğuk kış günlerinde güneşli/bulutlu ise kırağılı kış fotoğrafı.
    6 sn döngüde hafif nefes alan yakınlaşma (başı ve sonu aynı kare, video dikişsiz döner)."""
    import glob, math, hareket
    from PIL import ImageFilter, ImageEnhance
    kis = tarih.month in (11, 12, 1, 2, 3) and (en_yuksek is None or en_yuksek < 14)  # ılık kış günü (Adana) yaz fotoğrafı
    klasor = {"karli": "karli", "yagmurlu": "yagmurlu", "firtinali": "firtinali", "sisli": "sisli"}.get(
        sahne, "soguk" if kis else ("ruzgarli" if sahne == "bulutlu" else "gunesli"))
    a = (klasor, tarih, W2, H2)
    if a not in _FOTO:
        kok = os.path.join(os.path.dirname(os.path.abspath(__file__)), "arka_plan")
        fs = sorted(glob.glob(os.path.join(kok, klasor, "*.jp*g"))) or sorted(glob.glob(os.path.join(kok, "sisli", "*.jp*g")))
        if tarih.month in (11, 12, 1, 2): fs = [f for f in fs if "bahar" not in f] or fs  # kışın çiçekli bahar fotoğrafı yok
        fs = [f for f in fs if "gunes_park" not in f] or fs  # Serdar (22 Ara): güneşli havada yeşil ağaçlı park fotoğrafı olmasın
        src = Image.open(fs[tarih.toordinal() % len(fs)]).convert("RGB")
        o = max(W2 / src.width, H2 / src.height) * 1.06
        src = src.resize((int(src.width * o + 1), int(src.height * o + 1)), Image.LANCZOS).filter(ImageFilter.GaussianBlur(FOTO_BULANIK))
        _FOTO[a] = ImageEnhance.Brightness(src).enhance(1.04)
    src = _FOTO[a]; faz = hava_bot_faz()
    z = 1 + .025 * (1 - math.cos(2 * math.pi * faz)) / 2
    w, h = int(src.width / z), int(src.height / z)
    x0, y0 = (src.width - w) // 2, (src.height - h) // 2
    img = src.crop((x0, y0, x0 + w, y0 + h)).resize((W2, H2), Image.BILINEAR)
    efekt = {"karli": hareket._kar, "yagmurlu": hareket._yagmur, "firtinali": hareket._yagmur}.get(sahne)
    if efekt:
        kat = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
        efekt(ImageDraw.Draw(kat), W2, H2, faz, random.Random(7))
        img = img.convert("RGBA"); img.alpha_composite(kat); img = img.convert("RGB")
    return img


def hava_bot_faz():
    import hava_bot
    return hava_bot.FAZ or 0


BINA_PAY = 130  # yapılar için ilçe alanından ayrılan yükseklik (px)
_BINA = {}
YAPI_AYAR = {"Kayseri": (.88, .85)}  # il: (yapı resminin ölçeği, ilçe kartlarından ayrılan pay); Erciyes kartların arkasında kalmasın


def il_binalari(il, genislik):
    """İlin hazır tasarımındaki (tasarimlar/<İl>/0.png) alt yapı şeridi, gökyüzü saydam. Şimdilik Sivas."""
    hazir = os.path.join("yapilar", il.translate(str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")) + ".png")
    if os.path.exists(hazir):  # kullanıcının verdiği il resminden kesilmiş yapı şeridi (gökyüzü saydam)
        if (il, genislik) not in _BINA:
            im = Image.open(hazir).convert("RGBA")
            o = YAPI_AYAR.get(il, (1, .5))[0]; g = int(genislik * o)
            im = im.resize((g, int(im.height * g / im.width)), Image.LANCZOS)
            tam = Image.new("RGBA", (genislik, im.height), (0, 0, 0, 0)); tam.paste(im, ((genislik - g) // 2, 0))
            _BINA[(il, genislik)] = tam
        return _BINA[(il, genislik)]
    if il != "Sivas":
        return None
    if (il, genislik) not in _BINA:
        import numpy as np
        from PIL import ImageFilter
        yol = os.path.join("tasarimlar", il, "0.png")
        if not os.path.exists(yol):
            _BINA[(il, genislik)] = None
        else:
            a = np.array(Image.open(yol).convert("RGB")).astype(int)[1100:1226]
            r, g, b = a[..., 0], a[..., 1], a[..., 2]
            gok = ((b - r > 40) & (b > 140)) | ((np.minimum(np.minimum(r, g), b) > 222) &
                                                 ((np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)) < 22))
            im = Image.fromarray(np.dstack([a.astype(np.uint8), np.where(gok, 0, 255).astype(np.uint8)]), "RGBA")
            im.putalpha(im.split()[3].filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1)))
            _BINA[(il, genislik)] = im.resize((genislik, int(im.height * genislik / im.width * 1.32)), Image.LANCZOS)
    return _BINA[(il, genislik)]


OLCEK, UST_KAY = 0.88, 20  # A tasarımının küçültme oranı ve üstten kayması (px)


def gap_x(n):
    return 12 * n


def _buyuk_kare(a):
    import hava_bot
    hava_bot.FAZ = a[0]
    gorsel_buyuk(*a[1:])


def animasyon(il, merkez, ilceler, tarih, yol, gun_no=1, sure=6, fps=20, tema=0, tam_ekran=False, hikaye=False):
    """Görselin hareketli hali (kar/yağmur/bulut akar): <ad>_hareketli.mp4, 6 sn kesintisiz döngü.
    tam_ekran: 9:16 (üst/alt kenar sahnenin renkleriyle uzatılır, yağmur/kar oraya da yağar), yakınlaşma yok."""
    import random, shutil, subprocess, tempfile
    import hava_bot, hareket
    from hazir_tasarim import dikey
    tmp = tempfile.mkdtemp()
    n = sure * fps
    t = tarih.isoformat()
    ilce_v = [dict(v[t]) for v in ilceler.values() if t in v]
    m = merkez.get(t) or {}
    sahne = baskin_sahne([{"hadise": m.get("hadise")}] * 3 + [{"hadise": v["hadise"]} for v in ilce_v])
    efekt = {"karli": "kar", "yagmurlu": "yagmur", "firtina": "yagmur", "saganak": "yagmur", "sisli": None}.get(sahne)
    if YUMUSAK_ZEMIN and tam_ekran and not hikaye:  # damla/kar akıcı görünsün: 30 kare/sn; kareler çekirdeklere paylaştırılır
        import multiprocessing
        fps = 30; n = sure * fps
        isler = [(i / n, il, merkez, ilceler, tarih, os.path.join(tmp, f"k{i:03d}.jpg"), gun_no, tema) for i in range(n)]
        with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1), mp_context=multiprocessing.get_context("fork")) as ex:
            list(ex.map(_buyuk_kare, isler, chunksize=6))
        shutil.copy(isler[0][5], yol[:-4] + "_kapak.jpg")
        n = 0  # kareler hazır; aşağıdaki tek tek çizim atlanır
    try:
        for i in range(n):
            hava_bot.FAZ = i / n
            k_yol = os.path.join(tmp, f"k{i:03d}.jpg")
            buyuk = tam_ekran and not hikaye  # Reels: 1080x1920 doğrudan büyük yazılı düzen
            (gorsel_hikaye if hikaye else gorsel_buyuk if buyuk else gorsel)(il, merkez, ilceler, tarih, k_yol, gun_no, tema)
            if (hikaye or buyuk) and i == 0:
                shutil.copy(k_yol, yol[:-4] + "_kapak.jpg")
            if tam_ekran and not hikaye and not buyuk:
                kare = Image.open(k_yol).convert("RGB")
                h0 = kare.height
                kare = dikey(kare)
                dy = (kare.height - h0) // 2
                if efekt:  # uzatılan şeritlere de aynı efekt
                    kat = Image.new("RGBA", kare.size, (0, 0, 0, 0))
                    fn = {"kar": hareket._kar, "yagmur": hareket._yagmur}[efekt]
                    fn(ImageDraw.Draw(kat), kare.width, kare.height, i / n, random.Random(7))
                    mk = Image.new("L", kare.size, 255)
                    ImageDraw.Draw(mk).rectangle([0, dy + 20, kare.width, dy + h0 - 20], fill=0)
                    kat.putalpha(Image.composite(kat.getchannel("A"), Image.new("L", kare.size, 0), mk))
                    kare.paste(kat, (0, 0), kat)
                from hazir_tasarim import guvenli, guvenli_zemin
                if i == 0:
                    zemin_g = guvenli_zemin(kare)
                kare = guvenli(kare, zemin_g, oran=0.92)  # yanlar telefonda kırpılsa da kart büyük kalsın
                if i == 0:
                    kare.save(yol[:-4] + "_kapak.jpg", quality=93)
                kare.save(k_yol, quality=90)
    finally:
        hava_bot.FAZ = None
    mp4 = yol[:-4] + "_hareketli.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", os.path.join(tmp, "k%03d.jpg"),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", mp4], check=True)
    shutil.rmtree(tmp)
    return mp4


def video(gorsel_yolu, sure=12, hikaye=False, buyuk=False):
    """9:16 Reels: bulanık arka plan ortasında hareketli kart + Pixabay müziği. Döner: (video, kapak, sanatçı)"""
    import glob, subprocess
    from reels_bot import dikey
    kapak = gorsel_yolu[:-4] + "_kapak.jpg"
    mp4 = gorsel_yolu[:-4] + ".mp4"
    hareketli = gorsel_yolu[:-4] + "_hareketli.mp4"
    if buyuk and os.path.exists(kapak) and os.path.exists(hareketli):  # kapak: büyük düzenin ilk karesi (animasyon yazdı)
        pass
    elif hikaye:  # görsel zaten 1080x1920 hikâye düzeninde
        import shutil
        shutil.copy(gorsel_yolu, kapak)
    else:
        dikey(gorsel_yolu, kapak)
    parcalar = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "muzik", "*.mp3")))
    girdi = ["-loop", "1", "-t", str(sure), "-i", kapak]
    if os.path.exists(hareketli):
        girdi += ["-stream_loop", "-1", "-t", str(sure), "-i", hareketli]
        vf = (f"[0:v]fps=30,setsar=1[a];[1:v]fps=30,setsar=1[h];[a][h]overlay=0:(H-h)/2:shortest=1,"
              f"fade=t=in:d=0.6,fade=t=out:st={sure - 0.8}:d=0.8,format=yuv420p[v]")
    else:
        vf = f"[0:v]fade=t=in:d=0.6,fade=t=out:st={sure - 0.8}:d=0.8,format=yuv420p[v]"
    ses = 2 if os.path.exists(hareketli) else 1  # müzik girdisinin sırası
    sanatci = None
    if parcalar:
        parca = parcalar[(datetime.date.today().toordinal() + 5) % len(parcalar)]  # sabah reels'inden farklı parça
        girdi += ["-i", parca]
        ad = os.path.basename(parca)[3:-4]
        sanatci = {"alex": "Alex Morgan", "atlasaudio": "AtlasAudio", "nastelbom": "Nastelbom",
                   "velariomusic": "VelarioMusic", "andriig": "AndriiG"}.get(ad.split("-")[0], ad.split("-")[0])
    komut = ["ffmpeg", "-y", "-loglevel", "error", *girdi, "-filter_complex", vf, "-map", "[v]", "-r", "30",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-movflags", "+faststart"]
    if sanatci:
        komut += ["-map", f"{ses}:a", "-af", f"afade=t=in:d=0.8,afade=t=out:st={sure - 2}:d=2",
                  "-c:a", "aac", "-b:a", "128k"]
    subprocess.run(komut + ["-t", str(sure), mp4], check=True)
    if not hikaye and not os.path.exists(hareketli):  # hareketli kareler zaten güvenli alanda; ikinci kez küçültme
        from hareket import guvenli_alan
        guvenli_alan(mp4)  # tam ekranda kırpılmasın
    return mp4, kapak, sanatci


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--il", default="Sivas")
    ap.add_argument("--gun", type=int, default=1)
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--cikti", default="yayin/il_ozel")
    ap.add_argument("--video", action="store_true", help="Reels videosu da üret")
    ap.add_argument("--varyant", type=int, default=1, help="Kaç farklı gün (her ortak sayfaya ayrı içerik)")
    ap.add_argument("--karsilama", action="store_true", help="k. video ortaklar.json'daki k. sayfayı adıyla karşılar")
    a = ap.parse_args()
    os.makedirs(a.cikti, exist_ok=True)
    merkez, ilceler = demo_veri() if a.demo else veri_cek(a.il)
    tum_ilceler = ilceler
    ascii_ad = a.il.translate(str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU"))
    etiket = ascii_ad.lower()
    yollar = []
    # Her ortak sayfaya aynı içerik, farklı renk/tasarım (kopya Reels sayılmasın)
    gun = a.gun
    tarih = datetime.datetime.now(TR).date() + datetime.timedelta(days=gun - 1)
    ort = json.load(open("ortaklar.json", encoding="utf-8")).get(a.il, []) if os.path.exists("ortaklar.json") else []
    hk = json.load(open("hikaye_ortaklar.json", encoding="utf-8")).get(a.il, []) if os.path.exists("hikaye_ortaklar.json") else []
    hk = [x for x in hk if x not in ort or x in HIKAYE_AYRI]  # sadece hikâye isteyen sayfalar: ortaklardan sonraki varyantlar, 9:16 düzen
    for k in range(max(1, min(a.varyant, 8))):
        hikaye_k = len(ort) <= k < len(ort) + len(hk)
        yol = os.path.join(a.cikti, f"{ascii_ad}_{tarih:%Y%m%d}" + (f"_t{k}" if k else "") + ".jpg")
        import hazir_tasarim
        hazir = hazir_tasarim.var_mi(a.il)  # ile özel hazır tasarımlar (tasarimlar/<İl>/) varsa onlar
        try:
            kod = hazir and hazir_tasarim.ayar(a.il, k).get("kod")  # bu sayfa için kodla çizilen tema (ör. "acik")
            if not kod and a.il in IL_TEMA and k < len(IL_TEMA[a.il]):
                kod = IL_TEMA[a.il][k]
                if kod == "sondakika38" and tarih < datetime.date(2026, 12, 28): kod = "turuncu38"  # yeni tasarım 28 Aralık'ta başlar
            tema_k = next((i for i, x in enumerate(TEMALAR) if x["ad"] == kod), k) if kod else k
            if kod and k < len(ort):  # renk her gün sırayla döner; düzen ve logo sayfanınki kalır
                import renk_sirasi
                r_ = renk_sirasi.renk(ort[k], ort, tarih)
                if r_:
                    TEMALAR.append(renk_sirasi.tema(TEMALAR[tema_k], r_)); tema_k = len(TEMALAR) - 1
                    print(f"@{ort[k]}: {r_}")
            if kod and TEMALAR[tema_k].get("ilk"):  # seslendirme ve açıklama da karttaki ilçe sırasıyla
                ilceler = dict(sorted(tum_ilceler.items(), key=ilce_sirasi(TEMALAR[tema_k])))
            else:
                ilceler = tum_ilceler
            if kod:
                (gorsel_hikaye if hikaye_k else gorsel)(a.il, merkez, ilceler, tarih, yol, gun, tema_k)
            elif hazir:
                t_ = tarih.isoformat()
                iv = [{"il": ad, **d[t_]} for ad, d in sorted(ilceler.items(), key=lambda x: x[0].replace("Ş", "Sz").replace("İ", "Iz"))
                      if t_ in d]
                hazir_tasarim.kart(a.il, k % hazir_tasarim.sayi(a.il), merkez, iv, tarih, yol)
            else:
                gorsel(a.il, merkez, ilceler, tarih, yol, gun, k)
        except Exception as e:
            print(f"{tarih} görseli üretilemedi:", e)
            continue
        gun_ad = {1: "bugün", 2: "yarın"}.get(gun, f"{GUNLER[tarih.weekday()]} ({tarih.day} {AYLAR[tarih.month]})")
        yorum_c = ""
        if YORUM:
            try:
                yorum_c = "🗣️ " + hava_yorumu(a.il, merkez, [{"il": n, **v[tarih.isoformat()]} for n, v in ilceler.items()
                                                            if tarih.isoformat() in v], tarih, kisa=False) + "\n\n"
            except Exception:
                pass
        cap = ((f"📍 {a.il} – {gun_ad} hava nasıl? Merkezde bugün ve yarın, tüm ilçelerde bugün 👇\n\n" if gun == 1 else
                f"📍 {a.il} – {gun_ad} hava nasıl? Merkezde yarın ve öbür gün, tüm ilçelerde yarın 👇\n\n" if gun == 2 else
                f"📍 {a.il} – {gun_ad} hava nasıl? 👇\n\n") + yorum_c +
               f"💬 Yorumlara \"{a.il} 5 günlük\" yaz, tahmini hemen gönderelim!\n"
               f"📤 Hemşehrilerine gönder, hazırlıklı olsunlar!\n\n"
               f"Kaynak: Meteoroloji Genel Müdürlüğü (MGM)\n\n"
               + il_etiketleri(a.il, merkez.get(tarih.isoformat(), {}).get("hadise")))
        if a.video:
            try:
                if kod:  # kodla çizilen tema, tam ekran
                    print("Hareketli:", animasyon(a.il, merkez, ilceler, tarih, yol, gun, tema=tema_k, tam_ekran=True,
                                                  hikaye=hikaye_k))
                elif hazir:  # hazır tasarım: ikonlar ve arka plandaki güneş hareketli
                    print("Hareketli:", hazir_tasarim.animasyon(a.il, k % hazir_tasarim.sayi(a.il), merkez, iv, tarih, yol))
                else:
                    print("Hareketli:", animasyon(a.il, merkez, ilceler, tarih, yol, gun, tema=k))
            except Exception as e:
                print("Hareketli görsel üretilemedi:", e)
            ym, ses_h, vsure = None, None, 12
            if YORUM and os.environ.get("SESLI_OKUMA", "1") == "1":  # kart altındaki hava yorumu sesli okunur
                try:  # önce seslendir: video konuşma bitene kadar sürsün (görüntü kararıp kaybolmasın)
                    from ses import ses_hazirla, gerekli_sure
                    ym = emojisiz(hava_yorumu(a.il, merkez, [{"il": n, **v[tarih.isoformat()]} for n, v in ilceler.items()
                                                             if tarih.isoformat() in v], tarih))
                    if a.karsilama and k < len(ort):
                        from ses import karsilama, takip_sozu
                        ym = karsilama(ort[k]) + ym + takip_sozu(ort[k])
                    print("Ses:", ym)
                    ses_h = ses_hazirla(ym, yol[:-4] + "_yorum.mp3")
                    if ses_h:
                        vsure = gerekli_sure(ses_h[1])
                except Exception as e:
                    print("Sesli yorum hazırlanamadı:", e)
            mp4, kapak, sanatci = (video(yol, sure=vsure, hikaye=True) if hikaye_k and kod else
                                   hazir_tasarim.video(yol, sure=vsure) if hazir else video(yol, sure=vsure, buyuk=bool(kod)))
            if ym and ses_h:
                try:
                    from ses import sesli_ekle
                    print(f"Sesli yorum ({ses_h[1]:.1f} sn konuşma, {vsure} sn video):", sesli_ekle(mp4, ym, hazir=ses_h))
                except Exception as e:
                    print("Sesli yorum eklenemedi:", e)
            if sanatci:
                cap += f"\n\n🎵 Müzik: {sanatci} (Pixabay)"
            print("Video:", mp4)
        open(yol[:-4] + ".txt", "w", encoding="utf-8").write(cap)
        yollar.append(yol)
        print("Hazır:", yol, len(ilceler), "ilçe")
    if not yollar:
        raise SystemExit("Görsel üretilemedi")
    open(os.path.join(a.cikti, "son.txt"), "w").write(yollar[0])
    open(os.path.join(a.cikti, "liste.txt"), "w").write("\n".join(yollar))


if __name__ == "__main__":
    main()
