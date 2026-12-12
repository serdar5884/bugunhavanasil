"""ÖNİZLEME (yalnızca 'seslendirme-onizleme' dalı): kar geliyor, son dakika haber ve açılış Reels'lerini
sesli üretir, Instagram'a HİÇBİR ŞEY göndermez (paylaşım fonksiyonları sahteyle değiştirilir)."""
import datetime, json, os, shutil, sys

CIKTI = os.path.abspath("cikti"); os.makedirs(CIKTI, exist_ok=True)
import konu
konu.dolu_mu = lambda *a, **k: False
konu.kaydet = lambda *a, **k: None
import instagram_paylas as ip

ETIKET = ["x"]
def sahte_url(dosya):
    if dosya.endswith(".mp4"):
        shutil.copy(dosya, os.path.join(CIKTI, ETIKET[0] + ".mp4"))
    return "https://example.invalid/x"
ip.url = sahte_url
ip.istek = lambda *a, **k: {"id": "0"}
ip.hazir_bekle = lambda *a, **k: None
ip.yayinla = lambda *a, **k: "0"
ip._simdi = lambda: datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).replace(hour=13)
ip.akis_sayisi = lambda: 0

def uyari_videosu(klasor, etiket):
    ETIKET[0] = etiket
    for p in json.load(open(os.path.join(klasor, "paylasim.json"), encoding="utf-8")):
        print(etiket, "anons:", p.get("anons"))
    ip.uyari(klasor)

# 1) Yurt geneli: KAR GELİYOR (örnek veri)
import ulke_bot
sys.argv = ["ulke_bot.py", "--demo", "--cikti", "/tmp/ulke"]
ulke_bot.DURUM = "/tmp/ulke_durum.json"
ulke_bot.main()
pj = "/tmp/ulke/paylasim.json"
json.dump([p for p in json.load(open(pj, encoding="utf-8")) if "_kar" in p["gorsel"]][:1], open(pj, "w", encoding="utf-8"))
uyari_videosu("/tmp/ulke", "kar_geliyor")

# 2) Son dakika haber: İstanbul fırtına (örnek)
import haber_bot
os.makedirs("/tmp/haber", exist_ok=True)
x = {"il": "İstanbul", "olay": "FIRTINA", "kaynak": "NTV", "renk": (90, 110, 200),
     "tarih": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3)))}
g = "/tmp/haber/haber_ornek.jpg"
haber_bot.haber_gorseli(x, g)
json.dump([{"gorsel": g, "tur": "hikaye", "anons": haber_bot.anons(x), "hareket": "firtina",
            "caption": "🔴 SON DAKİKA | İstanbul: Fırtına\nHaber kaynağı: NTV"}], open("/tmp/haber/paylasim.json", "w", encoding="utf-8"))
uyari_videosu("/tmp/haber", "son_dakika")

# 3) Günlük Reels açılışı ("... İLDE KAR VAR!") gerçek yarın tahminiyle
import subprocess
subprocess.run([sys.executable, "-u", "hava_bot.py", "--gun", "2", "--cikti", "/tmp/gunluk"], check=True)
import reels_bot
reels_bot.main("/tmp/gunluk")
shutil.copy("/tmp/gunluk/reels.mp4", os.path.join(CIKTI, "acilis_reels.mp4"))
print(sorted(os.listdir(CIKTI)))
