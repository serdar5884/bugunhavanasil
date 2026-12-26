"""Paylaşımsız uçtan uca deneme: Instagram'a hiçbir istek gitmez"""
import json, os, subprocess, sys, glob, shutil
import instagram_paylas as ig
def istek(yol, veri=None, yontem="POST"):
    print("SAHTE", yol[-20:], {k: str(v)[:90] for k, v in (veri or {}).items() if k != "caption"}); return {"id": "1", "status_code": "FINISHED"}
ig.istek = istek; ig.url = lambda f: (print("   dosya:", f, os.path.getsize(f)), f)[1]
ig.SESSIZ = (25, 0), (0, 0); ig.akis_sayisi = lambda: 0; ig.akis_say = lambda k: None
K = "yayin/ulke_deneme"; subprocess.run([sys.executable, "-c", "import ulke_bot,konu,sys; ulke_bot.DURUM='yok.json'; konu.dolu_mu=lambda *a:False; konu.kaydet=lambda *a:None; sys.argv=['x','--cikti','%s']; ulke_bot.main()" % K], check=True)
for p in json.load(open(K + "/paylasim.json")): print(p["gorsel"], "haber" in p)
ig.uyari(K); ig.genel("yayin/aksam"); ig.genel("yayin/haftasonu")
import haber_kirmizi  # yedek yol: yeni tasarım hata verirse önceki tasarım çıkmalı
def bozuk(*a, **k): raise RuntimeError("deneme hatası")
haber_kirmizi.uret = bozuk; print("--- YEDEK"); ig.genel("yayin/aksam"); shutil.rmtree(K + "/x", ignore_errors=True)
os.path.exists(K + "/kuyruk.json") and os.remove(K + "/kuyruk.json"); P = json.load(open(K + "/paylasim.json"))[:1]; json.dump(P, open(K + "/paylasim.json", "w")); ig.uyari(K)
os.makedirs("cikti", exist_ok=True)
for f in glob.glob(K + "/*_kirmizi_m*.mp4") + glob.glob("yayin/aksam/*_kirmizi_m*.mp4"): shutil.copy(f, "cikti")
