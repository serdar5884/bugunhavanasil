"""ÖNİZLEME (yalnızca 'haber-stil-onizleme' dalı): yeni yurt geneli haber kartı + sesli KAR GELİYOR Reels.
Instagram'a HİÇBİR ŞEY göndermez (paylaşım fonksiyonları sahteyle değiştirilir)."""
import datetime, json, os, shutil, sys
CIKTI = os.path.abspath("cikti"); os.makedirs(CIKTI, exist_ok=True)
import konu
konu.dolu_mu = lambda *a, **k: False
konu.kaydet = lambda *a, **k: None
import instagram_paylas as ip
def sahte_url(dosya):
    if dosya.endswith(".mp4"):
        shutil.copy(dosya, os.path.join(CIKTI, "kar_geliyor_yeni.mp4"))
    return "https://example.invalid/x"
ip.url = sahte_url
ip.istek = lambda *a, **k: {"id": "0"}
ip.hazir_bekle = lambda *a, **k: None
ip.yayinla = lambda *a, **k: "0"
ip._simdi = lambda: datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).replace(hour=13)
ip.akis_sayisi = lambda: 0
import ulke_bot
sys.argv = ["ulke_bot.py", "--demo", "--cikti", "/tmp/ulke"]
ulke_bot.DURUM = "/tmp/ulke_durum.json"
ulke_bot.main()
pj = "/tmp/ulke/paylasim.json"
sec = [p for p in json.load(open(pj, encoding="utf-8")) if "_kar" in p["gorsel"]][:1]
json.dump(sec, open(pj, "w", encoding="utf-8"))
from ses import okunur
print("anons:", okunur(sec[0]["anons"]))
shutil.copy(sec[0]["gorsel"], os.path.join(CIKTI, "kar_geliyor_kart.jpg"))
ip.uyari("/tmp/ulke")
print(sorted(os.listdir(CIKTI)))
