"""Haber Reels'leri için sesli okuma: neşeli, hızlı Türkçe erkek sesi (Microsoft Edge nöral sesi, edge-tts)."""
import asyncio, os, subprocess, time

SES = "tr-TR-AhmetNeural"
HIZ, PERDE = "+12%", "+2Hz"  # NeHaberÖzet ile aynı ses ayarı


def sure(yol):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", yol]).decode().strip())


def kucuk(metin):
    """Büyük harfli başlıkları okunur hale getirir (İLDE KAR VAR! -> ilde kar var!)."""
    return metin.replace("İ", "i").replace("I", "ı").lower()


def konus(metin, yol):
    """Metni seslendirir, baş/son sessizliği keser. Döner: (dosya, süre sn)."""
    import edge_tts
    ham = yol[:-4] + "_ham.mp3"

    async def m():
        await edge_tts.Communicate(metin, SES, rate=HIZ, pitch=PERDE).save(ham)
    son = None
    for _ in range(3):
        try:
            asyncio.run(m()); break
        except Exception as e:
            son = e; time.sleep(2)
    else:
        raise RuntimeError(f"Seslendirme olmadı: {son}")
    kes = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.02"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", ham, "-af", f"{kes},areverse,{kes},areverse,volume=1.6", yol], check=True)
    os.remove(ham)
    return yol, sure(yol)


def karsilama(sayfa):
    """Ortak sayfanın videosu kendi adıyla karşılar (Serdar, 30 Ara 2026). Ad karsilama.json'da; yoksa karşılama yok."""
    import json
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "karsilama.json"), encoding="utf-8") as f:
            ad = json.load(f).get(sayfa)
    except (OSError, ValueError) as e:
        print("Karşılama adları okunamadı:", e)
        return ""
    return f"{ad} sayfamıza hoş geldiniz. " if ad else ""


def takip_sozu(sayfa):
    """Karşılaması olan ortak sayfanın videosu bu sözle biter (Serdar, 30 Ara 2026)."""
    return " Sayfamızı takip etmeyi unutmayın." if karsilama(sayfa) else ""


def okunur(metin):
    """Hava yorumunu sese uygun yazıya çevirir: 0°/-3° -> 0 derece ile eksi 3 derece."""
    import re
    # MGM kısaltması tam adıyla okunur (ekiyle birlikte): MGM'nin -> Meteoroloji Genel Müdürlüğü'nün
    ek = {"nin": "nün", "ye": "ne", "yi": "nü", "de": "nde", "den": "nden", "da": "nde", "dan": "nden", "ya": "ne", "yı": "nü",
          "nın": "nün"}
    metin = re.sub(r"\bMGM(?:['’](\w+))?", lambda x: "Meteoroloji Genel Müdürlüğü" + (ek.get(x.group(1), "") if x.group(1) else ""),
                   metin)
    m = re.sub(r"\(([^)]*°[^)]*)\)", lambda x: " (" + x.group(1) + ") ", metin)
    m = re.sub(r"-(\d)", r"eksi \1", m)
    m = m.replace("°C", " derece").replace("°", " derece").replace("/", " ile ").replace("(", ", ").replace(")", ",")
    m = re.sub(r"derece'(\w)", r"derece\1", m)  # 20 derece'den -> 20 dereceden
    m = re.sub(r"\s+([,.!?])", r"\1", re.sub(r"\s+", " ", m))  # "yarın , 13 Aralık," -> "yarın, 13 Aralık,"
    return re.sub(r",+(?=[,.!?])", "", m).strip()  # "9 il,." -> "9 il."


def seslendir(mp4, sy, d, cikti, muzik=None, min_sure=12, gecik=0.9, nefes=0.8):
    """Sesi videoya koyar. Hiçbir zaman hızlandırmaz: konuşma videodan uzunsa video son karesiyle uzatılır.
    muzik: videoda ses varsa müziğin ses seviyesi (ör. 0.16), yoksa None. Süre = en az min_sure ve konuşma+nefes."""
    video = sure(mp4)
    toplam = max(min_sure, video, gecik + d + nefes)
    uz = max(0.0, toplam - video)
    if uz > 0.05:  # yedek: videonun sonundaki kararmadan önceki kare dondurulur, kararma yeni sona taşınır
        kes = max(1.0, video - 1.0)
        vf = (f"[0:v]trim=0:{kes:.2f},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration={toplam - kes:.2f},"
              f"fade=t=out:st={toplam - 0.8:.2f}:d=0.8[v]")
    else:
        vf = "[0:v]null[v]"
    if muzik is None:
        af = f"[1:a]adelay={int(gecik * 1000)}|{int(gecik * 1000)},apad[a]"
    else:
        af = (f"[0:a]volume={muzik},apad[m];[1:a]adelay={int(gecik * 1000)}|{int(gecik * 1000)},apad[s];"
              "[m][s]amix=inputs=2:duration=first:normalize=0[a]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp4, "-i", sy, "-filter_complex", f"{vf};{af}",
                    "-map", "[v]", "-map", "[a]", "-t", f"{toplam:.2f}", "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", cikti], check=True)
    return cikti


GOOGLE_SES, GOOGLE_HIZ = "tr-TR-Wavenet-E", 1.08  # il özel Reels sesi (kullanıcının seçimi)


def google_konus(metin, yol):
    """Google Cloud TTS (WaveNet E) ile seslendirir. Anahtar GOOGLE_TTS_API_KEY'den okunur; adresi hiç yazdırılmaz."""
    import base64, json, urllib.error, urllib.request
    anahtar = os.environ.get("GOOGLE_TTS_API_KEY", "")
    if not anahtar:
        raise RuntimeError("GOOGLE_TTS_API_KEY yok")
    govde = {"input": {"text": metin}, "voice": {"languageCode": "tr-TR", "name": GOOGLE_SES},
             "audioConfig": {"audioEncoding": "MP3", "speakingRate": GOOGLE_HIZ}}
    req = urllib.request.Request(f"https://texttospeech.googleapis.com/v1/text:synthesize?key={anahtar}",
                                 data=json.dumps(govde).encode(), headers={"Content-Type": "application/json"})
    son = None
    for _ in range(3):
        try:
            r = json.load(urllib.request.urlopen(req, timeout=60)); break
        except urllib.error.HTTPError as e:  # yalnız hata kodu ve gövdesi, anahtarlı adres değil
            son = f"HTTP {e.code}: {e.read().decode(errors='ignore')[:200]}"
        except Exception as e:
            son = type(e).__name__
        time.sleep(2)
    else:
        raise RuntimeError(f"Google seslendirme olmadı ({son})")
    ham = yol[:-4] + "_ham.mp3"
    with open(ham, "wb") as f:
        f.write(base64.b64decode(r["audioContent"]))
    kes = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.02"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", ham, "-af", f"{kes},areverse,{kes},areverse,volume=1.6", yol], check=True)
    os.remove(ham)
    return yol, sure(yol)


def oku(metin, yol):
    """Sayfanın sesi: önce Google WaveNet E, olmazsa Edge (Ahmet). Döner: (dosya, süre); ikisi de olmazsa hata."""
    if os.environ.get("GOOGLE_TTS_API_KEY"):
        try:
            return google_konus(metin, yol)
        except Exception as e:
            print("Google sesi olmadı, Edge sesine geçiliyor:", e)
    return konus(metin, yol)


def ses_hazirla(metin, yol):
    """İl özel yorumunu önceden seslendirir (video bu süreye göre üretilsin diye). Döner: (dosya, süre) ya da None."""
    try:
        return oku(okunur(metin), yol)
    except Exception as e:
        print("Yorum seslendirilemedi:", e)
        return None


def gerekli_sure(d, min_sure=12, gecik=0.9, nefes=0.8):
    """Konuşma d saniye sürüyorsa videonun olması gereken süresi (tam saniye, en az min_sure)."""
    import math
    return max(min_sure, math.ceil(gecik + d + nefes + 0.2))


def sesli_ekle(mp4, metin, sure=12, hazir=None):
    """Hareketli kart videosuna yorumu okur; müzik altta %16'ya iner. Müzikli kopyalar için sade sesli sürüm
    <ad>_konusma.mp4 olarak ayrıca saklanır. Hiç hızlandırmaz, süreyi uzatır. Hata olursa videoya dokunmaz. Döner: True/False.
    hazir: ses_hazirla'nın döndürdüğü (dosya, süre); verilirse yeniden seslendirilmez."""
    try:
        sy, d = hazir or oku(okunur(metin), mp4[:-4] + "_yorum.mp3")
        konusma = mp4[:-4] + "_konusma.mp4"
        seslendir(mp4, sy, d, konusma, None, sure)
        var = bool(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", mp4],
                                  capture_output=True, text=True).stdout.strip())
        if var:
            yeni = mp4[:-4] + "_s.mp4"
            seslendir(mp4, sy, d, yeni, 0.16, sure)
            os.replace(yeni, mp4)
        else:
            os.replace(konusma, mp4)
        return True
    except Exception as e:
        print("Yorum seslendirilemedi:", e)
        return False


# Sivas sayfası videolarında seslendirmenin sonu (Serdar, 30 Ara 2026)
SIVAS_KAPANIS = "Sivas'ta Hava Nasıl sayfamızı takip etmeyi ve paylaşmayı unutmayalım!"

KAPANIS = "Bugün Hava Nasıl sayfasını takip etmeyi ve paylaşmayı unutmayın!"


def _son_kare_karanlik(mp4):
    """Videonun son karesi kararmış mı (sonda solma varsa kapanış sesi siyah ekranda okunmasın)."""
    from PIL import Image, ImageStat
    jpg = mp4[:-4] + "_sonkare.jpg"
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-sseof", "-0.1", "-i", mp4, "-frames:v", "1", jpg], check=True)
        return sum(ImageStat.Stat(Image.open(jpg).convert("RGB")).mean) / 3 < 25
    except Exception:
        return False
    finally:
        if os.path.exists(jpg):
            os.remove(jpg)


def kapanis_ekle(mp4, metin=KAPANIS):
    """Videonun sonuna sayfanın sesiyle (WaveNet E) kısa takip çağrısı ekler: son kare konuşma boyunca durur.
    Sonda kararma varsa kararmadan önceki kare durdurulur, kararma yeni sona taşınır. Videodaki ses (konuşma/müzik)
    korunur. Hata olursa videoya dokunmaz. Döner: True/False. İl ortak Reels'inde kullanılmaz."""
    try:
        sy, d = oku(metin, mp4[:-4] + "_kapanis.mp3")
        v = sure(mp4)
        karanlik = _son_kare_karanlik(mp4)
        kes = max(1.0, v - 1.0) if karanlik else v  # kararan son saniye atılır
        ek = d + 1.0
        toplam = kes + ek
        vf = f"[0:v]trim=0:{kes:.2f},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration={ek:.2f}"
        vf += f",fade=t=out:st={toplam - 0.6:.2f}:d=0.6[v]" if karanlik else "[v]"
        var = bool(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                                   "-of", "csv=p=0", mp4], capture_output=True, text=True).stdout.strip())
        gec = int(kes * 1000) + 150
        af = (f"[0:a]atrim=0:{kes:.2f},apad[o];[1:a]adelay={gec}|{gec},apad[s];[o][s]amix=inputs=2:duration=first:normalize=0[a]"
              if var else f"[1:a]adelay={gec}|{gec},apad[a]")
        yeni = mp4[:-4] + "_kp.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp4, "-i", sy, "-filter_complex", f"{vf};{af}",
                        "-map", "[v]", "-map", "[a]", "-t", f"{toplam:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", yeni], check=True)
        os.replace(yeni, mp4)
        os.remove(sy)
        print(f"Kapanış sesi eklendi ({d:.1f} sn)")
        return True
    except Exception as e:
        print("Kapanış sesi eklenemedi:", e)
        return False
