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
