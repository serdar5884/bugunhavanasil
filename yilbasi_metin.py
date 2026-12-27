"""Yılbaşı haberi: MGM verisinden sahneler (başlık, şerit, cümleler, harita günü). Rakamların hepsi veriden gelir."""
import datetime
from hava_bot import HADISE
from ulke_bot import bulunma, tr_sira
from okul_tatil import NUFUS

GUN = ["2026-12-27", "2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31"]
TR = datetime.timezone(datetime.timedelta(hours=3))


def tur(kod):
    """kar / karma / yagmur / kuru"""
    t = HADISE.get(kod or "", ("", "bulut"))[1]
    return {"kar": "kar", "karla_yagmur": "karma", "yagmur": "yagmur", "firtina": "yagmur"}.get(t, "kuru")


def hazirla(v):
    t = v["tahmin"]
    for g in GUN: assert sum(g in x for x in t.values()) == 81, g
    G = {g: {il: dict(x[g], tur=tur(x[g]["hadise"])) for il, x in t.items()} for g in GUN}
    nuf = lambda l: sorted(l, key=lambda i: (NUFUS.index(i) if i in NUFUS else 99, tr_sira(i)))
    sec = lambda g, k: nuf([i for i, x in G[g].items() if x["tur"] == k])
    say = {g: {k: len(sec(g, k)) for k in ("kar", "karma", "yagmur", "kuru")} for g in GUN}
    simdi = datetime.datetime.now(TR)
    sari = nuf({i for u in v["uyari"] if u["gun"] == "today" and datetime.datetime.fromisoformat(u["bitis"].replace("Z", "+00:00")) > simdi for i in u["iller"]})
    liste = lambda l: ", ".join(l[:-1]) + " ve " + l[-1] if len(l) > 1 else l[0]
    n = {g: say[g]["kar"] for g in GUN}; y = GUN[4]; kuru = say[y]["kuru"]
    kar1, kary = sec(GUN[1], "kar"), sec(y, "kar")
    S = [
        dict(gun=None, sahne="karli", baslik=["YILBAŞINDA", "KAR VAR MI?"], serit="81 İLİN TAHMİNİ", cumle=["Yılbaşına 4 gün kaldı!", "Peki yılbaşında kar var mı?"], vurgu=["4", "kar"], kam="tr", ad=[]),
        dict(gun=GUN[0], sahne="yagmurlu", baslik=["BUGÜN", f"{say[GUN[0]]['yagmur']} İLDE YAĞMUR"], serit=f"{len(sari)} İLDE SARI KOD", cumle=[f"Bugün {say[GUN[0]]['yagmur']} ilde yağmur var.", f"{liste(sari[:-1] + [bulunma(sari[-1])])} sarı kodlu uyarı var."], vurgu=[str(say[GUN[0]]["yagmur"]), "sarı", "kodlu"], kam="sari", ad=sari, sari=sari),
        dict(gun=GUN[1], sahne="karli", baslik=["YARIN", f"{n[GUN[1]]} İLDE KAR"], serit="KAR DOĞUDAN GELİYOR", cumle=["Yarın doğuda kar başlıyor.", f"{liste(kar1[:-1] + [bulunma(kar1[-1])])} kar bekleniyor."], vurgu=kar1, kam="kar", ad=kar1),
        dict(gun=GUN[2], sahne="karli", baslik=["SALI", f"{n[GUN[2]]} İLDE KAR"], serit="KAR YAYILIYOR", cumle=[f"Salı kar Sivas'a kadar ilerliyor, {n[GUN[2]]} ilde kar var."], vurgu=[str(n[GUN[2]]), "Sivas"], kam="dogu", ad=sec(GUN[2], "kar")),
        dict(gun=GUN[3], sahne="karli", baslik=["ÇARŞAMBA", f"{n[GUN[3]]} İLDE KAR"], serit="KAR DOĞUDA SÜRÜYOR", cumle=[f"Çarşamba karlı il sayısı {n[GUN[3]]}."], vurgu=[str(n[GUN[3]])], kam="dogu", ad=sec(GUN[3], "kar")),
        dict(gun=y, sahne="bulutlu", baslik=["YILBAŞINDA", f"{n[y]} İLDE KAR"], serit=f"{kuru} İLDE YAĞIŞ YOK", cumle=[f"31 Aralık'ta ise kar yalnız {n[y]} ilde: {liste(kary)}.", f"{kuru} ilde yağış beklenmiyor."], vurgu=kary + [str(n[y]), str(kuru)], kam="tr", ad=["İstanbul", "Ankara", "İzmir", "Antalya", "Erzurum", "Samsun", "Gaziantep"], derece=True),
        dict(gun=y, sahne="bulutlu", baslik=["SENİN İLİNDE", "HAVA NASIL?"], serit="YORUMA İLİNİ YAZ", cumle=["Senin ilinde hava nasıl?", "Yoruma ilini yaz, hemen söyleyelim.", "Takip etmeyi unutma!"], vurgu=["ilini"], kam="tr", ad=[], son=True),
    ]
    assert G[GUN[2]]["Sivas"]["tur"] == "kar" and n[GUN[2]] > n[GUN[1]] and n[GUN[3]] >= n[GUN[2]] > n[y], "metin tahmine uymuyor"
    return S, G, say


if __name__ == "__main__":
    import json, sys
    v = json.load(open(sys.argv[1], encoding="utf-8")); S, G, say = hazirla(v)
    print(v["okundu"], say)
    for s in S: print(s["baslik"], "|", s["serit"], "|", " ".join(s["cumle"]))
