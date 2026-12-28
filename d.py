import instagram_paylas as ip
L=[];u=f"{ip.USER}/media";p={"fields":"id,timestamp,permalink,caption,media_product_type,is_shared_to_feed","limit":100}
r=ip.istek(u,p,"GET");L+=r["data"]
c=r.get("paging",{}).get("cursors",{}).get("after")
if c: L+=ip.istek(u,dict(p,after=c),"GET")["data"]
for m in L:
    if m["timestamp"]<"2026-12-24T20": continue
    if "Kayseri" not in (m.get("caption") or "")[:200]: continue
    try: o=ip.istek(m["id"]+"/collaborators",{},"GET").get("data",[])
    except Exception as e: o=["HATA "+str(e)[:150]]
    print("DAVET",m["timestamp"][:16],m["permalink"][-13:],m.get("is_shared_to_feed"),o,"|",(m.get("caption") or "")[:60].replace("\n"," "))
