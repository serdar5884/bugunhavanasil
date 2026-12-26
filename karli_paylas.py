#!/usr/bin/env python3
"""Karlı gece Reels'i: 26 Aralık 2026 12:00 (TR), @bugun.hava.nasil, tek sefer.
Yayından hemen önce MGM yeniden okunur; videodaki iller/günler tutmuyorsa ya da MGM okunamıyorsa paylaşılmaz.
DENEME=1: her şeyi yapar (hazırlık dahil), yayınlamaz."""
import datetime, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import hava_bot as hb

TR = datetime.timezone(datetime.timedelta(hours=3)); simdi = lambda: datetime.datetime.now(TR)
SAAT = datetime.datetime(2026, 12, 26, 12, 0, tzinfo=TR); SON = SAAT + datetime.timedelta(minutes=120)
HESAP, K = "bugun.hava.nasil", "yayin/tek_karli_gece"
VIDEO = {  # videoda ve açıklamada söylenenler
    "2026-12-28": {"kar": "Erzurum Kars Ardahan Ağrı Iğdır Erzincan", "karla karışık": "Van Hakkari Bitlis Muş Bingöl Tunceli Elazığ Malatya Bayburt"},
    "2026-12-29": {"kar": "Kars Ardahan Ağrı Erzincan", "karla karışık": "Van Hakkari Bayburt Iğdır"}}
KARS = ("2026-12-28", -1, -6)   # videodaki örnek cevap: en yüksek, en düşük; en çok 2 derece oynayabilir
TUR = {"K": "kar", "HKY": "kar", "YKY": "kar", "KKY": "karla karışık"}


def oku():
    M = hb.merkezleri_yukle()
    def al(a):
        for i in range(4):
            try:
                t = hb.mgm_get(f"/tahminler/gunluk?istno={a[1]}"); return a[0], (t[0] if isinstance(t, list) else t)
            except Exception as e:
                time.sleep(3 * (i + 1))
        return a[0], None
    v = dict(ThreadPoolExecutor(10).map(al, M.items())); g = {}
    if len(v) != 81 or not all(v.values()): raise RuntimeError(f"MGM eksik: {[i for i in v if not v[i]]} ({len(v)} il)")
    for il, t in v.items():
        for i in range(1, 6): g.setdefault(str(t.get(f"tarihGun{i}"))[:10], {})[il] = (t.get(f"hadiseGun{i}"), t.get(f"enYuksekGun{i}"), t.get(f"enDusukGun{i}"))
    return g


def farklar(g):
    f = []
    for gun, b in VIDEO.items():
        if len(g.get(gun, {})) != 81: f.append(f"{gun}: 81 ilin tahmini yok"); continue
        for tur, iller in b.items():
            v, m = set(iller.split()), {il for il, x in g[gun].items() if TUR.get(x[0]) == tur}
            if v - m: f.append(f"{gun} {tur}: artık yok: {', '.join(sorted(v - m))}")
            if m - v: f.append(f"{gun} {tur}: videoda yok: {', '.join(sorted(m - v))}")
    _, mx, mn = g.get(KARS[0], {}).get("Kars", (None, None, None))
    if mx is None or mn is None or abs(mx - KARS[1]) > 2 or abs(mn - KARS[2]) > 2: f.append(f"Kars sıcaklığı değişti: {mx}/{mn}")
    return f


def kontrol():
    try: f = farklar(oku())
    except Exception as e: f = [f"MGM okunamadı: {e}"]
    for x in f: print("FARK", x)
    print("MGM kontrolü:", "TUTMUYOR" if f else "tutuyor", simdi().strftime("%H:%M:%S")); return not f


def main():
    deneme = os.environ.get("DENEME") == "1"
    if not deneme and not (SAAT - datetime.timedelta(minutes=60) <= simdi() <= SON): print("Zamanı değil, paylaşılmadı:", simdi()); return
    import instagram_paylas as ip
    ip.caption_duzenle = lambda c, reels=False: c   # onaylanan metin aynen
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(); u = f"https://raw.githubusercontent.com/{ip.REPO}/{sha}/{K}/"
    caption = open(K + "/caption.txt", encoding="utf-8").read().strip(); ilk = caption.split("\n")[0]
    def var():
        for m in ip.istek(f"{ip.USER}/media", {"fields": "id,caption,permalink,timestamp", "limit": "25"}, "GET").get("data", []):
            if (m.get("caption") or "").startswith(ilk): return m
    h = ip.istek(ip.USER if ip.API.startswith("https://graph.facebook") else "me", {"fields": "username"}, "GET").get("username"); print("Hesap:", h)
    if h != HESAP: sys.exit("Beklenen hesap değil, paylaşılmadı")
    if var(): print("Zaten paylaşılmış:", var()["permalink"]); return
    if not deneme:
        b = (SAAT - datetime.timedelta(minutes=5) - simdi()).total_seconds()
        if b > 0: print("Bekleniyor (sn):", int(b), flush=True); time.sleep(b)
    cid = ip.istek(f"{ip.USER}/media", {"media_type": "REELS", "video_url": u + "reels.mp4", "cover_url": u + "kapak.jpg", "caption": caption, "share_to_feed": "true"})["id"]
    ip.hazir_bekle(cid, deneme=60); print("Instagram videoyu hazırladı", flush=True)
    if not deneme:
        b = (SAAT - simdi()).total_seconds()
        if b > 0: time.sleep(b)
    tamam = kontrol()
    if deneme: print("DENEME: yayınlanmadı; gerçek çalışmada", "paylaşılırdı" if tamam else "paylaşılmazdı"); return
    if not tamam: sys.exit("SONUC paylaşılmadı: tahmin videoyla aynı değil ya da okunamadı")
    if simdi() > SON or var(): print("Geç kaldı ya da zaten paylaşılmış"); return
    try: print("Yayın:", ip.istek(f"{ip.USER}/media_publish", {"creation_id": cid})["id"])   # bir kez; hatada tekrar basılmaz, listeye bakılır
    except Exception as e: print("Yayın çağrısı hata verdi:", e)
    for _ in range(9):
        time.sleep(10); m = var()
        if m: print("SONUC paylaşıldı:", m["permalink"], m["timestamp"]); return
    sys.exit("SONUC listede görünmedi")


if __name__ == "__main__": main()
