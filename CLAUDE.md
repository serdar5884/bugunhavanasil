# bugunhavanasil — @bugun.hava.nasil Instagram hava botu
- Paylaşım: GitHub Actions (uyarilar.yml = uyarı+haber+okul, il_ozel.yml, genel_reels.yml); tetikleme cron-job.org. Akşam 19:00-01:00 :15/:45'te yorumlar.yml yalnız okul tatili kontrolünü tetikler (uyarilar.yml sadece_okul).
- Okul tatili: okul_tatil.py (kaynak: büyük ulusal haber siteleri site site + il MEB siteleri; valilik IG/site taraması kapalı, Meta izin vermiyor #10); elle düzeltme okul_elle.json ([]=il geneli, "tasimali", "yok"); durum okul_durum.json.
- Kartlar: uyarı ve okul tatili ilk sayfası = kurumsal_kart.py (valilik duyurusu tarzı, açık buz mavisi, samimi dil, resmi hitap yok; içerik kurumsal_uyari.py / okul_tatil.kurumsal_okul); diğer kartlar ulke_bot.py; ses: ses.py (hız artırma yok, video uzatılır).
- Doğruluk: yalnızca valilik duyurusu ya da büyük ulusal kaynak; tarih açıkça hedef günü söylemeli.
- Güvenlik: IG token yalnızca GitHub Secrets'ta; ajans fotoğrafı yok; başka hesaplara otomatik yorum yok.
- Actions: dispatch'ten sonra bekleme döngüsü yok; sonucu kısa bir sorguyla sonra kontrol et.
