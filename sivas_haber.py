"""@sivasta.hava.nasil için Sivas'a özel kar / yağmur haberi, kırmızı siyah "SON DAKİKA" tasarımıyla (haber_kirmizi.py).
Kullanım: sivas_haber.py ornek klasor   (paylaşmaz: önümüzdeki günlerin ilk kar ve ilk yağmur haberi)"""
import datetime, json, os, sys
import haber_kirmizi as hk
from hava_bot import HADISE

KAR, KARMA, YAGMUR = {"kar"}, {"karla_yagmur"}, {"yagmur", "firtina"}  # karla karışık yağmur ayrı sayılır, kar diye geçmez
tip = lambda v: HADISE.get((v or {}).get("hadise") or "", ("", "bulut"))[1]


def haber(tur, tarih, merkez, ilceler):
    """tur: 'kar' ya da 'yagmur'; o gün için haber . Kar: ilçelerin en az yarısında düz kar; yağmur: en az yarısında
    yağmur ya da karla karışık yağmur; yoksa None"""
    t = tarih.isoformat(); m = merkez.get(t); iv = {a: v[t] for a, v in ilceler.items() if v.get(t) and v[t].get("max") is not None}
    var = [a for a, v in iv.items() if tip(v) in (KAR if tur == "kar" else YAGMUR)]; karma = [a for a, v in iv.items() if tip(v) in KARMA]
    if not m or not iv or not var or len(var) + (len(karma) if tur == "yagmur" else 0) < len(iv) / 2: return None
    g = "Yarın" if (tarih - datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).date()).days == 1 else hk.GUNLER[tarih.weekday()]
    gk = "yarın" if g == "Yarın" else g + " günü"; ad = "kar" if tur == "kar" else "yağmur"; hepsi = len(var) == len(iv)
    s = min(iv, key=lambda a: iv[a]["min"]); drm = HADISE.get(m["hadise"], ("bulutlu",))[0].replace("İ", "i").replace("I", "ı").lower(); drm += "lu" if drm.endswith("yağmur") else ""
    nerede = "16 ilçenin hepsinde" if hepsi and len(iv) == 16 else f"{len(var)} ilçede"
    ek = f", {len(karma)} ilçede karla karışık yağmur" if karma else ""
    c = [f"Sivas'ta {gk} {nerede} {ad}{ek} bekleniyor.", f"Merkezde hava {drm}, sıcaklık {m['min']}° ile {m['max']}° arasında.",
         f"En soğuk ilçe {iv[s]['min']}° ile {s}. " + ("Yola çıkacaklar dikkat!" if tur == "kar" else "Şemsiyeyi unutmayın!")]
    ks = [dict(ad=a, ikon=tip(iv[a]), alt=f"{iv[a]['max']}° /{iv[a]['min']}°") for a in sorted(iv, key=lambda a: [hk_sira(ch) for ch in a.lower()])]
    return dict(baslik=["SİVAS'A", "KAR GELİYOR!" if tur == "kar" else "YAĞMUR GELİYOR!"], serit=f"{hk.buyuk(g)} {len(var)} İLÇEDE {hk.buyuk(ad)}", anons=f"Sivas'a {ad} geliyor!",
                tarih=tarih, sahne="karli" if tur == "kar" else "yagmurlu", cumleler=c, vurgu=["Merkezde", str(len(var)), *([str(len(karma))] if karma else []), s], kutu_baslik=f"İlçeler · {g} (en yüksek / en düşük)", kutular=ks,
                logo="sivasta.hava.nasil.png", hesap="@sivasta.hava.nasil", yorum="Hangi ilçedesin? Yorumlara yaz!", yapi="Sivas",
                kaynak="Kaynak: Meteoroloji Genel Müdürlüğü (MGM) · ilçe tahminleri", kapanis="Sivas'ta Hava Nasıl sayfasını takip etmeyi ve paylaşmayı unutmayın!")


def hk_sira(ch):
    from ulke_bot import ALFABE
    return ALFABE.index(ch) if ch in ALFABE else 99


if __name__ == "__main__":
    import il_ozel
    kl = sys.argv[2]; os.makedirs(kl, exist_ok=True); merkez, ilceler = il_ozel.veri_cek("Sivas"); json.dump([merkez, ilceler], open(kl + "/veri.json", "w"), ensure_ascii=False)
    bugun = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).date()
    for i in range(1, 5):
        t = (bugun + datetime.timedelta(days=i)).isoformat(); print(t, merkez.get(t), {a: v.get(t, {}).get("hadise") for a, v in ilceler.items()})
    for tur in ("kar", "yagmur"):
        o = next((x for x in (haber(tur, bugun + datetime.timedelta(days=i), merkez, ilceler) for i in range(1, 5)) if x), None)
        if not o: print(tur, "beklenen gün yok"); continue
        print(o["serit"], o["tarih"], o["cumleler"]); hk.uret(o, f"{kl}/sivas_{tur}.mp4", kapak=f"{kl}/sivas_{tur}_kapak.jpg")
