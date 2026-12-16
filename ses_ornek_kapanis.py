"""Kapanış sesli örnek (paylaşmaz): yeni başlıklı Türkiye geneli Reels + sonda takip çağrısı (WaveNet E)."""
import os
import yazi_anim, instagram_paylas as ig
from ses import oku, okunur, kucuk, kapanis_ekle
os.makedirs("ornek", exist_ok=True)
metin = ["Bugün Türkiye'de bölgeler arasında fark büyük: Doğu, Karadeniz ve İç Anadolu tarafında hava karlı, Akdeniz ve Ege tarafında ise güneş yüzünü gösteriyor.",
         "Erzurum, Kars ve Sivas başta olmak üzere 20 ilde kar yağışı bekleniyor,", "yola çıkacaklar dikkat!"]
baslik = "BUGÜN TÜM BÖLGELERDE HAVA NASIL?"
yollar, sureler = [], []
for i, p in enumerate([kucuk(baslik)] + metin):
    y, d = oku(okunur(p), f"ornek/s{i}.mp3"); yollar.append(y); sureler.append(d); print(i, round(d, 2), p)
mp4 = yazi_anim.uret(None, yazi_anim._satirla(baslik), "16 Aralık", "karli", metin, ["Erzurum", "Kars", "Sivas", "20"],
                     "ornek/kapanis_ornek.mp4", ses={"yollar": yollar, "sure": sureler})
print("kapanış:", kapanis_ekle(mp4))
print("müzik:", ig.muzik_degistir(mp4, 6))
