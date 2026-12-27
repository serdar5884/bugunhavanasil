"""Ortak il Reels'lerinin rengi her gün sırayla değişir (Serdar, 27 Ara 2026: "önce yeşil, sonra turuncu, kırmızı gibi").
Sayfanın düzeni, logosu ve kart türü (koyu ya da açık) aynı kalır; yalnız zemin, kart ve vurgu rengi döner.
Renk tarihten hesaplanır, durum dosyası yok: video aynı gün yeniden üretilirse renk aynı çıkar.
Aynı ilin sayfaları aynı gün farklı renkte olur, bir sayfa art arda iki gün aynı rengi almaz.

  python renk_sirasi.py [gün sayısı] [YYYY-MM-DD]     sırayı yazar"""
import datetime, json, sys

SIRA = ["yesil", "turuncu", "kirmizi", "turkuaz", "mor", "mavi"]
AD = {"yesil": "yeşil", "kirmizi": "kırmızı"}
# zemin: yumusak_zemin.RENK sırası (sol üst, orta, sağ alt, ışık, yazı vurgusu); kart: koyu kart, beyaz yazı;
# acik: açık kartlı sayfaların (@sivasekspres, @global.sivas.haber) kartı ve üstündeki koyu vurgu
RENKLER = {
    "yesil":   dict(zemin=((6, 36, 28), (16, 84, 56), (44, 146, 84), (240, 226, 150), (190, 255, 170)), kart=((26, 112, 70), (10, 62, 42)),
                    acik=((250, 255, 250), (226, 243, 231)), acik_vurgu=(14, 104, 58)),
    "turuncu": dict(zemin=((62, 26, 20), (150, 66, 24), (210, 108, 34), (255, 214, 140), (255, 240, 150)), kart=((190, 84, 22), (140, 50, 14)),
                    acik=((255, 252, 247), (252, 234, 218)), acik_vurgu=(172, 66, 16)),
    "kirmizi": dict(zemin=((44, 8, 16), (120, 18, 30), (200, 44, 50), (255, 200, 170), (255, 224, 120)), kart=((176, 30, 42), (112, 14, 28)),
                    acik=((255, 250, 250), (250, 228, 228)), acik_vurgu=(168, 20, 34)),
    "turkuaz": dict(zemin=((4, 44, 62), (0, 100, 122), (14, 148, 168), (236, 240, 200), (255, 236, 110)), kart=((0, 120, 144), (0, 76, 102)),
                    acik=((248, 255, 255), (220, 243, 246)), acik_vurgu=(0, 96, 116)),
    # Serdar, 27 Ara: "Mor rengi hepsinde daha açık renk olsun" (önceki: zemin 22,8,56 / 58,16,118 / 116,40,186)
    "mor":     dict(zemin=((62, 36, 112), (118, 76, 186), (174, 130, 234), (255, 230, 180), (255, 240, 130)), kart=((126, 82, 200), (92, 54, 162)),
                    acik=((253, 250, 255), (239, 231, 252)), acik_vurgu=(104, 52, 176)),
    "mavi":    dict(zemin=((14, 32, 78), (28, 80, 150), (70, 140, 206), (250, 220, 165), (255, 236, 110)), kart=((38, 106, 188), (20, 66, 138)),
                    acik=((255, 255, 255), (232, 242, 253)), acik_vurgu=(20, 90, 200)),
}
# dönüşüme girmeyen sayfalar ve ilde tuttukları renk (o ilin sırasından çıkar, yanlarında ikinci kez görünmesin)
SABIT = {"kayseri.guncelhaber38": "kirmizi",  # kırmızı siyah "Son Dakika" (Serdar, 27 Ara: "bundan sonra böyle gönder")
         "kayseri38haber": "mavi",            # haritalı video (il_bolge_video.py)
         "gastepress": "kirmizi",             # haritalı video, füme kırmızı (Serdar, 27 Ara)
         "kayseri_fisilti": "turkuaz", "sivaskulishaberr": "kirmizi"}  # Serdar, 27 Ara: turkuaz ve bordo kalsın (il_ozel.TEMALAR'daki hâlleri)
BAS = datetime.date(2026, 12, 28)
# sayfanın ilk gündeki yeri (27 Ara'daki rengiyle aynı düşmesin diye); burada olmayan sayfa ilinde boş kalan ilk yeri alır
YER = {"adanahaber_tv": 1, "adana.radar": 2, "adana.haberi": 3,
       "kayseritelgraf": 2, "bizimelbistan": 3}


def renk(sayfa, sayfalar, tarih):
    """sayfa: hesap adı, sayfalar: ilin ortaklar.json listesi. Döner: renk adı; dönüşüme girmeyen sayfada None"""
    if sayfa in SABIT or sayfa not in sayfalar:
        return None
    sira = [r for r in SIRA if r not in {SABIT.get(x) for x in sayfalar}]
    donen = [x for x in sayfalar if x not in SABIT]
    yer = {x: YER[x] % len(sira) for x in donen if x in YER}
    for x in donen:
        if x not in yer:
            yer[x] = next((i for i in range(len(sira)) if i not in yer.values()), len(yer) % len(sira))
    return sira[((tarih - BAS).days + yer[sayfa]) % len(sira)]


def tema(T, r):
    """Sayfanın teması T, r renginde: düzen, logo ve ilçe sırası T'den, renkler RENKLER'den"""
    import yumusak_zemin
    R = RENKLER[r]; ad = "sira_" + r
    yumusak_zemin.RENK[ad] = R["zemin"]
    Y = {k: v for k, v in T.items() if k not in ("baslik_renk", "baslik_vurgu")}
    Y.update(ad=ad, ton=(R["zemin"][2], R["zemin"][0]), oran=.62, vurgu=R["zemin"][4], kart=R["kart"])
    if T.get("koyu_kart"): Y.update(kart=R["acik"], vurgu=R["acik_vurgu"])
    return Y


def ilce_tema(S, r):
    """Tek ilçelik sayfanın (ilce_ozel.SAYFALAR) ayarı, r renginde"""
    import yumusak_zemin
    yumusak_zemin.RENK["sira_" + r] = RENKLER[r]["zemin"]
    return dict(S, tema="sira_" + r, vurgu=RENKLER[r]["zemin"][4], kart=RENKLER[r]["kart"])


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 7
    t0 = datetime.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else BAS
    for il, L in json.load(open("ortaklar.json", encoding="utf-8")).items():
        for s in L:
            print(f"{il:9} @{s:22}", " ".join(f"{AD.get(r, r) if (r := renk(s, L, t0 + datetime.timedelta(days=i))) else 'sabit':8}" for i in range(n)))
