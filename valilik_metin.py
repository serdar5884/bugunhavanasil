"""Valiliğin okul/eğitim kararının TAM METNİNİ bulur (resmi duyuru metni; FSEK md.31 kapsamında serbest).
Sıra: 1) Valiliğin Instagram hesabı (business_discovery, son 24 saat), 2) haber sitelerinde tırnak içinde verilen
valilik açıklaması. Bulamazsa None (kartta kendi özetimiz kalır)."""
import datetime, html, json, os, re, urllib.parse, urllib.request

TOKEN = os.environ.get("IG_TOKEN", "")
IG_ID = os.environ.get("IG_USER_ID", "")
TR = datetime.timezone(datetime.timedelta(hours=3))
KARAR = re.compile(r"ara veril|tatil edil|eğitim[- ]öğretim(e|in)? .{0,20}(yapılmayacak|durdurul)", re.I)
HESAPLAR = "valilik_hesaplar.json"  # {"Kırklareli": "kirklarelivaliligi"} — doğrulanan hesaplar buraya yazılır


def slug(il):
    t = il.translate(str.maketrans("çğıöşüÇĞİÖŞÜâ", "cgiosuCGIOSUa")).lower()
    return re.sub(r"[^a-z]", "", t)


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


def instagramdan(il, simdi):
    if not TOKEN.startswith("EAA") or not IG_ID:  # business_discovery sadece Facebook girişli tokenla çalışır
        return None
    try:
        kayitli = json.load(open(HESAPLAR, encoding="utf-8"))
    except Exception:
        kayitli = {}
    s = slug(il)
    adaylar = [kayitli[il]] if il in kayitli else [f"{s}valiligi", f"tc{s}valiligi", f"t.c.{s}valiligi", f"{s}_valiligi",
                                                   f"vali{s}", f"{s}valilik"]
    for u in adaylar:
        f = f"business_discovery.username({u}){{media.limit(8){{caption,timestamp,permalink}}}}"
        url = f"https://graph.facebook.com/v21.0/{IG_ID}?fields={urllib.parse.quote(f)}&access_token={TOKEN}"
        try:
            v = json.loads(_get(url))
        except Exception:
            continue
        if il not in kayitli:
            kayitli[il] = u
            json.dump(kayitli, open(HESAPLAR, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        for m in v.get("business_discovery", {}).get("media", {}).get("data", []):
            t = datetime.datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z")
            c = m.get("caption") or ""
            if simdi - t < datetime.timedelta(hours=24) and KARAR.search(c) and re.search(r"eğitim|okul", c, re.I):
                return {"metin": temizle(c), "kaynak": f"Instagram @{u}", "link": m.get("permalink")}
        return None
    return None


def temizle(t):
    t = re.sub(r"#\w+", "", t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def haberden(il, linkler):
    """Haber sayfasında tırnak içinde verilen valilik açıklaması (en uzun, karar içeren alıntı)."""
    en = None
    ilk = il.replace("İ", "i").replace("I", "ı").lower()
    for url in linkler[:6]:
        try:
            h = _get(url)
        except Exception:
            continue
        g = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", h)
        g = re.sub(r"(?i)<br\s*/?>|</p>", "\n", g)
        g = html.unescape(re.sub(r"<[^>]+>", " ", g))
        g = re.sub(r"[ \t\r]+", " ", g)
        if ilk not in g.replace("İ", "i").replace("I", "ı").lower():
            continue
        for a in re.findall(r"[“\"]([^”\"]{120,1800})[”\"]", g):
            if KARAR.search(a) and (en is None or len(a) > len(en["metin"])):
                en = {"metin": temizle(a), "kaynak": urllib.parse.urlparse(url).netloc.replace("www.", ""), "link": url}
    return en


def bul(il, linkler, simdi=None):
    simdi = simdi or datetime.datetime.now(TR)
    for f in (lambda: instagramdan(il, simdi), lambda: haberden(il, linkler)):
        try:
            r = f()
        except Exception as e:
            print("valilik metni hata:", il, e)
            r = None
        if r:
            return r
    return None
