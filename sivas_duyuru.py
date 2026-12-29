"""@sivasta.hava.nasil için Sivas'a özel duyuru Reels'i (okul tatili / MGM hava uyarısı / kapalı yollar), sabah gökyüzü tasarımıyla.
Üstte SON DAKİKA + SİVAS, ortada büyük duyuru kartı, altında kapsam (il geneli / ilçeler) ve kısa açıklama,
altta Sivas binaları + paylaş bandı. Arka plan duyurunun havasına göre hareketli.
Kullanım: sivas_duyuru.py ornek klasor   (önizleme: okul tatili + uyarı örnekleri)
          sivas_duyuru.py kontrol klasor [--demo]  (bot: Sivas okul tatili / MGM uyarısı (sarı, turuncu, kırmızı) / hava kaynaklı kapalı yol varsa
          klasor/<anahtar>/ altına reels.mp4, reels_kapak.jpg, hikaye.jpg, caption.txt üretir)"""
import sys, os, math, datetime, subprocess
import sivas_sayfa_gok as sg
from sivas_sayfa_gok import guvenli, W, H, LACI, MAVI, cam_kart, sar, gradyan, bina_seridi, alt_bant, Gokyuzu, AY, GUN
from PIL import Image, ImageDraw, ImageFilter
from hava_bot import font, ikon, metni_sigdir

YESIL = (18, 128, 96); KIRMIZI = (214, 36, 52); TURUNCU = (240, 120, 20); SARI_K = (226, 160, 0); YOL_R = (190, 60, 40)


def ust(img, etiket, renk):
    d = ImageDraw.Draw(img, "RGBA")
    # SON DAKİKA rozeti
    f = font("Black", 44); tw = d.textlength(etiket, font=f)
    d.rounded_rectangle([52, 52, 52 + tw + 76, 120], radius=34, fill=renk)
    d.ellipse([74, 76, 94, 96], fill=(255, 255, 255)); d.text((106, 86 - f.size * .66), etiket, font=f, fill=(255, 255, 255))
    fh = font("Bold", 34); h = sg.HESAP; d.text((W - 52 - d.textlength(h, font=fh), 70), h, font=fh, fill=LACI,
                                                stroke_width=2, stroke_fill=(255, 255, 255, 170))
    # SİVAS başlığı (sabah tasarımındaki gibi)
    fs = font("Black", 172); txt = "SİVAS"; x, y = 48, 128
    gl = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(gl).text((x + 4, y + 10), txt, font=fs, fill=(10, 30, 80, 120))
    img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(8)))
    d = ImageDraw.Draw(img, "RGBA"); d.text((x, y), txt, font=fs, fill=(255, 255, 255), stroke_width=12, stroke_fill=(255, 255, 255))
    m = Image.new("L", img.size, 0); ImageDraw.Draw(m).text((x, y), txt, font=fs, fill=255)
    img.paste(gradyan((60, 120, 235), (10, 45, 150)), (0, 0), m)


def duyuru_karti(img, y0, renk, ust_yazi, buyuk, alt_yazi, simge, nabiz=1.0):
    x0, x1, y1 = 52, W - 52, y0 + 380
    g = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(g).rounded_rectangle([x0, y0 + 10, x1, y1 + 10], radius=36, fill=(60, 10, 10, 90))
    img.alpha_composite(g.filter(ImageFilter.GaussianBlur(12)))
    k = gradyan(tuple(min(255, c + 30) for c in renk), tuple(max(0, c - 30) for c in renk)).crop((0, 0, x1 - x0, y1 - y0))
    m = Image.new("L", k.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, k.width - 1, k.height - 1], radius=36, fill=255)
    img.paste(k, (x0, y0), m); d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle([x0, y0, x1, y1], radius=36, outline=(255, 255, 255, 235), width=4)
    d.text((x0 + 44, y0 + 34), ust_yazi, font=metni_sigdir(d, ust_yazi, "Black", 44, x1 - x0 - 88), fill=(255, 255, 255, 235))
    fb = metni_sigdir(d, buyuk, "Black", int(112 * nabiz), x1 - x0 - 240)
    d.text((x0 + 40, y0 + 104), buyuk, font=fb, fill=(255, 255, 255), stroke_width=3, stroke_fill=(120, 10, 20, 120))
    d.text((x0 + 44, y1 - 78), alt_yazi, font=font("ExtraBold", 40), fill=(255, 255, 255))
    ikon(d, simge, x1 - 120, y0 + 190, 180)
    return y1


def kapsam_karti(img, y0, baslik, maddeler):
    x0, x1 = 52, W - 52; d = ImageDraw.Draw(img, "RGBA")
    f = font("ExtraBold", 44); sat = []
    for m in maddeler: sat += [(i == 0, x) for i, x in enumerate(sar(d, m, f, x1 - x0 - 130))]
    LH = 62; h = 100 + len(sat) * LH + 24
    cam_kart(img, (x0, y0, x1, y0 + h), r=30, alfa=232); d = ImageDraw.Draw(img, "RGBA")
    d.text((x0 + 36, y0 + 28), baslik, font=font("Black", 44), fill=MAVI)
    for j, (ilk, s) in enumerate(sat):
        if ilk: d.ellipse([x0 + 40, y0 + 120 + j * LH, x0 + 58, y0 + 138 + j * LH], fill=MAVI)
        d.text((x0 + 80, y0 + 106 + j * LH), s, font=f, fill=LACI)
    return y0 + h


def sivas_yapilari():
    """Minareli Sivas yapıları (yapilar/Sivas.png, ortak Reels'teki resim); yoksa eski şerit."""
    try:
        from il_ozel import il_binalari
        return il_binalari("Sivas", W) or bina_seridi()
    except Exception:
        return bina_seridi()


def kare(o, nabiz=1.0):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ust(img, o["etiket"], o["renk"])
    b = sivas_yapilari(); img.alpha_composite(b, (0, sg.Y_BINA + 150 - b.height + 40))  # kartların arkasında kalır
    y = duyuru_karti(img, 384, o["renk"], o["ust"], o["buyuk"], o["alt"], o["simge"], nabiz)
    kapsam_karti(img, y + 40, o["kapsam_baslik"], o["kapsam"])
    alt_bant(img)
    # alt bant altındaki MGM kaynak satırı yerine duyurunun kaynağı
    d = ImageDraw.Draw(img, "RGBA"); y1 = sg.Y_BANT + sg.H_BANT
    d.rectangle([0, y1 + 8, W, y1 + 52], fill=(0, 0, 0, 0))
    return img


def video(o, yol, sure=12, fps=24):
    gok = Gokyuzu(o["gok"])
    sabit = kare(o)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
                          "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "21", "-preset", "veryfast", yol], stdin=subprocess.PIPE)
    on = {}
    for k in range(int(fps * sure)):
        t = k / fps; n = round(1 + .04 * math.sin(t * 2 * math.pi / 1.6), 2)
        if n not in on: on[n] = guvenli(kare(o, n))
        img = gok.kare(t); img.alpha_composite(on[n])
        if t < .6:  # açılışta beyaz flaş
            ImageDraw.Draw(img, "RGBA").rectangle([0, 0, W, H], fill=(255, 255, 255, int(200 * (1 - t / .6))))
        p.stdin.write(img.convert("RGB").tobytes())
    p.stdin.close(); p.wait()


def ornekler(tarih):
    yarin = tarih + datetime.timedelta(days=1)
    gun = f"{yarin.day} {AY[yarin.month]} {GUN[yarin.weekday()]}"
    return {
        "okul_il": dict(etiket="SON DAKİKA", renk=YESIL, gok="kar", simge="kar", ust=f"YARIN • {gun.upper()}",
                        buyuk="OKULLAR TATİL", alt="Sivas Valiliği duyurdu", kapsam_baslik="KAPSAM: İL GENELİ",
                        kapsam=["Merkez ve 16 ilçenin tamamında", "Tüm okullarda eğitime 1 gün ara verildi",
                                "Kamuda hamile, engelli ve küçük çocuklu personel idari izinli"]),
        "okul_ilce": dict(etiket="SON DAKİKA", renk=YESIL, gok="kar", simge="kar", ust=f"YARIN • {gun.upper()}",
                          buyuk="5 İLÇEDE TATİL", alt="Sivas Valiliği duyurdu", kapsam_baslik="TATİL OLAN İLÇELER",
                          kapsam=["Zara, İmranlı, Suşehri", "Koyulhisar, Divriği", "Merkez ve diğer ilçelerde eğitim normal"]),
        "uyari": dict(etiket="MGM UYARISI", renk=TURUNCU, gok="kar", simge="kar", ust=f"TURUNCU KOD • {gun.upper()}",
                      buyuk="YOĞUN KAR", alt="Yarın sabahtan akşama kadar", kapsam_baslik="DİKKAT",
                      kapsam=["Kuzey ve doğu ilçelerinde 20-30 cm kar", "Buzlanma ve tipi, ulaşımda aksama",
                              "Zorunlu değilse yola çıkmayın, zincir bulundurun"]),
    }


# ---------------------------------------------------------------- BOT (kontrol)
import json, re, shutil
DURUM = "sivas_duyuru_durum.json"
IL = "Sivas"
SAAT_DILIMI = datetime.timezone(datetime.timedelta(hours=3))
GUNLUK = 5  # günde en fazla haber
HADISE_GOK = [("Kar", "kar", "kar"), ("Çığ", "kar", "kar"), ("Buzlanma", "kar", "kar"), ("Soğuk", "kar", "kar"),
              ("Gök Gürültülü", "firtina", "firtina"), ("Rüzgar", "firtina", "firtina"), ("Yağış", "yagmur", "yagmur"),
              ("Sel", "yagmur", "yagmur"), ("Sis", "sis", "sis"), ("Toz", "sis", "sis"), ("Sıcak", "gunes", "gunes")]


def gun_yazi(t, bugun):
    on = "BUGÜN" if t == bugun else "YARIN" if t == bugun + datetime.timedelta(days=1) else ""
    g = f"{t.day} {AY[t.month]} {GUN[t.weekday()]}"
    return on, g


def okul_ogeleri(simdi):
    if not os.path.exists("okul_durum.json"):
        return []
    veri = json.load(open("okul_durum.json", encoding="utf-8")); bugun = simdi.date(); cikti = []
    for ts, v in veri.items():
        try:
            t = datetime.date.fromisoformat(ts)
        except ValueError:
            continue
        if not isinstance(v, dict) or t < bugun or (t == bugun and simdi.hour >= 10):
            continue  # ana bot gibi: o günün tatili en geç saat 10'a kadar paylaşılır
        et = [e for e in v.get("paylasilan", []) if e == IL or e.startswith(IL + " (")]
        if not et:
            continue  # ana bot Sivas'ı doğrulayıp paylaşmadıysa Sivas sayfası da paylaşmaz
        k = (v.get("kapsam") or {}).get(IL) or {}
        on, g = gun_yazi(t, bugun)
        ust = f"{on} • {g}".upper() if on else g.upper()
        ilc = [i for i in k.get("ilceler", [])]
        sade = [re.sub(r"\s*\(.*?\)", "", i) for i in ilc]
        gun_soz = {"YARIN": "Yarın", "BUGÜN": "Bugün"}.get(on) or g
        if k.get("tasimali"):
            tey = k.get("teyit") or {}
            iz = (str(tey.get("not", "")) + " " + str(tey.get("kaynak", "")) + " " + " ".join(k.get("linkler", []))).lower()
            merkez = "merkez" in iz and "il genelinde taşımalı" not in iz
            if merkez:
                buyuk, kb = "TAŞIMALI EĞİTİM YOK", "KAPSAM: İL MERKEZİ"
                mad = ["Merkeze bağlı köy ve belde öğrencileri", "Taşımalı eğitime 1 gün ara verildi", "Diğer okullarda eğitim normal"]
                ses = (f"{gun_soz} Sivas'ta merkeze bağlı köy ve beldelerden taşımalı eğitim alan öğrencilere ara verildi. "
                       "Diğer okullarda eğitim normal.")
            else:
                buyuk, kb = "TAŞIMALI EĞİTİM YOK", "KAPSAM: TAŞIMALI EĞİTİM"
                mad = ["Yalnızca taşımalı eğitime ara verildi", "Diğer okullarda eğitim normal devam ediyor"]
                ses = f"{gun_soz} Sivas'ta taşımalı eğitime ara verildi. Diğer okullarda eğitim normal."
        elif ilc:
            if len(ilc) == 1:
                buyuk = "MERKEZDE TATİL" if sade[0] == "Merkez" else "1 İLÇEDE TATİL"
            else:
                buyuk = f"{len(ilc)} İLÇEDE TATİL"
            kb = "TATİL OLAN İLÇELER" if len(ilc) > 1 else "KAPSAM"
            mad = []
            tam = [x for x, i in zip(sade, ilc) if "taşımalı" not in i]
            tsm = [x for x, i in zip(sade, ilc) if "taşımalı" in i]
            if tam: mad.append(", ".join(tam) + (": tüm okullar tatil" if len(tam) < 4 else ""))
            if tsm: mad.append(", ".join(tsm) + ": yalnızca taşımalı eğitim")
            mad.append("Diğer ilçelerde eğitim normal")
            parca = []
            if tam: parca.append(", ".join(tam) + (" ilçesinde" if len(tam) == 1 else " ilçelerinde") + " okullar tatil edildi")
            if tsm: parca.append(("il merkezinde" if tsm == ["Merkez"] else ", ".join(tsm)) + ("" if tsm == ["Merkez"] else " ilçesinde" if len(tsm) == 1 else " ilçelerinde") +
                                 " yalnızca taşımalı eğitime ara verildi")
            ses = f"{gun_soz} Sivas'ta " + ", ".join(parca) + ". Diğer ilçelerde eğitim normal."
            if tsm and not tam:
                buyuk = "TAŞIMALI EĞİTİM YOK" if len(tsm) > 1 or sade == ["Merkez"] else buyuk
        else:
            buyuk, kb = "OKULLAR TATİL", "KAPSAM: İL GENELİ"
            mad = ["Merkez ve tüm ilçelerde", "Tüm okullarda eğitime 1 gün ara verildi"]
            ses = f"{gun_soz} Sivas'ta il genelinde okullar tatil edildi."
        o = dict(etiket="SON DAKİKA", renk=YESIL, gok="kar", simge="kar", ust=ust, buyuk=buyuk,
                 alt="Sivas Valiliği duyurdu", kapsam_baslik=kb, kapsam=mad)
        cap = (f"🏫 {ses}\n\n" + "\n".join("• " + m for m in mad) +
               "\n\nKaynak: Sivas Valiliği\n\nOkulu olan yakınlarınla paylaş! Takip et: @sivasta.hava.nasil\n\n"
               "#Sivas #sivasokultatili #okultatili #sivashava #sivashavadurumu")
        cikti.append({"anahtar": "okul-" + ts + "-" + re.sub(r"\W+", "", "-".join(et))[:60], "o": o, "ses": ses, "caption": cap, "tarih": t})
    return cikti


def saat_yazi(iso):
    try:
        d = datetime.datetime.fromisoformat(str(iso).replace("Z", "+00:00")).astimezone(SAAT_DILIMI)
        return d, f"{d.day} {AY[d.month]} {d.strftime('%H:%M')}"
    except Exception:
        return None, ""


def uyari_ogeleri(simdi, demo=False):
    import uyari_bot
    if demo:
        ul = [{"id": "demo-sivas", "seviye": "orange", "iller": ["Sivas", "Tokat", "Erzincan"], "hadise": ["Kar Yağışı", "Buzlanma ve Don"],
               "metin": "Sivas'ın kuzey ve doğu kesimlerinde yer yer kuvvetli kar yağışı bekleniyor. Buzlanma, tipi ve ulaşımda aksamalara karşı dikkatli olunmalıdır.",
               "baslangic": (simdi + datetime.timedelta(hours=14)).isoformat(), "bitis": (simdi + datetime.timedelta(hours=30)).isoformat()}]
    else:
        ul = uyari_bot.mgm_uyarilar()
    cikti = []
    for u in ul:
        if IL not in u.get("iller", []) or u["seviye"] not in ("yellow", "orange", "red"):
            continue
        b, bs = saat_yazi(u.get("baslangic")); e, es = saat_yazi(u.get("bitis"))
        if e and e < simdi:
            continue
        ad = {"red": "KIRMIZI", "orange": "TURUNCU"}.get(u["seviye"], "SARI")
        hadise = u.get("hadise") or ["Olumsuz Hava"]
        gok, simge = "kar", "kar"
        for k, g, s in HADISE_GOK:
            if k in hadise[0]: gok, simge = g, s; break
        buyuk = hadise[0].upper().replace("KAR YAĞIŞI", "YOĞUN KAR").replace("KUVVETLİ YAĞIŞ", "KUVVETLİ YAĞIŞ")
        on, g = gun_yazi(b.date(), simdi.date()) if b else ("", "")
        ust = f"{ad} KOD • {on or g}".upper().strip(" •")
        alt = f"{bs} - {es}" if bs and es else (f"{bs} itibarıyla" if bs else "Meteoroloji uyardı")
        cumle = [c.strip() for c in re.split(r"(?<=[.!])\s+", u.get("metin") or "") if c.strip()]
        mad = [c.rstrip(".") for c in cumle[:2]] + (["Ayrıca: " + ", ".join(hadise[1:])] if len(hadise) > 1 else [])
        if not mad: mad = ["Tedbirli olun, gelişmeleri takip edin"]
        mad = [m if len(m) <= 110 else m[:107].rsplit(" ", 1)[0] + "…" for m in mad][:3]
        o = dict(etiket="MGM UYARISI", renk={"red": KIRMIZI, "orange": TURUNCU}.get(u["seviye"], SARI_K), gok=gok, simge=simge, ust=ust,
                 buyuk=buyuk, alt=alt, kapsam_baslik="DİKKAT", kapsam=mad)
        ses = (f"Meteoroloji Genel Müdürlüğü Sivas için {ad.replace('I', 'ı').lower()} kodlu uyarı yaptı: {', '.join(hadise).lower()}. "
               + (f"Uyarı {bs} ile {es} arasında geçerli. " if bs and es else "") + " ".join(cumle[:2]))
        cap = (f"⚠️ {ad} KODLU UYARI: {', '.join(hadise)}\n\n📍 Sivas" + (f"\n🕒 {bs} - {es}" if bs and es else "") +
               (f"\n\n{' '.join(cumle[:2])}" if cumle else "") +
               "\n\nTedbirli ol, gelişmeleri takip et.\nKaynak: Meteoroloji Genel Müdürlüğü (MGM)\n\n"
               "📤 Uyarıdan haberi olmayan yakınlarınla paylaş. Takip et: @sivasta.hava.nasil\n\n"
               f"#Sivas #sivashava #sivashavadurumu #meteorolojikuyarı #{ad.replace('I', 'ı').lower()}kod")
        cikti.append({"anahtar": u["id"], "o": o, "ses": ses, "caption": cap, "tarih": b.date() if b else simdi.date()})
    return cikti


# ---------------------------------------------------------------- KAPALI YOLLAR (Karayolları Genel Müdürlüğü)
_SINIR = None


def _ilce_bul(lon, lat):
    """Nokta Sivas'ın hangi ilçesinde? (veri/ilce_sinirlari/Sivas.json) Değilse None."""
    global _SINIR
    if _SINIR is None:
        _SINIR = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "veri", "ilce_sinirlari", "Sivas.json"), encoding="utf-8"))
    for ad, halkalar in _SINIR.items():
        for h in halkalar:
            ic = False
            for (x1, y1), (x2, y2) in zip(h, h[1:] + h[:1]):
                if (y1 > lat) != (y2 > lat) and lon < x1 + (lat - y1) * (x2 - x1) / (y2 - y1):
                    ic = not ic
            if ic:
                return ad.replace(" merkez", " Merkez")
    return None


def _guzel(s):
    """KGM yol adını düzelt: 'ZARA-İMRANLI (KIZILDAĞ GEÇİDİ)' -> 'Zara-İmranlı (Kızıldağ Geçidi)'."""
    s = re.sub(r"\s+", " ", s or "").strip(" -")
    if s and s.upper() == s:
        kucuk = s.replace("I", "ı").replace("İ", "i").lower()
        s = re.sub(r"(^|[\s\-(/])([^\s\-(/])", lambda m: m.group(1) + m.group(2).replace("i", "İ").replace("ı", "I").upper(), kucuk)
    return s


def kapali_yollar(demo=False):
    """Sivas sınırları içinde, hava kaynaklı (kar, tipi, çığ, heyelan, sel...) trafiğe kapalı yollar."""
    import uyari_bot
    if demo:
        veri = [{"id": 1, "reason": "Kar ve Tipi", "roadNo": "880-02", "shortDescription": "Zara-İmranlı (Kızıldağ Geçidi)", "startKm": 12, "endKm": 31, "extent": [38.05, 39.95, 38.2, 40.0]},
                {"id": 2, "reason": "Kar ve Tipi", "roadNo": "58-11", "shortDescription": "Suşehri-Polatderesi-İmranlı", "startKm": 0, "endKm": 24, "extent": [38.3, 40.05, 38.45, 40.12]},
                {"id": 3, "reason": "Çığ Tehlikesi", "roadNo": "58-02", "shortDescription": "Koyulhisar-Gölova", "startKm": 5, "endKm": 14, "extent": [37.9, 40.25, 38.0, 40.33]}]
    else:
        try:
            veri = json.loads(uyari_bot.http_get(uyari_bot.KGM_URL)).get("data") or []
        except Exception as e:
            print("KGM alınamadı:", e)
            return None
    yollar = []
    for k in veri:
        sebep = (k.get("reason") or "").strip()
        if not any(w in sebep.lower() for w in uyari_bot.HAVA_KELIME):
            continue  # yapım/bakım kaynaklı kapanmalar paylaşılmaz
        ilce = None
        e = k.get("extent") or []
        if len(e) == 4:
            ilce = _ilce_bul((e[0] + e[2]) / 2, (e[1] + e[3]) / 2) or _ilce_bul(e[0], e[1]) or _ilce_bul(e[2], e[3])
        if not ilce and str(k.get("roadNo") or "").split("-")[0] != "58":
            continue
        ad = _guzel(k.get("shortDescription")) or _guzel(k.get("explanation"))
        km = f" ({k['startKm']}-{k['endKm']}. km)" if k.get("endKm") else ""
        yollar.append({"id": str(k.get("id")), "ad": ad, "km": km, "sebep": sebep, "ilce": ilce or ""})
    return yollar


def yol_ogeleri(simdi, demo=False):
    yollar = kapali_yollar(demo)
    if not yollar:
        return []
    n = len(yollar)
    sebepler = sorted({y["sebep"] for y in yollar})
    sebep = sebepler[0] if len(sebepler) == 1 else "Kötü hava"
    gun = f"{simdi.day} {AY[simdi.month]} {GUN[simdi.weekday()]}"
    mad = [y["ad"] for y in yollar[:4]] + ([f"ve {n - 4} yol daha (açıklamada)"] if n > 4 else [])
    o = dict(etiket="YOL DURUMU", renk=YOL_R, gok="kar", simge="kar", ust=f"ŞU AN • {gun.upper()} {simdi.strftime('%H:%M')}",
             buyuk=f"{n} YOL KAPALI", alt=f"{sebep} nedeniyle trafiğe kapalı", kapsam_baslik="KAPALI YOLLAR", kapsam=mad)
    ses = (f"Sivas'ta {sebep.lower()} nedeniyle {n} yol ulaşıma kapalı. "
           + " ".join(f"{y['ad'].split('(')[0].strip()} yolu kapalı." for y in yollar[:3])
           + " Yola çıkmadan önce güzergahınızı kontrol edin. Bilgiler Karayolları Genel Müdürlüğü'nden alındı.")
    cap = (f"🚧 SİVAS'TA {n} YOL ULAŞIMA KAPALI\n\n📍 {gun} {simdi.strftime('%H:%M')} itibarıyla\n\n"
           + "\n".join(f"⛔ {y['ad']}{y['km']} – {y['sebep']}" for y in yollar[:15])
           + "\n\nYola çıkmadan önce güzergahını kontrol et, zincir bulundur.\nKaynak: Karayolları Genel Müdürlüğü\n\n"
           "📤 Yola çıkacak yakınlarınla paylaş. Takip et: @sivasta.hava.nasil\n\n#Sivas #sivashava #kapalıyollar #yoldurumu #sivaskar")
    # Yalnızca daha önce paylaşılmamış bir kapalı yol varsa paylaşılır (yol açılınca tekrar paylaşılmaz)
    return [{"anahtar": "yol-" + str(max(int(y["id"]) if y["id"].isdigit() else 0 for y in yollar)), "o": o, "ses": ses, "caption": cap,
             "ek_anahtar": ["yolid-" + y["id"] for y in yollar]}]


def uret(oge, klasor):
    os.makedirs(klasor, exist_ok=True)
    mp4 = os.path.join(klasor, "reels.mp4")
    try:  # kırmızı siyah "SON DAKİKA" tasarımı (Serdar, 27 Ara 2026); olmazsa önceki gökyüzü tasarımı
        import haber_kirmizi, sivas_haber
        haber_kirmizi.uret(oge.get("haber") or sivas_haber.duyuru(oge, datetime.datetime.now(SAAT_DILIMI)), mp4, kapak=os.path.join(klasor, "reels_kapak.jpg"))
        return _bitir(oge, klasor)
    except Exception as e:
        if oge.get("haber"): raise  # kar / yağmur haberinin eski tasarımı yok
        print("::warning::Kırmızı siyah tasarım üretilemedi, önceki tasarım kullanılıyor:", e)
    okunacak = oge["ses"] + " Takip etmeyi ve paylaşmayı unutmayın."
    hazir, sure = None, 12
    try:
        from ses import ses_hazirla, gerekli_sure, sesli_ekle
        hazir = ses_hazirla(okunacak, os.path.join(klasor, "yorum.mp3"))
        if hazir: sure = gerekli_sure(hazir[1], min_sure=12)
    except Exception as e:
        print("Ses hazırlanamadı:", e)
    video(oge["o"], mp4, sure=sure)
    if hazir: print("Ses:", sesli_ekle(mp4, okunacak, sure=sure, hazir=hazir))
    g = Gokyuzu(oge["o"]["gok"]).kare(1.5); g.alpha_composite(guvenli(kare(oge["o"])))
    g.convert("RGB").save(os.path.join(klasor, "reels_kapak.jpg"), quality=92)
    _bitir(oge, klasor)


def _bitir(oge, klasor):
    shutil.copy(os.path.join(klasor, "reels_kapak.jpg"), os.path.join(klasor, "hikaye.jpg"))
    open(os.path.join(klasor, "caption.txt"), "w", encoding="utf-8").write(oge["caption"])
    for f in os.listdir(klasor):  # ara dosyalar paylaşılmasın
        if f.endswith((".mp3", "_konusma.mp4")): os.remove(os.path.join(klasor, f))


def kontrol(out, demo=False):
    simdi = datetime.datetime.now(SAAT_DILIMI)
    durum = {"gorulen": []}
    if os.path.exists(DURUM) and not demo:
        durum = json.load(open(DURUM, encoding="utf-8"))
    gorulen = set(durum["gorulen"])
    ogeler = []
    for f in (okul_ogeleri, uyari_ogeleri, yol_ogeleri):
        try:
            ogeler += f(simdi, demo) if f is not okul_ogeleri else f(simdi)
        except Exception as e:
            print("Kontrol hatası:", f.__name__, e)
    bakildi = None
    if not demo:
        try:  # yarının kar / yağmur / ayaz haberi (günde en çok bir)
            import sivas_haber
            hv, bakildi = sivas_haber.hava_ogeleri(simdi, gorulen); ogeler += hv
        except Exception as e:
            print("Kontrol hatası: hava_ogeleri", e)
    yeni = [x for x in ogeler if (any(k not in gorulen for k in x["ek_anahtar"]) if x.get("ek_anahtar") else x["anahtar"] not in gorulen)]
    # günde en fazla 5 haber (Serdar, 29 Ara 2026); okul tatili ve MGM uyarısı sınıra takılmaz ama sayılır
    g = durum.get("gun") or {}
    sayilan = g.get("anahtar", []) if g.get("tarih") == simdi.date().isoformat() else []
    secilen = []
    for x in yeni:
        if x["anahtar"].startswith(("okul-", "mgm-")) or x["o"]["etiket"] == "MGM UYARISI" or len(sayilan) + len(secilen) < GUNLUK:
            secilen.append(x)
        else:
            print("Günlük haber sınırı dolu, paylaşılmadı:", x["anahtar"])
    yeni = secilen
    if os.path.isdir(out): shutil.rmtree(out)
    os.makedirs(out, exist_ok=True)
    for i, x in enumerate(yeni):
        print("Yeni Sivas duyurusu:", x["anahtar"], x["o"]["buyuk"])
        ad = x["anahtar"].translate(str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU"))
        kl = os.path.join(out, f"{i + 1:02d}_" + re.sub(r"[^A-Za-z0-9]+", "_", ad)[:40])  # URL'de Türkçe harf olmasın
        try:
            uret(x, kl)
        except Exception as e:  # biri üretilemezse öbür duyurular kalmasın; sonraki kontrolde yeniden denenir
            print("::warning::Sivas duyurusu üretilemedi:", x["anahtar"], e); shutil.rmtree(kl, ignore_errors=True); x["olmadi"] = True; continue
        try:
            if x.get("ana_hikaye", True): ana_sayfa_hikayesi(kl)
        except Exception as e:
            print("Ana sayfa tanıtım hikâyesi üretilemedi:", e)
        open(os.path.join(kl, "anahtar.txt"), "w", encoding="utf-8").write(" ".join([x["anahtar"]] + x.get("ek_anahtar", [])))
    if not demo:
        durum["gorulen"] = (list(gorulen) + [k for x in yeni if not x.get("olmadi") for k in [x["anahtar"]] + x.get("ek_anahtar", [])] + ([bakildi] if bakildi else []))[-800:]
        durum["gun"] = {"tarih": simdi.date().isoformat(), "anahtar": sayilan + [x["anahtar"] for x in yeni if not x.get("olmadi")]}
        json.dump(durum, open(DURUM, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"Sivas sayfası: {len(yeni)} yeni duyuru")


def ana_sayfa_hikayesi(klasor):
    """@bugun.hava.nasil hikâyesi için Sivas duyurusunun tanıtımı: kart ortada, üstte başlık, altta büyük @sivasta.hava.nasil.
    (Instagram API hikâyeye etiket/bahsetme çıkartması eklemiyor; hesap adı görselin üstüne yazılır.)"""
    kart = Image.open(os.path.join(klasor, "hikaye.jpg")).convert("RGB")
    img = gradyan((14, 40, 110), (40, 110, 220)).convert("RGBA")
    k = kart.resize((int(W * .72), int(H * .72)), Image.LANCZOS)
    m = Image.new("L", k.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, k.width - 1, k.height - 1], radius=36, fill=255)
    gol = Image.new("RGBA", img.size, (0, 0, 0, 0)); x0, y0 = (W - k.width) // 2, 250
    ImageDraw.Draw(gol).rounded_rectangle([x0 - 6, y0 + 14, x0 + k.width + 6, y0 + k.height + 20], radius=40, fill=(0, 0, 20, 140))
    img.alpha_composite(gol.filter(ImageFilter.GaussianBlur(16))); img.paste(k, (x0, y0), m)
    d = ImageDraw.Draw(img, "RGBA")
    d.text((W // 2, 120), "SİVAS'TAN SON DAKİKA", font=font("Black", 64), fill=(255, 255, 255), anchor="mm")
    d.text((W // 2, 190), "Sivas'ın kendi hava sayfası açıldı", font=font("Bold", 38), fill=(255, 255, 255, 220), anchor="mm")
    yb = y0 + k.height + 70
    d.rounded_rectangle([90, yb, W - 90, yb + 170], radius=44, fill=(255, 214, 40))
    d.text((W // 2, yb + 52), "Sivas'taysan takip et", font=font("ExtraBold", 40), fill=(20, 30, 60), anchor="mm")
    d.text((W // 2, yb + 115), "@sivasta.hava.nasil", font=metni_sigdir(d, "@sivasta.hava.nasil", "Black", 70, W - 260),
           fill=(20, 30, 60), anchor="mm")
    img.convert("RGB").save(os.path.join(klasor, "hikaye_ana.jpg"), quality=92)


def geri(anahtar):
    """Paylaşılamayan duyuruyu 'görüldü' listesinden çıkar; sonraki kontrolde yeniden denensin."""
    d = json.load(open(DURUM, encoding="utf-8")) if os.path.exists(DURUM) else {}
    sil = set(anahtar.split())
    d["gorulen"] = [x for x in d.get("gorulen", []) if x not in sil]
    if d.get("gun"): d["gun"]["anahtar"] = [x for x in d["gun"].get("anahtar", []) if x not in sil]
    json.dump(d, open(DURUM, "w", encoding="utf-8"), ensure_ascii=False)
    print("Yeniden denenecek:", anahtar)


if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[1] == "geri":
    geri(sys.argv[2])

if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[1] == "kontrol":
    kontrol(sys.argv[2], demo="--demo" in sys.argv)

if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[1] == "ornek":
    out = os.path.abspath(sys.argv[2]); os.makedirs(out, exist_ok=True)
    tarih = datetime.date(2026, 12, 17)
    for ad, o in ornekler(tarih).items():
        g = Gokyuzu(o["gok"]).kare(1.0); g.alpha_composite(kare(o)); g.convert("RGB").save(f"{out}/{ad}.jpg", quality=90)
        if "video" in sys.argv: video(o, f"{out}/{ad}.mp4")
        print(ad, "ok")
