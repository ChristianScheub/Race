"""Fetch cluster ids, camera data and creator names for the photos near the chosen houses."""
import sys, json, urllib.parse; sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from common import *
from mlyapi import get

sel = json.load(open(SP + "/data/selection.json"))
P = json.load(open(SP + "/photos.json"))
hx = np.array([BY_ID[c["id"]]["c"] for c in sel["houses"]])
near = []
for i in P:
    g = i.get("computed_geometry")
    if not g or i.get("is_pano"):
        continue
    xy = np.array(utm32(g["coordinates"][1], g["coordinates"][0]))
    if np.linalg.norm(hx - xy, axis=1).min() < 75:
        near.append(i)
FIELDS = "id,sfm_cluster,creator,quality_score,merge_cc,atomic_scale,make,model"
meta = {}
for k in range(0, len(near), 100):
    ids = [i["id"] for i in near[k:k + 100]]
    j = get("images", image_ids=",".join(ids), fields=FIELDS)
    for d in j.get("data", []):
        meta[d["id"]] = d
    print(len(meta), end=" ", flush=True)
json.dump({"near": near, "meta": meta}, open(SP + "/data/near.json", "w"))
cl = {}
for i in near:
    m = meta.get(i["id"], {})
    c = m.get("sfm_cluster")
    if c:
        e = cl.setdefault(c["id"], [c.get("url"), 0, i["captured_at"], i["sequence"], m.get("creator", {}).get("username"), i["id"]])
        e[1] += 1
        e[0] = e[0] or c.get("url")
print()
print("clusters", len(cl), "without url in batch answer", sum(not v[0] for v in cl.values()))
for k, v in cl.items():
    if not v[0]:
        v[0] = get(v[5], fields="sfm_cluster").get("sfm_cluster", {}).get("url")
json.dump(cl, open(SP + "/data/clusters_index.json", "w"))
import datetime
for k, v in sorted(cl.items(), key=lambda kv: kv[1][2]):
    print(k, v[1], datetime.datetime.fromtimestamp(v[2] / 1000, datetime.UTC).strftime("%Y-%m-%d %H:%M"), v[3][:8], v[4], urllib.parse.urlparse(v[0] or '').hostname)
