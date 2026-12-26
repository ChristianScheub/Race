import sys, json, zlib, os; sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from mlyapi import download
SP = __import__("os").environ["ROAD_DATA"] + "/data"
cl = json.load(open(SP + "/clusters_index.json"))
ok = fail = 0
tot = 0
for cid, v in cl.items():
    url, n = v[0], v[1]
    if n < 4 or not url:
        continue
    dest = f"{SP}/clusters/{int(cid)}.z"
    if not os.path.exists(dest):
        try:
            tot += download(url, dest)
        except Exception as e:
            fail += 1; print("fail", cid, str(e)[:100]); continue
    ok += 1
print("clusters", ok, "failed", fail, "MB", round(tot / 1e6, 1))
