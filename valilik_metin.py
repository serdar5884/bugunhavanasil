"""Valiliğin okul/eğitim kararının TAM METNİNİ bulur (resmi duyuru metni; FSEK md.31 kapsamında serbest).
Sıra: 1) Valiliğin Instagram hesabı (business_discovery, son 24 saat), 2) valiliğin .gov.tr sitesi, 3) haber sitelerinde tırnak içinde verilen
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
    if il not in kayitli:  # valiliğin resmi sitesindeki Instagram ikonundan (taklit hesaplara karşı en güvenilir yol)
        u = siteden_instagram(il)
        if u:
            kayitli[il] = u
            json.dump(kayitli, open(HESAPLAR, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    adaylar = [kayitli[il]] if il in kayitli else [f"tc{s}valiligi", f"{s}valiligi", f"tc.{s}valiligi", f"{s}valilik"]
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


def site(il):
    return f"https://www.{slug(il)}.gov.tr"


def siteden_instagram(il):
    try:
        h = _get(site(il))
    except Exception:
        return None
    for u in re.findall(r"instagram\.com/([A-Za-z0-9_.]+)", h):
        if u.lower() not in ("p", "reel", "explore", "accounts", "icisleri", "tcicisleri") and "vali" in u.lower():
            return u.rstrip(".")
    return None


def siteden_duyuru(il, simdi):
    """Valiliğin resmi sitesindeki duyuru/haber: başlığında eğitim/okul geçen ilk bağlantıların metni."""
    ana = site(il)
    h = _get(ana)
    for href, yazi in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', h, re.S)[:400]:
        y = html.unescape(re.sub(r"<[^>]+>", " ", yazi))
        if not re.search(r"eğitim|okul|tatil", y, re.I):
            continue
        bakilan = locals().get("bakilan", 0) + 1
        if bakilan > 4:  # her sitede en fazla 4 duyuru aç
            break
        url = urllib.parse.urljoin(ana, href)
        try:
            s = _get(url)
        except Exception:
            continue
        s = re.sub(r"(?is)<(script|style|nav|header|footer)\b.*?</\1>", " ", s)
        pars = [html.unescape(re.sub(r"<[^>]+>", " ", p)).strip() for p in re.findall(r"(?is)<p\b[^>]*>(.*?)</p>", s)]
        pars = [re.sub(r"\s+", " ", p) for p in pars if len(p) > 30]
        metin = "\n".join(pars)
        if KARAR.search(metin) and len(metin) < 3000:
            gun = f"{simdi.day:02d}"
            if gun in metin or f"{simdi.day + 1:02d}" in metin or "yarın" in metin.lower() or "bugün" in metin.lower():
                return {"metin": temizle(metin), "kaynak": urllib.parse.urlparse(ana).netloc.replace("www.", ""), "link": url}
    return None


_COP = re.compile(r"(?is)(açıklamasında bulundu\s*)?(\w+\s+){0,2}(Haber\s+Ajansı|Haber\s+Merkezi)?\s*(Giriş|Güncelleme)\s*:.{0,320}?"
                  r"(tıklayın|tıklayınız|abone\s+ol\w*|paylaş)\b[.!]?")
_COP_KELIME = re.compile(r"(?i)\b(facebook|twitter(-x)?|nsosyal|linkedin|whatsapp|mail\s+print|copy|e-?posta|yazdır|"
                         r"haber kaynağınızı|google.?da|tıklayın|abone ol|ilgili haberler|son dakika haber|reklam|"
                         r"giriş\s*:|güncelleme\s*:|fotoğraf\s*:|foto\s*:|editör|muhabir|haber merkezi|haber ajansı)\b")


def sitecopu(t):
    """Haber sitesi artıkları: giriş/güncelleme saati, paylaşım düğmeleri, 'kaynak olarak seç' satırı vb."""
    t = _COP.sub(" ", t)
    cumleler = re.split(r"(?<=[.!?])\s+|\n+", t)
    temiz = [c for c in cumleler if c.strip() and not _COP_KELIME.search(c)]
    return " ".join(temiz) if "\n" not in t else "\n".join(temiz)


def temizle(t):
    t = sitecopu(t)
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
    for f in (lambda: instagramdan(il, simdi), lambda: siteden_duyuru(il, simdi), lambda: haberden(il, linkler)):
        try:
            r = f()
        except Exception as e:
            print("valilik metni hata:", il, e)
            r = None
        if r:
            return r
    return None
