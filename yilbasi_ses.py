"""Yılbaşı haberinin sesleri (WaveNet E); her cümle ayrı dosya"""
import json, os, sys
from ses import google_konus, okunur
from yilbasi_metin import hazirla
k = sys.argv[1]; S, _, _ = hazirla(json.load(open(os.path.join(k, "veri.json"), encoding="utf-8"))); out = {}
for i, s in enumerate(S):
    for j, c in enumerate(s["cumle"]):
        y, d = google_konus(okunur(c), os.path.join(k, f"s{i}_{j}.mp3")); out[f"{i}_{j}"] = [c, d]; print(i, j, round(d, 2), c)
json.dump(out, open(os.path.join(k, "ses.json"), "w"), ensure_ascii=False, indent=1); print("toplam", sum(x[1] for x in out.values()))
