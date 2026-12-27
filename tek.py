"""Bir kerelik: @kayseri.guncelhaber38 bugünkü Reels, kırmızı siyah Son Dakika tasarımıyla (Serdar: "Evet, şimdi paylaş").
Serdar'ın gördüğü video aynen gider. Etiket sayesinde ikinci kez paylaşmaz. MGM değerleri değiştiyse paylaşmaz."""
import json, subprocess, sys, time
import ortak_sabah as O
SAYFA, ETIKET = "kayseri.guncelhaber38", "tek-guncelhaber38-20261227"
if O.bugun() != "2026-12-27": sys.exit("gün değişti, paylaşılmadı")
assert O.ortaklar()["Kayseri"][2] == SAYFA
eski = json.load(open("beklenen.json", encoding="utf-8")); yeni = O.tahmin("Kayseri")
fark = {k: (eski[k], yeni[k]) for k in yeni if json.loads(json.dumps(yeni[k])) != eski[k]}
if fark: print("TEK fark:", json.dumps(fark, ensure_ascii=False)); sys.exit("TEK MGM tahmini değişti, paylaşılmadı")
print("TEK tahmin güncel")
if subprocess.run(["git", "ls-remote", "--exit-code", "origin", f"refs/tags/{ETIKET}"], capture_output=True).returncode == 0: sys.exit("TEK daha önce denendi, paylaşılmadı")
subprocess.run(["git", "push", "-q", "origin", f"HEAD:refs/tags/{ETIKET}"], check=True)
import instagram_paylas as ip
ip.muzik_degistir = lambda *a, **k: None  # görülen video aynen
mid, asil = [], ip.yayinla
ip.yayinla = lambda c: (mid.append(asil(c)), mid[-1])[1]
print("TEK sonuç:", O.tek_paylas(ip, "Kayseri", 2, SAYFA), f"{O.simdi():%H:%M}")
if mid:
    for i in range(3):
        time.sleep(10)
        try: print("TEK bağlantı:", ip.istek(mid[0], {"fields": "permalink,timestamp"}, "GET"), "davet:", ip.istek(f"{mid[0]}/collaborators", {}, "GET").get("data"))
        except Exception as e: print("TEK okunamadı:", e)
