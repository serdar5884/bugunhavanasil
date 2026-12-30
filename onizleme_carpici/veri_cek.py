"""31 Aralık için 81 ilin güncel MGM tahmini -> $CARPICI_IS/veri.json"""
import datetime, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, ".")
import hava_bot

TR = datetime.timezone(datetime.timedelta(hours=3))
simdi = datetime.datetime.now(TR)
assert simdi.date() == datetime.date(2026, 12, 31), "video 31 Aralık için"
iller = [il for L in hava_bot.BOLGELER.values() for il in L]
hava_bot.merkezleri_yukle()


def al(il):
    for i in range(3):
        try:
            v = hava_bot.il_tahmin(il, 1)
            assert v["min"] is not None and v["hadise"]
            return il, v
        except Exception as e:
            son = e; time.sleep(3)
    raise RuntimeError(f"{il}: {son}")


with ThreadPoolExecutor(4) as ex:
    tum = dict(ex.map(al, iller))
assert len(tum) == 81
karli = [il for il, v in tum.items() if v["hadise"] in ("K", "HKY", "YKY")]
sirali = sorted(tum, key=lambda il: (tum[il]["min"], il))
soguk = sirali[:5]
assert len(karli) >= 2, f"karlı il sayısı {len(karli)}: bu kurgu uymuyor"
json.dump({"iller": tum, "karli": karli, "soguk": soguk, "alindi": f"31 Aralık {simdi:%H.%M}",
           "altinci": [sirali[5], tum[sirali[5]]["min"]]},
          open(os.path.join(os.environ["CARPICI_IS"], "veri.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("karlı", len(karli), karli, "\nen soğuk", [(il, tum[il]["min"]) for il in sirali[:7]])
