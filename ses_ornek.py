"""Sesli okumalı Reels örneği (paylaşmaz): dünkü gerçek haber metniyle."""
import os, sys
import yazi_anim, instagram_paylas as ig
from ses import konus, kucuk
os.makedirs("ornek", exist_ok=True)
metin = ["Yarın Türkiye'nin büyük bölümünde hava karlı.",
         "İstanbul, Ankara ve Bursa başta olmak üzere 56 ilde kar yağışı bekleniyor,",
         "yola çıkacaklar dikkat!"]
anons = "56 ilde kar var!"
yollar, sureler = [], []
for i, p in enumerate([anons] + metin):
    y, d = konus(p, f"ornek/s{i}.mp3"); yollar.append(y); sureler.append(d); print(i, round(d, 2), p)
mp4 = yazi_anim.uret(56, ["İLDE", "KAR VAR!"], "7 Aralık", "karli", metin, ["İstanbul", "Ankara", "Bursa", "56"], "ornek/sesli_ornek.mp4",
                     ses={"yollar": yollar, "sure": sureler})
m = ig.muzik_degistir(mp4, 6)
print("hazır:", mp4, m)
