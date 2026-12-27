#!/usr/bin/env python3
"""NeHaberÖzet ortak paylaşım reklam videosunun seslendirmesi (WaveNet E); her sahne ayrı dosya. Paylaşım yapmaz."""
import os, sys
from ses import google_konus
METIN = {
    "1_giris": "İlinizin son dakika haberleri, her gün otomatik olarak sayfanızda!",
    "2_hazirlik": "Siz haber aramakla uğraşmayın, haberleri biz hazırlayalım.",
    "3_reels": "Sizin logonuzla, kırmızı siyah son dakika tasarımında, ortak Reels olarak.",
    "4_nasil": "Haberler her gün taranır, en az iki kaynaktan kontrol edilir, günde üç habere kadar otomatik paylaşılır.",
    "5_cagri": "Sayfanız hep güncel kalsın. Yedi gün deneme ücretsiz! İlinizi yazıp di em atmanız yeterli.",
}
if __name__ == "__main__":
    k = sys.argv[1]; os.makedirs(k, exist_ok=True)
    for ad, m in METIN.items():
        print(ad, google_konus(m, os.path.join(k, ad + ".mp3"))[1])
