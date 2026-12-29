#!/usr/bin/env python3
"""
Instagram'a otomatik paylaşım (Instagram API – Instagram ile giriş).
Gerekli GitHub Secrets:  IG_TOKEN (uzun ömürlü erişim anahtarı), IG_USER_ID (hesap kimliği)
Görseller herkese açık depodan (raw.githubusercontent.com) Instagram'a verilir.

Kullanım:
  python instagram_paylas.py karusel yayin/gunluk     -> klasördeki 7 bölge görselini tek gönderi (kaydırmalı) olarak paylaşır
  python instagram_paylas.py uyari yayin/uyari        -> paylasim.json'daki yeni uyarıları hikâye (+ önemliyse gönderi) olarak paylaşır
  python instagram_paylas.py reels yayin/gunluk        -> reels.mp4'i Reels olarak paylaşır
  python instagram_paylas.py kontrol                  -> anahtar çalışıyor mu, hesap adı ne
"""
import re, glob, json, os, subprocess, sys, time, urllib.parse, urllib.request

TOKEN = os.environ.get("IG_TOKEN", "").strip().strip('"').strip("'").strip()
USER = os.environ.get("IG_USER_ID", "").strip().strip('"').strip() or "me"
REPO = os.environ.get("GITHUB_REPOSITORY", "serdar5884/bugunhavanasil")
# "IGAA..." = Instagram girişli anahtar, "EAA..." = Facebook (sayfa/kullanıcı) anahtarı
API = "https://graph.facebook.com/v21.0" if TOKEN.startswith("EAA") else "https://graph.instagram.com/v21.0"


GENEL_ETIKET = {"#hava", "#meteoroloji", "#mgm", "#reels", "#havadurumureels", "#bugunhavanasil", "#türkiye"}
OLAY = re.compile(r"kar|yağ|yag|sel|çığ|fırtına|rüzgar|soğuk|sıcak|ayaz|don|sis|dolu|hortum|uyarı|sondakika|kapalı", re.I)


def etiket_sinirla(metin, n=5):
    """Instagram en fazla 5 hashtag'e izin veriyor: en ilgili 5'i kalır (havadurumu > olay > il > genel)."""
    etiketler = list(dict.fromkeys(re.findall(r"#[\wçğıöşüÇĞİÖŞÜ]+", metin)))
    if len(etiketler) <= n:
        return metin
    def puan(e):
        k = e.lower()
        if e in IL_ONCELIK:
            return 0.5   # il etiketleri (#İstanbulkar) #havadurumu'ndan hemen sonra
        return 0 if k == "#havadurumu" else 4 if k in GENEL_ETIKET else 2 if k.endswith("havadurumu") else 1 if OLAY.search(k) else 3
    IL_ONCELIK = set(il_etiketleri(metin))
    kalan = set(sorted(etiketler, key=puan)[:n])
    metin = re.sub(r"#[\wçğıöşüÇĞİÖŞÜ]+", lambda m: m.group(0) if m.group(0) in kalan and not kalan.discard(m.group(0)) else "", metin)
    return re.sub(r"[ \t]{2,}", " ", re.sub(r"[ \t]+\n", "\n", metin))


def otomatik_etiket(c):
    """Hashtag'i olmayan açıklamaya (haber, son dakika, hava uyarısı) olay, il ve genel etiketleri üretir."""
    ilk = c.split("\n")[0]
    alt = c.lower()
    et = ["#havadurumu", "#hava"]
    if "SON DAKİKA" in ilk.upper():
        et.append("#sondakika")
    elif "UYARI" in ilk.upper():
        et.append("#uyarı")
    for kok, etk in (("kar", "#kar"), ("sel", "#sel"), ("çığ", "#çığ"), ("fırtına", "#fırtına"), ("sağanak", "#sağanak"),
                     ("don", "#don"), ("dolu", "#dolu"), ("hortum", "#hortum"), ("yağmur", "#yağmur"), ("sis", "#sis"),
                     ("buzlanma", "#buzlanma"), ("soğuk", "#soğukhava"), ("sıcak", "#sıcakhava")):
        if re.search(rf"(?<![a-zçğıöşü]){kok}", alt):
            et.append(etk)
            break
    m = re.search(r"\|\s*([^:|\n]+?)\s*(?::|felaket)", ilk)
    if m:  # il adı: 'İstanbul' -> #istanbul
        et.append("#" + m.group(1).strip().replace("İ", "i").replace("I", "ı").lower().replace(" ", ""))
    et += ["#meteoroloji", "#bugunhavanasil"]
    return " ".join(dict.fromkeys(et))


IL_OLAY = (("kar", "kar"), ("sel", "sel"), ("çığ", "çığ"), ("heyelan", "heyelan"), ("fırtına", "fırtına"),
           ("hortum", "hortum"), ("sağanak", "sağanak"), ("yağmur", "yağmur"), ("dolu", "dolu"), ("sis", "sis"),
           ("buzlanma", "buzlanma"), ("ayaz", "ayaz"), ("don", "don"), ("soğuk", "soğuk"), ("sıcak", "sıcak"))


def il_etiketleri(c):
    """Bir-iki ili ilgilendiren paylaşıma il etiketi: #İstanbulkar #İstanbulhavadurumu (çok illi listelerde eklenmez)."""
    from uyari_bot import PLAKA
    bas = "\n".join(c.split("\n")[:3]) + "\n" + "\n".join(x for x in c.split("\n") if x.startswith("📍"))
    iller = [il for il in PLAKA[1:] if re.search(rf"(?<![\wçğıöşü]){re.escape(il)}(?![a-zçğıöşü]{{0,1}}[a-zçğıöşü]{{3,}})", bas)]
    iller = [il for il in iller if not any(il != o and il in o for o in iller)]   # "Kars" ⊂ "Karsta" gibi çakışmalar
    if not 1 <= len(iller) <= 2:
        return []
    alt = c.split("\n")[0].lower()
    olay = next((e for k, e in IL_OLAY if re.search(rf"(?<![a-zçğıöşü]){k}", alt)), "")
    et = []
    for il in iller:
        ad = il.replace(" ", "")
        if olay:
            et.append(f"#{ad}{olay}")
        et.append(f"#{ad}havadurumu")
    return et


def caption_duzenle(c, reels=False):
    """Tüm açıklamalar: paylaşma çağrısı en üstte (algoritmanın en güçlü sinyali), kısa takip satırı, en fazla 5 hashtag."""
    satirlar = c.split("\n")
    paylas = next((x for x in satirlar if x.startswith(("📤", "🔁"))), "")
    paylas = re.split(r",\s*takip", paylas)[0].rstrip(" .!") if paylas else ""
    if not paylas or "gönderiyi sevdiklerinle" in paylas:
        paylas = "📤 Ailene ve arkadaşlarına gönder, hazırlıklı olsunlar"
    paylas = "📤 " + paylas.lstrip("📤🔁 ").replace("Hemşehrilerinle paylaş", "Hemşehrilerine gönder") + "!"
    at = re.compile(r"^(📤|🔁)|bildirim|^👉 @bugun|^🔔")
    satirlar = [x for x in satirlar if not at.search(x) and not (reels and "kaydır" in x.lower())]
    takip = "🔔 Takipte kal 👉 @bugun.hava.nasil"
    k = next((i for i, x in enumerate(satirlar) if x.startswith(("Kaynak", "#"))), len(satirlar))
    satirlar[k:k] = ["", takip, ""]
    i = satirlar.index("", 1) if "" in satirlar[1:k] else 1
    satirlar[i:i] = ["", paylas, ""]
    c = re.sub(r"\n{3,}", "\n\n", "\n".join(satirlar)).strip()
    if "#" not in c:  # her açıklamada hashtag olsun (haber, son dakika, uyarı dahil)
        c = c + "\n\n" + otomatik_etiket(c)
    kucuk = lambda t: t.replace("İ", "i").replace("I", "ı").lower()
    ek = [e for e in il_etiketleri(c) if not re.search(re.escape(kucuk(e)) + r"(?![\wçğıöşü])", kucuk(c))]
    if ek:  # il etiketleri en sona eklenir, 5 etiket sınırında öncelikli kalır
        c = c.rstrip() + " " + " ".join(ek)
    c = etiket_sinirla(c)
    if len(c) > 2190 and "🏛️ Valilik kararları:" in c:  # Instagram sınırı 2200: ayrıntılı valilik metinleri kartlarda zaten var
        bas, son = c.split("🏛️ Valilik kararları:", 1)
        j = son.find("Liste yeni")
        c = bas + "🏛️ Valilik kararlarının tam metni kartlarda." + ("\n\n" + son[j:] if j >= 0 else "")
    if len(c) > 2190:  # son çare: sondaki hashtag'leri koruyup ortadan kes
        etk = c[c.rfind("\n#"):] if "\n#" in c else ""
        c = c[:2190 - len(etk) - 2].rstrip() + "…" + etk
    return c


def istek(yol, veri=None, yontem="POST"):
    if veri and veri.get("caption") and yontem == "POST":
        veri = dict(veri, caption=caption_duzenle(veri["caption"], reels=veri.get("media_type") == "REELS"))
    veri = dict(veri or {}, access_token=TOKEN)
    for deneme in range(4):
        if yontem == "GET":
            req = urllib.request.Request(f"{API}/{yol}?{urllib.parse.urlencode(veri)}")
        else:
            req = urllib.request.Request(f"{API}/{yol}", data=urllib.parse.urlencode(veri).encode(), method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            govde = e.read().decode(errors="replace")
            # istek sınırı (#4/#17/#32/#613, is_transient): bekleyip tekrar dene (1, 3, 6 dk)
            if deneme < 3 and re.search(r'"code":\s*(4|17|32|613)\b|"is_transient":\s*true', govde):
                bekle = (60, 180, 360)[deneme]
                print(f"Instagram istek sınırı, {bekle} sn bekleniyor ({yol})", flush=True)
                time.sleep(bekle)
                continue
            raise RuntimeError(f"Instagram hatası ({yol}): {govde}")


_MEDYA_SHA = None


def medya_yukle():
    """Videolar ana dala girmesin (depo şişmesin): yayin/ altındaki tüm .mp4'ler tek commit'le 'medya' dalına
    zorla gönderilir; eski videolar geçmişte birikmez. Döner: commit kimliği."""
    global _MEDYA_SHA
    if _MEDYA_SHA:
        return _MEDYA_SHA
    import tempfile
    videolar = sorted(glob.glob("yayin/**/*.mp4", recursive=True))
    env = dict(os.environ, GIT_INDEX_FILE=os.path.join(tempfile.mkdtemp(), "index"))
    subprocess.run(["git", "add", "-f", *videolar], env=env, check=True)
    agac = subprocess.check_output(["git", "write-tree"], env=env, text=True).strip()
    sha = subprocess.check_output(["git", "-c", "user.name=hava-bot", "-c", "user.email=hava-bot@users.noreply.github.com",
                                   "commit-tree", agac, "-m", "medya"], text=True).strip()
    subprocess.run(["git", "push", "-q", "-f", "origin", f"{sha}:refs/heads/medya"], check=True)
    _MEDYA_SHA = sha
    print("Videolar medya dalına yüklendi:", len(videolar))
    return sha


def url(dosya):
    sha = medya_yukle() if dosya.endswith(".mp4") else subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    return f"https://raw.githubusercontent.com/{REPO}/{sha}/{urllib.parse.quote(dosya)}"


def hazir_bekle(cid, deneme=30):
    for _ in range(deneme):
        d = istek(cid, {"fields": "status_code"}, "GET")
        if d.get("status_code") == "FINISHED":
            return
        if d.get("status_code") == "ERROR":
            raise RuntimeError(f"Instagram görseli işleyemedi: {d}")
        time.sleep(8)  # seyrek sorgu: istek sınırına takılmasın
    raise RuntimeError("Instagram işleme zaman aşımı")


def yayinla(cid):
    hazir_bekle(cid)
    return istek(f"{USER}/media_publish", {"creation_id": cid})["id"]


def karusel(klasor):
    gorseller = sorted(g for g in glob.glob(os.path.join(klasor, "*.jpg"))
                       if not os.path.basename(g).startswith("hikaye") and "kapak" not in os.path.basename(g) and "_reels" not in os.path.basename(g))[:10]
    if len(gorseller) == 1:  # tek sayfa: normal gönderi
        caption = open(os.path.join(klasor, "caption.txt"), encoding="utf-8").read()
        h = istek(f"{USER}/media", {"image_url": url(gorseller[0]), "caption": caption})["id"]
        hazir_bekle(h, deneme=60)
        mid = yayinla(h)
        print("Gönderi paylaşıldı:", mid)
        return mid
    if len(gorseller) < 2:
        sys.exit("Paylaşılacak görsel yok")
    cocuklar = []
    for g in gorseller:
        mp4 = g[:-4] + ".mp4"
        cid = None
        if os.path.exists(mp4):  # hareketli kart (6 sn video)
            try:
                cid = istek(f"{USER}/media", {"media_type": "VIDEO", "video_url": url(mp4), "is_carousel_item": "true"})["id"]
                hazir_bekle(cid, deneme=60)
            except Exception as e:
                print("Hareketli kart yüklenemedi, sabit görsel kullanılıyor:", os.path.basename(g), e)
                cid = None
        if not cid:
            cid = istek(f"{USER}/media", {"image_url": url(g), "is_carousel_item": "true"})["id"]
        cocuklar.append(cid)
    for c in cocuklar:
        hazir_bekle(c, deneme=60)
    caption = open(os.path.join(klasor, "caption.txt"), encoding="utf-8").read()
    kap = istek(f"{USER}/media", {"media_type": "CAROUSEL", "children": ",".join(cocuklar), "caption": caption})["id"]
    mid = yayinla(kap)
    print("Gönderi paylaşıldı:", mid)
    return mid


def reels(klasor, yayinlama=True):
    video = os.path.join(klasor, "reels.mp4")
    if not os.path.exists(video):
        sys.exit("reels.mp4 yok")
    caption = open(os.path.join(klasor, "caption.txt"), encoding="utf-8").read()
    kc = os.path.join(klasor, "kanca.txt")
    if os.path.exists(kc) and open(kc, encoding="utf-8").read().strip():  # dikkat çeken ilk satır
        caption = open(kc, encoding="utf-8").read().strip() + "\n\n" + caption
    mz = os.path.join(klasor, "muzik.txt")
    if os.path.exists(mz):
        caption += f"\n\n🎵 Müzik: {open(mz, encoding='utf-8').read().strip()} (Pixabay)"
    veri = {"media_type": "REELS", "video_url": url(video), "caption": caption, "share_to_feed": "true"}
    kapak = os.path.join(klasor, "reels_kapak.jpg")
    if os.path.exists(kapak):
        veri["cover_url"] = url(kapak)
    ortak_hesap = os.environ.get("ORTAK_HESAP", "").strip().lstrip("@")
    cid, ortak = None, False
    if ortak_hesap and yayinlama:  # ortak gönderi (collab): davet edilen hesap kabul edince onun takipçilerine de çıkar
        try:
            cid = istek(f"{USER}/media", dict(veri, collaborators=json.dumps([ortak_hesap])))["id"]
            ortak = True
            print(f"Ortak gönderi daveti: @{ortak_hesap}")
        except RuntimeError as e:  # ortak kurulamazsa paylaşım kaybolmasın, tek başına paylaşılır
            print(f"@{ortak_hesap} ile ortak gönderi kurulamadı, tek başına paylaşılıyor:", e)
    if not cid:
        cid = istek(f"{USER}/media", veri)["id"]
    hazir_bekle(cid, deneme=60)  # video işleme birkaç dakika sürebilir
    if not yayinlama:
        return print("Reels testi: Instagram videoyu kabul etti ve işledi (yayınlanmadı)")
    mid = istek(f"{USER}/media_publish", {"creation_id": cid})["id"]
    print("Reels paylaşıldı:", mid)
    if ortak:
        ortak_kabul(mid)
    return mid


FB_INSTAGRAM = os.environ.get("FB_INSTAGRAM", "").strip().lstrip("@")


def fb_metni(klasor):
    """Facebook sayfası açıklaması: Instagram açıklamasının aynısı + Instagram hesabına yönlendirme."""
    c = open(os.path.join(klasor, "caption.txt"), encoding="utf-8").read().strip()
    kc = os.path.join(klasor, "kanca.txt")
    if os.path.exists(kc) and open(kc, encoding="utf-8").read().strip():
        c = open(kc, encoding="utf-8").read().strip() + "\n\n" + c
    mz = os.path.join(klasor, "muzik.txt")
    if os.path.exists(mz):
        c += f"\n\n🎵 Müzik: {open(mz, encoding='utf-8').read().strip()} (Pixabay)"
    if FB_INSTAGRAM:
        c += f"\n\n📲 Instagram'da da takip et: instagram.com/{FB_INSTAGRAM}"
    return c


def fb_paylas(klasor):
    """Aynı paylaşımı Instagram hesabına bağlı Facebook Sayfasına da gönderir (Sayfa anahtarı, pages_manage_posts).
    Video varsa sayfa videosu, yoksa hikâye görseli fotoğraf olarak paylaşılır."""
    if not TOKEN.startswith("EAA"):
        sys.exit("Facebook paylaşımı için Sayfa anahtarı (EAA…) gerekli")
    metin = fb_metni(klasor)
    mp4 = os.path.join(klasor, "reels.mp4")
    if os.path.exists(mp4):
        r = istek("me/videos", {"file_url": url(mp4), "description": metin})
    else:
        g = next((os.path.join(klasor, f) for f in ("reels_kapak.jpg", "hikaye.jpg") if os.path.exists(os.path.join(klasor, f))), None)
        if not g:
            sys.exit("Facebook için video ya da görsel yok")
        r = istek("me/photos", {"url": url(g), "message": metin})
    print("Facebook sayfasında paylaşıldı:", r.get("id") or r.get("post_id"))


def ortak_kabul(mid, deneme=8, bekle=15):
    """Ortak gönderi davetini, davet edilen hesap da bizimse onun anahtarıyla (ORTAK_KABUL_TOKEN) kabul eder; elle onay gerekmez.
    Hata paylaşımı etkilemez: kabul olmazsa gönderi ana sayfada kalır, davet Instagram'dan elle onaylanabilir."""
    anahtar = os.environ.get("ORTAK_KABUL_TOKEN", "").strip()
    hesap = os.environ.get("ORTAK_KABUL_USER", "").strip()
    if not (anahtar and hesap):
        print("Ortak davet: kabul anahtarı yok, davet elle onaylanmalı")
        return False
    taban = "https://graph.facebook.com/v21.0" if anahtar.startswith("EAA") else "https://graph.instagram.com/v21.0"
    adres, hata = f"{taban}/{hesap}/collaboration_invites", "davet listede görünmedi"
    for i in range(deneme):
        if i:
            time.sleep(bekle)  # davet karşı hesaba birkaç saniye sonra düşebilir
        try:
            q = urllib.parse.urlencode({"limit": 50, "access_token": anahtar})
            with urllib.request.urlopen(f"{adres}?{q}", timeout=30) as r:
                davetler = [str(x.get("media_id")) for x in json.loads(r.read()).get("data", [])]
            if str(mid) not in davetler:
                continue
            q = urllib.parse.urlencode({"media_id": mid, "accept": "true", "access_token": anahtar}).encode()
            with urllib.request.urlopen(urllib.request.Request(adres, data=q, method="POST"), timeout=30) as r:
                cevap = json.loads(r.read())
            if cevap.get("success"):
                print("Ortak davet otomatik kabul edildi:", mid)
                return True
            hata = str(cevap)
        except Exception as e:
            hata = e.read().decode(errors="replace")[:300] if hasattr(e, "read") else type(e).__name__
    print("::warning::Ortak davet otomatik kabul edilemedi, elle onaylanmalı:", hata)
    return False


def video_paylas(klasor):
    """Hazır dikey videoyu (klasor/reels.mp4 + caption.txt) müzikle hikâye ve Reels olarak paylaşır (ör. pazartesi_bot)."""
    mp4 = os.path.join(klasor, "reels.mp4")
    if not os.path.exists(mp4):
        return print("Video yok, paylaşılmadı")
    caption = open(os.path.join(klasor, "caption.txt"), encoding="utf-8").read()
    yeni = muzik_degistir(mp4, 0)
    if yeni:
        mp4 = yeni[0]
        caption += f"\n\n🎵 Müzik: {yeni[1]} (Pixabay)"
    caption = etiket_sinirla(caption)[:2190]
    try:
        h = istek(f"{USER}/media", {"video_url": url(mp4), "media_type": "STORIES"})["id"]
        hazir_bekle(h, deneme=60)
        print("Hikâye:", yayinla(h))
    except Exception as e:
        print("Hikâye paylaşılamadı:", e)
    veri = {"media_type": "REELS", "video_url": url(mp4), "caption": caption,
            "share_to_feed": "true", "thumb_offset": "2500"}  # kapak: soru ekranı
    ortak_hesap = os.environ.get("ORTAK_HESAP", "").strip().lstrip("@")
    g = None
    if ortak_hesap:
        try:
            g = istek(f"{USER}/media", dict(veri, collaborators=json.dumps([ortak_hesap])))["id"]
            hazir_bekle(g, deneme=60)
            print(f"Ortak gönderi daveti: @{ortak_hesap}")
        except Exception as e:  # ortak kurulamazsa günlük paylaşım kaybolmasın, tek başına paylaşılır
            print(f"@{ortak_hesap} ile ortak gönderi kurulamadı, tek başına paylaşılıyor:", e)
            g = None
    ortak = bool(g)
    if not g:
        g = istek(f"{USER}/media", veri)["id"]
        hazir_bekle(g, deneme=60)
    mid = yayinla(g)
    print("Reels:", mid)
    if ortak:
        ortak_kabul(mid)


def genel(klasor):
    """Türkiye geneli yorum kartını (genel_reels.jpg, 9:16) ayrıca müzikli Reels olarak paylaşır."""
    from hareket import hareketlendir
    jpg = os.path.join(klasor, "genel_reels.jpg")
    if not os.path.exists(jpg):
        sys.exit("genel_reels.jpg yok")
    cap = open(os.path.join(klasor, "caption.txt"), encoding="utf-8").read()
    try:
        sahne = json.load(open(os.path.join(klasor, "ozet.json"), encoding="utf-8")).get("sahne", "")
    except Exception:
        sahne = ""
    ef = {"karli": "kar", "yagmurlu": "yagmur", "firtinali": "firtina"}.get(sahne)
    if ef is None:  # özet yoksa yorumdan
        cl = cap.lower()
        ef = "kar" if "kar yağış" in cl else "yagmur" if "yağmur" in cl else None
    try:  # hareketli haber yazısı (sayaç, daktilo, karaoke, çarpma); olmazsa eski sabit kart
        from yazi_anim import genel_video
        mp4 = genel_video(klasor, jpg[:-4] + "_yazi.mp4")
    except Exception as e:
        print("Hareketli yazı üretilemedi, sabit kart:", e, flush=True)
        mp4 = hareketlendir(jpg, ef, jpg[:-4] + "_8sn.mp4", sure=8, soluk=[(0, .2, 1, .85)])
    m = muzik_degistir(mp4, 6)
    if m:
        mp4, sanatci = m
        cap += f"\n\n🎵 Müzik: {sanatci} (Pixabay)"
    cap = cap.replace("bölge bölge hava durumu", "hava durumu yorumu", 1) + "\n\n👉 Bölge bölge kartlar profilde!"
    veri = {"media_type": "REELS", "video_url": url(mp4), "caption": cap, "share_to_feed": "true", "cover_url": url(jpg)}
    cid = istek(f"{USER}/media", veri)["id"]
    hazir_bekle(cid, deneme=60)
    mid = istek(f"{USER}/media_publish", {"creation_id": cid})["id"]
    print("Genel yorum Reels paylaşıldı:", mid)
    return mid


AKIS_SINIRI = 3          # uyarı/haber/yurt geneli kartlarından günde en fazla bu kadarı akışa (Reels) düşer, gerisi sadece hikâye
OKUL_KAPANIS = "Bizi takip etmeyi unutma, bu haberi sevdiklerinle paylaş!"
SESSIZ = (23, 0), (6, 30)  # bu saatler arası paylaşım yok (kırmızı uyarı hikâyesi hariç); kartlar kuyrukta bekler
KUYRUK_OMRU = 14 * 3600    # saniye: bundan eski kartlar artık paylaşılmaz
UYARI_KLASORLERI = ("yayin/uyari", "yayin/ozel", "yayin/ulke")


def _simdi():
    import datetime
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3)))


def akis_sayisi():
    bugun = _simdi().date().isoformat()
    n = 0
    for k in UYARI_KLASORLERI:
        try:
            d = json.load(open(os.path.join(k, "akis.json"), encoding="utf-8"))
            n += d.get("n", 0) if d.get("tarih") == bugun else 0
        except Exception:
            pass
    return n


def akis_say(klasor):
    yol, bugun = os.path.join(klasor, "akis.json"), _simdi().date().isoformat()
    d = json.load(open(yol, encoding="utf-8")) if os.path.exists(yol) else {}
    d = d if d.get("tarih") == bugun else {"tarih": bugun, "n": 0}
    d["n"] += 1
    json.dump(d, open(yol, "w", encoding="utf-8"))


def olay_ortaklari(p, klasor):
    """Hava olayı gönderisinde adı geçen ortak illerin (ortaklar.json) birer sayfası, en çok 3 (Instagram sınırı).
    Yalnız il sayfaları (ilçe sayfası il merkezi tahminiyle eşleşmez); okul tatili ve Sivas sayfasının kendi paylaşımı hariç.
    İlin sayfaları gönderiden gönderiye sırayla döner. (Serdar, 28 Ara 2026)"""
    import datetime as _dt, zlib
    if os.environ.get("ORTAK_OLAY", "1") == "0" or os.environ.get("IG_USER_ID") == "17841458438467204":
        return []
    if "okul" in klasor or p.get("okul_anim") or (p.get("haber") or {}).get("okul"):
        return okul_ortaklari(p)[0]
    kok = os.path.dirname(os.path.abspath(__file__))
    try:
        ortaklar = json.load(open(os.path.join(kok, "ortaklar.json"), encoding="utf-8"))
        from ilce_ozel import SAYFALAR
        ilceler = {S["ilce"] for S in SAYFALAR.values()}
    except Exception as e:
        print("Ortak sayfalar okunamadı:", e); return []
    metin = p.get("caption", "")
    yer = {}
    for il, sayfalar in ortaklar.items():
        if il in ilceler or not sayfalar: continue
        m = re.search(rf"(?<![\wçğıöşüÇĞİÖŞÜ]){re.escape(il)}(?![a-zçğıöşü])", metin)
        if m: yer[il] = m.start()
    secim = []
    for il in sorted(yer, key=yer.get)[:3]:
        s = ortaklar[il]
        secim.append(s[(zlib.crc32(p["gorsel"].encode()) + _dt.date.today().toordinal()) % len(s)])
    return secim


def okul_ortaklari(p):
    """Okul tatili haberinde tatil olan ortak illerin sayfaları: (gönderiye eklenecek en çok 3 sayfa, ayrı kopya gidecek kalanlar).
    İl sayfası ilin herhangi bir yerinde tatil varsa; ilçe sayfası (Elbistan, Ortaköy) il geneli ya da kendi ilçesi listedeyse.
    Önce her ilden bir sayfa eklenir, kalan yerler sırayla dolar. (Serdar, 29 Ara 2026)"""
    if os.environ.get("ORTAK_OLAY", "1") == "0" or os.environ.get("IG_USER_ID") == "17841458438467204":
        return [], []
    iller = (p.get("okul_anim") or {}).get("iller") or []
    if not iller:
        return [], []
    kok = os.path.dirname(os.path.abspath(__file__))
    try:
        ortaklar = json.load(open(os.path.join(kok, "ortaklar.json"), encoding="utf-8"))
        from ilce_ozel import SAYFALAR
        ilce_il = {S["ilce"]: S["il"] for S in SAYFALAR.values()}
    except Exception as e:
        print("Ortak sayfalar okunamadı:", e); return [], []
    tatil = {}  # il -> None (il geneli ya da ilçeler belirsiz) | {ilçeler}
    for x in iller:
        il, _, ic = x.partition(" (")
        ic = ic.rstrip(")")
        ilc = {y.strip() for y in ic.split(",")} if ic and "bazı" not in ic and "taşımalı" not in ic else None
        tatil[il.strip()] = ("tum" if not ic or "taşımalı" in ic else ilc)  # "bazı ilçeler": ilçe sayfası için belirsiz
    sira = []  # [[il sayfaları], ...] tatil listesindeki sırayla
    for ad, sayfalar in ortaklar.items():
        if not sayfalar: continue
        if ad in ilce_il:
            k = tatil.get(ilce_il[ad], "yok")
            if k == "tum" or (isinstance(k, set) and ad in k): sira.append((list(tatil).index(ilce_il[ad]), list(sayfalar)))
        elif ad in tatil:
            sira.append((list(tatil).index(ad), list(sayfalar)))
    gruplar = [s for _, s in sorted(sira, key=lambda x: x[0])]
    secim = [g[0] for g in gruplar] + [x for g in gruplar for x in g[1:]]
    return secim[:3], secim[3:]


def uyari(klasor, yalniz=None, basla=None):
    """Uyarı / son dakika / yurt geneli kartları kuyruğa girer; her çalışmada kuyruk paylaşılır:
    hikâye hareketli müzikli video, akışa Reels (günde en fazla AKIS_SINIRI). Gece sessiz saatlerde beklenir,
    hata olursa sonraki çalışmada tekrar denenir (en fazla 3 kez).
    Haberler (kar, yağmur, ayaz ...) burada yalnız kuyruğa girer; haber_sira.py onları en az 30 dakika arayla tek tek
    paylaştırır (yalniz: o haberin görseli, basla: yayından hemen önce çağrılır). Döner: "tam", "hikaye" (Reels'i sonra yeniden denenecek)
    ya da None (hiçbir şey çıkmadı)."""
    import haber_sira
    cikti, cikanlar = None, []
    from hareket import hareketlendir, tur_bul, guvenli_alan
    kyol = os.path.join(klasor, "kuyruk.json")
    kuyruk = json.load(open(kyol, encoding="utf-8")) if os.path.exists(kyol) else []
    yol = os.path.join(klasor, "paylasim.json")
    simdi = _simdi()
    if os.path.exists(yol) and not yalniz:
        mevcut = {p["gorsel"] for p in kuyruk}
        for p in json.load(open(yol, encoding="utf-8")):
            if p.get("paylasildi") or p["gorsel"] in mevcut:
                continue
            if "kapali_yollar" in p["gorsel"]:  # kapalı yollar: sadece en güncel liste beklesin
                kuyruk = [q for q in kuyruk if "kapali_yollar" not in q["gorsel"]]
            kuyruk.append(dict(p, eklendi=simdi.timestamp(), deneme=0))
        json.dump([], open(yol, "w", encoding="utf-8"))  # kuyruğa alındı: aynı kart sonraki çalışmada yeniden eklenmesin
    omur = lambda p: 20 * 3600 if haber_sira.haber_mi(p) else KUYRUK_OMRU
    kuyruk = [p for p in kuyruk if simdi.timestamp() - p.get("eklendi", 0) < omur(p) and p.get("deneme", 0) < 3]
    if kuyruk:  # çıkan haberler haber_durum.json'da da yazılı (yayin/ulke kuyruğunu yalnız gunluk_hava.yml değiştirir)
        try:
            cikan = haber_sira.oku()["haber"]
            kuyruk = [p for p in kuyruk if cikan.get(p["gorsel"], {}).get("durum") not in ("cikti", "deneniyor")]
            for p in kuyruk:
                if cikan.get(p["gorsel"], {}).get("hikaye_ok"): p["hikaye_ok"] = True
        except Exception as e:
            print("Haber sırası okunamadı:", e)
    kuyruk = [q for q in kuyruk if "kapali_yollar" not in q["gorsel"]]  # kapalı yol paylaşımları kaldırıldı

    def kaydet():
        if yalniz and klasor == "yayin/ulke": return
        json.dump(kuyruk, open(kyol, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    kaydet()
    if not kuyruk:
        return print("Bekleyen uyarı yok")
    sa = (simdi.hour, simdi.minute)
    gece = sa >= SESSIZ[0] or sa < SESSIZ[1]
    sayac = 0
    for p in list(kuyruk):
        if yalniz and p["gorsel"] != yalniz: continue
        if not yalniz and haber_sira.haber_mi(p):
            print("Haber sırasına girdi:", os.path.basename(p["gorsel"])); continue
        kirmizi = "_red" in p["gorsel"] or "KIRMIZI" in p.get("caption", "").upper()
        if p.get("acil"):  # okul tatili gibi zamanı geçince anlamsızlaşan haberler: gece de, sınırsız paylaşılır
            gece, kirmizi = False, True
        if gece and not kirmizi:
            print("Sessiz saat, sabaha bekliyor:", os.path.basename(p["gorsel"]))
            continue
        ist_ank = bool(re.search(r"İstanbul|Ankara", " ".join(p.get("caption", "").split("\n")[:3]), re.I))  # büyük şehir haberi: ayrıca Reels
        reels_ister = (p.get("tur") != "hikaye" or ist_ank) and not p.get("reels_ok")
        if reels_ister and (gece or (akis_sayisi() >= AKIS_SINIRI and not kirmizi and not ist_ank)):
            if gece:
                reels_ister = False  # kırmızı uyarı gece: şimdi hikâye, Reels sabah
            else:
                print("Günlük akış sınırı dolu, sadece hikâye:", os.path.basename(p["gorsel"]))
                p["reels_ok"] = "sinir"
                reels_ister = False
        if p.get("hikaye_ok") and not reels_ister:
            if not gece:
                kuyruk.remove(p); cikti = "tam" if yalniz else cikti
            kaydet()
            continue
        p["deneme"] = p.get("deneme", 0) + 1
        kaydet()
        try:
            mp4, yeni_tasarim = None, False
            if p.get("haber"):  # haber (kar, ayaz, uyarı, okul tatili ...): kırmızı siyah "SON DAKİKA" tasarımı, sesi ve il listesi içinde
                try:
                    import haber_kirmizi
                    mp4 = haber_kirmizi.uret(p["haber"], p["gorsel"][:-4] + "_kirmizi.mp4")
                    yeni_tasarim = True
                except Exception as e:
                    print("::warning::Kırmızı siyah tasarım üretilemedi, önceki tasarım kullanılıyor:", e)
                    mp4 = None
            try:
                if yeni_tasarim: raise StopIteration
                # efekt türü kaydın kendisinden (ör. KAR -> kar); yoksa başlık satırından tahmin
                tur = p["hareket"] if "hareket" in p else tur_bul(p.get("caption", "").split("\n")[0])
                # yazı panellerinde (kartın alt yarısı) kar/yağmur soluk: yazı okunur kalsın
                mp4 = hareketlendir(p["gorsel"], tur, sure=p.get("ilk_sure", 6), soluk=p.get("soluk", [(0, .4, 1, .9)]))
                guvenli_alan(mp4)  # hikâye ve Reels tam ekranda kırpılmasın
            except StopIteration:
                pass
            except Exception as e:
                print("Hareketli kart üretilemedi:", e)
                try:  # sade (yakınlaşan) video
                    mp4 = hareketlendir(p["gorsel"], None, sure=p.get("ilk_sure", 6))
                    guvenli_alan(mp4)
                except Exception as e:
                    print("Video üretilemedi:", e)
                    mp4 = None
            ekler = [] if yeni_tasarim else p.get("ek") or []
            ekler = [ekler] if isinstance(ekler, str) else ekler
            ekler = [e for e in ekler if os.path.exists(e)]
            anim = None
            if mp4 and p.get("okul_anim") and not yeni_tasarim:  # okul tatili: iller listesi hareketli (iller tek tek belirir)
                try:
                    import datetime as _dt
                    from okul_anim import uret
                    oa = p["okul_anim"]
                    anim = uret(oa["iller"], _dt.date.fromisoformat(oa["gun"]), _dt.datetime.fromisoformat(oa["simdi"]),
                                mp4[:-4] + "_liste.mp4")[0]
                    guvenli_alan(anim)
                except Exception as e:
                    print("Hareketli il listesi üretilemedi, sabit liste sayfaları kullanılacak:", e)
                    anim = None
                    ekler = [e for e in p.get("liste_ek", []) if os.path.exists(e)] + ekler
            if mp4 and (ekler or anim):  # 2., 3. ... sayfa (iller/ilçeler listesi, karar kartları): kartın ardından gelir
                try:
                    parcalar = [mp4] + ([anim] if anim else [])
                    for e in ekler:
                        sn = (p.get("ek_sure") or {}).get(os.path.basename(e), 4)  # yazı çoksa sayfa daha uzun kalır
                        mb = hareketlendir(e, tur, sure=sn, soluk=[(0, .25, 1, .9)])
                        guvenli_alan(mb)
                        parcalar.append(mb)
                    birlesik = mp4[:-4] + "_iki.mp4"
                    girdi = sum((["-i", x] for x in parcalar), [])
                    n = len(parcalar)
                    bw, bh = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                                      "stream=width,height", "-of", "csv=p=0", mp4], text=True).strip().split(",")[:2]
                    fc = "".join(f"[{i}:v]fps=30,scale={bw}:{bh},setsar=1[v{i}];" for i in range(n)) + "".join(f"[v{i}]" for i in range(n)) + \
                        f"concat=n={n}:v=1:a=0,format=yuv420p[v]"
                    subprocess.run(["ffmpeg", "-y", "-loglevel", "error"] + girdi + ["-filter_complex", fc, "-map", "[v]",
                                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-movflags", "+faststart", birlesik],
                                   check=True)
                    mp4 = birlesik
                except Exception as e:
                    print("İl listesi sayfası eklenemedi:", e)
            if mp4 and p.get("anons") and not yeni_tasarim:  # kısa sesli anons (ilk kartın üstünde); olmazsa sessiz devam
                try:
                    from ses import oku, okunur, seslendir, kapanis_ekle
                    sy, dd = oku(okunur(p["anons"]), mp4[:-4] + "_anons.mp3")  # hızlandırılmaz: süre konuşmaya göre uzar
                    try:  # Reels'in sonunda kapanış: takip et + paylaş (ortak il gönderilerinde yok; onlar bu yoldan geçmez)
                        ky, kd = oku(OKUL_KAPANIS, mp4[:-4] + "_kapanis.mp3")
                        vs = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                                            "-of", "csv=p=0", mp4], text=True).strip())
                        bosluk = max(0.6, vs - 0.9 - dd - kd - 0.5)  # kapanış videonun son saniyelerine denk gelsin
                        tum = mp4[:-4] + "_anons_tum.mp3"
                        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", sy, "-f", "lavfi", "-t", f"{bosluk:.2f}",
                                        "-i", "anullsrc=r=24000:cl=mono", "-i", ky, "-filter_complex",
                                        "[0:a]aresample=24000,aformat=channel_layouts=mono[a];[2:a]aresample=24000,aformat=channel_layouts=mono[c];"
                                        "[a][1:a][c]concat=n=3:v=0:a=1[o]", "-map", "[o]", tum], check=True)
                        sy, dd = tum, dd + bosluk + kd
                    except Exception as e:
                        print("Kapanış seslendirmesi eklenemedi:", e)
                    mp4 = seslendir(mp4, sy, dd, mp4[:-4] + "_sesli.mp4")
                    kapanis_ekle(mp4)  # sonda takip çağrısı
                except Exception as e:
                    print("Sesli anons eklenemedi:", e)
            caption = p["caption"][:2190]  # Instagram açıklama sınırı 2200
            if mp4:  # sel, hortum, kapalı yol dahil tüm uyarı/haber videolarına müzik
                ilk = caption.split("\n")[0]
                ciddi = bool(re.search(r"SEL|HORTUM|FIRTINA|KAPAN|KAPALI|ÇIĞ|DOLU|TURUNCU|KIRMIZI|TAŞKIN|HEYELAN", ilk.upper()))
                yeni = muzik_degistir(mp4, sayac, ciddi)
                sayac += 1
                if yeni:
                    mp4 = yeni[0]
                    if "🎵" not in caption:
                        caption += f"\n\n🎵 Müzik: {yeni[1]} (Pixabay)"
            if basla: url(mp4 or p["gorsel"]); basla()  # video yüklendi, saati gelince yayınlanır
            if not p.get("hikaye_ok"):
                hik = None
                if mp4:
                    try:
                        hik = istek(f"{USER}/media", {"video_url": url(mp4), "media_type": "STORIES"})["id"]
                        hazir_bekle(hik, deneme=60)
                    except Exception as e:
                        print("Hareketli hikâye yüklenemedi, sabit görsel:", e)
                        hik = None
                if not hik:
                    hik = istek(f"{USER}/media", {"image_url": url(p["gorsel"]), "media_type": "STORIES"})["id"]
                print("Hikâye:", yayinla(hik))
                p["hikaye_ok"] = True; cikti = "hikaye"; cikanlar.append(p["gorsel"])
                kaydet()
            if reels_ister:
                if not mp4:
                    raise RuntimeError("video yok, Reels sonra tekrar denenecek")
                rv = {"media_type": "REELS", "video_url": url(mp4), **({"thumb_offset": "0"} if yeni_tasarim else {"cover_url": url(p["gorsel"])}),
                      "caption": caption, "share_to_feed": "true"}
                ortak = olay_ortaklari(p, klasor)
                g = None
                if ortak:  # olaydan etkilenen ortak illerin birer sayfası gönderiye ortak olarak eklenir (ek paylaşım yok)
                    try:
                        g = istek(f"{USER}/media", dict(rv, collaborators=json.dumps(ortak)))["id"]
                        print("Ortak sayfalar eklendi:", ", ".join("@" + x for x in ortak))
                    except Exception as e:
                        print("::warning::Ortak sayfalar eklenemedi, gönderi tek başına çıkacak:", e)
                if not g:
                    g = istek(f"{USER}/media", rv)["id"]
                hazir_bekle(g, deneme=60)
                try:
                    print("Reels:", yayinla(g))
                except Exception as e:
                    if not yalniz: raise
                    print("::warning::Reels yayın sonucu belirsiz, iki kez çıkmasın diye yeniden denenmeyecek:", e)
                p["reels_ok"] = True; cikti = "tam"
                akis_say(klasor)
                kalan = okul_ortaklari(p)[1] if p.get("okul_anim") else []
                for j, sayfa in enumerate(kalan):  # gönderiye sığmayan ortak sayfalara 10'ar dakika arayla ayrı kopya
                    time.sleep(600)
                    try:
                        km, kc = mp4, caption
                        yeni = muzik_degistir(mp4, sayac + j + 1, True)
                        if yeni:
                            km, kc = yeni[0], re.sub(r"🎵 Müzik: .*\(Pixabay\)", f"🎵 Müzik: {yeni[1]} (Pixabay)", caption)
                        kv = {"media_type": "REELS", "video_url": url(km), **({"thumb_offset": "0"} if yeni_tasarim else {"cover_url": url(p["gorsel"])}),
                              "caption": kc, "share_to_feed": "false", "collaborators": json.dumps([sayfa])}
                        kg = istek(f"{USER}/media", kv)["id"]; hazir_bekle(kg, deneme=60)
                        print(f"Okul tatili kopyası paylaşıldı (ortak: @{sayfa}):", yayinla(kg))
                    except Exception as e:
                        print(f"::warning::Okul tatili kopyası @{sayfa} paylaşılamadı:", e)
            if not (gece and p.get("tur") != "hikaye" and not p.get("reels_ok")):
                kuyruk.remove(p); cikti = "tam"
        except Exception as e:
            print("Paylaşılamadı, sonraki çalışmada tekrar denenecek:", os.path.basename(p["gorsel"]), e)
        kaydet()
    if cikti and not yalniz: haber_sira.haber_cikti(cikanlar)
    return cikti


def ozel(gorsel_yolu, il, sadece=None):
    """İle özel Reels'i ortak sayfalarla Collab olarak paylaşır. Her ortak sayfaya AYRI ve FARKLI içerik
    (bugün / yarın / sonraki günler; liste.txt) gider: ortaklar birbirini görmez, Instagram kopya saymaz.
    Bizim ızgarada yalnız 'bugün' Reels'i görünür; diğerleri sadece Reels sekmesinde. 10 dk arayla, farklı müzikle."""
    import datetime, time
    ortak = json.load(open("ortaklar.json", encoding="utf-8")).get(il, []) if os.path.exists("ortaklar.json") else []
    if sadece:  # elle tetiklemede sadece belirtilen sayfa(lar)a davet (ör. yeni ortak için ilk gönderi)
        ortak = [x.strip().lstrip("@") for x in sadece.split(",") if x.strip()]
    lst = os.path.join(os.path.dirname(gorsel_yolu), "liste.txt")
    varyantlar = [x for x in open(lst).read().split() if os.path.exists(x)] if os.path.exists(lst) else []
    if gorsel_yolu not in varyantlar:
        varyantlar = [gorsel_yolu] + varyantlar
    varyantlar = [v for v in varyantlar if os.path.exists(v[:-4] + ".mp4")]
    if not varyantlar:
        return print(f"{il}: video yok, paylaşılmadı")
    n = max(1, len(ortak))
    kay = 0  # her sayfanın tasarımı sabit: ortaklar.json'daki sırası = tasarım (1. sayfa klasik, 2. gökyüzü...)
    for k in range(n):
        grup = [ortak[(k + kay) % n]] if ortak else []
        g = varyantlar[k % len(varyantlar)]
        mp4 = g[:-4] + ".mp4"
        caption = open(g[:-4] + ".txt", encoding="utf-8").read()
        v = {"media_type": "REELS", "video_url": url(mp4), "cover_url": url(g[:-4] + "_kapak.jpg"), "caption": caption,
             "share_to_feed": "true" if k == 0 else "false"}
        if k:
            time.sleep(600)
            yeni = muzik_degistir(mp4, k)
            if yeni:
                v["video_url"], sanatci = url(yeni[0]), yeni[1]
                v["caption"] = re.sub(r"🎵 Müzik: .*\(Pixabay\)", f"🎵 Müzik: {sanatci} (Pixabay)", v["caption"])
        try:
            if grup:
                try:
                    cid = istek(f"{USER}/media", dict(v, collaborators=json.dumps(grup)))["id"]
                except RuntimeError as e:  # tek başına kopya paylaşmamak için bu sayfayı atla
                    print(f"Reels: @{grup[0]} için ortak gönderi kurulamadı, atlandı:", e)
                    continue
            else:
                cid = istek(f"{USER}/media", v)["id"]
            hazir_bekle(cid, deneme=60)
            print(f"{il} Reels ({os.path.basename(g)}) paylaşıldı" + (f" (ortak: @{grup[0]})" if grup else "") + ":", yayinla(cid))
        except Exception as e:
            print(f"{il} Reels paylaşılamadı" + (f" (@{grup[0]})" if grup else "") + ":", e)


def muzik_degistir(mp4, k, ciddi=False):
    """Aynı videonun farklı müzikli kopyası (k. ortak / k. uyarı için). Döner: (yol, sanatçı) ya da None.
    ciddi=True (sel, hortum, kapalı yol...): neşeli ("happy/cheerful") parçalar kullanılmaz."""
    parcalar = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "muzik", "*.mp3")))
    if ciddi:
        parcalar = [p for p in parcalar if not re.search(r"happy|cheerful", os.path.basename(p))] or parcalar
    if not parcalar:
        return None
    import datetime
    parca = parcalar[(datetime.date.today().toordinal() + 5 + k * 3) % len(parcalar)]
    out = mp4[:-4] + f"_m{k}.mp4"
    if os.path.exists(mp4[:-4] + "_konusma.mp4"):  # il Reels'inde yorum sesli: müziksiz sesli sürümün altına yeni müzik
        mp4 = mp4[:-4] + "_konusma.mp4"
    try:
        konusma = bool(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", mp4],
                                      capture_output=True, text=True).stdout.strip())
        if konusma:  # videoda sesli okuma var: müzik altta kısık çalar
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp4, "-ss", "8", "-i", parca, "-filter_complex",
                            "[1:a]volume=0.16,afade=t=in:d=0.8[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
                            "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                            "-movflags", "+faststart", out], check=True)
        else:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp4, "-ss", "8", "-i", parca, "-map", "0:v", "-map", "1:a",
                            "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-af", "afade=t=in:d=0.8", "-shortest",
                            "-movflags", "+faststart", out], check=True)
    except Exception as e:
        print("Müzik değiştirilemedi:", e)
        return None
    global _MEDYA_SHA
    _MEDYA_SHA = None  # yeni dosya medya dalına yüklensin
    ad = os.path.basename(parca)[3:-4].split("-")[0]
    return out, {"alex": "Alex Morgan", "atlasaudio": "AtlasAudio", "nastelbom": "Nastelbom",
                 "velariomusic": "VelarioMusic", "andriig": "AndriiG"}.get(ad, ad)


if __name__ == "__main__":
    if not TOKEN:
        sys.exit("IG_TOKEN tanımlı değil – Instagram paylaşımı atlandı")
    komut = sys.argv[1] if len(sys.argv) > 1 else "kontrol"
    if komut == "kontrol":
        print(f"Anahtar uzunluğu: {len(TOKEN)} karakter, başlangıcı: {TOKEN[:4]}… ; kullanıcı no uzunluğu: {len(USER)}")
        if API.startswith("https://graph.facebook"):
            print(istek(USER, {"fields": "id,username,followers_count"}, "GET"))
        else:
            print(istek("me", {"fields": "user_id,username,account_type"}, "GET"))
    elif komut == "karusel":
        karusel(sys.argv[2])
    elif komut == "reels":
        reels(sys.argv[2])
    elif komut == "genel":
        genel(sys.argv[2])
    elif komut == "fb":
        fb_paylas(sys.argv[2])
    elif komut == "fb-metin":
        print(fb_metni(sys.argv[2]))
    elif komut == "reels-test":
        reels(sys.argv[2], yayinlama=False)
    elif komut == "hikaye":
        h = istek(f"{USER}/media", {"image_url": url(sys.argv[2]), "media_type": "STORIES"})["id"]
        hazir_bekle(h)
        print("Hikâye:", yayinla(h))
    elif komut == "ozel":
        ozel(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None)
    elif komut == "video":
        video_paylas(sys.argv[2])
    elif komut == "uyari":
        uyari(sys.argv[2])
