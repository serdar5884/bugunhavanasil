"""Tanı: il milli eğitim müdürlüğü sitelerinde tatil duyurusu görünüyor mu? Paylaşım yok."""
import html, re, sys, urllib.parse
import valilik_metin as v
for il in sys.argv[1:]:
    u = f"https://{v.slug(il)}.meb.gov.tr"
    try:
        h = v._get(u)
    except Exception as e:
        print(il, u, "HATA", type(e).__name__, getattr(e, "code", ""), e); continue
    l = re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', h, re.S)
    print(f"\n== {il} {u}: {len(h)} bayt, {len(l)} bağlantı")
    for href, y in l:
        y = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", y))).strip()
        if re.search(r"ara ver|tatil|kar yağ|olumsuz hava|eğitim[- ]öğretime", y, re.I):
            print("  ", y[:120], "->", urllib.parse.urljoin(u, href)[:110])
