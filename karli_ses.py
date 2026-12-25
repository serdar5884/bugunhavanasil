#!/usr/bin/env python3
"""Karlı gece Reels'i seslendirmesi (WaveNet E) + kelime zamanları (SSML işaretleri). Paylaşım yapmaz."""
import base64, json, os, sys, urllib.error, urllib.request
import ses
METIN = {
    "1": "Pazartesi günü doğuya kar geliyor!",
    "2": "Erzurum, Kars, Ardahan, Ağrı, Iğdır ve Erzincan'da kar bekleniyor.",
    "3": "Van, Elazığ ve Malatya dahil dokuz ilde de karla karışık yağmur var.",
    "4": "Kar, salı günü Kars, Ardahan, Ağrı ve Erzincan'da sürüyor.",
    "5": "Sen hangi şehri merak ediyorsun? Bizi takip et, ilini yoruma yaz!",
}
k = sys.argv[1]; os.makedirs(k, exist_ok=True); zaman = {}
for ad, m in METIN.items():
    kel = m.split(); ssml = "<speak>" + " ".join(f'<mark name="{i}"/>{w}' for i, w in enumerate(kel)) + '<mark name="son"/></speak>'
    g = {"input": {"ssml": ssml}, "voice": {"languageCode": "tr-TR", "name": ses.GOOGLE_SES}, "enableTimePointing": ["SSML_MARK"],
         "audioConfig": {"audioEncoding": "LINEAR16", "speakingRate": ses.GOOGLE_HIZ, "sampleRateHertz": 48000}}
    try:
        r = json.load(urllib.request.urlopen(urllib.request.Request("https://texttospeech.googleapis.com/v1beta1/text:synthesize?key=" + os.environ["GOOGLE_TTS_API_KEY"],
                      data=json.dumps(g).encode(), headers={"Content-Type": "application/json"}), timeout=60))
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read().decode(errors='ignore')[:300]}")
    except Exception as e:
        sys.exit(type(e).__name__)
    open(f"{k}/{ad}.wav", "wb").write(base64.b64decode(r["audioContent"]))
    zaman[ad] = {"kelime": kel, "t": {p["markName"]: p.get("timeSeconds", 0) for p in r.get("timepoints", [])}}
    print(ad, ses.sure(f"{k}/{ad}.wav"), len(zaman[ad]["t"]))
json.dump(zaman, open(k + "/zaman.json", "w"), ensure_ascii=False, indent=1)
