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


def okunur(metin):
    """Hava yorumunu sese uygun yazıya çevirir: 0°/-3° -> 0 derece ile eksi 3 derece."""
    import re
    m = re.sub(r"\(([^)]*°[^)]*)\)", lambda x: " (" + x.group(1) + ") ", metin)
    m = re.sub(r"-(\d)", r"eksi \1", m)
    m = m.replace("°C", " derece").replace("°", " derece").replace("/", " ile ").replace("(", ", ").replace(")", ",")
    return re.sub(r"\s+", " ", m).strip()


def sesli_ekle(mp4, metin, sure=12):
    """Hareketli kart videosuna yorumu okur; müzik altta %16'ya iner. Müzikli kopyalar için sade sesli sürüm
    <ad>_konusma.mp4 olarak ayrıca saklanır. Hata olursa videoya dokunmaz. Döner: True/False."""
    try:
        sy, d = konus(okunur(metin), mp4[:-4] + "_yorum.mp3")
        tempo = ""
        if d > sure - 2:
            tempo = f"atempo={min(1.3, d / (sure - 2)):.3f},"
        v = f"[1:a]{tempo}adelay=900|900,volume=1.0,apad[v]"
        konusma = mp4[:-4] + "_konusma.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp4, "-i", sy, "-filter_complex", v, "-map", "0:v",
                        "-map", "[v]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", str(sure), konusma], check=True)
        var = bool(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", mp4],
                                  capture_output=True, text=True).stdout.strip())
        yeni = mp4[:-4] + "_s.mp4"
        if var:
            fc = f"[1:a]{tempo}adelay=900|900,apad[v];[0:a]volume=0.16[m];[m][v]amix=inputs=2:duration=first:normalize=0[a]"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp4, "-i", sy, "-filter_complex", fc, "-map", "0:v",
                            "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", str(sure), yeni], check=True)
            os.replace(yeni, mp4)
        else:
            os.replace(konusma, mp4)
        return True
    except Exception as e:
        print("Yorum seslendirilemedi:", e)
        return False
