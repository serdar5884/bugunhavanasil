"""Kırmızı siyah haber Reels örnekleri (PAYLAŞMAZ): güncel MGM tahminiyle bir yağmur, bir kar videosu -> cikti/"""
import datetime, json, os
import haber_kirmizi as hk, ulke_bot as ub
os.makedirs("cikti", exist_ok=True); bugun = datetime.datetime.now(ub.TR).date(); veri = ub.tum_tahminler()
json.dump(veri, open("cikti/veri.json", "w"), ensure_ascii=False)
for il in ("Ankara", "Erzurum"): print(il, veri[il])
g = bugun.isoformat(); gun = 1
if sum(g in x for x in veri.values()) < 81: gun, g = 2, (bugun + datetime.timedelta(days=1)).isoformat()
tum = {b: [dict(il=i, **veri[i][g]) for i in iller] for b, iller in ub.BOLGELER.items()}
a = hk.genel_haber(tum, datetime.date.fromisoformat(g), gun)
if "BÖLGE" in " ".join(a["baslik"]) or "BİR YANDA" in " ".join(a["baslik"]) or "GÜNEŞ" in " ".join(a["baslik"]):  # aynı kuralın başlık seçeneklerinden ekran görüntüsündeki
    a["baslik"], a["anons"] = ["HANGİ BÖLGEDE", "HAVA NASIL?"], "Hangi bölgede hava nasıl?"
print("YAĞMUR:", a["baslik"], a["serit"], a["cumleler"])
gunler = sorted({t for x in veri.values() for t in x if t > bugun.isoformat()})
kar = {t: [i for i, x in veri.items() if x.get(t, {}).get("hadise") in ub.KAR] for t in gunler}; print("KAR günleri:", {t: len(v) for t, v in kar.items()})
t = next((t for t in gunler if len(kar[t]) >= 5), max(gunler, key=lambda t: len(kar[t])))
if kar[t]:
    s = min(kar[t], key=lambda i: veri[i][t]["min"])
    b = hk.ulke_haber(dict(tur="KAR", baslik="KAR GELİYOR!", sahne="karli", iller=kar[t], tarih=datetime.date.fromisoformat(t), ek=f"En düşük sıcaklık {ub.bulunma(s)} {veri[s][t]['min']}°C olacak."), veri)
    print("KAR:", b["serit"], b["cumleler"]); hk.uret(b, "cikti/kar_ornek.mp4", kapak="cikti/kar_kapak.jpg")
hk.uret(a, "cikti/yagmur_ornek.mp4", kapak="cikti/yagmur_kapak.jpg")
