"""Bir kerelik: @kayseri.guncelhaber38 bu sabahki Reels'i, yeni ortak davetiyle aynen yeniden (Serdar: "Gelmedi diyor. Tekrar gönder.").
Etiket sayesinde ikinci kez paylaşmaz."""
import json, subprocess, sys, time
import ortak_sabah as O, instagram_paylas as ip
SAYFA, ETIKET, ESKI = "kayseri.guncelhaber38", "tek-guncelhaber38-20261228", "18123588610953909"
if O.bugun() != "2026-12-28": sys.exit("TEK gün değişti, paylaşılmadı")
d = ip.istek(f"{ESKI}/collaborators", {}, "GET").get("data", []); print("TEK eski davet:", d)
if d and d[0]["invite_status"] == "Accepted": sys.exit("TEK eski davet kabul edilmiş, paylaşılmadı")
aciklama = ip.istek(ESKI, {"fields": "caption"}, "GET")["caption"]
kok = "https://raw.githubusercontent.com/serdar5884/bugunhavanasil/"
v = {"media_type": "REELS", "video_url": kok + "408fd7b1ec49642da1145136c9f1c9a9f8c1c81e/yayin/il_ozel/Kayseri/Kayseri_20261228_t2_m2.mp4",
     "cover_url": kok + "4058d567fbf8f78a9fac9897ffcf71b50970f287/yayin/il_ozel/Kayseri/Kayseri_20261228_t2_kapak.jpg",
     "caption": aciklama, "share_to_feed": "false", "collaborators": json.dumps([SAYFA])}
if subprocess.run(["git", "ls-remote", "--exit-code", "origin", f"refs/tags/{ETIKET}"], capture_output=True).returncode == 0: sys.exit("TEK daha önce denendi, paylaşılmadı")
cid = None
for i in range(3):  # yalnız hazırlık yinelenir, yayın bir kez istenir
    try: cid = ip.istek(f"{ip.USER}/media", v)["id"]; ip.hazir_bekle(cid, deneme=30); break
    except Exception as e: print("TEK hazırlanamadı:", e); cid = None; time.sleep(10)
if not cid: sys.exit("TEK paylaşılmadı")
subprocess.run(["git", "push", "-q", "origin", f"HEAD:refs/tags/{ETIKET}"], check=True)
mid = ip.yayinla(cid); print("TEK paylaşıldı:", mid, f"{O.simdi():%H:%M}")
for i in range(3):
    time.sleep(8)
    try: print("TEK bağlantı:", ip.istek(mid, {"fields": "permalink,timestamp"}, "GET"), "davet:", ip.istek(f"{mid}/collaborators", {}, "GET").get("data"))
    except Exception as e: print("TEK okunamadı:", e)
