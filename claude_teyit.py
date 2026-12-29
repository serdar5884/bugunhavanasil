"""Okul tatili haberini paylaşmadan önce Claude'a internette araştırtıp teyit ettirir.

Claude (web araması açık) valilik/kaymakamlık açıklamasını ve tarihi kontrol eder.
Sonuç "dogru" değilse il paylaşılmaz. API anahtarı yoksa ya da hata olursa da paylaşılmaz (güvenli taraf).
Anahtar: GitHub Secrets -> GROQ_API_KEY (ücretsiz, Serdar 29 Ara 2026); yoksa ANTHROPIC_API_KEY
"""
import json, os, re, urllib.request
import groq_teyit

MODEL = os.environ.get("TEYIT_MODEL", "claude-sonnet-5-5")
API = "https://api.anthropic.com/v1/messages"

ISTEK = """Bugün {bugun}. Şu iddiayı internette araştırarak teyit et:
"{il} ilinde {gun} tarihinde okullar tatil" (bizim bulduğumuz kapsam: {kapsam}).
Bizim kaynağımız: {kaynak}

Kurallar:
- Yalnızca {il} Valiliği / ilgili kaymakamlıkların açıklamasına ya da bu açıklamayı aktaran büyük ulusal
  haber kaynaklarına güven. Tarih açıkça {gun} olmalı; başka günün ya da başka ilin kararı sayılmaz.
- "Tatil mi?", "karar bekleniyor" gibi haberler teyit değildir. Valilik "okullar açık" dediyse iddia yanlıştır.
- Sadece bazı ilçelerde tatilse kapsamı "ilceler" yap ve ilçeleri yaz. Sadece taşımalı eğitim tatilse "tasimali".
- Emin değilsen dogru=false.

Son olarak SADECE şu JSON'u yaz, başka hiçbir şey yazma:
{{"dogru": true/false, "kapsam": "il_geneli" | "ilceler" | "tasimali" | "yok", "ilceler": [], "kaynak": "url", "not": "kısa gerekçe"}}"""


def teyit(il, gun, bugun, kapsam_yazi, kaynak):
    """{"dogru": bool, "kapsam": ..., "ilceler": [...], "kaynak": url, "not": str}"""
    anahtar = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not anahtar and not groq_teyit.var():
        return {"dogru": False, "kapsam": "yok", "ilceler": [], "kaynak": "", "not": "ANTHROPIC_API_KEY yok"}
    istek = ISTEK.format(il=il, gun=gun, bugun=bugun, kapsam=kapsam_yazi, kaynak=kaynak)
    try:
        if groq_teyit.var():
            metin = groq_teyit.sor(istek, arama=True)
        else:
            govde = {
                "model": MODEL, "max_tokens": 1500,
                "tools": [{"type": "web_search_20250305", "name": "web_search", "max_uses": 5}],
                "messages": [{"role": "user", "content": istek}],
            }
            req = urllib.request.Request(API, data=json.dumps(govde).encode(), method="POST", headers={
                "x-api-key": anahtar, "anthropic-version": "2023-06-01", "content-type": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                cevap = json.load(r)
            metin = "".join(b.get("text", "") for b in cevap.get("content", []) if b.get("type") == "text")
        m = re.findall(r"\{[^{}]*\"dogru\"[^{}]*\}", metin, re.S)
        s = json.loads(m[-1])
        s["dogru"] = s.get("dogru") is True and s.get("kapsam") in ("il_geneli", "ilceler", "tasimali")
        s["ilceler"] = [il + " Merkez" if str(x) in (il, "Merkez") else str(x) for x in (s.get("ilceler") or [])]
        if s.get("kapsam") == "ilceler" and not s["ilceler"]:
            s["dogru"] = False
        return s
    except Exception as e:  # hata = teyit yok = paylaşım yok
        return {"dogru": False, "kapsam": "yok", "ilceler": [], "kaynak": "", "not": f"teyit hatası: {e}"[:200]}
