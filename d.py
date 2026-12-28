import instagram_paylas as ip
L=ip.istek(f"{ip.USER}/media",{"fields":"id,timestamp,permalink","limit":60},"GET")["data"]
for m in L:
    if m["timestamp"]<"2026-12-27T02": continue
    try: o=ip.istek(m["id"]+"/collaborators",{},"GET").get("data",[])
    except Exception as e: o=[]
    if o: print("DAVET",m["timestamp"][:16],m["permalink"],[(x.get("username"),x.get("invite_status")) for x in o])
