"""SES ÖNİZLEMESİ (yalnızca 'ses-onizleme' dalı): aynı il özel Reels'ini Edge sesiyle ve Google Cloud TTS Türkçe
sesleriyle üretir, karşılaştırma için. Paylaşım yapmaz. Anahtar GOOGLE_TTS_API_KEY ortam değişkeninden okunur, yazdırılmaz."""
import base64, json, os, shutil, subprocess, sys, urllib.error, urllib.request

IL = os.environ.get("ONIZLEME_IL", "Adana")
ANAHTAR = os.environ.get("GOOGLE_TTS_API_KEY", "")
API = "https://texttospeech.googleapis.com/v1"
SESLER = [  # (dosya etiketi, Google ses adı, konuşma hızı)
    ("google_wavenet_B", "tr-TR-Wavenet-B", 1.08),
    ("google_wavenet_E", "tr-TR-Wavenet-E", 1.08),
    ("google_chirp3hd_Charon", "tr-TR-Chirp3-HD-Charon", 1.0),
    ("google_chirp3hd_Fenrir", "tr-TR-Chirp3-HD-Fenrir", 1.0),
]


def istek(yol, govde=None):
    url = f"{API}/{yol}{'&' if '?' in yol else '?'}key={ANAHTAR}"
    req = urllib.request.Request(url, data=json.dumps(govde).encode() if govde else None,
                                 headers={"Content-Type": "application/json"})
    try:
        return json.load(urllib.request.urlopen(req, timeout=60))
    except urllib.error.HTTPError as e:  # anahtarı içeren adres yazdırılmaz, yalnız hata gövdesi
        raise RuntimeError(f"Google TTS hata {e.code}: {e.read().decode()[:400]}") from None


def google_konus(ad, hiz, perde=0.0):
    import ses
    def konus(metin, yol):
        print(f"[{ad}] {len(metin)} karakter")
        r = istek("text:synthesize", {"input": {"text": metin}, "voice": {"languageCode": "tr-TR", "name": ad},
                                      "audioConfig": {"audioEncoding": "MP3", "speakingRate": hiz,
                                                      **({"pitch": perde} if perde else {})}})
        ham = yol[:-4] + "_ham.mp3"
        open(ham, "wb").write(base64.b64decode(r["audioContent"]))
        kes = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.02"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", ham, "-af", f"{kes},areverse,{kes},areverse,volume=1.6", yol], check=True)
        os.remove(ham)
        return yol, ses.sure(yol)
    return konus


def uret(etiket, konus=None):
    """il_ozel'i bir kez çalıştırır (yalnız 1. varyant), videoyu cikti/<etiket>.mp4 olarak kopyalar."""
    kod = ("import os, sys, ses, il_ozel, tts_onizleme as t\n"
           + (f"ses.konus = t.google_konus({konus[0]!r}, {konus[1]!r})\n" if konus else "")
           + f"sys.argv = ['il_ozel.py', '--il', {IL!r}, '--gun', os.environ.get('ONIZLEME_GUN', '2'), '--video', '--varyant', '1', '--cikti', 'tmp_{etiket}']\n"
           + "il_ozel.main()\n")
    r = subprocess.run([sys.executable, "-c", kod])
    mp4 = sorted(f for f in os.listdir(f"tmp_{etiket}") if f.endswith(".mp4") and "_" in f
                 and not any(x in f for x in ("hareketli", "konusma", "_m")))
    if r.returncode or not mp4:
        print(f"[{etiket}] üretilemedi"); return
    shutil.copy(os.path.join(f"tmp_{etiket}", mp4[0]), os.path.join("cikti", f"{IL}_{etiket}.mp4"))
    yorum = os.path.join(f"tmp_{etiket}", mp4[0][:-4] + "_yorum.mp3")
    if os.path.exists(yorum):
        shutil.copy(yorum, os.path.join("cikti", f"{IL}_{etiket}_ses.mp3"))
    print(f"[{etiket}] hazır")


def ana():
    os.makedirs("cikti", exist_ok=True)
    if not ANAHTAR:
        sys.exit("GOOGLE_TTS_API_KEY yok")
    if os.environ.get("SADECE_SES") == "1":
        return sadece_ses()
    try:
        tr = [v["name"] for v in istek("voices?languageCode=tr-TR").get("voices", [])]
        print("Google Türkçe sesler:", ", ".join(sorted(tr)))
        open("cikti/google_turkce_sesler.txt", "w").write("\n".join(sorted(tr)))
    except Exception as e:
        print(e); tr = []
    uret("edge_ahmet")
    for etiket, ad, hiz in SESLER:
        if tr and ad not in tr:
            print(f"[{etiket}] {ad} listede yok, atlandı"); continue
        uret(etiket, (ad, hiz))


ERKEK = [  # (etiket, ses, hız, perde, heyecanlı metin)
    ("wavenet_E", "tr-TR-Wavenet-E", 1.08, 0, False),
    ("chirp3hd_Orus", "tr-TR-Chirp3-HD-Orus", 1.0, 0, False),
    ("chirp3hd_Iapetus", "tr-TR-Chirp3-HD-Iapetus", 1.0, 0, False),
    ("chirp3hd_Algenib", "tr-TR-Chirp3-HD-Algenib", 1.0, 0, False),
    ("chirp3hd_Enceladus", "tr-TR-Chirp3-HD-Enceladus", 1.0, 0, False),
    ("chirp3hd_Sadaltager", "tr-TR-Chirp3-HD-Sadaltager", 1.0, 0, False),
    ("chirp3hd_Schedar", "tr-TR-Chirp3-HD-Schedar", 1.0, 0, False),
]


def heyecan(metin):
    """Cümle sonlarını ünlemle bitirir (ses daha canlı okur): 'var , 14 derece' gibi boşlukları da toparlar."""
    import re
    m = re.sub(r"\s+,", ",", metin)
    m = re.sub(r",\s*\.", ".", m)
    return re.sub(r"\.(\s|$)", r"!\1", m)


def sadece_ses():
    """Yalnız ses dosyaları (hızlı karşılaştırma): il özel Reels'in sesli yorumu, her erkek sesiyle."""
    import datetime, il_ozel, ses
    gun = int(os.environ.get("ONIZLEME_GUN", "2"))
    tarih = datetime.datetime.now(il_ozel.TR).date() + datetime.timedelta(days=gun - 1)
    merkez, ilceler = il_ozel.veri_cek(IL)
    ym = il_ozel.emojisiz(il_ozel.hava_yorumu(IL, merkez, [{"il": n, **v[tarih.isoformat()]} for n, v in ilceler.items()
                                                           if tarih.isoformat() in v], tarih))
    metin = ses.okunur(ym)
    print("Metin:", metin)
    print("Heyecanlı metin:", heyecan(metin))
    for etiket, ad, hiz, perde, hey in ERKEK:
        try:
            y, d = google_konus(ad, hiz, perde)(heyecan(metin) if hey else metin, os.path.join("cikti", f"{IL}_{etiket}.mp3"))
            print(f"[{etiket}] {d:.1f} sn")
        except Exception as e:
            print(f"[{etiket}] olmadı:", e)


if __name__ == "__main__":
    ana()
