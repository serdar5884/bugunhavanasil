"""Ücretsiz Groq ile haber teyidi (Serdar, 29 Ara 2026). GROQ_API_KEY (GitHub Secrets) varsa haber_teyit buradan sorar.
Sınır aşılırsa ya da hata olursa hata yükseltilir (beklenmez, paylaşım süresi uzamaz); haber sonraki çalışmada yeniden denenir.
Okul tatili teyidi Groq'ta değil: ücretsiz web aramalı denemede 4 örneğin 2'sinde yanlış sonuç verdi."""
import json, os, urllib.error, urllib.request

MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
API = "https://api.groq.com/openai/v1/chat/completions"


def var():
    return bool(os.environ.get("GROQ_API_KEY", "").strip())


def sor(istek):
    """Cevap metni"""
    govde = {"model": MODEL, "messages": [{"role": "user", "content": istek}], "reasoning_effort": "low",
             "max_completion_tokens": 2000, "temperature": 0}
    req = urllib.request.Request(API, data=json.dumps(govde).encode(), method="POST", headers={
        "Authorization": "Bearer " + os.environ["GROQ_API_KEY"].strip(), "content-type": "application/json",
        "User-Agent": "bugunhavanasil-bot/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return json.load(r)["choices"][0]["message"].get("content") or ""
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Groq {e.code}: {e.read().decode('utf-8', 'replace')[:200]}")
