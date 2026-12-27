"""Paylaşımsız uçtan uca deneme: Instagram'a hiçbir istek gitmez"""
import os, sys, json, glob, shutil, datetime
import instagram_paylas as ig, haber_kirmizi as hk, haber_bot as hb, uyari_bot, kurumsal_uyari as ku, haber_sira
def istek(yol, veri=None, yontem="POST"):
    print("SAHTE", yol[-20:], {k: str(v)[:300] for k, v in (veri or {}).items()}, flush=True); return {"id": "1", "status_code": "FINISHED"}
ig.istek = istek; ig.url = lambda f: f; ig.hazir_bekle = lambda *a, **k: None; ig.yayinla = lambda *a, **k: "SAHTE"
ig._simdi = lambda: datetime.datetime.now(hb.TR).replace(hour=12)
adim = sys.argv[1]; s = datetime.datetime.now(hb.TR); K = "yayin/dnm_" + adim; os.makedirs(K); os.makedirs("cikti", exist_ok=True); g = f"{K}/k.jpg"
if adim == "firtina":
    x = dict(il="İzmir", olay="FIRTINA", tahmin=True, baslik="İzmir için fırtına uyarısı", kaynak="AA", tarih=s, yogun=False, renk=(80, 90, 140))
    hb.haber_gorseli(x, g); h = hk.olay_haberi(x, hb.haber_cumlesi(x), "firtina", s); cap = "⚠️ HAVA UYARISI | İzmir'de fırtına bekleniyor."
else:
    il = ["Çanakkale", "Balıkesir", "İzmir", "Edirne", "Tekirdağ", "İstanbul", "Kocaeli", "Bursa", "Yalova", "Manisa", "Aydın"]
    u = dict(hadise=["Fırtına"], seviye="orange", iller=il, gun="tomorrow"); shutil.copy("logolar/bugun.hava.nasil.png", g); h = hk.uyari_haber(u, ku.bilgi(u)[1]); cap = "TURUNCU KODLU UYARI: fırtına"
json.dump([dict(gorsel=g, tur="hikaye+gonderi", caption=cap, hareket="firtina", haber=dict(h, tarih=h["tarih"].isoformat()))], open(f"{K}/paylasim.json", "w"))
ig.uyari(K); 
if not glob.glob(f"{K}/*_kirmizi*.mp4"): ig.uyari(K, yalniz=g)
r = sorted(glob.glob(f"{K}/*_kirmizi*.mp4"), key=os.path.getmtime); print(r); assert r, "yeni tasarım çıkmadı"
shutil.copy(r[-1], f"cikti/{adim}.mp4")
