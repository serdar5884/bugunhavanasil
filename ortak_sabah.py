"""Ortak sayfaların günlük il Reels'i: sabah 06:00'da başlar, iller sırayla döner (Serdar, 24 Ara 2026).
Aynı ilin sayfaları arasında 10 dakika kalır (aynı içerik, Instagram kopya saymasın); farklı iller araya girer, toplam ~52 dk sürer.
Durum ortak_durum.json'da: her sayfaya günde bir kez. ortak_sabah.yml 05:30'da uyarilar.yml'den tetiklenir;
yetişmeyen ya da hata veren sayfaları 07:17'deki gunluk_hava.yml tamamlar.

  python ortak_sabah.py basla               bugünün işi başladı diye yazar (ikinci kez tetiklenmesin)
  python ortak_sabah.py uret [--deneme]     bekleyen sayfa varsa bütün illerin videolarını hazırlar
  python ortak_sabah.py paylas [--saat 06:00] [--deneme]
Her paylaşımdan önce MGM tahminine yeniden bakılır; video hazırlandıktan sonra değiştiyse o ilin videoları yenilenir."""
import datetime, json, os, subprocess, sys, tempfile, time

TR = datetime.timezone(datetime.timedelta(hours=3))
AKSAM = "--aksam" in sys.argv     # akşam: ortak sayfalara yarının Reels'i (Serdar, 28 Ara 2026)
DURUM = "ortak_aksam_durum.json" if AKSAM else "ortak_durum.json"
KLASOR = "yayin/il_ozel_aksam" if AKSAM else "yayin/il_ozel"
IL_ARASI, SAYFA_ARASI = 600, 120   # aynı ilin iki sayfası / herhangi iki paylaşım arası (sn)
SAAT = {"adanahaber_tv": "06:30", "kayseritelgraf": "07:00",  # ana ızgarada görünenler yarım saat arayla (Sivas 06:00; Serdar, 26 Ara)
        "asdagulbeldesi19": "07:00"}  # sayfanın kendi isteği. Bu saatlerden önce paylaşılmaz, ötekiler aralara sırayla girer
PAY = 120                          # bir paylaşımın kendi süresi (sn): saatli sayfanın önü bu kadar daha boş bırakılır
IZGARASIZ = ("bizimelbistan", "asdagulbeldesi19")  # Serdar: @bugun.hava.nasil ana ızgarasında görünmesin (Reels sekmesinde ve ortak sayfada kalır)
BOLGE_VIDEO = ("kayseri38haber", "gastepress")     # il_bolge_video.py ile haritalı video
TUTMA = 40 * 60                    # başka bir çalışmanın üstünde olduğu sayfaya bu süre dokunulmaz
DENEME = "--deneme" in sys.argv
KAYMA = 1 if (DENEME or AKSAM) else 0  # kaç gün sonrasının tahmini (sabah bugün, akşam ve deneme yarın)
if AKSAM: SAAT = {}                # sayfa saatleri sabah içindir
YALNIZ = sys.argv[sys.argv.index("--il") + 1] if "--il" in sys.argv else None   # elle denemek için tek il


def simdi(): return datetime.datetime.now(TR)
def bugun(): return simdi().date().isoformat()
def oku(ad, yok): return json.load(open(ad, encoding="utf-8")) if os.path.exists(ad) else yok
def git(*a, **k): return subprocess.run(["git", *a], capture_output=True, text=True, check=True, **k).stdout.strip()


def durum_uzak():
    """origin/main'deki güncel durum; başka güne aitse boş"""
    git("fetch", "-q", "origin", "main")
    try:
        d = json.loads(git("show", "FETCH_HEAD:" + DURUM))
    except (subprocess.CalledProcessError, ValueError):
        d = {}
    return d if d.get("tarih") == bugun() else {"tarih": bugun(), "sayfa": {}}


def durum_yaz(degistir):
    """Durumu origin/main'in ucuna tek dosyalık commit'le yazar; araya başkası girerse baştan okur. degistir False dönerse yazmaz."""
    if DENEME:
        return degistir({"tarih": bugun(), "sayfa": {}}) is not False
    for i in range(8):
        d = durum_uzak()
        if degistir(d) is False:
            return False
        uc = git("rev-parse", "FETCH_HEAD")
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(tempfile.mkdtemp(), "index"))
        blob = git("hash-object", "-w", "--stdin", input=json.dumps(d, ensure_ascii=False, indent=1) + "\n")
        git("read-tree", uc, env=env); git("update-index", "--add", "--cacheinfo", f"100644,{blob},{DURUM}", env=env)
        c = git("-c", "user.name=hava-bot", "-c", "user.email=hava-bot@users.noreply.github.com", "commit-tree",
                git("write-tree", env=env), "-p", uc, "-m", "Ortak Reels durumu")
        if subprocess.run(["git", "push", "-q", "origin", f"{c}:refs/heads/main"], capture_output=True).returncode == 0:
            return True
        time.sleep(2 + i)
    raise RuntimeError("ortak durum yazılamadı")


def ortaklar(): return {k: v for k, v in oku("ortaklar.json", {}).items() if not YALNIZ or k == YALNIZ}


def ilce_sayfasi(il):
    """ortaklar.json'daki ad bir ilçeyse (yalnız o ilçeyi isteyen sayfa, ör. Elbistan: @bizimelbistan) ilce_ozel ayarı; değilse None"""
    from ilce_ozel import SAYFALAR
    return next((dict(S, sayfa=x) for x, S in SAYFALAR.items() if S["ilce"] == il), None)


def tahmin(il):
    """Karttaki MGM değerleri: merkez bugün + yarın, ilçeler bugün"""
    g = simdi().date() + datetime.timedelta(days=KAYMA)
    S = ilce_sayfasi(il)
    if S:  # tek ilçelik sayfa: ilçenin bugünü, yarını ve sonraki günleri
        from ilce_ozel import veri
        v = {k: [x["hadise"], x["max"], x["min"]] for k, x in veri(S["il"], S["ilce"]).items() if k >= g.isoformat()}
        return {"merkez": v.get(g.isoformat()), "yarin": v.get((g + datetime.timedelta(days=1)).isoformat()), "ilceler": v}
    from il_ozel import veri_cek
    m, ilc = veri_cek(il)
    t, y = g.isoformat(), (g + datetime.timedelta(days=1)).isoformat()
    sec = lambda v: [v.get(k) for k in ("hadise", "max", "min")] if v else None
    return {"merkez": sec(m.get(t)), "yarin": sec(m.get(y)), "ilceler": {a: sec(v.get(t)) for a, v in sorted(ilc.items())}}


def il_uret(il):
    """İlin bütün sayfalarının videoları; kullanılan tahmin tahmin.json'a yazılır"""
    from il_ozel import HIKAYE_AYRI
    ort, hk = ortaklar()[il], oku("hikaye_ortaklar.json", {}); n = len(ort) + len([x for x in hk.get(il, []) if x not in ort or x in HIKAYE_AYRI])
    kl = f"{KLASOR}/{il}"; os.makedirs(kl, exist_ok=True)
    try:
        v = dict(tahmin(il), alindi=f"{simdi():%Y-%m-%d %H:%M}")
    except Exception as e:
        print(f"{il} tahmini okunamadı:", e); v = {}
    json.dump(v, open(f"{kl}/tahmin.json", "w", encoding="utf-8"), ensure_ascii=False)
    S = ilce_sayfasi(il)
    if S:
        r = subprocess.run([sys.executable, "-u", "ilce_ozel.py", "--sayfa", S["sayfa"], "--cikti", kl,
                            "--tarih", (simdi().date() + datetime.timedelta(days=KAYMA)).isoformat()] + (["--yarin"] if AKSAM else []))
        if r.returncode: print(f"{il} görseli üretilemedi")
        return
    r = subprocess.run([sys.executable, "-u", "il_ozel.py", "--il", il, "--gun", "2" if KAYMA else "1", "--video", "--varyant", str(n), "--cikti", kl, "--karsilama"])
    if r.returncode: print(f"{il} görseli üretilemedi")
    for k, sayfa in enumerate(ort):  # kendi video tasarımı olan sayfa (@kayseri38haber); üretilemezse kartlı videosu kalır
        if sayfa in BOLGE_VIDEO:
            try:
                r = subprocess.run([sys.executable, "-u", "il_bolge_video.py", "--il", il, "--sayfa", sayfa, "--gun", "2" if KAYMA else "1",
                                    "--yol", gorsel(il, k)[:-4] + ".mp4"], timeout=900)
                if r.returncode: print(f"@{sayfa}: bölge videosu üretilemedi, kartlı video kullanılacak")
            except subprocess.TimeoutExpired:
                print(f"@{sayfa}: bölge videosu uzun sürdü, kartlı video kullanılacak")


def tazele(ip, il):
    """Video hazırlandıktan sonra MGM tahmini değiştiyse ilin videolarını yeniler. MGM'ye ulaşılamazsa hazır videoyla devam."""
    eski = oku(f"{KLASOR}/{il}/tahmin.json", {})
    try:
        yeni = tahmin(il)
    except Exception as e:
        return print(f"{il}: tahmin yeniden okunamadı, hazır video kullanılıyor:", e)
    if not yeni["merkez"] or not eski or all(eski.get(k) == yeni[k] for k in yeni):
        return print(f"{il}: tahmin aynı ({eski.get('alindi', '?')} -> {simdi():%H:%M})")
    print(f"{il}: MGM tahmini değişti ({eski.get('alindi', '?')} -> {simdi():%H:%M}), videolar yenileniyor", flush=True)
    il_uret(il)
    if DENEME: return
    subprocess.run(["git", "add", f"{KLASOR}/{il}"], check=True)  # kapak görseli adresi son commit'ten alınır
    if subprocess.run(["git", "-c", "user.name=hava-bot", "-c", "user.email=hava-bot@users.noreply.github.com", "commit", "-qm", f"{il} görselleri yenilendi"]).returncode == 0:
        for i in range(6):
            if subprocess.run("git pull --rebase --autostash -q origin main && git push -q origin HEAD:main", shell=True).returncode == 0: break
            time.sleep(3 + i)
    ip._MEDYA_SHA = None


def bekleyen(d):
    """[(il, k, sayfa)]: önce her ilin 1. sayfası, sonra 2. sayfaları..."""
    ort = ortaklar(); L = []
    for k in range(max([len(v) for v in ort.values()] or [0])):
        for il, sayfalar in ort.items():
            if k < len(sayfalar) and d["sayfa"].get(sayfalar[k], {}).get("durum") not in ("paylasildi", "belirsiz"):
                L.append((il, k, sayfalar[k]))
    return L


def uret():
    d = {"tarih": bugun(), "sayfa": {}} if DENEME else durum_uzak()
    if not bekleyen(d):
        return print("Ortak Reels bugün zaten paylaşılmış, üretim atlandı")
    for il in ortaklar(): il_uret(il)
    if os.environ.get("GITHUB_ENV"):  # hikâye dosyaları yalnız videolar bu çalışmada üretildiyse güncellenir
        open(os.environ["GITHUB_ENV"], "a").write("ORTAK_URETILDI=1\n")


def gorsel(il, k):
    ascii_ad = il.translate(str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU"))
    t = simdi().date() + datetime.timedelta(days=KAYMA)
    return f"{KLASOR}/{il}/{ascii_ad}_{t:%Y%m%d}" + (f"_t{k}" if k else "") + ".jpg"


def tek_paylas(ip, il, k, sayfa):
    """instagram_paylas.ozel ile aynı gönderi (Collab). Döner: 'paylasildi' | 'belirsiz' | 'olmadi'"""
    import re
    g = gorsel(il, k); mp4 = g[:-4] + ".mp4"
    v = {"media_type": "REELS", "video_url": ip.url(mp4), "cover_url": ip.url(g[:-4] + "_kapak.jpg"),
         "caption": open(g[:-4] + ".txt", encoding="utf-8").read(), "share_to_feed": "true" if k == 0 and sayfa not in IZGARASIZ and not AKSAM else "false",
         "collaborators": json.dumps([sayfa])}
    if k:
        yeni = ip.muzik_degistir(mp4, k)
        if yeni:
            v["video_url"] = ip.url(yeni[0]); v["caption"] = re.sub(r"🎵 Müzik: .*\(Pixabay\)", f"🎵 Müzik: {yeni[1]} (Pixabay)", v["caption"])
    try:
        cid = ip.istek(f"{ip.USER}/media", v)["id"]; ip.hazir_bekle(cid, deneme=60)
    except Exception as e:
        print(f"{il} Reels @{sayfa} hazırlanamadı:", e); return "olmadi"
    try:
        print(f"{il} Reels paylaşıldı (ortak: @{sayfa}):", ip.yayinla(cid)); return "paylasildi"
    except Exception as e:  # yayın isteği gitti, sonucu belli değil: iki kez paylaşmamak için yeniden denenmez
        print(f"{il} Reels @{sayfa} yayın sonucu belirsiz:", e); return "belirsiz"


def paylas(saat=None):
    if saat:
        h, m = map(int, saat.split(":")); hedef = simdi().replace(hour=h, minute=m, second=0, microsecond=0)
        bek = (hedef - simdi()).total_seconds()
        if 0 < bek < 5400 and not DENEME:
            print(f"{saat} bekleniyor ({bek / 60:.0f} dk)", flush=True); time.sleep(bek)
    L = bekleyen({"tarih": bugun(), "sayfa": {}} if DENEME else durum_uzak())
    if not L: return print("Ortak Reels: bekleyen sayfa yok")
    ip = None
    if not DENEME: import instagram_paylas as ip
    son_il, son = {}, None
    enerken = {x: simdi().replace(hour=int(s[:2]), minute=int(s[3:]), second=0, microsecond=0).timestamp() for x, s in SAAT.items()}
    while L:
        # sırası gelen ilk sayfa; ili 10 dk dolmadıysa sıradaki il öne geçer
        t = time.time()
        def acik(x):
            a = max(son_il.get(x[0], 0) + IL_ARASI, (son or 0) + SAYFA_ARASI, enerken.get(x[2], 0), t)
            if x[2] not in enerken:  # saatli sayfanın hemen önüne girip onu geciktirme
                for y in sorted((y for y in L if y[2] in enerken), key=lambda y: enerken[y[2]]):
                    s = enerken[y[2]]
                    if s - PAY - (IL_ARASI if y[0] == x[0] else SAYFA_ARASI) < a < s: a = s + 1
            return a
        x = min(L, key=lambda y: (acik(y), L.index(y))); bek = acik(x) - t; L.remove(x); il, k, sayfa = x
        if DENEME:
            tazele(ip, il); print(f"DENEME {il} {k + 1}. sayfa @{sayfa}", "video var" if os.path.exists(gorsel(il, k)[:-4] + ".mp4") else "VİDEO YOK"); continue
        if not os.path.exists(gorsel(il, k)[:-4] + ".mp4"):
            print(f"{il} @{sayfa}: video yok, atlandı"); continue
        if bek > 0: time.sleep(bek)
        tazele(ip, il)

        def tut(d):
            s = d["sayfa"].get(sayfa, {})
            if s.get("durum") in ("paylasildi", "belirsiz") or (s.get("durum") == "deneniyor" and time.time() - s.get("an", 0) < TUTMA):
                return False
            d["sayfa"][sayfa] = {"durum": "deneniyor", "an": int(time.time())}
        try:
            if durum_yaz(tut) is False:
                print(f"@{sayfa}: başka çalışma paylaşmış ya da paylaşıyor, atlandı"); continue
        except Exception as e:  # durum yazılamıyorsa paylaşma: sonraki çalışma iki kez paylaşabilir
            print(f"@{sayfa}: durum yazılamadı, atlandı:", e); continue
        try:
            sonuc = tek_paylas(ip, il, k, sayfa)
        except Exception as e:
            print(f"{il} Reels @{sayfa} hazırlanamadı:", e); sonuc = "olmadi"
        son = son_il[il] = time.time()
        try:
            durum_yaz(lambda d: d["sayfa"].__setitem__(sayfa, {"durum": sonuc, "saat": f"{simdi():%H:%M}"}))
        except Exception as e:
            print(f"@{sayfa}: sonuç yazılamadı:", e)


if __name__ == "__main__":
    komut = sys.argv[1]
    if komut == "basla":
        durum_yaz(lambda d: d.__setitem__("basladi", f"{simdi():%H:%M}"))
    elif komut == "uret":
        uret()
    elif komut == "paylas":
        paylas(sys.argv[sys.argv.index("--saat") + 1] if "--saat" in sys.argv else None)
