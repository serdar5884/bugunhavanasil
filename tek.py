"""Bir kerelik: @kayseri.guncelhaber38 bugünkü Reels, logolu (Serdar: "Yeniden paylaş"). Etiket sayesinde ikinci kez paylaşmaz."""
import json, subprocess, sys
import ortak_sabah as O
SAYFA, ETIKET = "kayseri.guncelhaber38", "tek-guncelhaber38-20261225"
if O.bugun() != "2026-12-25": sys.exit("gün değişti, paylaşılmadı")
yeni, eski = O.tahmin("Kayseri"), json.load(open("beklenen.json", encoding="utf-8"))
if yeni != eski: print("TEK fark:", yeni, eski); sys.exit("TEK MGM tahmini değişti, paylaşılmadı")
print("TEK tahmin güncel")
if subprocess.run(["git", "ls-remote", "--exit-code", "origin", f"refs/tags/{ETIKET}"], capture_output=True).returncode == 0: sys.exit("TEK daha önce denendi, paylaşılmadı")
subprocess.run(["git", "push", "-q", "origin", f"HEAD:refs/tags/{ETIKET}"], check=True)
import instagram_paylas as ip
print("TEK sonuç:", O.tek_paylas(ip, "Kayseri", 2, SAYFA), f"{O.simdi():%H:%M}")
