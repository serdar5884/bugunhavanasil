"""SIVAS_IG_TOKEN kontrolü: jetonun gördüğü Instagram hesaplarını listeler. Paylaşım YAPMAZ."""
import os, json, urllib.request, urllib.parse
T = os.environ.get("SIVAS_IG_TOKEN", "").strip()
if not T:
    raise SystemExit("SIVAS_IG_TOKEN yok")
G = "https://graph.facebook.com/v21.0/"
print("Anahtar türü:", T[:3], "| uzunluk:", len(T))

def get(yol, **p):
    p["access_token"] = T
    try:
        return json.loads(urllib.request.urlopen(G + yol + "?" + urllib.parse.urlencode(p), timeout=30).read())
    except Exception as e:
        govde = e.read()[:300].decode("utf-8", "ignore") if hasattr(e, "read") else ""
        return {"_hata": f"{type(e).__name__} {govde}"}

adaylar = set()
me = get("me", fields="id,name")
print("me:", me)
d = get("debug_token", input_token=T)
dd = d.get("data", d)
print("debug_token:", {k: dd.get(k) for k in ("type", "is_valid", "expires_at", "scopes")} if "data" in d else d)
for g in dd.get("granular_scopes", []) if isinstance(dd, dict) else []:
    print("  ", g.get("scope"), "->", g.get("target_ids"))
    if g.get("scope", "").startswith("instagram"):
        adaylar.update(g.get("target_ids") or [])
acc = get("me/accounts", fields="name,instagram_business_account{id,username}")
print("me/accounts:", acc)
for s in acc.get("data", []):
    if s.get("instagram_business_account"):
        adaylar.add(s["instagram_business_account"]["id"])
bus = get("me/businesses", fields="name,instagram_business_accounts{id,username},owned_instagram_accounts{id,username}")
print("me/businesses:", bus)
for b in bus.get("data", []):
    for k in ("instagram_business_accounts", "owned_instagram_accounts"):
        for a in (b.get(k) or {}).get("data", []):
            adaylar.add(a["id"])
for a in sorted(adaylar):
    print("IG hesabı:", a, get(a, fields="id,username,followers_count"))

# Ek denemeler
for yol, f in [("me", "id,name,business"), ("1559943773859873", "id,username,ig_id,name"),
               ("1559943773859873", ""), ("me/assigned_business_asset_groups", ""),
               ("me/instagram_accounts", "id,username"), ("me/assigned_pages", "")]:
    r = get(yol, **({"fields": f} if f else {}))
    print("DENEME", yol, f, "->", json.dumps(r, ensure_ascii=False)[:400])
    for k in ("ig_id",):
        if isinstance(r, dict) and r.get(k): print("ig_id bulundu:", r[k])
b = get("me", fields="business").get("business", {})
if b.get("id"):
    for e in ("instagram_business_accounts", "owned_instagram_accounts", "instagram_accounts"):
        print("İŞLETME", e, "->", json.dumps(get(f"{b['id']}/{e}", fields="id,username"), ensure_ascii=False)[:400])

# Sayfa jetonu ise
r = get("me", fields="id,name,instagram_business_account{id,username,followers_count}")
print("SAYFA:", json.dumps(r, ensure_ascii=False)[:400])
