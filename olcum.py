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
    if not veri["after"] or not d["data"] or d["data"][-1]["timestamp"] < "2026-12-16": break
S={"sivashaberajansi","adiyamanhaberinolsun","adanahabersondakika","saricam_burada_0101","sivasekspres"}
for m in L:
    if m["timestamp"]>="2026-12-16" and "Merkezde" in (m.get("caption") or "").split("\n")[0]:
        for x in al(f"{m['id']}/collaborators", fields="username,invite_status").get("data",[]):
            if x["username"] in S: print("D", m["timestamp"][:16], x["username"], x["invite_status"])
