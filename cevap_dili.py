"""Yorum botu için doğal, soruya göre değişen cevaplar. Yapay zeka yok: MGM verisi kurallarla cümleye çevrilir,
her soru türü için birden çok kalıp vardır ve aynı kalıp art arda tekrarlanmaz."""
import random, re

_SON = {}


def sec(anahtar, havuz):
    """Havuzdan rastgele seç, bir önceki seçileni tekrarlama."""
    idx = [i for i in range(len(havuz)) if i != _SON.get(anahtar)] or [0]
    i = random.choice(idx)
    _SON[anahtar] = i
    return havuz[i]


SIMGE = {"gunes": "☀️", "az_bulut": "🌤️", "bulut": "☁️", "yagmur": "🌧️", "firtina": "⛈️", "kar": "❄️", "karla_yagmur": "🌨️", "sis": "🌫️"}

NIYET = [  # sırayla bakılır; ilk eşleşen kazanır
    ("giyim", r"giy|\bmont|kalin|\bbere|hirka|ceket|palto|kazak|atki"),
    ("yol", r"\byol\b|yola|yolculuk|seyahat|trafik|zincir|gidece|otoban|sefer|gecit|gidiyorum|donecegim|ugrayacag"),
    ("etkinlik", r"piknik|yuruyus|gezi|\bmac\b|deniz|sahil|bisiklet|kamp|balik|dugun|dis mekan|\bpark|cocuk|yuzme|tekne"),
    ("ruzgar", r"ruzgar|firtina|lodos|poyraz|esiyor"),
    ("yagmur", r"semsiye|yagmur|yagis|saganak|islan|\bsel\b|dolu"),
    ("kar", r"\bkar\b|karli|kar yag|karla"),
    ("derece", r"kac derece|derece|sicaklik|kac c\b|sicak mi|soguk mu|ne kadar sicak|ne kadar soguk"),
]


def niyet(sade_metin):
    for ad, kalip in NIYET:
        if re.search(kalip, sade_metin):
            return ad
    return "genel"


def _ib(s):
    return s[:1].upper() + s[1:] if s else s


def _isi(mx, mn):
    return sec("isi", [f"{mx}° / {mn}°", f"en yüksek {mx}°, en düşük {mn}°", f"{mn}° ile {mx}° arası", f"gündüz {mx}°, gece {mn}°"])


def _his(mx):
    return ("kavurucu sıcak" if mx >= 35 else "sıcak" if mx >= 28 else "ılık" if mx >= 18 else "serin" if mx >= 10
            else "soğuk" if mx >= 2 else "dondurucu soğuk")


def _giyim(tp, mx, mn):
    if mx >= 28: t = "İnce, açık renk giysiler yeter, güneş kremi ve su da yanında olsun"
    elif mx >= 20: t = "İnce giyin, akşam için yanına bir hırka al"
    elif mx >= 12: t = "Mont ya da kalın bir ceket iyi olur"
    elif mx >= 3: t = "Kalın mont şart, katmanlı giyinmek iyi fikir"
    else: t = "Kalın mont, bere ve eldiven olmadan çıkma"
    ek = {"yagmur": " Bir de şemsiye ya da yağmurluk 🌂", "firtina": " Şemsiyeyi unutma, sağanak olabilir 🌂",
          "kar": " Botun da olsun, zemin kayabilir 🥾", "karla_yagmur": " Su geçirmeyen ayakkabı iyi olur 🥾"}.get(tp, "")
    return t + "." + ek


def tek(nt, yer, yer_ta, g, v):
    """Tek yer, tek gün. v = (hadise_metni, max, min, ruzgar, kod, tip). Döner: gövde metni."""
    met, mx, mn, ruz, _, tp = v
    m = met.lower(); G = _ib(g); isi = _isi(mx, mn); em = SIMGE.get(tp, "🌡️")
    yagisli = tp in ("yagmur", "firtina", "karla_yagmur", "kar")
    if nt == "yagmur":
        if tp in ("yagmur", "firtina"):
            a = sec("y1", [f"Evet, {g} {yer_ta} yağış var: {m}.", f"Var, {g} {yer_ta} {m} bekleniyor.", f"{G} {yer_ta} yağmur görünüyor ({m}).",
                           f"Maalesef var, {g} {yer_ta} hava {m}."])
            return f"{a} {sec('y2', ['Şemsiyeni almadan çıkma ☔', 'Yanına şemsiye ya da yağmurluk al 🌂', 'Islanmamak için hazırlıklı ol ☔'])} ({isi})"
        if tp == "karla_yagmur":
            return f"{sec('y3', [f'{G} {yer_ta} yağmurdan çok karla karışık yağış görünüyor.', f'Var, ama karla karışık bir yağış: {g} {yer_ta}.'])} Şemsiye ve sıcak bir mont iyi olur 🌨️ ({isi})"
        if tp == "kar":
            return f"{sec('y4', [f'Yağmur değil ama kar var: {g} {yer_ta} kar bekleniyor.', f'{G} {yer_ta} yağmur yok, onun yerine kar bekleniyor.'])} Sıkı giyin ❄️ ({isi})"
        return f"{sec('y5', [f'Hayır, {g} {yer_ta} yağış görünmüyor, hava {m}.', f'{G} {yer_ta} yağmur yok, hava {m}.', f'Yağış beklenmiyor, {g} {yer_ta} hava {m}.'])} {sec('y6', ['Şemsiyeyi evde bırakabilirsin 🙂', 'Rahat ol, ıslanmazsın 😊', 'Yağmurluğa gerek yok gibi 👍'])} ({isi})"
    if nt == "kar":
        if tp == "kar":
            return f"{sec('k1', [f'Evet, {g} {yer_ta} kar bekleniyor.', f'Var, {g} {yer_ta} kar yağışı görünüyor.', f'{G} {yer_ta} kar var ❄️'])} {sec('k2', ['Yola çıkacaksan dikkatli ol ❄️', 'Sıkı giyin, yollar kayganlaşabilir ❄️', 'Kar sevenlere müjde, diğerlerine sabır ⛄'])} ({isi})"
        if tp == "karla_yagmur":
            return f"{sec('k3', [f'Tam kar değil ama karla karışık yağmur var: {g} {yer_ta} {m}.', f'{G} {yer_ta} karla karışık yağış görünüyor.'])} Hava soğuk ({isi}), dikkatli ol 🌨️"
        a = sec('k4', [f'Hayır, {g} {yer_ta} kar görünmüyor, hava {m}.', f'{G} {yer_ta} kar yok, hava {m}.', f'Şimdilik kar işareti yok: {g} {yer_ta} hava {m}.'])
        if mx < 3: a += " Soğuk ama kuru bir gün."
        return f"{a} ({isi}) {sec('k5', ['🙂', '👍', '☁️'])}"
    if nt == "giyim":
        a = sec("g1", [f"{G} {yer_ta} hava {isi}, {m}.", f"{yer} için {g}: {m}, {isi}.", f"{yer} {g} {_his(mx)} ve {m} olacak ({isi})."])
        return f"{a} {_giyim(tp, mx, mn)}"
    if nt == "yol":
        uyar = {"kar": "Yollar karlı ve kaygan olabilir; zincir ve lastiği kontrol et, acele etme 🚗❄️",
                "karla_yagmur": "Yollar ıslak ve buzlanmaya açık olabilir, hızını düşür 🚗",
                "yagmur": "Yollar ıslak olacak, takip mesafeni açık tut ☔",
                "firtina": "Gök gürültülü sağanak var, mümkünse en şiddetli saatlerde yola çıkma ⚡",
                "sis": "Görüş mesafesi düşebilir, sis farlarını kullan ve yavaş git 🌫️"}.get(tp)
        if uyar is None:
            uyar = sec("yol0", ["Yolun açık görünüyor, iyi yolculuklar 🛣️", "Hava yolculuğa engel görünmüyor, keyifli yolculuklar 🙂", "Büyük bir sorun yok, yine de yola çıkmadan trafiğe bak 👍"])
            if ruz and ruz >= 40:
                uyar += f" (Rüzgâr {ruz} km/sa, geniş araçlarda dikkat)"
        return f"{sec('yol1', [f'{G} {yer_ta} hava {m} ({isi}).', f'{yer} tarafında {g} {m}, {isi}.'])} {uyar}"
    if nt == "derece":
        return sec("d1", [f"{G} {yer_ta} {isi} ({m}) {em}", f"{yer} {g}: {isi}, hava {m} {em}", f"{G} {yer_ta} hava {_his(mx)}, {isi} {em}"])
    if nt == "ruzgar":
        if ruz is None:
            return f"{G} {yer_ta} hava {m} ({isi}); rüzgâr bilgisi şu an yok."
        s = "hafif" if ruz < 20 else "orta şiddette" if ruz < 40 else "kuvvetli"
        ek = {"hafif": "Rahat edersin 🍃", "orta şiddette": "Hafif bir esinti hissedilir 🌬️", "kuvvetli": "Hafif eşyaları ve çatı üstlerini kontrol et 💨"}[s]
        return f"{G} {yer_ta} rüzgâr {s}, {ruz} km/sa civarında. {ek} (Hava {m}, {isi})"
    if nt == "etkinlik":
        iyi = tp in ("gunes", "az_bulut") and 12 <= mx <= 33
        orta = tp in ("bulut",) and 10 <= mx <= 33
        if iyi:
            return f"{sec('e1', [f'Güzel görünüyor! {G} {yer_ta} hava {m}, {isi}.', f'Evet, {g} {yer_ta} dış mekan için uygun: {m}, {isi}.', f'{G} {yer_ta} hava elverişli ({m}, {isi}).'])} {sec('e2', ['Keyfini çıkar 😊', 'İyi eğlenceler 🌿', 'Güneş kremini unutma ☀️'] if tp == 'gunes' else ['Keyfini çıkar 😊', 'İyi eğlenceler 🌿'])}"
        if orta:
            return f"{G} {yer_ta} hava kapalı ama yağış yok ({m}, {isi}). Yanına bir mont al, planını yapabilirsin 🙂"
        neden = {"yagmur": "yağış var", "firtina": "gök gürültülü sağanak var", "kar": "kar bekleniyor", "karla_yagmur": "karla karışık yağış var", "sis": "sis var"}.get(tp, "hava soğuk" if mx < 12 else "hava çok sıcak")
        return f"{sec('e3', [f'Pek uygun görünmüyor: {g} {yer_ta} {neden} ({m}, {isi}).', f'{G} {yer_ta} {neden}, açık hava planı için en iyi gün olmayabilir ({isi}).'])} {sec('e4', ['Başka bir güne bakmak istersen yaz 🙂', 'İstersen diğer günlere de bakalım 🗓️'])}"
    # genel
    ek = ""
    if ruz and ruz >= 35: ek = f" Rüzgâr da {ruz} km/sa."
    sat = [f"{G} {yer_ta} {m}, {isi} {em}{ek}",
           f"{em} {yer} {g}: {m}.\n🌡️ {_ib(isi)}{ek}",
           f"{yer_ta} {g} hava {m}. {_ib(isi)} {em}{ek}"]
    s = sec("gn", sat)
    tip_ = ("Şemsiye al ☔" if tp in ("yagmur", "firtina") and random.random() < .6 else
            "Sıkı giyin 🧣" if tp in ("kar", "karla_yagmur") and random.random() < .6 else
            "Kalın giyin 🧥" if mx <= 3 and random.random() < .5 else "")
    if tip_:
        s += ("\n" if "\n" in s else " ") + tip_
    return s


def cok_gun(nt, yer, yer_ta, gunler):
    """gunler: [(gün_adı, tarih_str, v)]. Hafta sonu gibi çok günlü kısa cevap."""
    acilis = {"etkinlik": [f"{yer} için günlere göre durum şöyle:", f"{yer_ta} plan yapacaklara:"],
              "giyim": [f"{yer} için günlük tahminler, ona göre giyin:", f"{yer_ta} günlere göre hava:"],
              "yol": [f"{yer} yolculuğu için günlere göre durum:"], }.get(nt, [f"{yer} için sorduğun günler:", f"{yer_ta} hava durumu:", f"{yer}: günlere göre tahmin"])
    sat = [f"{SIMGE.get(v[5], '🌡️')} {_ib(g)} ({t}): {v[0]}, {v[1]}° / {v[2]}°" for g, t, v in gunler]
    return sec("cg", acilis) + "\n" + "\n".join(sat)


def bes_gun_baslik(yer, n):
    return sec("bg", [f"📍 {yer} için önümüzdeki {n} gün:", f"{yer}: {n} günlük görünüm 👇", f"📅 {yer} – {n} günlük tahmin", f"{yer} için {n} günün tahmini şöyle 👇"])


HITAP = [("\n", 3), (" Merhaba! ", 2), (" Selam! ", 1), (" ", 3), (" Selamlar 👋\n", 1)]
KAYNAK = ["Kaynak: Meteoroloji Genel Müdürlüğü", "Veriler Meteoroloji Genel Müdürlüğü'nden.", "(Meteoroloji Genel Müdürlüğü tahminidir)"]


def sarmala(kullanici, govdeler, kaynak_zorunlu=False):
    ayrac = random.choices([h for h, _ in HITAP], weights=[w for _, w in HITAP])[0]
    s = f"@{kullanici}{ayrac}" + "\n\n".join(govdeler)
    if kaynak_zorunlu or random.random() < .34:
        s += "\n\n" + sec("kaynak", KAYNAK)
    return s


# ---------------- OKUL TATİLİ ----------------
def _gece():
    """Gece/sabaha karşı (21:00-10:00): kararlar büyük ölçüde açıklanmıştır; 'akşama doğru gelir' denmez."""
    import datetime
    h = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).hour
    return h >= 21 or h < 10


def okul_yok(yer, tyazi):
    if _gece():
        return sec("o_yok_g", [
            f"{yer} için {tyazi} tatil duyurusu görmedik, şu an okullar açık görünüyor 🙂 Sabah yeni bir karar çıkarsa hemen paylaşırız 🔔",
            f"Şu an {yer} tatil listesinde değil ({tyazi}). Valilik yeni bir karar açıklarsa sayfamızda olacak, bildirimleri açık tut 🔔",
            f"{yer} için ({tyazi}) resmi bir tatil kararı yok, okullar açık. Değişirse ilk biz yazarız 🤞",
            f"ℹ️ {yer} için {tyazi} tatil kararı gelmedi; eğitim normal devam ediyor görünüyor. Sabah son durumu paylaşırız 🙂"])
    return sec("o_yok", [
        f"😔 {yer} için {tyazi} tatil kararı henüz çıkmadı. Valilik açıklarsa ilk biz paylaşırız, takipte kal 🙏",
        f"Şimdilik {yer} için {tyazi} tatil haberi yok 🤞 Karar çıkarsa hemen sayfamızda olur, bildirimleri açık tut 🔔",
        f"🕐 {yer} için {tyazi} tatil kararı henüz açıklanmadı. Karar genelde akşama doğru gelir, geldiği an paylaşacağız!",
        f"{yer} için henüz resmi bir {tyazi} tatil kararı yok. Çıkarsa anında yazarız, takipte kal 🙂",
        f"😕 Maalesef henüz {yer} tatil duyurusu görmedik ({tyazi}). Valilik açıklayınca burada olacak 🔔",
        f"Valilikten {yer} için ({tyazi}) bir tatil kararı gelmedi, gelirse haber veririz 🤞"])


def okul_var(yer_ta, tyazi):
    return sec("o_var", [
        f"🎉 Müjde! {tyazi} {yer_ta} okullar tatil. Sıcak kal, dikkatli ol ❄️",
        f"Güzel haber: {tyazi} {yer_ta} okullar tatil! 🎉 Evde sıcak bir şeyler iç ☕",
        f"{_ib(yer_ta)} okullar {tyazi} tarihinde tatil ✅ Keyfini çıkar, yola çıkacaksan dikkatli ol 🙂",
        f"Tatil var! 🎒 {tyazi} {yer_ta} okullar kapalı.",
        f"🥳 {tyazi} {yer_ta} okullar tatil edildi. Sıkı giyin, kendine iyi bak ❄️"])


def okul_tasimali(yer_ta, tyazi):
    return sec("o_tas", [
        f"🚌 {tyazi} {yer_ta} okullar açık; sadece taşımalı eğitime ara verildi. Servisle gidiyorsan senin için tatil 🙂",
        f"{_ib(yer_ta)} {tyazi} için tatil yok, sadece taşımalı eğitim yapılmayacak 🚌 Servisle gelenler evde kalacak.",
        f"ℹ️ {tyazi} {yer_ta} okullar açık, taşımalı eğitime ara verildi. Okula yürüyerek ya da kendi imkânıyla gidenler için ders var."])


def okul_ilceler(ilce, il, tyazi, liste):
    bas = f"{sec('o_il1', ['Maalesef', 'Ne yazık ki', 'Şimdilik'])} {ilce} için tatil kararı çıkmadı. " if ilce else ""
    return bas + sec("o_il2", [f"🏫 {tyazi} {il} için tatil sadece şu ilçelerde: {liste}.", f"{tyazi} tarihinde {il}'de tatil olan ilçeler: {liste}.",
                               f"Tatil kararı {il}'de yalnızca şu ilçeleri kapsıyor ({tyazi}): {liste}."])


def okul_bazi(il, tyazi):
    return sec("o_bazi", [f"🏫 {tyazi} {il} içinde bazı ilçelerde tatil var; kendi ilçen için valiliğin duyurusuna bakmanı öneririz.",
                          f"{tyazi} için {il}'de tatil bazı ilçelerde; hangi ilçeler olduğu netleşince paylaşacağız, kendi ilçeni de valilikten kontrol et."])


def okul_erken(yer, tyazi):
    return sec("o_erken", [
        f"{yer} için {tyazi} tatil kararı henüz açıklanmadı. Valilikler kararı genelde bir gün önce akşam duyurur; çıkarsa hemen paylaşırız 🔔",
        f"{tyazi} için {yer} adına henüz bir karar yok, açıklama genelde bir akşam önce gelir. Takipte kal, ilk biz yazarız 🤞",
        f"Şimdilik {yer} için {tyazi} tarihli bir tatil duyurusu yok. Karar çıkınca sayfamızda olacak 🙂"])


def okul_notu_yok():
    if _gece():
        return sec("o_not_g", [
            "Şu an için tatil kararı görmedik, okullar açık görünüyor 🙂 Sabah yeni bir karar çıkarsa hemen paylaşırız 🔔",
            "Resmi bir tatil duyurusu yok; değişirse sayfamızda olacak, bildirimleri açık tut 🔔",
            "Valilikten tatil kararı gelmedi. Yeni bir açıklama olursa ilk biz haber veririz 🤞"])
    return sec("o_not", [
        "😔 Henüz tatil kararı çıkmadı. Kararı valilik verir; genelde bir akşam önce açıklanır. Gelirse ilk biz paylaşırız, takipte kal 🙏",
        "🤞 Şimdilik bir tatil kararı yok. Valilik açıklayınca sayfamızda olur, bildirimleri açık tut 🔔",
        "Tatil kararı henüz açıklanmadı. Kar yağışında karar çoğunlukla akşama doğru gelir, çıkarsa hemen paylaşırız 🙂",
        "Resmi bir tatil duyurusu görmedik. Valilik açıklayınca ilk biz haber veririz 🔔",
        "Karar valilikte; açıklanana kadar tahmin yürütmeyelim. Çıkarsa hemen paylaşacağız 🤞"])


def okul_genel():
    return sec("o_gen", [
        "🏫 Okulların tatil kararını valilik verir, biz tahmin yürütemeyiz. Karar genelde bir akşam önce valiliğin sitesinden ve sosyal medya hesaplarından duyurulur; açıklanınca sayfamızda da paylaşıyoruz.\n📍 İlini ya da ilçeni yazarsan hava tahminini hemen gönderelim!",
        "Tatil kararı valiliklerden çıkıyor, biz açıklandığı an paylaşıyoruz 🔔 Bu arada ilini ya da ilçeni yazarsan hava tahminini de hemen yollarız 🙂",
        "🏫 Tatil için son söz valiliğin; çıkarsa sayfamızda göreceksin. İstersen ilini yaz, kar ve hava durumuna bakalım ❄️"])


def hangi_yer():
    return sec("hy", ["📍 Hangi il ya da ilçe için sormuştun? Yoruma yazman yeterli, tahmini hemen gönderelim 🙂\n(Örnek: \"Sivas yarın\", \"Kadıköy\", \"Erzurum cumartesi\")",
                      "Hangi yer için bakalım? İl ya da ilçe adını yaz, hemen yollayalım 🙂 (örn. \"Konya yarın\")",
                      "Yer adını yazar mısın? İl ya da ilçe olabilir, tahmini hemen gönderirim 🌤️"])


def kaynaksiz(metin):
    """Cevabın sonundaki kaynak satırını çıkarır (okul notu eklenirken)."""
    for k in KAYNAK:
        metin = metin.replace("\n\n" + k, "")
    return metin.rstrip()
