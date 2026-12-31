"""Çarpıcı Reels'i havaya göre hazırlar ve @bugun.hava.nasil'de paylaşır (Serdar, 31 Ara 2026: "günlük veya 2 günlük bu şekilde
haberler olsun havanın durumuna göre bot hazırlayıp paylaşsın").
Kural: kayda değer hava (kar, sağanak, aşırı sıcak/soğuk, yaygın yağmur) varsa her gün; aynı tablo sürüyorsa ya da hava sakinse 2 günde bir.
Gün: hep YARIN anlatılır (MGM'nin günlük tahmininde gündüz saatlerinde bugün yok).
  python carpici.py uret [--cikti yayin/carpici]   video, kapak, açıklama (paylaşılacaksa durum 'deneniyor' yazılır)
  python carpici.py paylas [--cikti yayin/carpici] Reels + hikâye
  python carpici.py deneme --cikti klasor          yalnız üretir, duruma dokunmaz"""
import argparse, datetime, json, os, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor

import hava_bot
import ses

TR = datetime.timezone(datetime.timedelta(hours=3))
KOK = os.path.dirname(os.path.abspath(__file__))
DURUM = os.path.join(KOK, "carpici_durum.json")
AY = ["OCAK", "ŞUBAT", "MART", "NİSAN", "MAYIS", "HAZİRAN", "TEMMUZ", "AĞUSTOS", "EYLÜL", "EKİM", "KASIM", "ARALIK"]
GUN = ["PAZARTESİ", "SALI", "ÇARŞAMBA", "PERŞEMBE", "CUMA", "CUMARTESİ", "PAZAR"]
KAR = ("K", "HKY", "YKY")
KUVVETLI = ("KY", "KSY", "KGY", "GSY")
YAGMUR = KUVVETLI + ("Y", "SY", "HY", "HSY", "MSY")
ARA = 30 * 60  # haberler arası en az 30 dk (Serdar, 27 Ara)


def simdi(): return datetime.datetime.now(TR)


def buyuk(s): return s.replace("i", "İ").upper()


def oku_durum():
    try: return json.load(open(DURUM, encoding="utf-8"))
    except (OSError, ValueError): return {}


def yaz_durum(d):
    json.dump(d, open(DURUM, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def mgm(gun):
    """81 ilin tahmini; bir il bile alınamazsa hata (eksik veriyle paylaşım yok)."""
    iller = [il for L in hava_bot.BOLGELER.values() for il in L]
    hava_bot.merkezleri_yukle()

    def al(il):
        son = None
        for _ in range(3):
            try:
                v = hava_bot.il_tahmin(il, gun)
                if v["min"] is None or v["max"] is None or not v["hadise"]: raise RuntimeError("boş veri")
                return il, v
            except Exception as e:
                son = e; time.sleep(3)
        raise RuntimeError(f"{il}: {son}")

    with ThreadPoolExecutor(4) as ex:
        return dict(ex.map(al, iller))


def tema_sec(tum, tarih):
    """(tema, öne çıkan iller). tema: kar | saganak | sicak | soguk | yagmur | sakin"""
    def bul(kosul): return [il for il, v in tum.items() if kosul(v)]
    kar = bul(lambda v: v["hadise"] in KAR)
    if len(kar) >= 3: return "kar", kar
    if len(bul(lambda v: v["hadise"] in KUVVETLI)) >= 3: return "saganak", bul(lambda v: v["hadise"] in KUVVETLI)
    if len(bul(lambda v: v["max"] >= 35)) >= 5: return "sicak", bul(lambda v: v["max"] >= 35)
    if min(v["min"] for v in tum.values()) <= -12: return "soguk", bul(lambda v: v["min"] <= -8)
    if len(bul(lambda v: v["hadise"] in YAGMUR)) >= 25: return "yagmur", bul(lambda v: v["hadise"] in YAGMUR)
    return "sakin", []


def yazilacak_mi(durum, tema, iller, bugun):
    """Bugün paylaşılmalı mı? (günde en fazla bir; tablo aynıysa ya da hava sakinse 2 günde bir)"""
    if not durum.get("son"): return True
    gecen = (bugun - datetime.date.fromisoformat(durum["son"])).days
    if gecen < 1: return False
    if gecen >= 2: return True
    if tema == "sakin": return False
    eski = set(durum.get("iller", []))
    ayni = tema == durum.get("tema") and len(eski & set(iller)) / max(1, len(eski | set(iller))) > .7
    return not ayni


def kurgu(tum, tema, iller, hedef, bugun):
    """Videonun başlıkları, sıralaması ve söylenecek cümleler"""
    yilbasi = (hedef.month, hedef.day) == (12, 31)
    ne_zaman = "YILBAŞINDA" if yilbasi else "BUGÜN" if hedef == bugun else "YARIN"
    soz_zaman = ne_zaman.replace("I", "ı").replace("İ", "i").lower().capitalize()
    sicak_mevsim = 4 <= hedef.month <= 9
    alan = "max" if tema == "sicak" or (tema == "sakin" and sicak_mevsim) else "min"
    ters = alan == "max"
    sirali = sorted(tum, key=lambda il: (-tum[il][alan] if ters else tum[il][alan], il))
    if tema == "sakin": iller = sirali[:5]
    n = len(iller)
    baslik2, serit, liste, soz1, soz2 = {
        "kar": ("KAR VAR!", f"{n} İLDE KAR BEKLENİYOR", "KAR BEKLENEN İLLER", "kar var!", f"{n} ilde kar bekleniyor."),
        "saganak": ("SAĞANAK!", f"{n} İLDE KUVVETLİ YAĞIŞ", "KUVVETLİ YAĞIŞ", "sağanak var!", f"{n} ilde kuvvetli yağış bekleniyor."),
        "yagmur": ("YAĞMUR VAR!", f"{n} İLDE YAĞMUR BEKLENİYOR", "YAĞIŞLI İLLER", "yağmur var!", f"{n} ilde yağmur bekleniyor."),
        "sicak": ("ÇOK SICAK!", f"{n} İLDE 35° VE ÜSTÜ", "KAVURAN İLLER", "kavurucu sıcak var!", f"{n} ilde sıcaklık 35 derece ve üstünde."),
        "soguk": ("AYAZ VAR!", f"{n} İLDE DONDURUCU SOĞUK", "DONDURAN İLLER", "dondurucu soğuk var!", f"{n} ilde dondurucu soğuk bekleniyor."),
        "sakin": ("EN SICAK 5" if ters else "EN SOĞUK 5", "İLİNİZ LİSTEDE Mİ?", "EN SICAK İLLER" if ters else "EN SOĞUK İLLER",
                  "en sıcak beş il." if ters else "en soğuk beş il.", "İliniz listede mi?"),
    }[tema]
    metin = {"cip": f"{hedef.day} {AY[hedef.month - 1]} · {GUN[hedef.weekday()]}", "baslik1": ne_zaman, "baslik2": baslik2,
             "serit": serit, "ust": ne_zaman, "liste": liste, "sira": "EN SICAK" if ters else "EN SOĞUK"}
    renk = {"kar": "kar", "soguk": "kar", "saganak": "yagmur", "yagmur": "yagmur", "sicak": "sicak", "sakin": "sicak" if ters else "kar"}[tema]
    parcacik = {"kar": "kar", "soguk": "kar", "saganak": "yagmur", "yagmur": "yagmur", "sicak": "yok", "sakin": "yok" if ters else "kar"}[tema]
    return {"tema": tema, "iller": tum, "karli": iller, "sira": sirali[:5], "alan": alan, "metin": metin, "renk": renk,
            "parcacik": parcacik, "etiketli": n <= 16, "soz1": f"{soz_zaman} {soz1}", "soz2": soz2}


def aciklama(V, hedef):
    il = V["sira"][0]; der = V["iller"][il][V["alan"]]; t = V["tema"]; n = len(V["karli"])
    gun = f"{hedef.day} {AY[hedef.month - 1].replace('I', 'ı').replace('İ', 'i').lower().capitalize()}"
    uc = "en sıcak" if V["alan"] == "max" else "en soğuk"
    ilk = V["soz1"]
    if ilk.startswith("Yılbaşında"): ilk = "Yılbaşında kar var!" if t == "kar" else ilk
    orta = {"kar": f"{n} ilde kar bekleniyor", "saganak": f"{n} ilde kuvvetli yağış bekleniyor", "yagmur": f"{n} ilde yağmur bekleniyor",
            "sicak": f"{n} ilde sıcaklık 35° ve üstünde", "soguk": f"{n} ilde dondurucu soğuk bekleniyor", "sakin": "Listeye bakın"}[t]
    emoji = {"kar": "❄️", "saganak": "⛈️", "yagmur": "🌧️", "sicak": "🔥", "soguk": "🥶", "sakin": "🌡️"}[t]
    ek = {"kar": "kar", "saganak": "sağanak", "yagmur": "yağmur", "sicak": "sıcak", "soguk": "ayaz", "sakin": "hava"}[t]
    etiket_iller = [x for x in V["sira"] if x in V["karli"]][:2]
    if V["metin"]["ust"] == "YILBAŞINDA" and "Erzurum" in V["karli"] and V["sira"][0] != "Erzurum":
        etiket_iller = [V["sira"][0], "Erzurum"]  # Serdar'ın onayladığı açıklamadaki etiketler
    tags = ["#yılbaşı" if V["metin"]["ust"] == "YILBAŞINDA" else "#yarınhavanasıl" if V["metin"]["ust"] == "YARIN" else "#bugünhavanasıl",
            f"#{ek}", "#havadurumu"] + [f"#{x}{ek}" for x in etiket_iller]
    if t == "sakin":
        return (f"{emoji} {ilk[:-1]}! {uc.capitalize()} {il}: {der}°. İliniz listede mi, sizin orada kaç derece? 👇\n"
                f"Kaynak: MGM\n{' '.join(tags)}")
    return (f"{emoji} {ilk} {gun}'{ {'Ocak': 'ta', 'Şubat': 'ta', 'Mart': 'ta', 'Nisan': 'da', 'Mayıs': 'ta', 'Haziran': 'da', 'Temmuz': 'da', 'Ağustos': 'ta', 'Eylül': 'de', 'Ekim': 'de', 'Kasım': 'da', 'Aralık': 'ta'}[gun.split()[1]]} {orta}, "
            f"{uc} {il}: {der}°. Sizin orada kaç derece? 👇\nKaynak: MGM\n{' '.join(tags)}")


BIR = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
ON = ["", "on", "yirmi", "otuz", "kırk", "elli"]


def sayi(n):
    a = abs(n)
    s = "sıfır" if a == 0 else f"{ON[a // 10]} {BIR[a % 10]}".strip()
    return ("eksi " if n < 0 else "") + s


def seslendir(V, is_):
    """Söz parçalarını üretir, zaman çizelgesini bunlara göre kurar -> zaman.json"""
    sinir = json.load(open(os.path.join(KOK, "veri", "il_sinirlari.json"), encoding="utf-8"))["iller"]

    def kuzey(il):
        r = max(sinir[il], key=len)
        return -sum(p[1] for p in r) / len(r)

    soz = []

    def soyle(metin, t0):
        yol, d = ses.oku(metin, os.path.join(is_, f"soz_{len(soz) + 1:02d}.mp3"))
        soz.append((os.path.basename(yol), round(t0, 3)))
        return t0 + d

    TUM, alan = V["iller"], V["alan"]
    cip = soyle(V["soz1"], .15) + .15
    ucus = max(2.35, soyle(V["soz2"], cip) + .25)
    iller = sorted(V["karli"], key=kuzey)
    il_t, t = [], ucus + .9
    for il in iller:
        il_t.append(round(t, 3))
        t = max(t + .45, soyle(f"{il}.", t) + .08) if V["etiketli"] else t + min(.16, 4 / len(iller))
    liste = t + .5
    uc = "En sıcak beş il." if alan == "max" else "En soğuk beş il."
    t = soyle(uc, liste + .15) + .2
    kart = []
    for i in range(4, -1, -1):
        il = V["sira"][i]
        kart.append(round(t, 3))
        m = f"Ve {'en sıcak' if alan == 'max' else 'en soğuk'}: {il}, {sayi(TUM[il][alan])} derece!" if i == 0 else f"{il}, {sayi(TUM[il][alan])}."
        t = max(t + .6, soyle(m, t + .05) + .15)
    son = t + .5
    t = soyle("Sizin orada kaç derece? Yorumlara yazın.", son + .15) + .35
    t = soyle(ses.KAPANIS, t)
    Z = {"karli": iller, "cip": cip, "ucus": ucus, "il": il_t, "liste": liste, "kart": kart, "son": son, "sure": round(t + .7, 1), "soz": soz}
    json.dump(Z, open(os.path.join(is_, "zaman.json"), "w", encoding="utf-8"), ensure_ascii=False)
    return Z


def uret(cikti, deneme=False):
    t = simdi(); bugun = t.date()
    hedef = bugun + datetime.timedelta(days=1)  # MGM gündüz bugünün günlük tahminini vermiyor: hep yarın anlatılır
    durum = oku_durum()
    if not deneme:
        if durum.get("gun") == bugun.isoformat() and (durum.get("durum") in ("deneniyor", "cikti", "atlandi") or durum.get("deneme", 0) >= 3):
            return print("Bugünün çarpıcı videosu zaten işlendi:", durum.get("durum"))
        try:
            import haber_sira
            if time.time() - haber_sira.oku()["son"] < ARA: return print("Son haberin üstünden 30 dk geçmedi, sonraki kontrolde")
        except Exception as e:
            print("::warning::Haber saati okunamadı:", e)
    tum = mgm(1 if hedef == bugun else 2)
    tema, iller = tema_sec(tum, hedef)
    V = kurgu(tum, tema, iller, hedef, bugun)
    print("Tema:", tema, len(V["karli"]), "il; sıralama:", [(i, tum[i][V["alan"]]) for i in V["sira"]])
    if not deneme and not yazilacak_mi(durum, tema, V["karli"], bugun):
        durum.update(gun=bugun.isoformat(), durum="atlandi", deneme=0); yaz_durum(durum)
        return print("Bugün paylaşım yok (tablo aynı ya da hava sakin, 2 günde bir)")
    V["alindi"] = f"{t.day} {AY[t.month - 1].replace('I', 'ı').replace('İ', 'i').lower().capitalize()} {t:%H.%M}"
    is_ = tempfile.mkdtemp()
    json.dump(V, open(os.path.join(is_, "veri.json"), "w", encoding="utf-8"), ensure_ascii=False)
    Z = seslendir(V, is_)
    shutil.rmtree(cikti, ignore_errors=True); os.makedirs(cikti)
    mp4 = os.path.join(cikti, "reels.mp4")
    env = dict(os.environ, CARPICI_IS=is_)
    video = [sys.executable, os.path.join(KOK, "carpici_video.py"), KOK]
    subprocess.run(video + [mp4], env=env, check=True)
    subprocess.run(video + [os.path.join(is_, "k"), "--kare", "0"], env=env, check=True)  # kapak: açılış başlığı
    shutil.copy(os.path.join(is_, "k_000.jpg"), os.path.join(cikti, "reels_kapak.jpg"))
    shutil.copy(os.path.join(is_, "k_000.jpg"), os.path.join(cikti, "hikaye.jpg"))
    open(os.path.join(cikti, "caption.txt"), "w", encoding="utf-8").write(aciklama(V, hedef))
    print(aciklama(V, hedef))
    print("Süre:", Z["sure"], "sn")
    if not deneme:
        ayni_gun = durum.get("gun") == bugun.isoformat()
        durum.update(gun=bugun.isoformat(), durum="deneniyor", deneme=(durum.get("deneme", 0) if ayni_gun else 0) + 1,
                     aday={"tema": tema, "iller": V["karli"]})
        yaz_durum(durum)


def paylas(cikti):
    durum = oku_durum()
    if durum.get("gun") != simdi().date().isoformat() or durum.get("durum") != "deneniyor" or not os.path.exists(os.path.join(cikti, "reels.mp4")):
        return print("Paylaşılacak çarpıcı video yok")
    import instagram_paylas
    try:
        instagram_paylas.reels(cikti)
    except BaseException as e:
        durum["durum"] = "olmadi"; yaz_durum(durum)
        raise SystemExit(f"Reels paylaşılamadı: {e}")
    aday = durum.pop("aday", {})
    durum.update(durum="cikti", son=durum["gun"], tema=aday.get("tema"), iller=aday.get("iller", []))
    yaz_durum(durum)
    try:
        import haber_sira
        haber_sira.haber_cikti()
    except Exception as e:
        print("::warning::Haber saati yazılamadı:", e)
    try:
        h = instagram_paylas.istek(f"{instagram_paylas.USER}/media",
                                   {"image_url": instagram_paylas.url(os.path.join(cikti, "hikaye.jpg")), "media_type": "STORIES"})["id"]
        instagram_paylas.yayinla(h)
    except Exception as e:
        print("Hikâye paylaşılamadı:", e)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("komut", choices=["uret", "paylas", "deneme"])
    ap.add_argument("--cikti", default="yayin/carpici")
    a = ap.parse_args()
    paylas(a.cikti) if a.komut == "paylas" else uret(a.cikti, deneme=a.komut == "deneme")
