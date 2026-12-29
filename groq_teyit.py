"""Ücretsiz Groq ile teyit (Serdar, 29 Ara 2026). GROQ_API_KEY (GitHub Secrets) varsa haber ve okul tatili teyidi buradan yapılır.
Ücretsiz sınır aşılırsa ya da hata olursa hata yükseltilir; çağıran paylaşmaz (güvenli taraf)."""
import json, os, time, urllib.error, urllib.request

MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
API = "https://api.groq.com/openai/v1/chat/completions"


def var():
    return bool(os.environ.get("GROQ_API_KEY", "").strip())


def sor(istek, arama=False):
    """Cevap metni. arama=True: Groq'un yerleşik web araması açık"""
    govde = {"model": MODEL, "messages": [{"role": "user", "content": istek}], "reasoning_effort": "low",
             "max_completion_tokens": 2000, "temperature": 0}
    if arama:
        govde.update(tools=[{"type": "browser_search"}], tool_choice="required")
    for deneme in range(3):
        req = urllib.request.Request(API, data=json.dumps(govde).encode(), method="POST", headers={
            "Authorization": "Bearer " + os.environ["GROQ_API_KEY"].strip(), "content-type": "application/json",
            "User-Agent": "bugunhavanasil-bot/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                c = json.load(r)
                h = r.headers
                print(f"Groq {'aramalı' if arama else 'aramasız'}: {(c.get('usage') or {}).get('total_tokens')} jeton; "
                      f"kalan istek {h.get('x-ratelimit-remaining-requests')}/{h.get('x-ratelimit-limit-requests')}, "
                      f"kalan dakikalık jeton {h.get('x-ratelimit-remaining-tokens')}/{h.get('x-ratelimit-limit-tokens')}")
                return c["choices"][0]["message"].get("content") or ""
        except urllib.error.HTTPError as e:
            ayrinti = e.read().decode("utf-8", "replace")[:250]
            if e.code == 429 and deneme < 2:  # dakikalık ücretsiz sınır: bekle, yeniden dene
                time.sleep(min(float(e.headers.get("retry-after") or 30), 65)); continue
            raise RuntimeError(f"Groq {e.code}: {ayrinti}")
