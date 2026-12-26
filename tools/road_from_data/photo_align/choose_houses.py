"""Choose the probe houses from geometry only (no photo is looked at)."""
import json, sys, math, random
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from common import *

RP = road_points(4.0)
cands = []
for b in B:
    if b["function"] in EXCLUDE or footprint_area(b) < 60:
        continue
    g = np.vstack([p for k, p in b["surf"] if k == "G"] or [p for k, p in b["surf"] if k == "W"])
    # sample the outline densely
    s = []
    for k, p in b["surf"]:
        if k == "G":
            for i in range(len(p)):
                a, c = p[i, :2], p[(i + 1) % len(p), :2]
                s += [a + (c - a) * t for t in np.linspace(0, 1, max(int(np.linalg.norm(c - a)), 2))]
    s = np.array(s)
    d = road_dist(s)[0].min()
    base = float(np.median(TER(s[:, 0], s[:, 1])))
    h = b["zmax"] - base
    if d > 28 or h < 5.0:
        continue
    cands.append({"id": b["id"], "d": float(d), "h": float(h), "area": footprint_area(b), "x": float(b["c"][0]), "y": float(b["c"][1]),
                  "street": b["street"], "no": b["no"], "function": b["function"], "roof": b["roofType"]})
xy = np.array([[c["x"], c["y"]] for c in cands])
print("qualifying houses within 28 m of B14 in window:", len(cands))
# densest stretch of road, 260 m long
best = None
for p in RP:
    n = (np.linalg.norm(xy - p, axis=1) < 150).sum()
    if best is None or n > best[0]:
        best = (n, p)
centre = best[1]
stretch = [c for c, q in zip(cands, xy) if np.linalg.norm(q - centre) < 150]
print("densest stretch centre", np.round(centre), "houses", len(stretch))

# geometric visibility from the road: share of wall sample points seen from any road point within 60 m
for c in stretch:
    b = BY_ID[c["id"]]
    samples, normals = [], []
    for p, n2 in walls_of(b):
        t = np.array([-n2[1], n2[0]]); s = (p[:, :2] - p[0, :2]) @ t
        a = p[int(s.argmin()), :2]; e = p[int(s.argmax()), :2]
        if np.linalg.norm(e - a) < 1.5:
            continue
        for u in np.linspace(0.15, 0.85, max(int(np.linalg.norm(e - a) / 2), 2)):
            q = a + (e - a) * u + n2 * 0.05
            zg = float(TER(q[0], q[1]))
            for hz in (1.5, 4.0):
                samples.append((q[0], q[1], zg + hz)); normals.append(n2)
    samples, normals = np.array(samples), np.array(normals)
    near = RP[np.linalg.norm(RP - [c["x"], c["y"]], axis=1) < 60]
    facing = np.zeros(len(samples), bool); seen = np.zeros(len(samples), bool)
    for e in near:
        eye = np.array([e[0], e[1], float(TER(*e)) + 1.5])
        f = ((eye[:2] - samples[:, :2]) * normals).sum(1) / np.maximum(np.linalg.norm(eye[:2] - samples[:, :2], axis=1), 1e-6) > 0.25
        if not f.any():
            continue
        vis = np.zeros(len(samples), bool)
        vis[f] = ~occluded(eye, samples[f], c["id"])
        facing |= f; seen |= vis
    c["vis"] = float(seen.sum() / max(facing.sum(), 1))

def band(c):
    return "near" if c["d"] <= 9 else ("middle" if c["d"] <= 16 else "setback")

rng = random.Random(14)
for c in stretch:
    c["band"] = band(c)
picked = []
hidden = [c for c in stretch if c["vis"] < 0.6]
rng.shuffle(hidden)
picked += hidden[:2]
for name, want in (("near", 4), ("middle", 3), ("setback", 3)):
    pool = [c for c in stretch if c["band"] == name and c not in picked]
    rng.shuffle(pool)
    have = sum(c["band"] == name for c in picked)
    picked += pool[:max(want - have, 0)]
pool = [c for c in stretch if c not in picked]; rng.shuffle(pool)
picked += pool[:max(10 - len(picked), 0)]
picked = picked[:10]
picked.sort(key=lambda c: (c["x"], c["y"]))
for i, c in enumerate(picked):
    c["name"] = f"H{i+1}"
for c in sorted(stretch, key=lambda c: c["x"]):
    print(f'{c.get("name","  -"):>4} {c["id"]} d={c["d"]:5.1f} vis={c["vis"]:.2f} h={c["h"]:4.1f} A={c["area"]:4.0f} {c["band"]:7s} {c["function"]} roof {c["roof"]} {c["street"]} {c["no"]} ({c["x"]:.0f},{c["y"]:.0f})')
json.dump({"centre": [float(centre[0]), float(centre[1])], "houses": picked, "stretch": stretch,
           "n_qualifying_window": len(cands)}, open(SP + "/data/selection.json", "w"), ensure_ascii=False, indent=1)
