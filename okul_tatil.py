"""
Kar tatili: valiliklerin "eğitime ara verildi / okullar tatil" duyurularını haber akışlarından toplar,
kesinleşen illeri "YARIN X İLDE OKULLAR TATİL!" kartı (haber + il listesi sayfası) olarak paylaşıma hazırlar.

- Sadece kesin ifadeler sayılır ("tatil edildi", "ara verildi", "okullar tatil" ...); "tatil mi?", "olacak mı",
  "tatil değil" gibi soru/olumsuz başlıklar sayılmaz.
- Hangi gün: metinde "yarın"/"bugün"/tarih varsa ona göre; yoksa 14:00'ten sonraki haber ertesi gün sayılır.
- Aynı gün için: ilk kart hemen; yeni iller eklendikçe güncel kart (en fazla 3 paylaşım, en az 3 yeni il ya da 2 saat).
  python okul_tatil.py --cikti yayin/okul [--demo]
"""
import argparse, datetime, json, os, re, urllib.parse

from uyari_bot import PLAKA, http_get
import ulke_bot as ub
import valilik_metin
import claude_teyit

TR = datetime.timezone(datetime.timedelta(hours=3))
DURUM = "okul_durum.json"
AYLAR = ["", "ocak", "şubat", "mart", "nisan", "mayıs", "haziran", "temmuz", "ağustos", "eylül", "ekim", "kasım", "aralık"]
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]

# YALNIZCA büyük ulusal haber kuruluşları sayılır; küçük yerel siteler (yanlış/eski haber riski) dikkate alınmaz
GUVENILIR = ("anadolu ajansı", "aa.com.tr", "ntv", "habertürk", "haberturk", "cnn türk", "cnnturk", "hürriyet", "hurriyet",
             "milliyet", "sabah", "sözcü", "sozcu", "cumhuriyet", "trt haber", "trthaber", "yeni şafak", "yenisafak", "milli gazete",
             "posta", "dha", "demirören", "i̇ha", "iha", "ihlas haber ajansı", "i̇hlas haber ajansı", "ihlas", "türkiye gazetesi", "turkiyegazetesi", "a haber", "ahaber", "haber global",
             "haberglobal", "t24", "birgün", "karar", "ensonhaber", "en son haber", "gazete duvar", "bbc", "euronews", "dünya",
             "ekonomim", "star gazete", "takvim", "yeni akit", "tgrt", "show tv", "kanal d", "atv", "fanatik", "mynet", "internet haber")
GUVENILIR_ALAN = ("aa.com.tr", "ntv.com.tr", "haberturk.com", "cnnturk.com", "hurriyet.com.tr", "milliyet.com.tr", "sabah.com.tr",
                  "sozcu.com.tr", "cumhuriyet.com.tr", "trthaber.com", "yenisafak.com", "milligazete.com.tr", "posta.com.tr",
                  "dha.com.tr", "iha.com.tr", "turkiyegazetesi.com.tr", "ahaber.com.tr", "haberglobal.com.tr", "t24.com.tr",
                  "birgun.net", "karar.com", "ensonhaber.com", "gazeteduvar.com.tr", "bbc.com", "euronews.com", "ekonomim.com",
                  "star.com.tr", "takvim.com.tr", "yeniakit.com.tr", "atv.com.tr", "mynet.com", "internethaber.com", "gov.tr")


def guvenilir_site(ad):
    t = ad.replace("İ", "i").replace("I", "ı").lower().strip()
    return any(re.search(rf"(?<![a-zçğıöşü]){re.escape(k)}(?![a-zçğıöşü])", t) for k in GUVENILIR)


ARAMALAR = ["okullar tatil edildi", "eğitime ara verildi kar", "okullar tatil kar valilik", "yarın okullar tatil",
            "ilçesinde eğitime ara verildi", "ilçelerinde okullar tatil", "valilik eğitime 1 gün ara"]
# Büyük ulusal kaynaklar ayrıca site site aranır: valilik açıklamalarını aynen aktarıyorlar, genel aramada geri planda kalabiliyorlar.
BUYUK_SITELER = ["aa.com.tr", "trthaber.com", "ntv.com.tr", "haberturk.com", "milliyet.com.tr", "sozcu.com.tr",
                 "yenisafak.com", "hurriyet.com.tr", "cnnturk.com", "sabah.com.tr", "iha.com.tr", "dha.com.tr"]
ARAMALAR += [f"(okullar tatil OR \"eğitime ara verildi\") site:{s}" for s in BUYUK_SITELER]
KAYNAKLAR = [("Google Haberler", "https://news.google.com/rss/search?q=" + urllib.parse.quote(q + " when:1d") + "&hl=tr&gl=TR&ceid=TR:tr")
             for q in ARAMALAR] + [
    ("AA", "https://www.aa.com.tr/tr/rss/default?cat=guncel"),
    ("NTV", "https://www.ntv.com.tr/turkiye.rss"),
    ("Habertürk", "https://www.haberturk.com/rss/kategori/gundem.xml"),
]
KESIN = re.compile(r"(okul\w*|eğitim\w*|eğitim-öğretim\w*|ders\w*)[^.?!]{0,60}?(tatil edil\w*|ara veril\w*|tatil oldu|tatil ilan|"
                   r"yapılmayacak|iptal edil\w*)|okullar(da)? (\d+ gün )?tatil(?! mi)(?! m[ıi]\b)|kar tatili", re.I)
SORU_OLUMSUZ = re.compile(r"\bm[iıuü]\s*\?|\bm[iıuü]\b|olacak m|var m[ıi]|tatil değil|tatil yok|edilmedi|verilmedi|"
                          r"açıklama bekleniyor|merak ediliyor|son dakika mı", re.I)
# bir cümlede birden çok il varsa: ili geçen bölümde bu ifadeler varsa o il SAYILMAZ ("Kofçaz'da tatil, İstanbul'da karar yok")
BOLUM_OLUMSUZ = re.compile(r"karar yok|karar çıkmadı|açıklanmadı|bulunmuyor|tatil değil|tatil yok|okullar açık|eğitim devam|"
                           r"normal|bekleniyor|merak|\bm[iıuü]\b|\?", re.I)


def il_bul(metin):
    t = metin.replace("İ", "i").replace("I", "ı").lower()
    bulunan = []
    for il in PLAKA[1:]:
        k = il.replace("İ", "i").replace("I", "ı").lower()
        if re.search(rf"(?<![a-zçğıöşü]){re.escape(k)}(?=['’ ,.:;\-/]|da\b|de\b|ta\b|te\b|$|ın|in|un|ün|nın|nin|yı|yi)", t):
            bulunan.append(il)
    return bulunan


def ilceleri_bul(metin, il):
    """Başlıkta geçen, o ile ait ilçe adları (ör. "Kırklareli'nin Demirköy ve Vize ilçelerinde" -> [Demirköy, Vize])."""
    try:
        ilceler = json.load(open("ilceler.json", encoding="utf-8")).get(il, {})
    except Exception:
        return []
    t = metin.replace("İ", "i").replace("I", "ı").lower()
    bulunan = []
    for ilce in ilceler:
        k = ilce.replace("İ", "i").replace("I", "ı").lower()
        if k in ("merkez", il.replace("İ", "i").replace("I", "ı").lower()):
            continue
        # ay adıyla aynı ilçeler (Iğdır'ın "Aralık"ı): "8 Aralık" gibi tarih ifadeleri ilçe sayılmaz
        ay = r"(?<!\d )(?<!\d)" if k in AYLAR else ""
        m = re.search(rf"{ay}(?<![a-zçğıöşü]){re.escape(k)}(?=['’ ,.:;\-/]|da\b|de\b|ta\b|te\b|$|ve\b)", t)
        if m:
            bulunan.append((m.start(), ilce))
    return [x for _, x in sorted(bulunan)]


def ilceler_haberden(il, gun, simdi):
    """Başlıkta ilçe adı yoksa ("Konya'da 20 ilçede okullar tatil"): Bing Haberler'deki haberlerin metninden,
    hedef günün tarihini ya da yarın/bugün içeren ve karar bildiren paragraflardaki ilçe adları."""
    import html as _h
    gun_y = f"{gun.day} {AYLAR[gun.month]}"
    zaman = "yarın" if gun > simdi.date() else "bugün"
    q = urllib.parse.quote(f"{il} ilçelerinde okullar tatil {gun_y}")
    try:
        xml = http_get(f"https://www.bing.com/news/search?q={q}&format=rss&setlang=tr")
    except Exception as e:
        print("Bing alınamadı:", e)
        return []
    linkler = []
    for o in re.findall(r"<item\b[^>]*>(.*?)</item>", xml, re.S | re.I)[:8]:
        l = _etiket(o, "link")
        u = urllib.parse.parse_qs(urllib.parse.urlparse(l).query).get("url", [l])[0]
        if any(x in urllib.parse.urlparse(u).netloc for x in GUVENILIR_ALAN):
            linkler.append(u)
    sayac = {}
    for u in linkler[:6]:
        try:
            s = http_get(u)
        except Exception:
            continue
        s = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", s)
        for p in re.findall(r"(?is)<(?:p|li|h2|h3|strong)\b[^>]*>(.*?)</(?:p|li|h2|h3|strong)>", s):
            p = _h.unescape(re.sub(r"<[^>]+>", " ", p))
            pl = p.lower()
            if not re.search(r"ara veril|tatil edil", pl) or "taşımalı" in pl:
                continue
            # YALNIZCA hedef günün açıkça yazıldığı paragraflar ("7 Aralık"); tarihsiz paragraf eski günün kararı olabilir
            diger_tarih = re.search(r"\b\d{1,2}\s+(" + "|".join(AYLAR[1:]) + r")\b", pl)
            if gun_y not in pl and not (zaman in pl and not diger_tarih):
                continue
            if diger_tarih and gun_y not in pl:
                continue
            if re.search(r"edilmedi|yapılmadı|yapılmamıştır|bekleniyor|beklen|\bmı\b|\bmi\b|kısmi|kısmen|mahalle", pl):
                continue  # olumsuz / belirsiz / kısmi (yalnızca bazı mahalleler) ifadeler ilçeyi tam tatil saymaz
            for x in ilceleri_bul(p, il):
                sayac[x] = sayac.get(x, 0) + 1
    # en az 2 haberde/paragrafta geçen ilçeler (tek kaynaklı yanlışa karşı); sıra korunur
    return [x for x, n in sayac.items() if n >= 2]


def etiket(il, kapsam):
    """Listede görünecek ad: ilin tamamı tatilse sadece il, değilse il (ilçeler)."""
    k = kapsam.get(il) or {"tum": True}
    if k.get("tasimali"):  # okullar açık, sadece taşımalı öğrenciler tatil
        return f"{il} (yalnızca taşımalı eğitim)"
    if k.get("tum"):
        return il
    return f"{il} ({', '.join(k['ilceler'])})" if k.get("ilceler") else f"{il} (bazı ilçeler)"


def ilce_il(metin):
    """Başlıkta il yok ama ilçe varsa (ör. "Kofçaz'da eğitime ara verildi") o ilçenin ili."""
    try:
        ilceler = json.load(open("ilceler.json", encoding="utf-8"))
    except Exception:
        return []
    t = metin.replace("İ", "i").replace("I", "ı").lower()
    sonuc = []
    for il, d in ilceler.items():
        for ilce in d:
            k = ilce.replace("İ", "i").replace("I", "ı").lower()
            if len(k) >= 4 and k != "merkez" and re.search(rf"(?<![a-zçğıöşü]){re.escape(k)}(?=['’ ,.:;\-/]|da\b|de\b|ta\b|te\b|$)", t):
                sonuc.append(il)
    return sorted(set(sonuc)) if len(set(sonuc)) == 1 else []  # belirsizse (aynı ad iki ilde) sayma


def hedef_gun(metin, yayin, saatle=False):
    """Tatilin hangi gün olduğu (date) ya da None."""
    t = metin.replace("I", "ı").replace("İ", "i").lower()
    m = re.search(r"(\d{1,2})\s+(" + "|".join(AYLAR[1:]) + r")", t)
    if m:
        try:
            return datetime.date(yayin.year, AYLAR.index(m.group(2)), int(m.group(1)))
        except ValueError:
            pass
    if "yarın" in t:
        return yayin.date() + datetime.timedelta(days=1)
    if "bugün" in t:
        return yayin.date()
    if saatle:  # tarihsiz başlık: akşam (18+) çıktıysa ertesi gün, sabah (10 öncesi) çıktıysa o gün; arası belirsiz
        if yayin.hour >= 18:
            return yayin.date() + datetime.timedelta(days=1)
        if yayin.hour < 10:
            return yayin.date()
    return None  # tarihsiz başlık hangi güne ait belli değil: kullanılmaz (Konya 2 Aralık haberi 3 Aralık sanılmıştı)


def _etiket(xml, ad):
    m = re.search(rf"<{ad}[^>]*>(.*?)</{ad}>", xml, re.S | re.I)
    if not m:
        return ""
    v = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", m.group(1), flags=re.S)
    return re.sub(r"<[^>]+>", " ", v).replace("&amp;", "&").replace("&#39;", "'").replace("&quot;", '"').strip()


def duyurular(simdi):
    """{tarih: {il: kaynak}} — son 18 saatteki kesin tatil duyuruları."""
    import email.utils
    sonuc = {}
    import time
    for kaynak, url in KAYNAKLAR:
        if kaynak == "Google Haberler":
            time.sleep(1.2)  # art arda ~20 arama: Google 429 (Too Many Requests) veriyordu
        try:
            try:
                xml = http_get(url)
            except Exception as e:
                if "429" not in str(e):
                    raise
                time.sleep(8)
                xml = http_get(url)
        except Exception as e:
            print(f"{kaynak} alınamadı: {e}")
            continue
        for o in re.findall(r"<item\b[^>]*>(.*?)</item>", xml, re.S | re.I):
            baslik = _etiket(o, "title")
            ozet = _etiket(o, "description")[:300]
            try:
                yayin = email.utils.parsedate_to_datetime(_etiket(o, "pubDate")).astimezone(TR)
            except Exception:
                continue
            if simdi - yayin > datetime.timedelta(hours=18):
                continue
            metin = f"{baslik}. {ozet}"
            if not KESIN.search(baslik) or SORU_OLUMSUZ.search(baslik):
                continue  # başlık kesin değilse (soru, olumsuz, tahmin) sayma
            # il SADECE başlıktan: Google Haberler açıklaması başka haberlerin başlıklarını da içeriyor (yanlış il çıkıyordu)
            baslik_temiz = re.sub(r"\s+-\s+[^-]+$", "", baslik) if kaynak == "Google Haberler" else baslik
            iller = il_bul(baslik_temiz) or ilce_il(baslik_temiz)
            gun = hedef_gun(baslik_temiz if kaynak == "Google Haberler" else metin, yayin, saatle=(kaynak == "Google Haberler"))
            if not iller or gun not in (simdi.date(), simdi.date() + datetime.timedelta(days=1)):
                continue
            if kaynak == "Google Haberler":
                site_ad = baslik.rsplit(" - ", 1)[1] if " - " in baslik else ""
                if not guvenilir_site(site_ad):
                    print("Yerel/bilinmeyen site, sayılmadı:", site_ad, "|", baslik_temiz[:70])
                    continue
            kay = re.sub(r"\s+-\s+[^-]+$", "", baslik) if kaynak == "Google Haberler" else baslik
            link = _etiket(o, "link").strip()
            bolumler = re.split(r",|;|\bama\b|\bfakat\b|\bancak\b|\bise\b|\s[-–]\s", baslik_temiz)
            for il in iller:
                ilk = il.replace("İ", "i").replace("I", "ı").lower()
                bolum = next((b for b in bolumler if ilk in b.replace("İ", "i").replace("I", "ı").lower()), baslik_temiz)
                if BOLUM_OLUMSUZ.search(bolum):
                    print("Olumsuz bölüm, sayılmadı:", il, "|", baslik_temiz)
                    continue
                ilc = ilceleri_bul(baslik_temiz, il)
                if not ilc and re.search(r"(il|kent)\s+merkez|merkezde|merkezindeki", bolum, re.I) and not re.search(r"tüm ilçe", bolum, re.I):
                    ilc = ["Merkez"]  # sadece il merkezi: "il geneli" sayılmaz
                tum = not ilc and not re.search(r"ilçe", baslik_temiz, re.I)  # ilçe adı/ilçe kelimesi yoksa ilin tamamı
                k = sonuc.setdefault(gun.isoformat(), {}).setdefault(il, {"kaynak": f"{kaynak}: {kay[:90]}", "tum": False,
                                                                          "ilceler": []})
                k["tum"] = k["tum"] or tum
                # "il genelinde" açıkça yazıyorsa kesin; yazmıyorsa belirsiz (haberler taşımalı/ilçe tatilini de "X'de okullar tatil" diye verebiliyor)
                acik = bool(re.search(r"il genel|kent genel|tüm il\b|ilin tamamı|il merkezi ve tüm ilçe|tüm ilçelerinde", bolum, re.I))
                k["tum_acik"] = k.get("tum_acik", False) or (acik and not ilc and "taşımalı" not in bolum.lower())
                k["kaynak_say"] = k.get("kaynak_say", 0) + 1
                site = baslik.rsplit(" - ", 1)[1].strip() if kaynak == "Google Haberler" and " - " in baslik else kaynak
                k.setdefault("siteler", [])
                if site not in k["siteler"]:
                    k["siteler"].append(site)
                k["ilceler"] += [x for x in ilc if x not in k["ilceler"]]
                if link and "news.google" not in link and link not in k.setdefault("linkler", []):
                    k["linkler"].append(link)
                # bu haber yalnızca taşımalı eğitimi mi durduruyor? (tüm okullar / yüz yüze eğitim geçmiyorsa)
                bl = bolum.lower()
                if "taşımalı" in bl and not re.search(r"tüm (eğitim|okul)|yüz yüze", bl):
                    k["tasimali_kaynak"] = True
                elif k["tum_acik"] or ilc or re.search(r"tüm (eğitim|okul)", bl):  # sadece açık ifadeler "tam tatil" sayılır
                    k["tam_kaynak"] = True
                sy = re.search(r"(\d+)\s*ilçe", bolum)
                if sy:
                    k["ilce_sayi"] = max(k.get("ilce_sayi", 0), int(sy.group(1)))
                k.setdefault("notlar", [])
                k["notlar"] += [n for n in karar_notlari(f"{bolum} {baslik_temiz}") if n not in k["notlar"]]
    return sonuc


def karar_notlari(metin):
    """Başlıktan kararın türü: taşımalı, yarım gün, süre, uzaktan eğitim, idari izin."""
    m = metin.replace("İ", "i").replace("I", "ı").lower()
    n = []
    if "taşımalı" in m:
        n.append("tasimali")
    if re.search(r"yarım gün|öğleden sonra", m):
        n.append("yarim")
    g = re.search(r"\b(\d|bir|iki|üç)\s*gün", m)
    if g:
        n.append("gun:" + {"bir": "1", "iki": "2", "üç": "3"}.get(g.group(1), g.group(1)))
    if "uzaktan" in m:
        n.append("uzaktan")
    if "idari izin" in m:
        n.append("izin")
    return n


def karar_metni(il, ks, tarih_yazi):
    """Valilik kararının kendi cümlemizle özeti (haber metni kopyalanmaz)."""
    notlar = ks.get("notlar", [])
    ilc = sorted(ks.get("ilceler", []), key=ub.tr_sira)
    if ilc and not ks.get("tum"):
        yer = (", ".join(ilc[:-1]) + " ve " + ilc[-1] if len(ilc) > 1 else ilc[0]) + (" ilçelerinde" if len(ilc) > 1 else " ilçesinde")
    elif ks.get("tum_acik") or (ks.get("elle") and ks.get("tum")):
        yer = "il genelinde"
    elif ks.get("tum"):
        yer = "valilik kararıyla"
    else:
        yer = "bazı ilçelerde"
    gun = next((x[4:] for x in notlar if x.startswith("gun:")), None)
    ne = "yalnızca taşımalı eğitime" if ks.get("tasimali") else "öğleden sonraki derslere" if "yarim" in notlar else "eğitime"
    c = f"{tarih_yazi}: {yer} {gun + ' gün ' if gun and gun != '1' else ''}{ne} ara verildi."
    if "uzaktan" in notlar:
        c += " Dersler uzaktan eğitimle sürecek."
    if "izin" in notlar:
        c += " Kamu personeli için idari izin kararı da açıklandı."
    return c


def sirala(iller):
    return sorted(iller, key=ub.tr_sira)


NUFUS = ("İstanbul Ankara İzmir Bursa Antalya Konya Adana Şanlıurfa Gaziantep Kocaeli Mersin Diyarbakır Hatay Manisa Kayseri "
         "Samsun Balıkesir Tekirdağ Aydın Van Sakarya Denizli Muğla Eskişehir Mardin Trabzon Kahramanmaraş Malatya Erzurum "
         "Sivas Ordu Batman Afyonkarahisar Elazığ Tokat Zonguldak Kütahya Çorum Şırnak Osmaniye Çanakkale Ağrı Giresun Isparta "
         "Aksaray Yozgat Edirne Düzce Muş Kastamonu Uşak Kırklareli Niğde Bitlis Rize Amasya Siirt Nevşehir Bolu Kırşehir "
         "Hakkari Kars Bingöl Burdur Karaman Karabük Kırıkkale Yalova Erzincan Bilecik Sinop Iğdır Bartın Çankırı Artvin "
         "Gümüşhane Kilis Ardahan Tunceli Bayburt").split()


def etiketler(iller):
    """#okullartatil #kartatili + en kalabalık (en çok aranan) en fazla 4 ilin etiketi: #İstanbulokultatil"""
    tam = [x.split(" (")[0] for x in iller if "taşımalı" not in x] or [x.split(" (")[0] for x in iller]
    tam = sorted(set(tam), key=lambda i: NUFUS.index(i) if i in NUFUS else 99)[:4]
    return "#okullartatil #kartatili " + " ".join(f"#{i}okultatil" for i in tam)


def tamlayan(il):
    """Konya'nın, Kırklareli'nin, Sivas'ın, Ordu'nun, Tokat'ın, Muş'un, Gümüşhane'nin"""
    son = next(c for c in reversed(il.lower()) if c in "aeıioöuü")
    u = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}[son]
    return ("'n" if il[-1].lower() in "aeıioöuü" else "'") + u + "n"


def ilk5(etiket_):
    """'Konya (A, B, C, D, E, F, G)' -> 'A, B, C, D, E ve 2 ilçesinde daha' / 'A ve B ilçelerinde'."""
    ilc = etiket_.split(" (")[1].rstrip(")").split(", ")
    if len(ilc) > 5:
        return ", ".join(ilc[:5]) + f" ilçeleri ile {len(ilc) - 5} ilçesinde daha"
    if len(ilc) == 1:
        return f"{ilc[0]} ilçesinde"
    return ", ".join(ilc[:-1]) + f" ve {ilc[-1]} ilçelerinde"


def _ilceler(x):
    """'Konya (A, B)' -> {'A', 'B'}; il geneli / taşımalı / 'bazı ilçeler' için None."""
    if " (" not in x or "taşımalı" in x or "bazı ilçeler" in x:
        return None
    return set(x.split(" (", 1)[1].rstrip(")").split(", "))


def fark(tum, once):
    """Daha önce paylaşılan illeri tekrar yazmamak için: yalnızca yeni il, yeni ilçe ya da il geneli olan kalır."""
    eski = {}
    for x in once:
        eski.setdefault(x.split(" (")[0], x)
    out = []
    for x in tum:
        if x in once:
            continue
        il = x.split(" (")[0]
        e = eski.get(il)
        if e is None:
            out.append(x)
            continue
        yeni_ilc, eski_ilc = _ilceler(x), _ilceler(e)
        if yeni_ilc is None or eski_ilc is None:  # tamamı oldu ya da durumu değişti: il bilgisinin tamamını yaz
            out.append(il if " (" not in x else x)
        else:
            ek = yeni_ilc - eski_ilc
            if ek:
                out.append(f"{il} ({', '.join(sorted(ek, key=ub.tr_sira))})")
    return out


def etiket_gosterim(x, ilce_ac=False):
    """Ana kartta görünen ad: 'Düzce (il geneli)', 'Konya (bazı ilçeler)', 'Sakarya (yalnızca taşımalı eğitim)'.
    İlçe adları yalnızca ilçe_ac (hepsi ana karta sığıyorsa) doğruysa yazılır; yoksa ilçeler sonraki sayfada kalır."""
    il = x.split(" (")[0]
    if "taşımalı" in x:
        return f"{il} (yalnızca taşımalı eğitim)"
    if " (" not in x:
        return f"{il} (il\u00a0geneli)"
    if ilce_ac and "bazı ilçeler" not in x:
        return x
    return f"{il} (bazı ilçeler)"


def _bir(liste):
    return liste[0] if len(liste) == 1 else ", ".join(liste[:-1]) + " ve " + liste[-1]


def anons_metni(iller, tarih_yazi):
    """İlk kartta yazanların aynısı, sesli okunur: il merkezleri (il geneli / bazı ilçeler / taşımalı). İlçe adları okunmaz."""
    tam, kismi, tas = [], [], []
    for x in iller:
        il = x.split(" (")[0]
        (tas if "taşımalı" in x else kismi if " (" in x else tam).append(il)
    parca = [f"{tarih_yazi}, okullar tatil!"]
    if tam:
        parca.append(f"{_bir(tam)} il genelinde tatil.")
    if kismi:
        parca.append(f"{_bir(kismi)} bazı ilçelerinde tatil.")
    if tas:
        parca.append(f"{_bir(tas)} okullar açık, yalnızca taşımalı eğitime ara verildi.")
    return " ".join(parca)


def kart_bilgisi(gun, iller, simdi):
    ad = "Bugün" if gun == simdi.date() else "Yarın"
    tas = [x for x in iller if "taşımalı" in x]
    n = len(iller) - len(tas)  # okulların gerçekten tatil olduğu il sayısı
    kismi = any("(" in x and "taşımalı" not in x for x in iller)
    tarih_yazi = f"{gun.day} {AYLAR[gun.month].capitalize()} {GUNLER[gun.weekday()]}"
    paragraf = ((f"Valilik açıklamalarına göre {ad.lower()} ({tarih_yazi}) {n} ilde eğitime ara verildi"
                 + ((" (yalnızca belirli ilçelerde)" if n == 1 else " (bazılarında yalnızca belirli ilçelerde)") if kismi else "")
                 + (f"; {len(tas)} ilde ise okullar açık, yalnızca taşımalı eğitime ara verildi. " if tas else ". "))
                if n else
                f"Valilik açıklamalarına göre {ad.lower()} ({tarih_yazi}) {len(tas)} ilde yalnızca taşımalı eğitime ara verildi; okullar açık. ")

    if False:  # ilk kartta il/ilçe adı yazılmaz (kullanıcı isteği): sadece kaç ilde tatil olduğu; liste 2. sayfada
        parca = []
        for x in iller:
            il = x.split(" (")[0]
            ek = tamlayan(il)
            if "taşımalı" in x:
                parca.append(f"{il}'{'de' if il[-1] not in 'çfhkpsşt' else 'te'} okullar açık, yalnızca taşımalı eğitime ara verildi")
            elif "(" in x and "bazı" not in x:
                parca.append(f"{il}{ek} {ilk5(x)} okullar tatil")
            elif "(" in x:
                parca.append(f"{il}{ek} bazı ilçelerinde okullar tatil")
            else:
                parca.append(f"{il} il genelinde okullar tatil")
        paragraf = f"Valilik ve kaymakamlık açıklamalarına göre {ad.lower()} ({tarih_yazi}) " + "; ".join(parca) + "."

    ekstra = {}
    if n == 1 and kismi and not tas:  # tek il, bazı ilçeler: ilk kartta ilçe adı yok (merak), ilçeler 2. sayfada
        il = iller[0].split(" (")[0]
        ilc = iller[0].split(" (")[1].rstrip(")").split(", ") if "bazı" not in iller[0] else []
        ekstra = dict(ipucu="İller ve ilçeler sonraki sayfada »",
                      liste=sorted(ilc, key=ub.tr_sira) or [iller[0]], liste_baslik="TATİL OLAN İLÇELER", liste_alt_baslik=f"{tarih_yazi} · {il}")
    else:  # ilk kart: sadece il sayısı, iller ve ilçeler 2. sayfada
        ekstra = dict(ipucu="İller ve ilçeler sonraki sayfada »")
    tarih_buyuk = f"{gun.day} {AYLAR[gun.month].upper().replace('I', 'I')} {GUNLER[gun.weekday()].upper()}"
    sayi_yazi = f"{n} İLDE OKULLAR TATİL!" if not kismi else "OKULLAR TATİL!"
    ilce_say = sum(len(_ilceler(x) or ()) for x in iller)
    gosterim = [etiket_gosterim(x, ilce_say <= 6) for x in iller]  # ilçeler ana karta sığarsa oraya, yoksa 2. sayfaya
    caption = (f"🏫❄️ {tarih_buyuk} ({ad.upper()}): {sayi_yazi}\n\n{paragraf}\n\n📍 {', '.join(gosterim)}\n\n"
               "Liste yeni duyurular geldikçe güncellenir. İlinin hava tahmini için yorumlara ilini yaz!\n\n"
               "Kaynak: Valilik açıklamaları (haber siteleri)\n\n" + etiketler(iller))
    baslik = "OKULLAR TATİL!" if n else "TAŞIMALI EĞİTİME ARA!"
    if not n:
        caption = caption.replace(sayi_yazi, f"{len(tas)} İLDE TAŞIMALI EĞİTİME ARA!")
    o = dict(tur="KAR", sahne="karli", foto="karli", tarih=gun, iller=iller, il_satir=[], tema="renkli", baslik=baslik,
             alt_baslik=tarih_yazi if kismi else f"{tarih_yazi} · {n or len(tas)} ilde", paragraf=paragraf, caption=caption,
             kaynak="Kaynak: Valilik / kaymakamlık açıklamaları")
    if ekstra.pop("baslik_ozel", None):
        o["alt_baslik"] = tarih_yazi  # il adı üstte yok: açıklamada ve 2. kartta
    o.update(ekstra)
    return o


ILK_SAYFA_IL = 5   # ilk sayfada gösterilecek en fazla il sayısı; kalanlar 'diğer iller' sayfasında, tamamı sonraki sayfada


def il_onceligi(iller):
    """İlk sayfaya girecek iller: Sivas (kendi sayfamız) önde, sonra nüfusa göre en kalabalık iller."""
    def anahtar(x):
        il = x.split(" (")[0]
        return (0 if il == "Sivas" else 1, NUFUS.index(il) if il in NUFUS else 99)
    return sorted(iller, key=anahtar)


def il_pill(x):
    il = x.split(" (")[0]
    if "taşımalı" in x:
        return il, "taşımalı"
    if " (" not in x:
        return il, ""
    if "bazı" in x:
        return il, "bazı ilçeler"
    n = len(x.split(" (")[1].rstrip(")").split(", "))
    return il, f"{n} ilçe"


def kurumsal_okul(o, g, h, simdi):
    """İlk sayfa: kurumsal (valilik duyurusu tarzı) kart – 4:5 gönderi (g) ve 9:16 hikâye/Reels (h)."""
    import kurumsal_kart
    gun = o["tarih"]
    p1 = o["paragraf"].replace("*", "").strip()
    for desen in (r"\d+ ilde", r"eğitime ara verildi", r"taşımalı eğitime ara verildi", r"okullar açık",
                  r"(bazılarında )?yalnızca belirli ilçelerde", r"bazı ilçelerinde"):
        p1 = re.sub(desen, lambda m: f"*{m.group()}*", p1, count=1)
    p1 = p1.replace("**", "")
    liste = o.get("liste_alt_baslik", "")
    if " · " in liste and not re.search(r"\d+ ilde", o.get("alt_baslik", "")):
        baslik2 = f"{liste.split(' · ')[-1].upper()} BAZI İLÇELERİNDE"
    else:
        n = len([x for x in o["iller"] if "taşımalı" not in x])
        baslik2 = f"{n} İLDE EĞİTİME ARA" if n else "OKULLAR AÇIK"
    fark = (gun - simdi.date()).days
    rozet = (str(gun.day), AYLAR[gun.month].upper().replace("i", "İ"),
             GUNLER[gun.weekday()].upper().replace("i", "İ") + (" · YARIN" if fark == 1 else " · BUGÜN" if fark == 0 else ""))
    k = dict(baslik1=o["baslik"].rstrip("!"), baslik2=baslik2, tema="kar", tarih=rozet, kaynak="Kaynak: Valilikler",
             paragraflar=[p1, "Tatil olan il ve ilçelerin tam listesi *sonraki sayfada.* İlinin hava tahmini için "
                              "yorumlara ilini yaz, hemen cevaplayalım!"],
             ipuclari=[("okul", "Karar valilikten."), ("ev", "Tadını evde çıkar."), ("arac", "Yolda dikkatli ol."),
                       ("bilgi", "Liste sonraki sayfada.")], tohum=gun.toordinal() % 97)
    ilk = il_onceligi(o["iller"])[:ILK_SAYFA_IL]
    if len(o["iller"]) > 1 or any(" (" in x for x in o["iller"]):
        k["pillar"] = [il_pill(x) for x in ilk]
        k["paragraflar"][0] = re.sub(r" \(\*?(bazılarında )?yalnızca belirli ilçelerde\*?\)", "", k["paragraflar"][0]).replace("**", "")
        if len(o["iller"]) > ILK_SAYFA_IL:
            k["paragraflar"][1] = "Diğer iller *sonraki sayfada,* tüm liste *en sonda.*"
        else:
            k["paragraflar"][1] = "İlçelerin tam listesi *sonraki sayfada.* Hava tahmini için yorumlara ilini yaz!"
    kurumsal_kart.kart(yol=g, **k)
    kurumsal_kart.kart(yol=h, h=1920, **k)


def valilik_kararlari(simdi):
    """ÖNCE valiliklerin kendi duyuruları: 81 valiliğin .gov.tr sitesi + bilinen Instagram hesapları.
    Bulunan resmi karar, haberlerden çıkarılanın yerine geçer. {gun_s: {il: {...}}}"""
    from concurrent.futures import ThreadPoolExecutor
    iller = list(json.load(open("ilceler.json", encoding="utf-8")))

    tani = {"ig_hata": 0, "site_hata": 0, "site_hatalar": {}}

    def bak(il):
        r = None
        try:
            r = valilik_metin.instagramdan(il, simdi)
        except Exception:
            tani["ig_hata"] += 1
        if not r:
            try:
                r = valilik_metin.siteden_duyuru(il, simdi)
            except Exception as e:
                tani["site_hata"] += 1
                ad = type(e).__name__ + (f" {e.code}" if hasattr(e, "code") else "")
                tani["site_hatalar"][ad] = tani["site_hatalar"].get(ad, 0) + 1
                r = None
        return il, r

    sonuc = {}
    ig_acik = valilik_metin.TOKEN.startswith("EAA") and bool(valilik_metin.IG_ID)
    with ThreadPoolExecutor(16) as ex:
        for il, r in ex.map(bak, iller):
            if not r:
                continue
            m = r["metin"]
            gun = hedef_gun(m, simdi)  # resmi metinde tarih açıkça yazar; yazmıyorsa kullanılmaz
            if gun not in (simdi.date(), simdi.date() + datetime.timedelta(days=1)):
                continue
            ml = m.replace("I", "ı").replace("İ", "i").lower()
            tas = "taşımalı" in ml and not re.search(r"tüm (resmi ve özel )?(eğitim|okul)", ml)
            ilc = [] if re.search(r"il(imiz)? genel|tüm ilçeler", ml) else ilceleri_bul(m, il)
            print(f"Valilik kararı: {il} {gun} {'taşımalı' if tas else ''} {ilc or 'il geneli'} ({r['kaynak']})")
            sonuc.setdefault(gun.isoformat(), {})[il] = {"kaynak": "Valilik", "tum": tas or not ilc, "ilceler": [] if tas else ilc,
                                                         "elle": True, "tasimali": tas, "resmi": r}
    print(f"Valilik taraması: {len(iller)} il, Instagram {'açık' if ig_acik else 'KAPALI (token EAA değil)'}, "
          f"site hatası {tani['site_hata']} {tani['site_hatalar']}, bulunan karar {sum(len(v) for v in sonuc.values())}")
    return sonuc


def meb_kararlari(simdi):
    """İl milli eğitim müdürlüğü sitelerindeki (il.meb.gov.tr) tatil duyuruları: resmi, saatli; bazı iller yalnızca buraya koyuyor.
    Haberlerin YERİNE geçmez; yalnızca haberlerde hiç geçmeyen iller eklenir. {gun_s: {il: {...}}}"""
    import html as _h
    from concurrent.futures import ThreadPoolExecutor
    iller = list(json.load(open("ilceler.json", encoding="utf-8")))
    ay_kisa = {"Oca": 1, "Şub": 2, "Mar": 3, "Nis": 4, "May": 5, "Haz": 6, "Tem": 7, "Ağu": 8, "Eyl": 9, "Eki": 10, "Kas": 11, "Ara": 12}

    def bak(il):
        ana = f"https://{valilik_metin.slug(il)}.meb.gov.tr"
        try:
            h = http_get(ana)
        except Exception:
            return il, [], 1
        bulunan = []
        for href, yazi in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', h, re.S):
            y = re.sub(r"\s+", " ", _h.unescape(re.sub(r"<[^>]+>", " ", yazi))).strip()
            m = re.match(r"(\d{2}) (\w{3}) (\d{4}) (\d{2}):(\d{2})", y)
            if not m or not re.search(r"ara veril|tatil edil", y, re.I) or m.group(2) not in ay_kisa:
                continue
            yayin = datetime.datetime(int(m.group(3)), ay_kisa[m.group(2)], int(m.group(1)), int(m.group(4)), int(m.group(5)), tzinfo=TR)
            if not (datetime.timedelta(0) <= simdi - yayin <= datetime.timedelta(hours=18)):
                continue
            url = urllib.parse.urljoin(ana, href)
            try:
                g = http_get(url)
            except Exception:
                continue
            g = re.sub(r"(?is)<(script|style|nav|header|footer)\b.*?</\1>", " ", g)
            metin = re.sub(r"\s+", " ", _h.unescape(re.sub(r"<[^>]+>", " ", g)))
            # hedef gün: duyuru metninde açıkça yazan bugün/yarın tarihi (10.12.2026 ya da 10 Aralık); yoksa "yarın/bugün"
            hedefler = (simdi.date(), simdi.date() + datetime.timedelta(days=1))
            ml = metin.replace("I", "ı").replace("İ", "i").lower()
            gun = next((d for d in hedefler if f"{d.day:02d}.{d.month:02d}.{d.year}" in ml or f"{d.day}.{d.month:02d}.{d.year}" in ml
                        or re.search(rf"(?<!\d){d.day} {AYLAR[d.month]}", ml)), None)
            if gun is None:
                gun = hedef_gun(y[17:], yayin) or hedef_gun(ml[:1500], yayin)
            if gun not in hedefler:
                continue
            bulunan.append((gun, y, metin, url))
        return il, bulunan, 0

    sonuc, hata = {}, 0
    with ThreadPoolExecutor(16) as ex:
        for il, liste, h in ex.map(bak, iller):
            hata += h
            for gun, baslik, metin, url in liste:
                bl = f"{baslik} {metin[:3000]}".replace("I", "ı").replace("İ", "i").lower()
                tas = "taşımalı" in baslik.lower() or ("taşımalı" in bl and not re.search(r"tüm (resmi ve özel )?(eğitim|okul)", bl))
                acik = bool(re.search(r"il(imiz)? genel|tüm ilçeler", bl))
                ilc = [] if acik else ilceleri_bul(baslik, il) or (["Merkez"] if re.search(r"merkez ilçe", bl) else [])
                if not acik and not ilc and not tas:
                    print(f"MEB duyurusu kapsamı belirsiz, eklenmedi: {il} | {baslik[:90]}")
                    continue
                print(f"MEB kararı: {il} {gun} {'taşımalı' if tas else ''} {ilc or 'il geneli'} | {baslik[:80]}")
                sonuc.setdefault(gun.isoformat(), {})[il] = {
                    "kaynak": f"{il} İl Milli Eğitim Müdürlüğü", "tum": tas or not ilc, "ilceler": [] if tas else ilc,
                    "tum_acik": acik and not tas, "tasimali_kaynak": tas, "tam_kaynak": not tas, "kaynak_say": 2,
                    "siteler": [f"{il} İl MEM"], "linkler": [url],
                    "notlar": [f"{', '.join(ilc)} ilçesinde taşımalı eğitim"] if tas and ilc else []}
    print(f"MEB taraması: {len(iller)} il, açılamayan site {hata}, bulunan karar {sum(len(v) for v in sonuc.values())}")
    return sonuc


def tarama_saati_mi(simdi, durum):
    """Akşam 19:00-01:00 ve sabah 05:30-09:30 (gece/sabah ani kararlar için); son taramadan en az 15 dk geçmiş olmalı."""
    dk = simdi.hour * 60 + simdi.minute
    if not (dk >= 19 * 60 or dk < 60 or 5 * 60 + 30 <= dk < 9 * 60 + 30):
        return False
    try:
        son = datetime.datetime.fromisoformat(durum.get("_son_tarama", ""))
        return (simdi - son).total_seconds() >= 15 * 60
    except ValueError:
        return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cikti", default="yayin/okul")
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.cikti, exist_ok=True)
    simdi = datetime.datetime.now(TR)
    durum = json.load(open(DURUM, encoding="utf-8")) if os.path.exists(DURUM) else {}
    if a.demo:
        bulunan = {(simdi.date() + datetime.timedelta(days=1)).isoformat():
                   {il: "demo" for il in ["Sivas", "Kars", "Ardahan", "Erzurum", "Ağrı", "Bayburt", "Yozgat", "Tokat"]}}
    elif not tarama_saati_mi(simdi, durum):
        # Gündüz karar çıkmaz: haber/kaynak taraması yalnızca 19:00-01:00 ve 05:30-09:30 arasında, en az 15 dk arayla.
        # Elle eklenen kararlar (okul_elle.json) bu saatlerin dışında da paylaşılır.
        print("Okul tatili taraması bu saatte yapılmıyor (19:00-01:00 ve 05:30-09:30, en az 15 dk arayla).")
        bulunan = {}
    else:
        durum["_son_tarama"] = simdi.isoformat()
        bulunan = duyurular(simdi)
        # Valilik Instagram/site taraması kapalı (Aralık 2026 tanısı): Meta başka hesapları okuma izni vermiyor (#10),
        # valilik siteleri tatil kararını ana sayfaya koymuyor; 81 siteye her çalışmada boşuna istek atılıyordu.
        for gun_s, iller in meb_kararlari(simdi).items():  # yalnızca haberlerde hiç geçmeyen iller eklenir
            for il, k in iller.items():
                bulunan.setdefault(gun_s, {}).setdefault(il, k)
        if os.environ.get("VALILIK_TARA") == "1" and (simdi.hour >= 15 or simdi.hour < 10):
            for gun_s, iller in valilik_kararlari(simdi).items():  # resmi karar haberin yerine geçer
                bulunan.setdefault(gun_s, {}).update(iller)
    yok = set()
    # elle eklenen, doğrulanmış duyurular: okul_elle.json {"2026-12-01": {"Kırklareli": ["Kofçaz", "Vize"], "Kars": []}}
    # (boş liste = ilin tamamı)
    if os.path.exists("okul_elle.json"):
        for gun_s, iller in json.load(open("okul_elle.json", encoding="utf-8")).items():
            if gun_s not in (simdi.date().isoformat(), (simdi.date() + datetime.timedelta(days=1)).isoformat()):
                continue
            for il, ilc in iller.items():
                # elle doğrulanan kapsam haberlerden çıkarılanın yerine geçer ("tasimali" = yalnızca taşımalı eğitim)
                if ilc == "yok":  # doğrulanamayan / yanlış çıkarılan il: o günün listesinden tamamen çıkar
                    bulunan.setdefault(gun_s, {}).pop(il, None)
                    yok.add((gun_s, il))
                    continue
                tas = ilc == "tasimali"
                bulunan.setdefault(gun_s, {})[il] = {"kaynak": "Elle doğrulandı", "tum": tas or not ilc,
                                                     "ilceler": [] if tas else list(ilc), "elle": True, "tasimali": tas}
    paylasim = []
    for gun_s, iller in sorted(bulunan.items()):
        d = durum.setdefault(gun_s, {"iller": {}, "paylasilan": [], "son": ""})
        kapsam = d.setdefault("kapsam", {})
        for (g_, il_) in yok:
            if g_ == gun_s:
                d["iller"].pop(il_, None); kapsam.pop(il_, None)
                d["paylasilan"] = [x for x in d["paylasilan"] if x.split(" (")[0] != il_]
        for il, k in iller.items():
            if isinstance(k, str):  # demo
                k = {"kaynak": k, "tum": True, "ilceler": []}
            d["iller"].setdefault(il, k["kaynak"])
            if k.get("elle"):
                kapsam[il] = {"tum": k["tum"], "ilceler": list(k["ilceler"]), "elle": True, "tasimali": k.get("tasimali", False),
                              "tum_acik": not k.get("tasimali") and not k["ilceler"],
                              "notlar": kapsam.get(il, {}).get("notlar", []), "linkler": kapsam.get(il, {}).get("linkler", [])}
                if k.get("resmi"):
                    kapsam[il]["tam_metin"] = k["resmi"]
                continue
            ks = kapsam.setdefault(il, {"tum": False, "ilceler": []})
            if ks.get("elle"):
                continue
            ks["ilceler"] += [x for x in k["ilceler"] if x not in ks["ilceler"]]
            ks["tum_acik"] = ks.get("tum_acik", False) or k.get("tum_acik", False)
            ks["ilce_sayi"] = max(ks.get("ilce_sayi", 0), k.get("ilce_sayi", 0))
            ks["siteler"] = list(dict.fromkeys(ks.get("siteler", []) + k.get("siteler", [])))
            ks["kaynak_say"] = ks.get("kaynak_say", 0) + k.get("kaynak_say", 1)
            ks["tasimali_kaynak"] = ks.get("tasimali_kaynak", False) or k.get("tasimali_kaynak", False)
            # ilçe adı veren haber varsa, ayrıca "il genelinde" denmedikçe ilin tamamı sayılmaz
            # "14 ilçede tatil" gibi sayı veren haber varsa il geneli değildir
            ks["tum"] = ks["tum_acik"] or (not ks["ilceler"] and not ks["ilce_sayi"] and (ks["tum"] or k["tum"]))
            ks["notlar"] = list(dict.fromkeys(ks.get("notlar", []) + k.get("notlar", [])))
            ks["linkler"] = list(dict.fromkeys(ks.get("linkler", []) + k.get("linkler", [])))[:8]
            ks["tam_kaynak"] = ks.get("tam_kaynak") or k.get("tam_kaynak", False)
            ks["tasimali"] = not ks["tam_kaynak"] and ks["tasimali_kaynak"]
            if not ks["tum"] and not ks.get("elle") and len(ks["ilceler"]) < max(ks.get("ilce_sayi", 0), 1) and not a.demo:
                ek = ilceler_haberden(il, datetime.date.fromisoformat(gun_s), simdi)
                ks["ilceler"] += [x for x in ek if x not in ks["ilceler"]]
            # kapsamı belirsiz il (sadece "X'de eğitime ara verildi" gibi başlıklar): netleşene kadar paylaşılmaz
            ks["kesin"] = bool(ks["tum_acik"] or ks["ilceler"] or ks["tasimali"] or ks["tam_kaynak"] or ks["ilce_sayi"] or ks["kaynak_say"] >= 3)
        def guvenilir(il):
            ks = kapsam.get(il, {})
            if ks.get("elle"):
                return True
            if il == "Sivas":  # kendi sayfamızın ili: tek güvenilir kaynak yeter, hemen paylaşılır
                return ks.get("kesin", True) and (len(ks.get("siteler", [])) >= 1 or bool(ks.get("tam_metin")))
            return ks.get("kesin", True) and (len(ks.get("siteler", [])) >= 2 or ks.get("tam_metin"))
        kesinler = [il for il in d["iller"] if guvenilir(il)]
        for il in set(d["iller"]) - set(kesinler):
            print("Kapsam belirsiz, bekleniyor:", il)
        # Claude teyidi: paylaşılmamış her il, paylaşımdan önce internette araştırılıp doğrulanır (elle doğrulananlar hariç)
        gun_ = datetime.date.fromisoformat(gun_s)
        paylasilmis = {x.split(" (")[0] for x in d["paylasilan"]}
        if not a.demo and not (gun_ < simdi.date() or (gun_ == simdi.date() and simdi.hour >= 10)):
            gun_yazi = f"{gun_.day} {AYLAR[gun_.month].capitalize()} {gun_.year} {GUNLER[gun_.weekday()]}"
            bugun_yazi = f"{simdi.day} {AYLAR[simdi.month].capitalize()} {simdi.year} saat {simdi:%H:%M}"
            for il in list(kesinler):
                ks = kapsam.setdefault(il, {"tum": True, "ilceler": []})
                t = ks.get("teyit")
                if ks.get("elle") or (il in paylasilmis and not t):  # teyitten önce paylaşılmış eski kayıtlar
                    continue
                eski = t and (simdi - datetime.datetime.fromisoformat(t["zaman"])).total_seconds() > 3600
                if not t or (not t["dogru"] and eski):  # reddedilen il en erken 1 saat sonra yeniden sorulur
                    kz = "taşımalı eğitim" if ks.get("tasimali") else ("il geneli" if ks.get("tum") else
                                                                       "ilçeler: " + ", ".join(ks.get("ilceler", [])))
                    t = claude_teyit.teyit(il, gun_yazi, bugun_yazi, kz, d["iller"].get(il, ""))
                    t["zaman"] = simdi.isoformat()
                    ks["teyit"] = t
                    print(f"Claude teyidi {il}: {'DOĞRU' if t['dogru'] else 'RED'} ({t.get('kapsam')}) {t.get('not', '')}")
                if not t["dogru"]:
                    kesinler.remove(il)
                    continue
                # Claude'un bulduğu kapsam (il geneli / ilçeler / taşımalı) esas alınır
                ks["tasimali"] = t["kapsam"] == "tasimali"
                ks["tum"] = t["kapsam"] in ("il_geneli", "tasimali")
                ks["tum_acik"] = t["kapsam"] == "il_geneli"
                if t["kapsam"] == "ilceler":
                    ks["ilceler"] = t["ilceler"]
                if t.get("kaynak"):
                    ks["linkler"] = [t["kaynak"]] + [x for x in ks.get("linkler", []) if x != t["kaynak"]]
        tum = sirala([etiket(il, kapsam) for il in kesinler])
        once = set(d["paylasilan"])
        yeni_liste = fark(tum, list(once))  # daha önce paylaşılanlar tekrar yazılmaz
        yeni = [x.split(" (")[0] for x in yeni_liste]
        if not yeni:
            continue
        gecen = (simdi - datetime.datetime.fromisoformat(d["son"])).total_seconds() / 3600 if d["son"] else 99
        sayi = d.get("sayi", 0)
        elle_var = any(kapsam.get(il, {}).get("elle") for il in kesinler) or any(x.startswith("Sivas") for x in yeni)  # elle düzeltme / Sivas: bekleme yok
        if not elle_var and (sayi >= 3 or (sayi and len(yeni) < 3 and gecen < 1)):
            print(f"{gun_s}: {len(yeni)} yeni il, güncelleme bekliyor")
            continue
        gun = datetime.date.fromisoformat(gun_s)
        # tatil haberi: bir önceki gün (akşam) ya da en geç tatil gününün sabahı (10:00'a kadar) paylaşılır
        if gun < simdi.date() or (gun == simdi.date() and simdi.hour >= 10):
            print(f"{gun_s}: tatil günü sabahı geçti, paylaşılmaz")
            continue
        tarih_yazi = f"{gun.day} {AYLAR[gun.month].capitalize()} {GUNLER[gun.weekday()]}"  # 'diğer iller' sayfası da kullanıyor
        o = kart_bilgisi(gun, yeni_liste, simdi)
        o["kurumsal"] = True  # liste sayfaları da ilk sayfayla aynı kurumsal tasarımda
        if d.pop("duzeltme", None):  # önceki paylaşımdaki hata düzeltildi
            o["caption"] = "⚠️ DÜZELTME: Önceki paylaşımımızdaki kapsam bilgisi hatalıydı, doğrusu aşağıdadır.\n\n" + o["caption"]
        g = os.path.join(a.cikti, f"okul_{gun:%Y%m%d}_{len(tum)}.jpg")
        h = g.replace(".jpg", "_hikaye.jpg")
        kurumsal_okul(o, g, h, simdi)  # ilk sayfa: kurumsal tasarım (Aralık 2026)
        g2 = g.replace(".jpg", "_iller.jpg")
        h2 = []
        ek_sure = {}  # sonraki sayfaların Reels/hikâyedeki süresi: okunacak kadar (kelime başına ~0.4 sn, 5-7 sn)
        sayfalar = []
        if len(yeni_liste) > ILK_SAYFA_IL:  # ilk sayfada 5 il; kalanlar ayrı sayfada, sonra tam liste
            ilk5_ = set(il_onceligi(yeni_liste)[:ILK_SAYFA_IL])
            kalan = [x for x in yeni_liste if x not in ilk5_]
            o2 = dict(o, iller=kalan, liste=None, liste_baslik="DİĞER İLLER",
                      alt_baslik=f"{tarih_yazi} · +{len(kalan)} il", liste_alt_baslik=None)
            sayfalar += ub.il_listesi_karti(o2, g.replace(".jpg", "_diger.jpg"))
            o = dict(o, liste_baslik="TÜM LİSTE")
        sayfalar += ub.il_listesi_karti(o, g2)
        kelime = sum(len(x.replace("(", " ").replace(",", " ").split()) for x in yeni_liste)
        liste_ek = []  # il listesi sayfaları: Reels/hikâyede hareketli liste (okul_anim) üretilemezse bunlar kullanılır
        for p in sayfalar:
            hh = p.replace(".jpg", "_hikaye.jpg")
            ub.dikey(p, hh)
            liste_ek.append(hh)
            ek_sure[os.path.basename(hh)] = round(min(7, max(5, 3 + 0.4 * kelime / len(sayfalar))), 1)
        for il in kesinler:  # valiliğin kendi açıklamasının tam metni
            ks = kapsam.setdefault(il, {"tum": True})
            if not ks.get("tam_metin") and not a.demo:
                r = valilik_metin.bul(il, ks.get("linkler", []), simdi)
                if r:
                    ks["tam_metin"] = r
                    if "taşımalı" in r["metin"].lower() and not re.search(r"tüm (eğitim|okul)|yüz yüze", r["metin"], re.I):
                        ks["tasimali"] = True
        for il in kesinler:  # haber sitesi artıkları (giriş/güncelleme saati, paylaşım düğmeleri) kartta/açıklamada olmasın
            if kapsam[il].get("tam_metin"):
                from valilik_metin import sitecopu
                kapsam[il]["tam_metin"]["metin"] = sitecopu(kapsam[il]["tam_metin"]["metin"])
        # kısa valilik kararı kartları (il başına tek satır); haber sitesinden alınan uzun metinler kartlara ve açıklamaya konmaz
        kararlar = [(f"{il} Valiliği", karar_metni(il, kapsam.get(il, {"tum": True}), tarih_yazi)) for il in sirala(kesinler) if il in yeni]
        ksay = ub.karar_karti(o, g.replace(".jpg", "_karar.jpg"), kararlar)
        for p in ksay:
            hh = p.replace(".jpg", "_hikaye.jpg")
            ub.dikey(p, hh)
            h2.append(hh)
            ek_sure[os.path.basename(hh)] = round(min(7, max(5, 3 + 2.2 * len(kararlar) / len(ksay))), 1)
        o["caption"] = o["caption"][:2190]  # valilik karar sayfaları/metinleri artık eklenmiyor (kullanıcı isteği)
        paylasim.append({"gorsel": h, "ek": h2, "gonderi_gorsel": g, "tur": "hikaye+gonderi", "caption": o["caption"],
                         "hareket": "kar", "acil": True, "ek_sure": ek_sure, "soluk": [(0.04, 0.3, 0.96, 0.95)],
                         "anons": anons_metni(yeni_liste, tarih_yazi),
                         # 2., 3. ... sayfalar: iller tek tek beliren hareketli liste (ilk sayfa kurumsal kart kalır)
                         "okul_anim": {"iller": yeni_liste, "gun": gun_s, "simdi": simdi.isoformat()}, "liste_ek": liste_ek})
        d["paylasilan"] = tum
        d["son"] = simdi.isoformat()
        d["sayi"] = sayi + 1
        print(f"{gun_s}: {len(tum)} il ({len(yeni)} yeni) -> kart hazır")
    # 3 günden eski kayıtları sil
    for k in [k for k in durum if k < (simdi.date() - datetime.timedelta(days=3)).isoformat()]:
        del durum[k]
    json.dump(paylasim, open(os.path.join(a.cikti, "paylasim.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if not a.demo:
        json.dump(durum, open(DURUM, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(len(paylasim), "okul tatili kartı hazır")


if __name__ == "__main__":
    main()
