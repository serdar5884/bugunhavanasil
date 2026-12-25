#!/usr/bin/env python3
"""Ortak Reels tanıtım videosunun seslendirmesi (WaveNet E); her sahne ayrı dosya. Paylaşım yapmaz."""
import os, sys
from ses import google_konus
METIN = {
    "1_soru": "Her sabah herkesin aklında aynı soru: Bugün hava nasıl?",
    "2_iller": "Adana'da, Sivas'ta, Kayseri'de ve Elbistan'da cevabı, yerel sayfalarla birlikte veriyoruz.",
    "3_sayi": "Yirmi beş Aralık'ta paylaştığımız bu dokuz Reels, aynı gün toplam on altı bin iki yüz altı kez izlendi.",
    "4_icerik": "İlçe ilçe tahmin, sesli anlatım, Meteoroloji verisi. Her sabah altıdan itibaren hazır.",
    "5_tasarim": "Tasarımı, sayfanızın rengine ve logosuna göre hazırlıyoruz.",
    "6_davet": "Siz yalnızca ortaklık davetini kabul edin. Reels, sizin sayfanızda da yayınlansın.",
    "7_cagri": "Sizin iliniz için de hazırlayalım. Bugün Hava Nasıl sayfasına mesaj atın!",
}
if __name__ == "__main__":
    k = sys.argv[1]; os.makedirs(k, exist_ok=True)
    for ad, m in METIN.items():
        print(ad, google_konus(m, os.path.join(k, ad + ".mp3"))[1])
