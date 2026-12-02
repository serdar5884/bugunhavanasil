#!/usr/bin/env python3
"""
Kendi gönderilerimize gelen yorumlara MGM verisiyle otomatik cevap.
Örnek: "Sivas yarın kar var mı?" -> "@kullanici Sivas – yarın (13 Kasım): Hafif Kar Yağışlı, en yüksek 2°, en düşük -5°."

Sadece kendi hesabımızın gönderilerindeki yorumlara cevap verir (Instagram kurallarına uygun).
Bir yoruma bir kez cevap verilir; il adı geçmeyen yorumlar atlanır.

Kullanım: python yorum_bot.py           (IG_TOKEN, IG_USER_ID gerekli)
          python yorum_bot.py --dene "sivas yarın nasıl"   (cevap metnini test eder, paylaşmaz)
"""
import random
import argparse, datetime, json, os, re, sys
from hava_bot import BOLGELER, HADISE, mgm_get, merkezleri_yukle
import instagram_paylas as ig

DURUM = "yorum_durum.json"  # uyarı botuyla çakışmasın diye ayrı dosya
SON_GONDERI = 40  # tüm paylaşımlar Reels olduğu için günde 10+ gönderi var; son 40 gönderi (2-3 gün) izlenir
TUR_BASINA_EN_FAZLA = 25
TR = datetime.timezone(datetime.timedelta(hours=3))
AYLAR = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
ILLER = [il for v in BOLGELER.values() for il in v]


def sade(m):
    return m.lower().translate(str.maketrans("çğıöşüâîû", "cgiosuaiu")).replace("i̇", "i")


SADE_IL = {sade(il.replace("İ", "i").replace("I", "ı")): il for il in ILLER}
SADE_IL.update({"antep": "Gaziantep", "urfa": "Şanlıurfa", "maras": "Kahramanmaraş", "afyon": "Afyonkarahisar",
                "izmit": "Kocaeli", "adapazari": "Sakarya", "icel": "Mersin", "istanbul": "İstanbul"})


def illeri_bul(metin):
    s = sade(metin)
    bulunan = []
    for ad, il in sorted(SADE_IL.items(), key=lambda x: -len(x[0])):
        ek = r"(?:'?(?:da|de|ta|te|ya|ye|a|e|in|un|nin|nun|dan|den|tan|ten|li|lu|lar|ler|daki|deki))?"
        if re.search(rf"(?<![a-z]){ad}{ek}(?![a-z])", s) and il not in bulunan:
            bulunan.append(il)
    if not bulunan:  # yazım hatası toleransı: "İzmre", "Erzrum", "Trabzn" gibi (tek harf eksik/fazla/yanlış)
        bulunan = yakin_iller(s)
        if bulunan:
            return bulunan[:3]
    # yorumda geçtiği sıraya göre
    sirali = sorted(bulunan, key=lambda il: min([m.start() for ad, x in SADE_IL.items() if x == il for m in re.finditer(ad, s)] or [999]))
    return sirali[:3]


YAKIN_YASAK = {"adama", "adam", "kilise", "kiliste", "sirti", "sirt", "ordu", "bolu", "rize", "mus", "van", "kars", "aydin",
               "manisa", "deniz", "batma", "hatay", "artvin", "sinop", "bolum", "bilek", "bitti", "konu", "sivri", "sirin", "aydinlik", "aydinlar", "aydinlatma", "tokatla", "batmadi", "batmasin", "mersinler"}


def _mesafe(a, b):
    """Damerau-Levenshtein (komşu harf yer değiştirme dahil)."""
    d = [[i + j if i * j == 0 else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


def yakin_iller(s):
    """Tam eşleşme yoksa: 5+ harfli il adlarına (ekli halleriyle) tek harf farkla benzeyen kelimeler."""
    ekler = ["", "a", "e", "ya", "ye", "da", "de", "ta", "te", "dan", "den", "in", "un", "nin", "nun", "li", "lu", "i", "u",
             # "Kırşehirdede", "Sivastada", "İzmirdeki", "Vandami" gibi ek/ek+de yazımları
             "dede", "dada", "tede", "tada", "yada", "yede", "deki", "daki", "teki", "taki", "dekiler", "dakiler",
             "dami", "demi", "dayiz", "deyiz", "dayim", "deyim", "liyim", "luyum", "liler", "lular", "ndan", "nden"]
    bulunan = []
    for k in re.findall(r"[a-z]{4,}", s):
        if k in YAKIN_YASAK:
            continue
        for ad, il in SADE_IL.items():
            if len(ad) < 5 or ad[:2] != k[:2] or il in bulunan:
                continue
            if any(_mesafe(k, ad + e) <= 1 for e in ekler if abs(len(ad + e) - len(k)) <= 1):
                bulunan.append(il)
                break
    return bulunan


ILCE_DOSYA = "ilceler.json"
HARIC = ("havaliman", "kayak", "merkezi", "baraj", "liman", "istasyon", "üniversite", "tesis", "dağı", "gölü", "geçidi")
# günlük dilde başka anlamı olan ilçe adları: ancak il adı da yazılmışsa ilçe sayılır
GENEL_KELIME = {"pazar", "cay", "kale", "bor", "saray", "kas", "merkez", "guney", "kemer", "bahce", "hani", "tut", "cal",
                "can", "sur", "kartal", "fatih", "selim", "selcuk", "ulas", "kiraz", "mut", "bayat", "cat", "bucak", "ulus",
                "of", "susuz", "hacilar", "karasu", "konak", "golbasi", "aksu", "ortakoy", "yenice", "kocaali", "esenler",
                "ova",
                # günlük konuşmada sık geçen kelimelerle aynı ilçe adları ("ne olur", "olur mu", "hava bulanık"...):
                # sadece ili de yazılmışsa ilçe sayılır
                "olur", "bulanik", "kumru", "cinar", "kulp", "dicle", "arac", "dikmen", "dinar", "bozkir", "derbent",
                "celtik", "gole", "hayrat", "ovacik", "ilica", "erenler", "yatagan", "tire"}
EK = (r"(?:'?(?:dede|dada|tede|tada|dami|demi|daki|deki|taki|teki|da|de|ta|te|ya|ye|a|e|in|un|ın|nin|nun|dan|den|tan|ten|"
      r"li|lu|lar|ler|ilcesi|ilcesinde))?")
_ILCE = {}
SON_BELIRSIZ = {}  # son hedefleri_bul çağrısında il yazılmadan geçen, birden çok ilde olan ilçeler: {ilçe: [iller]}


def ilceleri_yukle():
    """{il: {ilçe: istasyon no}} – ilk çalışmada MGM'den çekilip ilceler.json'a kaydedilir."""
    if _ILCE:
        return _ILCE
    if os.path.exists(ILCE_DOSYA):
        _ILCE.update(json.load(open(ILCE_DOSYA, encoding="utf-8")))
        return _ILCE
    import urllib.parse
    from concurrent.futures import ThreadPoolExecutor

    def al(il):
        try:
            lst = mgm_get("/merkezler/ililcesi?il=" + urllib.parse.quote(il))
            return il, {x["ilce"]: x["gunlukTahminIstNo"] for x in lst if x.get("ilce") and x.get("gunlukTahminIstNo")
                        and x["ilce"] not in (il, "Merkez") and not any(h in x["ilce"].lower() for h in HARIC)}
        except Exception as e:
            print("İlçe listesi alınamadı:", il, e)
            return il, None
    with ThreadPoolExecutor(max_workers=8) as ex:
        sonuc = dict(ex.map(al, ILLER))
    _ILCE.update({k: v for k, v in sonuc.items() if v})
    if all(sonuc.values()):  # eksiksizse kalıcı kaydet
        json.dump(_ILCE, open(ILCE_DOSYA, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    return _ILCE


def hedefleri_bul(metin):
    """Yorumdaki il/ilçeleri bulur: [(etiket, istasyon no), ...] (yorumdaki sıraya göre, en fazla 3)"""
    s = sade(metin)
    iller = illeri_bul(metin)
    merkez = merkezleri_yukle()
    bulunan = []  # (konum, etiket, istno, il)
    SON_BELIRSIZ.clear()
    for il, ilceler in ilceleri_yukle().items():
        for ilce, istno in ilceler.items():
            ad = sade(ilce.replace("İ", "i").replace("I", "ı"))
            m = re.search(rf"(?<![a-z]){re.escape(ad)}{EK}(?![a-z])", s)
            if not m or (ad in GENEL_KELIME and il not in iller):
                continue
            bulunan.append((m.start(), f"{ilce} ({il})", istno, il))
    if not bulunan and not iller:  # yazım hatası toleransı: "Bahçeliever", "Kadıköyde" vb. (6+ harfli ilçeler, tek harf)
        kelimeler = [(m.start(), m.group()) for m in re.finditer(r"[a-z]{6,}", s)]
        for il, ilceler in ilceleri_yukle().items():
            for ilce, istno in ilceler.items():
                ad = sade(ilce.replace("İ", "i").replace("I", "ı"))
                if len(ad) < 6 or " " in ad or ad in GENEL_KELIME:
                    continue
                for poz, k in kelimeler:
                    if k[:2] == ad[:2] and k not in YAKIN_YASAK and any(
                            _mesafe(k, ad + e) <= 1 for e in ("", "de", "da", "te", "ta", "e", "a", "dede", "dada", "deki", "daki")
                            if abs(len(ad + e) - len(k)) <= 1):
                        bulunan.append((poz, f"{ilce} ({il})", istno, il))
                        break
    # aynı ilçe adı birden çok ilde varsa ve il yazılmışsa sadece o il
    if bulunan:
        ad_say = {}
        for b in bulunan:
            ad_say.setdefault(b[1].split(" (")[0], []).append(b)
        bulunan = []
        for adaylar in ad_say.values():
            secili = [b for b in adaylar if b[3] in iller]
            if not secili and len(adaylar) > 1:  # aynı adlı ilçe birden çok ilde, il yazılmamış: kullanıcıya sorulur
                SON_BELIRSIZ[adaylar[0][1].split(" (")[0]] = [b[3] for b in adaylar]
                continue
            bulunan += secili or adaylar
    ilce_illeri = {b[3] for b in bulunan}
    for il in iller:
        if il not in ilce_illeri and il in merkez:  # ilçesi sorulan ilin merkezini ayrıca verme
            konum = min([m.start() for ad, x in SADE_IL.items() if x == il for m in re.finditer(ad, s)] or [999])
            bulunan.append((konum, il, merkez[il], il))
    return [(b[1], b[2]) for b in sorted(bulunan)][:3]


def tahmin(istno, tarih):
    t = mgm_get(f"/tahminler/gunluk?istno={istno}")
    t = t[0] if isinstance(t, list) else t
    for i in range(1, 6):
        if str(t.get(f"tarihGun{i}", ""))[:10] == tarih.isoformat():
            return (HADISE.get(t.get(f"hadiseGun{i}"), (t.get(f"hadiseGun{i}"), ""))[0],
                    t.get(f"enYuksekGun{i}"), t.get(f"enDusukGun{i}"), t.get(f"ruzgarHizGun{i}"), t.get(f"hadiseGun{i}"))
    return None


# Haber Reels'ine gelen yorumda (ör. "KAR GELİYOR!" altına "Sivas?") cevap habere göre: Evet / Hayır
BAGLAM_TUR = [  # (başlıkta aranan, tür, olumlu cümle, olumsuz cümle)
    (r"\bKAR\b|ILK KARI", "kar", "kar yağışı bekleniyor", "kar beklenmiyor"),
    (r"FIRTINA|GOK GURULTU|SAGANAK", "firtina", "gök gürültülü sağanak bekleniyor", "fırtına beklenmiyor"),
    (r"YAGMUR|YAGIS|SEL\b", "yagmur", "yağış bekleniyor", "yağış beklenmiyor"),
    (r"RUZGAR|LODOS|POYRAZ", "ruzgar", "kuvvetli rüzgar bekleniyor", "kuvvetli rüzgar beklenmiyor"),
    (r"\bSIS\b", "sis", "sis bekleniyor", "sis beklenmiyor"),
]
AY_NO = {sade(a): i for i, a in enumerate(AYLAR) if a}


def bulunma_eki(ad):
    """Sivas -> Sivas'ta, Ankara -> Ankara'da, Zonguldak -> Zonguldak'ta"""
    sesli = [c for c in ad.lower() if c in "aeıioöuü"]
    son = sesli[-1] if sesli else "e"
    ek_s = "a" if son in "aıou" else "e"
    sert = ad[-1].lower() in "fstkçşhp"
    return f"{ad}'{'t' if sert else 'd'}{ek_s}"


def baglam_coz(caption):
    """Gönderi açıklamasının başlığından haber türü ve tarih: (tur, tarih, olumlu, olumsuz) ya da None"""
    if not caption:
        return None
    bas = sade(caption.split("\n")[0]).upper()
    for desen, tur, olumlu, olumsuz in BAGLAM_TUR:
        if re.search(desen, bas):
            m = re.search(r"(\d{1,2}) (ocak|subat|mart|nisan|mayis|haziran|temmuz|agustos|eylul|ekim|kasim|aralik)", sade(caption))
            if not m:
                return None
            bugun = datetime.datetime.now(TR).date()
            ay = AY_NO.get(m.group(2))
            if not ay:
                return None
            yil = bugun.year + (1 if ay < bugun.month - 6 else 0)
            try:
                t = datetime.date(yil, ay, int(m.group(1)))
            except ValueError:
                return None
            if t < bugun or (t - bugun).days > 4:
                return None
            return tur, t, olumlu, olumsuz
    return None


def baglam_uyar(tur, v):
    """Tahmin (metin, max, min, rüzgar, kod) haberdeki olayı içeriyor mu?"""
    tip = HADISE.get(v[4], ("", ""))[1] if len(v) > 4 else ""
    if tur == "kar":
        return tip in ("kar", "karla_yagmur")
    if tur == "firtina":
        return tip == "firtina"
    if tur == "yagmur":
        return tip in ("yagmur", "firtina", "karla_yagmur")
    if tur == "ruzgar":
        return (v[3] or 0) >= 40
    if tur == "sis":
        return v[4] in ("SIS", "PUS")
    return False


GUN_KISA = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]
SIMGE = {"gunes": "☀️", "az_bulut": "🌤️", "bulut": "☁️", "yagmur": "🌧️", "firtina": "⛈️", "kar": "❄️", "karla_yagmur": "🌨️", "sis": "🌫️"}


def simge(hadise_metni):
    tip = next((v[1] for v in HADISE.values() if v[0] == hadise_metni), "bulut")
    return SIMGE.get(tip, "🌡️")
COK_GUN = r"(5|bes|7|yedi)\s*gun|haftalik|bir hafta|1 hafta|bu hafta|hafta boyu|onumuzdeki gunler|gunluk tahmin|uzun vade"


def tahmin_cok(istno):
    """MGM'nin 5 günlük tahmini: [(tarih, hadise metni, max, min, rüzgar), ...]"""
    t = mgm_get(f"/tahminler/gunluk?istno={istno}")
    t = t[0] if isinstance(t, list) else t
    bugun = datetime.datetime.now(TR).date()
    out = []
    for i in range(1, 6):
        ts = str(t.get(f"tarihGun{i}", ""))[:10]
        if not ts:
            continue
        tarih = datetime.date.fromisoformat(ts)
        if tarih < bugun:
            continue
        out.append((tarih, HADISE.get(t.get(f"hadiseGun{i}"), (t.get(f"hadiseGun{i}"), ""))[0],
                    t.get(f"enYuksekGun{i}"), t.get(f"enDusukGun{i}"), t.get(f"ruzgarHizGun{i}")))
    return out


GUN_ADLARI = [("pazartesi", 0), ("cumartesi", 5), ("carsamba", 2), ("persembe", 3), ("sali", 1), ("cuma", 4), ("pazar", 6)]
GUN_EK = r"(?:'?(?:ya|ye|a|e|ki|gunu|gunku|dan|den))?(?![a-z])"


def istenen_gun(s, bugun, haric=()):
    """Yorumdaki gün adını/ifadesini tarihe çevirir: (tarih, ad) ya da None"""
    if re.search(r"obur gun|obur gun|yarindan sonra|ertesi gun", s):
        t = bugun + datetime.timedelta(days=2)
        return t, GUN_UZUN[t.weekday()]
    bulunan = []
    for ad, no in GUN_ADLARI:
        for m in re.finditer(rf"(?<![a-z]){ad}{GUN_EK}", s):
            if ad == "pazar" and s[m.start():m.start() + 9] == "pazartesi":
                continue
            if ad == "cuma" and s[m.start():m.start() + 9] == "cumartesi":
                continue
            if ad in haric:  # "Rize Pazar" gibi ilçe adı, gün değil
                continue
            bulunan.append((m.start(), no))
    if not bulunan:
        return None
    no = sorted(bulunan)[0][1]
    t = bugun + datetime.timedelta(days=(no - bugun.weekday()) % 7)
    ad = "bugün" if t == bugun else "yarın" if t == bugun + datetime.timedelta(days=1) else GUN_UZUN[no]
    return t, ad


GUN_UZUN = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]


def cevap_metni(yorum, kullanici, baglam=None):
    iller = hedefleri_bul(yorum)
    if not iller:
        return None
    s = sade(yorum)
    ruzgar_iste = "ruzgar" in s or "firtina" in s
    bugun = datetime.datetime.now(TR).date()
    if re.search(COK_GUN, s) and "hafta sonu" not in s and "haftasonu" not in s:
        bloklar = []
        for il, istno in iller[:2]:  # uzun cevap olmasın diye en fazla 2 yer
            gunler = tahmin_cok(istno)
            if gunler:
                satirlar = [f"{simge(h)} {GUN_KISA[t.weekday()]} {t.day} {AYLAR[t.month][:3]}  {mx}° / {mn}°  {h}"
                            + (f" · 💨{rz} km/sa" if ruzgar_iste and rz is not None else "") for t, h, mx, mn, rz in gunler]
                bloklar.append(f"📍 {il} – {len(gunler)} günlük\n" + "\n".join(satirlar))
        if not bloklar:
            return None
        return f"@{kullanici}\n" + "\n\n".join(bloklar) + "\n\nKaynak: Meteoroloji Genel Müdürlüğü"
    gun_ad = istenen_gun(s, bugun, {sade(e.split(" (")[0]) for e, _ in iller})
    if "hafta sonu" in s or "haftasonu" in s:
        gun_ad = None
    if gun_ad:
        gunler = [gun_ad]
        if (gun_ad[0] - bugun).days > 4:
            return (f"@{kullanici}\n📅 {gun_ad[1]} ({gun_ad[0].day} {AYLAR[gun_ad[0].month]}) için Meteoroloji Genel Müdürlüğü tahmini henüz yayınlanmadı. "
                    f"Tahminler en fazla 5 gün sonrası için veriliyor, birkaç gün sonra tekrar sorabilirsin 🙂")
    elif "yarin" in s:
        gunler = [(bugun + datetime.timedelta(days=1), "yarın")]
    elif "hafta sonu" in s or "haftasonu" in s:
        cmt = bugun + datetime.timedelta(days=(5 - bugun.weekday()) % 7)
        gunler = [(cmt, "Cumartesi"), (cmt + datetime.timedelta(days=1), "Pazar")]
    elif baglam:  # gün belirtilmemiş, haber gönderisine yorum: haberdeki günün tahmini
        t = baglam[1]
        gunler = [(t, "bugün" if t == bugun else "yarın" if (t - bugun).days == 1 else GUN_UZUN[t.weekday()])]
    else:
        gunler = [(bugun, "bugün")]
    satirlar = []
    for il, istno in iller:
        parcalar = []
        for tarih, ad in gunler:
            v = tahmin(istno, tarih)
            if v is None and ad == "bugün":  # öğleden sonra MGM bugünü kaldırıyor -> yarını ver
                tarih, ad = bugun + datetime.timedelta(days=1), "yarın"
                v = tahmin(istno, tarih)
            if v:
                parcalar.append(f"{simge(v[0])} {ad.capitalize()} ({tarih.day} {AYLAR[tarih.month]}): {v[0]}\n🌡️ En yüksek {v[1]}° · En düşük {v[2]}°"
                                + (f"\n💨 Rüzgar {v[3]} km/sa" if v[3] is not None else ""))
        if parcalar and baglam and len(gunler) == 1 and gunler[0][0] == baglam[1] and v:
            tur, t, olumlu, olumsuz = baglam
            yer = bulunma_eki(il.split(" (")[0])
            ad = gunler[0][1]
            ad = ad.capitalize() if ad in ("bugün", "yarın") else ad
            cevap = (f"✅ Evet, {ad} ({t.day} {AYLAR[t.month]}) {yer} {olumlu}." if baglam_uyar(tur, v)
                     else f"❌ Hayır, {ad} ({t.day} {AYLAR[t.month]}) {yer} {olumsuz}.")
            parcalar.insert(0, cevap)
        if parcalar:
            satirlar.append(f"📍 {il}\n" + "\n".join(parcalar))
    if not satirlar:
        return None
    return f"@{kullanici}\n" + "\n\n".join(satirlar) + "\n\nKaynak: Meteoroloji Genel Müdürlüğü"


OKUL_SORU = re.compile(r"okul|tatil|eğitim|egitim|ders(ler)? (var|yok)|kar tatili", re.I)


def okul_notu(yorum):
    """Okul tatili soran yoruma eklenecek not. Valilik duyurusu (okul_durum.json) varsa onu söyler; yoksa kararı
    valiliğin verdiğini hatırlatır. Tahmin/olasılık vermez."""
    if not OKUL_SORU.search(yorum or ""):
        return ""
    try:
        durum = json.load(open("okul_durum.json", encoding="utf-8"))
    except Exception:
        durum = {}
    bugun = datetime.datetime.now(TR).date()
    yerler = [e for e, _ in hedefleri_bul(yorum)]
    iller = {(e.split(" (")[1].rstrip(")") if " (" in e else e) for e in yerler}
    duyuru = []
    for gun in (bugun, bugun + datetime.timedelta(days=1)):
        for il in iller:
            if il in durum.get(gun.isoformat(), {}).get("iller", {}):
                k = durum[gun.isoformat()].get("kapsam", {}).get(il, {"tum": True})
                yer = (bulunma_eki(il) if k.get("tum") else
                       f"{il}'{'in' if il[-1] not in 'aeıioöuü' else 'nin'} {', '.join(k['ilceler'])} ilçe{'lerinde' if len(k['ilceler']) > 1 else 'sinde'}"
                       if k.get("ilceler") else f"{il}'{'in' if il[-1] not in 'aeıioöuü' else 'nin'} bazı ilçelerinde")
                duyuru.append(f"🎉 Müjde! {yer} {'bugün' if gun == bugun else 'yarın'} "
                              f"({gun.day} {AYLAR[gun.month]}) okullar tatil. Sıcak kal, dikkatli ol ❄️")
    if duyuru:
        return "\n\n" + "\n".join(duyuru)
    return "\n\n" + random.choice([
        "😔 Maalesef henüz beklediğin tatil kararı çıkmadı. Kararı valilik verir; genelde bir akşam önce açıklanır. "
        "Gelirse ilk biz paylaşacağız, takipte kal! 🙏",
        "🤞 Şimdilik bir tatil kararı yok. Valilik açıklama yaparsa anında sayfamızda olur, bildirimleri açık tut 🔔",
        "😕 Tatil kararı henüz açıklanmadı. Kar yağışında karar çoğunlukla akşam saatlerinde gelir; çıkarsa hemen paylaşırız!"])


def belirsiz_sorusu(kullanici):
    """Aynı adlı ilçe birden çok ilde: hangisi olduğunu sor."""
    satir = []
    for ilce, iller in SON_BELIRSIZ.items():
        satir.append(f"{ilce} adında {len(iller)} ilçe var: " + ", ".join(f"{il} {ilce}" for il in iller) + ".")
    ilk_ilce, ilk_il = next(iter(SON_BELIRSIZ.items()))
    return (f"@{kullanici}\n📍 " + "\n📍 ".join(satir) + f"\nHangisi için sormuştun? İliyle birlikte yazman yeterli "
            f"(ör. \"{ilk_il[0]} {ilk_ilce}\"), tahmini hemen gönderelim 🙂")


def okul_cevap(yorum, kullanici, caption):
    """Okul tatili haberinin altındaki yer adı yazılmış yorumlar ("Gümüşhane Kürtün"): önce tatil durumu, sonra hava."""
    yerler = hedefleri_bul(yorum)
    if not yerler:
        return None
    bugun = datetime.datetime.now(TR).date()
    m = re.search(r"(\d{1,2}) (ocak|subat|mart|nisan|mayis|haziran|temmuz|agustos|eylul|ekim|kasim|aralik)", sade(caption or ""))
    tarih = bugun
    if m and AY_NO.get(m.group(2)):
        try:
            tarih = datetime.date(bugun.year + (1 if AY_NO[m.group(2)] < bugun.month - 6 else 0), AY_NO[m.group(2)], int(m.group(1)))
        except ValueError:
            pass
    try:
        durum = json.load(open("okul_durum.json", encoding="utf-8")).get(tarih.isoformat(), {})
    except Exception:
        durum = {}
    tyazi = f"{tarih.day} {AYLAR[tarih.month]}"
    satirlar = []
    for etk, _ in yerler:
        il = etk.split(" (")[1].rstrip(")") if " (" in etk else etk
        ilce = etk.split(" (")[0] if " (" in etk else None
        k = durum.get("kapsam", {}).get(il, {"tum": True, "ilceler": []}) if il in durum.get("iller", {}) else None
        yer = ilce or il
        if k is None:
            satirlar.append(random.choice([
                f"😔 Maalesef, {yer} için beklediğin {tyazi} tatil kararı henüz çıkmadı. Valilikten bir açıklama gelirse ilk biz paylaşacağız, takipte kal! 🙏",
                f"😕 Henüz {yer} için {tyazi} tatil kararı açıklanmadı. Karar gelirse hemen sayfamızda olur, bildirimleri açık tut 🔔",
                f"🤞 Şimdilik {yer} için {tyazi} tatil haberi yok. Valilik bir karar verirse anında paylaşacağız!"]))
        elif k.get("tasimali"):
            satirlar.append(f"🚌 {tyazi} {bulunma_eki(il)} okullar açık; sadece taşımalı eğitime ara verildi. "
                            f"Servisle okula gidiyorsan senin için tatil 🙂")
        elif k.get("tum"):
            satirlar.append(f"🎉 Müjde! {tyazi} {bulunma_eki(il)} okullar tatil. Sıcak kal, dikkatli ol ❄️")
        elif ilce and ilce in k.get("ilceler", []):
            satirlar.append(f"🎉 Müjde! {tyazi} {bulunma_eki(ilce)} okullar tatil. Sıcak kal, dikkatli ol ❄️")
        elif k.get("ilceler"):
            liste = ", ".join(k["ilceler"])
            satirlar.append((f"😔 Maalesef {bulunma_eki(ilce)} tatil kararı çıkmadı. " if ilce else "") +
                            f"🏫 {tyazi} {il} için tatil sadece şu ilçelerde: {liste}.")
        else:
            satirlar.append(f"🏫 {tyazi} {il}'in bazı ilçelerinde tatil var; kendi ilçen için valiliğin duyurusuna bakmanı öneririz.")
    hava = cevap_metni(yorum, kullanici, None) or ""
    hava = "\n".join(hava.split("\n")[1:]).strip()  # ilk satır (@kullanıcı) zaten başta
    return f"@{kullanici}\n" + "\n".join(satirlar) + ("\n\n" + hava if hava else "")


SORU_KELIME = re.compile(r"\?|\bhava\b|\bkar\b|yağmur|yagmur|yağış|yagis|derece|soğuk|soguk|sıcak|sicak|"
                         r"var m[ıi]|olacak m[ıi]|yağacak|yagacak|\byarın\b|\byarin\b|nasıl|nasil|tahmin", re.I)


def soru_mu(metin):
    """İl/ilçe yazılmamış ama hava sorusu gibi görünen yorum mu? (teşekkür, emoji vb. hariç)"""
    t = (metin or "").strip()
    return len(t) >= 6 and not t.startswith("@") and bool(SORU_KELIME.search(t))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dene")
    a = ap.parse_args()
    if a.dene:
        print(cevap_metni(a.dene, "deneme"))
        return
    if not ig.TOKEN:
        sys.exit("IG_TOKEN yok – yorum cevaplama atlandı")
    durum = json.load(open(DURUM, encoding="utf-8")) if os.path.exists(DURUM) else {}
    cevaplanan = set(durum.get("cevaplanan_yorumlar", []))
    yanitlar = set(durum.get("cevaplanan_yanitlar", []))  # yorumlara yazılan yanıtlar ayrı tutulur
    sayilar = durum.get("yorum_sayilari", {})
    # 1 istek: son gönderiler + yorum sayıları. Sadece yorumu artan gönderilere bakılır (API sınırı için)
    medya = ig.istek(f"{ig.USER}/media", {"fields": "id,comments_count,caption", "limit": SON_GONDERI}, "GET").get("data", [])
    # profilde sabitlenen gönderiler eskise de her zaman kontrol edilsin
    son_idler = {m["id"] for m in medya}
    for sid in durum.get("sabit_gonderiler", []):
        if sid not in son_idler:
            try:
                medya.append(ig.istek(sid, {"fields": "id,comments_count,caption"}, "GET"))
            except Exception as e:
                print("Sabit gönderi okunamadı:", sid, e)
    tam_kontrol = datetime.datetime.now(TR).minute % 15 == 0  # 15 dakikada bir tüm yorumlara bak
    degisen = [m for m in medya if m.get("comments_count", 0) and
               (tam_kontrol or m.get("comments_count", 0) != sayilar.get(m["id"], -1))]
    for m in medya:
        sayilar[m["id"]] = m.get("comments_count", 0)
    if not degisen:
        return print("Yeni yorum yok")
    hesap = durum.get("hesap") or ig.istek(ig.USER, {"fields": "username"}, "GET").get("username", "")
    durum["hesap"] = hesap
    yeni = 0
    for m in degisen:
        sayilar[m["id"]] = m.get("comments_count", 0)
        ham, sonraki = [], None
        for _ in range(6):  # 50'şerli sayfalar: en fazla 300 yorum
            prm = {"fields": "id,text,username,timestamp,replies{id,text,username,timestamp}", "limit": 50}
            if sonraki:
                prm["after"] = sonraki
            cvp = ig.istek(f"{m['id']}/comments", prm, "GET")
            ham += cvp.get("data", [])
            sonraki = (cvp.get("paging") or {}).get("cursors", {}).get("after") if (cvp.get("paging") or {}).get("next") else None
            if not sonraki:
                break
        yorumlar = []
        sinir = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=12)).strftime("%Y-%m-%dT%H:%M:%S")
        for y in ham:
            yorumlar.append(dict(y, ust=y["id"]))
            for r in (y.get("replies") or {}).get("data", []):
                if r.get("timestamp", "") >= sinir:  # eski yanıtlara toplu cevap yağmasın
                    yorumlar.append(dict(r, ust=y["id"]))  # yanıta cevap, ana yorumun altına yazılır
        print(f"Gönderi {m['id']}: {len(ham)} yorum, {len(yorumlar) - len(ham)} yeni yanıt")
        baglam = baglam_coz(m.get("caption", ""))
        # Çift cevap koruması: bu yorum dizisinde hesabımızın o kişiye yazdığı cevaplar (zaman damgasıyla)
        bizim = {}
        for y0 in ham:
            for r in (y0.get("replies") or {}).get("data", []):
                if r.get("username") == hesap:
                    mm = re.match(r"@([\w.]+)", r.get("text", ""))
                    if mm:
                        bizim.setdefault((y0["id"], mm.group(1)), []).append(r.get("timestamp", ""))
        for y in yorumlar:
            yanit = y["id"] != y["ust"]
            kume = yanitlar if yanit else cevaplanan
            if y["id"] in kume or y.get("username") == hesap:
                continue
            if any(ts >= y.get("timestamp", "") for ts in bizim.get((y["ust"], y.get("username")), [])):
                kume.add(y["id"])
                print("Zaten cevaplanmış, atlandı:", y.get("username"))
                continue
            metin_y = y.get("text", "")
            bek = durum.setdefault("belirsiz_bekleyen", {}).get(y.get("username", ""))
            if bek and illeri_bul(metin_y) and set(illeri_bul(metin_y)) & set(bek["iller"]) and not any(
                    b[0] != bek["ilce"] for b in [(x.split(" (")[0],) for x, _ in hedefleri_bul(metin_y) if " (" in x]):
                y = dict(y, text=f"{metin_y} {bek['ilce']}")  # "Çorum" cevabı -> "Çorum Bayat"
                durum["belirsiz_bekleyen"].pop(y.get("username", ""), None)
            try:
                if "OKULLAR TATİL" in (m.get("caption") or "").upper().replace("I", "I") or "OKULLAR TATIL" in sade(m.get("caption") or "").upper():
                    metin = okul_cevap(y.get("text", ""), y.get("username", ""), m.get("caption", ""))  # tatil haberi altında
                else:
                    metin = None
                okul_haberi = bool(metin)
                metin = metin or cevap_metni(y.get("text", ""), y.get("username", ""), baglam)
            except Exception as e:  # işaretlenmez: sonraki turda tekrar denenir
                print("Tahmin alınamadı:", e)
                continue
            if metin and not okul_haberi and okul_notu(y.get("text", "")):  # "okullar tatil olur mu?" -> tahmine valilik notu
                metin = metin.replace("\n\nKaynak: Meteoroloji Genel Müdürlüğü", "") + okul_notu(y.get("text", "")) + "\n\nKaynak: Meteoroloji Genel Müdürlüğü"
            elif not metin and not yanit and OKUL_SORU.search(y.get("text", "")):
                metin = (f"@{y.get('username', '')}\n🏫 Okulların tatil kararını valilik verir, biz tahmin yürütemeyiz. "
                         "Karar genelde bir akşam önce valiliğin sitesinden ve sosyal medya hesaplarından duyurulur; "
                         "açıklanınca sayfamızda da paylaşıyoruz.\n📍 İlini ya da ilçeni yazarsan kar tahminini hemen gönderelim!")
            if not metin:
                hedefleri_bul(y.get("text", ""))
                if SON_BELIRSIZ:
                    metin = belirsiz_sorusu(y.get("username", ""))
                    ilce, iller_b = next(iter(SON_BELIRSIZ.items()))
                    durum.setdefault("belirsiz_bekleyen", {})[y.get("username", "")] = {"ilce": ilce, "iller": iller_b}
            if not metin and not yanit and soru_mu(y.get("text", "")):
                metin = (f"@{y.get('username', '')}\n📍 Hangi il ya da ilçe için sormuştun? Yoruma yazman yeterli, "
                         f"Meteoroloji Genel Müdürlüğü tahminini hemen gönderelim 🙂\n(Örnek: \"Sivas yarın\", \"Kadıköy\", \"Erzurum cumartesi\")")
            if not metin:
                kume.add(y["id"])
                if yanit:
                    print("Yanıtta yer bulunamadı:", y.get("username"), "|", y.get("text", "")[:80])
                continue
            try:
                ig.istek(f"{y['ust']}/replies", {"message": metin[:2000]})
            except Exception as e:  # işaretlenmez: sonraki turda tekrar denenir
                print("Cevap gönderilemedi:", e)
                continue
            kume.add(y["id"])
            print("Cevaplandı:", y.get("username"), "|", y.get("text", "")[:60], "->", metin[:90])
            yeni += 1
            if yeni >= TUR_BASINA_EN_FAZLA:
                break
        if yeni >= TUR_BASINA_EN_FAZLA:  # sınır çalışma başına
            break
    durum["yorum_sayilari"] = {k: v for k, v in sayilar.items() if k in {m["id"] for m in medya}}
    durum["cevaplanan_yorumlar"] = list(cevaplanan)[-5000:]
    durum["cevaplanan_yanitlar"] = list(yanitlar)[-3000:]
    json.dump(durum, open(DURUM, "w", encoding="utf-8"), ensure_ascii=False)
    print(yeni, "yoruma cevap verildi")


if __name__ == "__main__":
    main()
