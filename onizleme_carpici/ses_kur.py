"""WaveNet E ile söz parçaları ve bunlara göre zaman çizelgesi -> $CARPICI_IS/zaman.json"""
import json, os, sys
sys.path.insert(0, ".")
import ses

IS = os.environ["CARPICI_IS"]
V = json.load(open(f"{IS}/veri.json", encoding="utf-8"))
BIR = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
ON = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen"]


def sayi(n):
    a = abs(n)
    s = "sıfır" if a == 0 else f"{ON[a // 10]} {BIR[a % 10]}".strip()
    return ("eksi " if n < 0 else "") + s


def kuzey(il):
    r = max(json.load(open("veri/il_sinirlari.json", encoding="utf-8"))["iller"][il], key=len)
    return -sum(p[1] for p in r) / len(r)


soz, n = [], 0
def soyle(metin, t0):
    global n
    n += 1
    ad = f"soz_{n:02d}.mp3"
    _, d = ses.google_konus(metin, f"{IS}/{ad}")
    soz.append((ad, round(t0, 3)))
    return t0 + d


TUM = V["iller"]
b0 = soyle("Yılbaşında kar var!", .15)
cip = b0 + .15
b1 = soyle(f"{sayi(len(V['karli'])).capitalize()} ilde kar bekleniyor.", cip)
ucus = max(2.35, b1 + .25)
# karlı iller: video.py ile aynı sıra (kuzeyden güneye)
il_t, t = [], ucus + .9
sira_kar = sorted(V["karli"], key=kuzey)
for il in sira_kar:
    il_t.append(round(t, 3))
    t = max(t + .45, soyle(f"{il}.", t) + .08)
liste = t + .5
t = soyle("En soğuk beş il.", liste + .15) + .2
kart = []
for sira in range(4, -1, -1):
    il = V["soguk"][sira]
    kart.append(round(t, 3))
    metin = f"Ve en soğuk: {il}, {sayi(TUM[il]['min'])} derece!" if sira == 0 else f"{il}, {sayi(TUM[il]['min'])}."
    t = max(t + .6, soyle(metin, t + .05) + .15)
son = t + .5
t = soyle("Sizin orada kaç derece? Yorumlara yazın.", son + .15) + .35
t = soyle(ses.KAPANIS, t)
json.dump({"karli": sira_kar, "cip": cip, "ucus": ucus, "il": il_t, "liste": liste, "kart": kart, "son": son, "sure": round(t + .7, 1), "soz": soz},
          open(f"{IS}/zaman.json", "w"), indent=1)
print("süre", round(t + .7, 1))
