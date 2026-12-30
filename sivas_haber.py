"""@sivasta.hava.nasil haberleri, kırmızı siyah "SON DAKİKA" tasarımıyla (haber_kirmizi.py; Serdar, 27 Ara 2026):
- hava_ogeleri: yarın Sivas'ta kar / yağmur / ayaz varsa günde en çok bir haber (sivas_duyuru.py kontrol içinden, 12:00-18:00)
- duyuru: okul tatili, MGM uyarısı ve kapalı yol duyurusunu aynı tasarıma çevirir
Kullanım: sivas_haber.py ornek klasor   (paylaşmaz)"""
import datetime, json, os, re, sys
import haber_kirmizi as hk
from ses import SIVAS_KARSILAMA
from hava_bot import HADISE

TR = datetime.timezone(datetime.timedelta(hours=3))
KAR, KARMA, YAGMUR = {"kar"}, {"karla_yagmur"}, {"yagmur", "firtina"}  # karla karışık yağmur ayrı sayılır, kar diye geçmez
AYAZ = -10  # ayaz haberi: ilçelerin en az yarısında gece bu derece ve altı
tip = lambda v: HADISE.get((v or {}).get("hadise") or "", ("", "bulut"))[1]
SAYFA = dict(logo="sivasta.hava.nasil.png", hesap="@sivasta.hava.nasil", yorum="Hangi ilçedesin? Yorumlara yaz!", yapi="Sivas",
             karsilama=SIVAS_KARSILAMA,
             kapanis="Sivas'ta Hava Nasıl sayfasını takip etmeyi ve paylaşmayı unutmayın!")
AD = {"kar": "kar", "yagmur": "yağmur", "ayaz": "ayaz ve don"}


def _say(tur, iv):
    """O gün haberi hak eden ilçeler; yetmiyorsa None"""
    karma = [a for a, v in iv.items() if tip(v) in KARMA]
    var = [a for a, v in iv.items() if (v["min"] <= AYAZ if tur == "ayaz" else tip(v) in (KAR if tur == "kar" else YAGMUR))]
    if not var or len(var) + (len(karma) if tur == "yagmur" else 0) < len(iv) / 2: return None
    return var, karma if tur != "ayaz" else []


def haber(tur, tarih, merkez, ilceler):
    """tur: 'kar', 'yagmur' ya da 'ayaz'. Kar: ilçelerin en az yarısında düz kar; yağmur: en az yarısında yağmur ya da karla
    karışık yağmur; ayaz: en az yarısında gece -10 ve altı; yoksa None"""
    gun = lambda t: {a: v[t] for a, v in ilceler.items() if v.get(t) and v[t].get("max") is not None and v[t].get("min") is not None}
    t = tarih.isoformat(); m = merkez.get(t); iv = gun(t); s = _say(tur, iv) if m and iv else None
    if not s: return None
    var, karma = s; bugun = datetime.datetime.now(TR).date(); g = "Yarın" if (tarih - bugun).days == 1 else hk.GUNLER[tarih.weekday()]
    gk = "yarın" if g == "Yarın" else g + " günü"; ad = AD[tur]; once = gun((tarih - datetime.timedelta(days=1)).isoformat()); suruyor = bool(once and _say(tur, once))
    en = min(iv, key=lambda a: iv[a]["min"]); drm = HADISE.get(m["hadise"], ("bulutlu",))[0].replace("İ", "i").replace("I", "ı").lower(); drm += "lu" if drm.endswith("yağmur") else ""
    nerede = "16 ilçenin hepsinde" if len(var) == len(iv) == 16 else f"{len(var)} ilçede"
    ek = f", {len(karma)} ilçede karla karışık yağmur" if karma else ""
    c = [f"Sivas'ta {gk} {nerede} {ad}{ek} bekleniyor.", f"Merkezde hava {drm}, sıcaklık {m['min']}° ile {m['max']}° arasında.",
         f"En soğuk ilçe {iv[en]['min']}° ile {en}. " + {"kar": "Yola çıkacaklar dikkat!", "yagmur": "Şemsiyeyi unutmayın!", "ayaz": "Buzlanmaya dikkat, su sayaçlarını koruyun!"}[tur]]
    from ulke_bot import tr_sira
    ks = [dict(ad=a, ikon=tip(iv[a]), alt=f"{iv[a]['max']}° /{iv[a]['min']}°") for a in sorted(iv, key=tr_sira)]
    fiil = "devam ediyor!" if suruyor else "geliyor!"; kisa = {"kar": "KAR", "yagmur": "YAĞMUR", "ayaz": "AYAZ"}[tur]
    bas = ["SİVAS'TA", f"{kisa} SÜRÜYOR!"] if suruyor else ["SİVAS'A", f"{kisa} GELİYOR!"]
    return dict(baslik=bas, serit=f"{hk.buyuk(g)} {len(var)} İLÇEDE {hk.buyuk(ad)}", anons=f"{'Sivas’ta' if suruyor else 'Sivas’a'} {ad} {fiil}".replace("’", "'"),
                tarih=tarih, sahne={"kar": "karli", "yagmur": "yagmurlu", "ayaz": "bulutlu"}[tur], cumleler=c, vurgu=["Merkezde", str(len(var)), *([str(len(karma))] if karma else []), en],
                kutu_baslik=f"İlçeler · {g} (en yüksek / en düşük)", kutular=ks, kaynak="Kaynak: Meteoroloji Genel Müdürlüğü (MGM) · ilçe tahminleri", **SAYFA)


def hava_ogeleri(simdi, gorulen):
    """Yarının kar / yağmur / ayaz haberi: günde en çok bir (kar öncelikli), 12:00-18:00 arası; ayaz 3 günde en çok bir.
    Döner: (öğeler, 'bakıldı' anahtarı ya da None)"""
    bugun = simdi.date(); yarin = bugun + datetime.timedelta(days=1); bak = f"hava-bak-{bugun}"
    if not 12 <= simdi.hour < 18 or bak in gorulen or any(k.startswith("hava-") and k.endswith(str(yarin)) for k in gorulen): return [], None
    import il_ozel
    merkez, ilceler = il_ozel.veri_cek("Sivas")
    if not merkez.get(yarin.isoformat()) or sum(yarin.isoformat() in v for v in ilceler.values()) < 12: raise RuntimeError("MGM ilçe tahmini eksik")
    for tur in ("kar", "yagmur", "ayaz"):
        if tur == "ayaz" and any(f"hava-ayaz-{yarin - datetime.timedelta(days=i)}" in gorulen for i in (1, 2)): continue
        o = haber(tur, yarin, merkez, ilceler)
        if not o: continue
        cap = (f"{ {'kar': '❄️', 'yagmur': '🌧️', 'ayaz': '🥶'}[tur] } {' '.join(o['baslik'])}\\n\\n{' '.join(o['cumleler'])}\\n\\n📍 " + ", ".join(f"{k['ad']} {k['alt'].replace(' /', '/')}" for k in o["kutular"]) +
               "\\n\\nİlçeni yorumlara yaz, tahminini verelim. Yakınlarınla paylaş! Takip et: @sivasta.hava.nasil\\n\\nKaynak: Meteoroloji Genel Müdürlüğü (MGM)\\n\\n"
               f"#Sivas #sivashava #sivashavadurumu #sivas{ {'kar': 'kar', 'yagmur': 'yağmur', 'ayaz': 'ayaz'}[tur] } #havadurumu").replace("\\n", "\n")
        return [{"anahtar": f"hava-{tur}-{yarin}", "o": {"buyuk": " ".join(o["baslik"])}, "haber": o, "caption": cap, "ana_hikaye": False}], None
    return [], bak


def duyuru(oge, simdi):
    """sivas_duyuru öğesi (okul tatili / MGM uyarısı / kapalı yol) -> haber"""
    o = oge["o"]; uy = o["etiket"] == "MGM UYARISI"; yol = o["etiket"] == "YOL DURUMU"
    c = [x.strip() for x in re.split(r"(?<=[.!])\s+(?=[A-ZÇĞİÖŞÜ])", oge["ses"]) if x.strip()]
    ku = o["kapsam"][:5]
    if uy: ku = ([o["alt"]] if " - " in o["alt"] else []) + [x for x in o["kapsam"] if x.startswith("Ayrıca")] or ["Tedbirli olun"]  # açıklama zaten metinde
    if uy: anons, c, serit = "Sivas için hava uyarısı!", c, o["ust"].split(" • ")[0].replace("KOD", "KODLU UYARI")
    elif yol: anons, serit = "Sivas'ta kapalı yollar!", o["alt"].replace("trafiğe ", "")
    else: anons, serit = "Sivas'ta okul duyurusu!", o["alt"]
    renk = o["renk"] if uy else None; t = oge.get("tarih") or simdi.date()
    return dict(baslik=([o["buyuk"], "UYARISI!"] if len(o["buyuk"]) <= 16 else hk.bol(o["buyuk"] + " UYARISI!")) if uy else hk.bol(("SİVAS'TA " if len(o["buyuk"]) < 16 else "") + o["buyuk"]), serit=hk.buyuk(serit), serit_renk=renk, anons=anons, tarih=t,
                sahne={"kar": "karli", "yagmur": "yagmurlu", "firtina": "firtinali", "sis": "sisli", "gunes": "gunesli"}.get(o["gok"], "karli"), cumleler=c, vurgu=re.findall(r"\d+", o["buyuk"]),
                kutu_baslik="Uyarı saatleri" if uy and " - " in o["alt"] else hk.kucuk(o["kapsam_baslik"]).capitalize() if not o["kapsam_baslik"].startswith("İ") else o["kapsam_baslik"], kutular=[dict(ad=x) for x in ku], kutu_sut=1,
                kaynak="Kaynak: " + ("Meteoroloji Genel Müdürlüğü (MGM)" if uy else "Karayolları Genel Müdürlüğü" if yol else "Sivas Valiliği"), **SAYFA)


if __name__ == "__main__" and sys.argv[1:2] == ["ornek"]:
    import il_ozel
    kl = sys.argv[2]; os.makedirs(kl, exist_ok=True); merkez, ilceler = il_ozel.veri_cek("Sivas"); bugun = datetime.datetime.now(TR).date()
    for tur in ("kar", "yagmur", "ayaz"):
        o = next((x for x in (haber(tur, bugun + datetime.timedelta(days=i), merkez, ilceler) for i in range(1, 5)) if x), None)
        if not o: print(tur, "beklenen gün yok"); continue
        print(o["serit"], o["tarih"], o["cumleler"]); hk.uret(o, f"{kl}/sivas_{tur}.mp4", kapak=f"{kl}/sivas_{tur}_kapak.jpg")
