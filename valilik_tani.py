"""Tek seferlik tanı: valilik taramasının neden karar bulamadığını gösterir. Hiçbir şey paylaşmaz.
Kullanım: python valilik_tani.py Van Bolu Karabük Kastamonu"""
import datetime, html, json, re, sys, urllib.parse
import valilik_metin as v

simdi = datetime.datetime.now(v.TR)
kayitli = json.load(open(v.HESAPLAR, encoding="utf-8"))
for il in sys.argv[1:]:
    print(f"\n========== {il} ==========")
    s = v.slug(il)
    hesaplar = [kayitli[il]] if il in kayitli else []
    hesaplar += [u for u in (v.siteden_instagram(il), f"tc{s}valiligi", f"{s}valiligi", f"tc.{s}valiligi", f"{s}valilik") if u and u not in hesaplar]
    print("Kayıtlı hesap:", kayitli.get(il, "YOK"))
    for u in hesaplar:
        f = f"business_discovery.username({u}){{username,media_count,media.limit(6){{caption,timestamp,media_type}}}}"
        url = f"https://graph.facebook.com/v21.0/{v.IG_ID}?fields={urllib.parse.quote(f)}&access_token={v.TOKEN}"
        try:
            d = json.loads(v._get(url)).get("business_discovery", {})
        except Exception as e:
            govde = e.read().decode()[:300] if hasattr(e, "read") else ""
            print(f"  IG @{u}: HATA {type(e).__name__} {getattr(e, 'code', '')} {govde}")
            continue
        print(f"  IG @{u}: bulundu, {d.get('media_count')} gönderi")
        for m in d.get("media", {}).get("data", []):
            c = re.sub(r"\s+", " ", m.get("caption") or "")
            print(f"    {m['timestamp']} {m.get('media_type')} karar={bool(v.KARAR.search(c))} | {c[:160]}")
        break
    try:
        h = v._get(v.site(il))
        linkler = re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', h, re.S)
        print(f"  Site {v.site(il)}: {len(h)} bayt, {len(linkler)} bağlantı")
        say = 0
        for href, yazi in linkler:
            y = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", yazi))).strip()
            if re.search(r"eğitim|okul|tatil|duyuru|kar |ara ver", y, re.I) and say < 10:
                say += 1
                print(f"    [{y[:110]}] -> {urllib.parse.urljoin(v.site(il), href)[:120]}")
        if not say:
            print("    eğitim/okul/duyuru geçen bağlantı yok. Örnek başlıklar:",
                  [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", y))).strip()[:50] for _, y in linkler[40:55]])
    except Exception as e:
        print(f"  Site HATA: {type(e).__name__} {getattr(e, 'code', '')} {e}")
    print("  siteden_duyuru sonucu:", (v.siteden_duyuru(il, simdi) or {}).get("link"))
