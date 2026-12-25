"""Yalnız okur: ortak Reels'lerin beğeni/yorum ve davet durumu, takipçi sayıları. Hiçbir şey paylaşmaz."""
import json, datetime, instagram_paylas as ig
TR = datetime.timezone(datetime.timedelta(hours=3))
def al(yol, **v):
    try: return ig.istek(yol, v, "GET")
    except Exception as e: return {"hata": str(e)[-230:]}
b = al(ig.USER, fields="id,username,followers_count,media_count"); print("HESAP", json.dumps(b, ensure_ascii=False))
import urllib.request
son, L = None, []
veri = dict(fields="id,caption,timestamp,media_product_type,like_count,comments_count,shortcode", limit=50)
for _ in range(20):
    d = al(f"{ig.USER}/media", **veri)
    if "data" not in d: print("HATA", d); break
    L += d["data"]; veri["after"] = d.get("paging", {}).get("cursors", {}).get("after")
    if not veri["after"] or not d["data"] or d["data"][-1]["timestamp"] < "2026-11-01": break
print("ADET", len(L))
for m in L:
    c = m.get("caption") or ""; o = []
    if m.get("media_product_type") == "REELS" and "hava nasıl? Merkezde" in c.split("\n")[0]:
        r = al(f"{m['id']}/collaborators", fields="username,invite_status"); o = r.get("data") or ([r["hata"]] if "hata" in r else [])
    print("M", json.dumps([m["timestamp"], m.get("media_product_type"), m.get("like_count"), m.get("comments_count"), m["shortcode"], c.split("\n")[0][:70],
                           [[x.get("username"), x.get("invite_status")] if isinstance(x, dict) else x for x in o]], ensure_ascii=False))
for met in ("follower_count", "reach", "follows_and_unfollows"):
    print("INS", met, al(f"{ig.USER}/insights", metric=met, period="day", metric_type="total_value"))
me = b.get("id")
for s in sum(json.load(open("ortaklar.json")).values(), []):
    r = al(me, fields=f"business_discovery.username({s}){{followers_count,media_count}}"); print("SAYFA", s, json.dumps(r.get("business_discovery") or r, ensure_ascii=False))
