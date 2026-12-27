"""Yılbaşı haberi Reels'i: @bugun.hava.nasil, tek sefer (Serdar'ın 27 Ara 13:02 "Hemen paylaş" onayı).
Önce MGM yeniden okunur; videoda gösterilen herhangi bir bilgi değiştiyse paylaşılmaz."""
import json, subprocess, sys, time, datetime
import ulke_bot, uyari_bot
import instagram_paylas as ip
from yilbasi_metin import hazirla, GUN, TR
ip.caption_duzenle = lambda c, reels=False: c  # onaylanan metin aynen
HESAP, K = "bugun.hava.nasil", "yayin/tek_yilbasi"


def farklar():
    eski = json.load(open(K + "/veri.json", encoding="utf-8")); yeni = {"tahmin": ulke_bot.tum_tahminler(), "uyari": uyari_bot.mgm_uyarilar()}; f = []
    _, A, _ = hazirla(eski)
    for g in GUN:
        for il, x in A[g].items():
            y = yeni["tahmin"][il].get(g)
            if not y: f.append(f"{g} {il}: tahmin yok"); continue
            from yilbasi_metin import tur
            if tur(y["hadise"]) != x["tur"]: f.append(f"{g} {il}: {x['tur']} -> {tur(y['hadise'])}")
    y = GUN[4]
    for il in ("İstanbul", "Ankara", "İzmir", "Antalya", "Erzurum", "Samsun", "Gaziantep"):
        if yeni["tahmin"][il][y]["max"] != A[y][il]["max"]: f.append(f"{y} {il} en yüksek: {A[y][il]['max']} -> {yeni['tahmin'][il][y]['max']}")
    e = min((x[y]["min"], il) for il, x in yeni["tahmin"].items())
    if e != (-12, "Hakkari"): f.append(f"{y} en soğuk: -12 Hakkari -> {e}")
    s = {i for u in yeni["uyari"] if u["gun"] == "today" and datetime.datetime.fromisoformat(u["bitis"].replace("Z", "+00:00")) > datetime.datetime.now(TR) for i in u["iller"]}
    if s != {"Antalya", "Mersin", "Muğla", "Isparta", "Burdur"}: f.append(f"bugünkü uyarı illeri: {sorted(s)}")
    if any(u["gun"] == "today" and u["seviye"] != "yellow" for u in yeni["uyari"]): f.append("bugün sarıdan yüksek uyarı var")
    return f


def main():
    f = farklar(); print("MGM", datetime.datetime.now(TR).strftime("%H:%M:%S"), "fark:", len(f))
    for x in f: print("FARK", x)
    if f: sys.exit("SONUC paylaşılmadı: tahmin değişti")
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(); u = f"https://raw.githubusercontent.com/{ip.REPO}/{sha}/{K}/"
    caption = open(K + "/caption.txt", encoding="utf-8").read().strip(); ilk = caption.split("\n")[0]
    def var():
        for m in ip.istek(f"{ip.USER}/media", {"fields": "id,caption,permalink,timestamp", "limit": "25"}, "GET").get("data", []):
            if (m.get("caption") or "").startswith(ilk): return m
    h = ip.istek(ip.USER if ip.API.startswith("https://graph.facebook") else "me", {"fields": "username"}, "GET").get("username"); print("Hesap:", h)
    if h != HESAP: sys.exit("SONUC beklenen hesap değil, paylaşılmadı")
    if var(): print("SONUC zaten paylaşılmış:", var()["permalink"]); return
    cid = ip.istek(f"{ip.USER}/media", {"media_type": "REELS", "video_url": u + "reels.mp4", "cover_url": u + "kapak.jpg", "caption": caption, "share_to_feed": "true"})["id"]
    ip.hazir_bekle(cid, deneme=60); print("Instagram videoyu hazırladı", flush=True)
    if var(): print("SONUC zaten paylaşılmış"); return
    try: print("Yayın:", ip.istek(f"{ip.USER}/media_publish", {"creation_id": cid})["id"])  # bir kez; hatada tekrar basılmaz, listeye bakılır
    except Exception as e: print("Yayın çağrısı hata verdi:", e)
    for _ in range(9):
        time.sleep(8); m = var()
        if m: print("SONUC paylaşıldı:", m["permalink"], m["timestamp"]); return
    sys.exit("SONUC listede görünmedi")


if __name__ == "__main__": main()
