"""@bugun.hava.nasil haberleri (yağmur, kar, ayaz ve don, sis, son dakika ...) sırayla çıkar (Serdar, 27 Ara 2026: "aralarında en az 30 dakika ara olsun").
- Her çalışmada en fazla bir haber paylaşılır; bir öncekinin üstünden en az 30 dakika geçmiş olur. Önemli olan önce, kalan kuyrukta bekler.
- Haber, saatli paylaşımların (06:00 ... 22:00) hemen yanına konmaz. Son dakika olayları (sel, fırtına, kaza) yalnız 30 dakikayı bekler.
- Resmî MGM uyarısı ve okul tatili beklemez; onlardan sonra gelen haber yine 30 dakika bekler.
- Beklerken günü geçen haber atılır.
- Günde en fazla 5 haber, çoğu sabah (Serdar, 29 Ara 2026): 12:00'den önce en çok 4, sonrasında en çok 2.
  Resmî MGM uyarısı ve okul tatili sınıra takılmaz ama sayılır.
Durum haber_durum.json'da ve doğrudan origin/main'e yazılır (yayından önce ve sonra): çalışma yarıda kalsa da haber iki kez çıkmaz.

  python haber_sira.py        sıradaki haberi paylaşır (uyarilar.yml'nin son adımı)"""
import datetime, json, os, re, subprocess, sys, tempfile, time

TR = datetime.timezone(datetime.timedelta(hours=3))
DURUM = "haber_durum.json"
ARA = 30 * 60             # iki haber arası en az (sn)
EN_COK_BEKLE = 20 * 60    # bir çalışmada en fazla bu kadar beklenir; daha uzunsa sonraki çalışmaya kalır
HAZIRLIK = 3 * 60         # videonun hazırlanma payı
KLASORLER = ("yayin/uyari", "yayin/ulke", "yayin/ozel")
ONEM = ["KAR", "YAGIS", "RUZGAR", "AYAZ", "SOGUK", "YAGMUR", "SIS", "SICAK", "GUNES"]
SON_SAAT = 22 * 60 + 58   # 23:00'te sessiz saat başlar
GUNLUK = 5                # günde en fazla haber
SABAH_EN_COK, SONRA_EN_COK, OGLE = 4, 2, 12


def simdi(): return datetime.datetime.now(TR)


def saatler(gun):
    """Sayfadaki saatli paylaşımların gerçek çıkış dakikaları"""
    L = ["06:00", "06:30", "07:00", "07:30", "08:00", "08:30", "17:05", "19:05", "20:25", "21:00", "21:30", "22:00"]
    if gun.weekday() == 2: L.append("12:05")
    if gun.weekday() == 4: L += ["18:00", "18:30"]
    return [int(x[:2]) * 60 + int(x[3:]) for x in L]


def haber_mi(p): return not p.get("acil") and "_uyari_" not in os.path.basename(p["gorsel"])


def son_dakika_mi(p): return p.get("caption", "").startswith("🔴 SON DAKİKA")


def onem(p):
    if son_dakika_mi(p): return 0
    ad = os.path.basename(p["gorsel"]).upper()
    if ad.startswith("HABER_"): return 1
    return 2 + next((i for i, t in enumerate(ONEM) if f"_{t}_" in ad), len(ONEM))


def gunu_gecti(p, t):
    """Kuyrukta beklerken anlamını yitiren haber: tahmin günü geldi ya da 'yarın' / 'bugün' diyen kart ertesi güne kaldı"""
    eklendi = datetime.datetime.fromtimestamp(p.get("eklendi", t.timestamp()), TR).date()
    tarih = (p.get("haber") or {}).get("tarih") or ""
    if tarih and tarih < t.date().isoformat(): return True
    if eklendi == t.date(): return False
    metin = (p.get("caption", "") + json.dumps(p.get("haber") or {}, ensure_ascii=False) + str(p.get("anons", ""))).replace("I", "ı").replace("İ", "i").lower()
    return bool(tarih and tarih <= t.date().isoformat()) or bool(re.search(r"\b(yarın|bugün|bu gece|bu akşam|bu sabah)", metin))


def uygun_an(p, son, t):
    """Haberin çıkabileceği ilk an (datetime) ya da None (bugün uygun an yok)"""
    bas = max(t.timestamp() + HAZIRLIK, son + ARA)
    x = datetime.datetime.fromtimestamp(bas, TR)
    if x.date() != t.date(): return None
    ek = 0 if x.timestamp() % 60 == 0 else 1
    d = x.hour * 60 + x.minute; S = [] if son_dakika_mi(p) else saatler(t.date())
    for k in range(d + ek, SON_SAAT + 1):
        pay = 25 if k < 19 * 60 + 30 else 12   # akşam paylaşımları sık: haber ikisinin ortasına
        if k >= 390 and all(abs(k - s) >= pay for s in S):
            return x if k == d + ek and not S else t.replace(hour=k // 60, minute=k % 60, second=0, microsecond=0)
    return None


def bugun_cikanlar(d, gun):
    """O gün çıkan haberlerin saatleri (kuyruktan çıkanlar + beklemeden çıkan uyarı / tatil)"""
    an = {g: v.get("ilk", v.get("an", 0)) for g, v in d["haber"].items() if v.get("durum") in ("cikti", "deneniyor") or v.get("hikaye_ok")}
    an.update(d.get("anlik", {}))
    x = [datetime.datetime.fromtimestamp(a, TR) for a in an.values()]
    return [t for t in x if t.date() == gun]


def sinirda(d, an):
    """an saatinde sıradan bir haber daha çıkamıyorsa nedeni, çıkabiliyorsa None"""
    L = bugun_cikanlar(d, an.date())
    if len(L) >= GUNLUK: return f"günlük {GUNLUK} haber sınırı dolu"
    if an.hour < OGLE and len(L) >= SABAH_EN_COK: return f"sabah {SABAH_EN_COK} haber çıktı, kalan yer öğleden sonraya"
    if an.hour >= OGLE and sum(t.hour >= OGLE for t in L) >= SONRA_EN_COK: return f"öğleden sonra {SONRA_EN_COK} haber sınırı dolu"
    return None


# ---- durum (origin/main'de tek dosya) ----
def git(*a, **k): return subprocess.run(["git", *a], capture_output=True, text=True, check=True, **k).stdout.strip()


def oku():
    git("fetch", "-q", "origin", "main")
    try: d = json.loads(git("show", "FETCH_HEAD:" + DURUM))
    except (subprocess.CalledProcessError, ValueError): d = {}
    d.setdefault("son", 0); d.setdefault("haber", {}); return d


def yaz(degistir):
    """origin/main'in ucuna tek dosyalık commit; araya başka commit girerse baştan okur"""
    for i in range(8):
        d = oku(); degistir(d); esik = time.time() - 4 * 86400
        d["haber"] = {k: v for k, v in d["haber"].items() if v.get("an", 0) > esik}
        d["anlik"] = {k: a for k, a in d.get("anlik", {}).items() if a > esik}
        uc = git("rev-parse", "FETCH_HEAD"); env = dict(os.environ, GIT_INDEX_FILE=os.path.join(tempfile.mkdtemp(), "index"))
        blob = git("hash-object", "-w", "--stdin", input=json.dumps(d, ensure_ascii=False, indent=1) + "\n")
        git("read-tree", uc, env=env); git("update-index", "--add", "--cacheinfo", f"100644,{blob},{DURUM}", env=env)
        c = git("-c", "user.name=hava-bot", "-c", "user.email=hava-bot@users.noreply.github.com", "commit-tree", git("write-tree", env=env), "-p", uc, "-m", "Haber sırası")
        if subprocess.run(["git", "push", "-q", "origin", f"{c}:refs/heads/main"], capture_output=True).returncode == 0: return d
        time.sleep(2 + i)
    raise RuntimeError("haber sırası yazılamadı")


def haber_cikti(gorseller=()):
    """Bir haber / uyarı / tatil paylaşıldı: sonraki haber 30 dakika bekler, günlük sayıya yazılır. Yazılamazsa paylaşım bozulmaz."""
    def isle(d):
        d["son"] = int(time.time())
        for g in gorseller: d.setdefault("anlik", {}).setdefault(g, int(time.time()))
    try: yaz(isle)
    except Exception as e: print("::warning::Haber saati yazılamadı:", e)


# ---- sıra ----
def adaylar(d, t):
    """Kuyruklarda bekleyen haberler, önemli olan ve önce gelen başta: [(klasor, kayıt)]"""
    L = []
    for k in KLASORLER:
        yol = os.path.join(k, "kuyruk.json")
        for p in (json.load(open(yol, encoding="utf-8")) if os.path.exists(yol) else []):
            if not haber_mi(p) or "kapali_yollar" in p["gorsel"]: continue
            v = d["haber"].get(p["gorsel"], {})
            if v.get("durum") in ("cikti", "deneniyor") or v.get("deneme", 0) >= 3: continue
            if t.timestamp() - p.get("eklendi", 0) > 20 * 3600 or gunu_gecti(p, t):
                print("Günü geçti, paylaşılmayacak:", os.path.basename(p["gorsel"])); continue
            L.append((k, p))
    return sorted(L, key=lambda x: (onem(x[1]), x[1].get("eklendi", 0)))


def sec(d, t):
    """(klasor, kayıt, an) ya da None"""
    for k, p in adaylar(d, t):
        an = uygun_an(p, d["son"], t)
        dolu = an and sinirda(d, an)
        if dolu: print("Sırada bekliyor:", os.path.basename(p["gorsel"]), f"({dolu})"); continue
        if an and an.timestamp() - t.timestamp() <= EN_COK_BEKLE + HAZIRLIK: return k, p, an
        print("Sırada bekliyor:", os.path.basename(p["gorsel"]), f"(uygun saat {an:%H:%M})" if an else "(bugün uygun saat kalmadı)")
    return None


def calis(paylas=None):
    s = sec(oku(), simdi())
    if not s: return print("Şimdi paylaşılacak haber yok")
    klasor, p, an = s; g = p["gorsel"]; ad = os.path.basename(g)
    print(f"Sıradaki haber: {ad}, en erken {an:%H:%M}", flush=True)

    def basla():  # video hazır, yayından hemen önce: saatini bekle, sonra 'deneniyor' diye yaz
        bek = an.timestamp() - time.time()
        if bek > 0: print(f"{bek / 60:.0f} dk bekleniyor", flush=True); time.sleep(bek)
        yaz(lambda d: d["haber"].setdefault(g, {}).update(durum="deneniyor", an=int(time.time())))
    if paylas is None:
        import instagram_paylas
        paylas = instagram_paylas.uyari
    sonuc = paylas(klasor, yalniz=g, basla=basla)

    def bitir(d):
        v = d["haber"].setdefault(g, {}); v.update(an=int(time.time()), deneme=v.get("deneme", 0) + 1, durum="cikti" if sonuc == "tam" else "olmadi")
        if sonuc == "hikaye": v["hikaye_ok"] = True  # yalnız Reels'i yeniden denenir
        if sonuc: d["son"] = int(time.time()); v.setdefault("ilk", int(time.time()))
    yaz(bitir); print("Haber:", ad, {"tam": "çıktı", "hikaye": "hikâyesi çıktı, Reels'i sonra denenecek"}.get(sonuc, "çıkmadı, sonraki çalışmada yeniden denenir"), f"{simdi():%H:%M}")


if __name__ == "__main__":
    calis()
