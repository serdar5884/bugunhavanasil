#!/usr/bin/env python3
"""Karlı gece Reels'i: 81 ilin 5 günlük MGM tahmini + MGM'nin yazılı tahmini (varsa) + seslendirme. Paylaşım yapmaz."""
import json, os, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
import hava_bot as hb
from ses import google_konus

k = sys.argv[1]; os.makedirs(k, exist_ok=True)
M = hb.merkezleri_yukle()


def al(a):
    il, no = a
    for i in range(4):
        try:
            t = hb.mgm_get(f"/tahminler/gunluk?istno={no}")
            return il, (t[0] if isinstance(t, list) else t)
        except Exception as e:
            hata = e; time.sleep(3 * (i + 1))
    print("yok:", il, hata); return il, None


v = dict(ThreadPoolExecutor(10).map(al, M.items()))
json.dump({"alindi": time.strftime("%F %T UTC", time.gmtime()), "iller": v}, open(k + "/tahmin.json", "w"), ensure_ascii=False, indent=0)
print(len([x for x in v.values() if x]), "il")
for ad, u in {"turkiye": "https://www.mgm.gov.tr/tahmin/turkiye.aspx", "genel": hb.MGM + "/tahminler/genel",
              "metin": hb.MGM + "/tahminler/metinselTahmin", "meteoalarm": hb.MGM + "/meteoalarm/today",
              "tomorrow": hb.MGM + "/meteoalarm/tomorrow"}.items():
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=hb.HEADERS), timeout=20).read().decode("utf-8", "replace")
        open(f"{k}/{ad}.txt", "w").write(r[:400000]); print(ad, len(r))
    except Exception as e:
        print(ad, e)
if os.path.exists("karli_metin.json"):
    for ad, m in json.load(open("karli_metin.json", encoding="utf-8")).items():
        print(ad, google_konus(m, os.path.join(k, ad + ".mp3"))[1])
