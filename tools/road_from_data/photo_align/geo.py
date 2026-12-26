"""Geodata loading: LoD2 buildings, DGM terrain, DOP aerial photo, B14 line. Run with python3 -I."""
import glob, json, math, os, pickle, sys
import xml.etree.ElementTree as ET
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
SP = os.environ["ROAD_DATA"]
SRC = SP + "/lgl"
CACHE = SP + "/data/cache"
# working window (metres, UTM32) round the town along the B14
E0, N0, W_E, W_N = 535600.0, 5427500.0, 1400, 1200


def utm32(lat, lon):
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    a, f, k0 = 6378137.0, 1 / 298.257222101, 0.9996
    e2 = f * (2 - f); ep = e2 / (1 - e2)
    p, l = np.radians(lat), np.radians(lon - 9.0)
    n = a / np.sqrt(1 - e2 * np.sin(p) ** 2)
    t = np.tan(p) ** 2; c = ep * np.cos(p) ** 2; A = np.cos(p) * l
    m = a * ((1 - e2/4 - 3*e2**2/64 - 5*e2**3/256) * p - (3*e2/8 + 3*e2**2/32 + 45*e2**3/1024) * np.sin(2*p)
             + (15*e2**2/256 + 45*e2**3/1024) * np.sin(4*p) - (35*e2**3/3072) * np.sin(6*p))
    x = k0 * n * (A + (1-t+c)*A**3/6 + (5-18*t+t*t+72*c-58*ep)*A**5/120) + 500000
    y = k0 * (m + n*np.tan(p)*(A*A/2 + (5-t+9*c+4*c*c)*A**4/24 + (61-58*t+t*t+600*c-330*ep)*A**6/720))
    return x, y


def _tag(el):
    return el.tag.split("}")[-1]


def load_buildings():
    cache = CACHE + "/buildings.pkl"
    if os.path.exists(cache):
        return pickle.load(open(cache, "rb"))
    out = []
    for f in sorted(glob.glob(SRC + "/lod/*.gml")):
        for _, el in ET.iterparse(f):
            if _tag(el) != "Building":
                continue
            gid = el.get("{http://www.opengis.net/gml}id")
            b = {"id": gid, "function": "", "roofType": "", "height": 0.0, "street": "", "no": "", "surf": []}
            for s in el.iter():
                k = _tag(s)
                if k == "function" and not b["function"]:
                    b["function"] = s.text
                elif k == "roofType" and not b["roofType"]:
                    b["roofType"] = s.text
                elif k == "measuredHeight":
                    b["height"] = max(b["height"], float(s.text))
                elif k == "ThoroughfareName" and not b["street"]:
                    b["street"] = s.text or ""
                elif k == "ThoroughfareNumber" and not b["no"]:
                    b["no"] = s.text or ""
                elif k in ("RoofSurface", "WallSurface", "GroundSurface"):
                    for pl in s.iter():
                        if _tag(pl) == "exterior":
                            for q in pl.iter():
                                if _tag(q) == "posList":
                                    p = np.array(q.text.split(), float).reshape(-1, 3)
                                    b["surf"].append((k[0], p[:-1]))
            if b["surf"]:
                o = np.vstack([p for _, p in b["surf"]])
                c = o[:, :2].mean(0)
                if E0 - 100 < c[0] < E0 + W_E + 100 and N0 - 100 < c[1] < N0 + W_N + 100:
                    b["c"] = c
                    b["zmin"], b["zmax"] = float(o[:, 2].min()), float(o[:, 2].max())
                    out.append(b)
            el.clear()
    pickle.dump(out, open(cache, "wb"))
    return out


def load_dgm():
    cache = CACHE + "/dgm.npy"
    if os.path.exists(cache):
        return np.load(cache)
    dgm = np.zeros((W_N, W_E), np.float32)
    for f in glob.glob(SRC + "/dgm/*.xyz"):
        a = np.fromfile(f, sep=" ").reshape(-1, 3)
        m = (a[:, 0] >= E0) & (a[:, 0] < E0 + W_E) & (a[:, 1] >= N0) & (a[:, 1] < N0 + W_N)
        a = a[m]
        dgm[(a[:, 1] - N0).astype(int), (a[:, 0] - E0).astype(int)] = a[:, 2]
    assert (dgm > 0).mean() > 0.99, "dgm window not covered"
    np.save(cache, dgm)
    return dgm


def load_dop():
    cache = CACHE + "/dop.npy"
    if os.path.exists(cache):
        return np.load(cache, mmap_mode="r")
    dop = np.zeros((W_N * 5, W_E * 5, 3), np.uint8)
    for f in sorted(glob.glob(SRC + "/dop/*.tif")):
        w = [float(v) for v in open(f[:-4] + ".tfw").read().split()]
        col = int(round((w[4] - E0) / 0.2 - 0.5)); row = int(round((N0 + W_N - w[5]) / 0.2 - 0.5))
        if col >= W_E * 5 or row >= W_N * 5 or col + 5000 <= 0 or row + 5000 <= 0:
            continue
        im = np.asarray(Image.open(f).convert("RGB"))
        r0, c0 = max(row, 0), max(col, 0)
        r1, c1 = min(row + im.shape[0], W_N * 5), min(col + im.shape[1], W_E * 5)
        dop[r0:r1, c0:c1] = im[r0 - row:r1 - row, c0 - col:c1 - col]
    np.save(cache, dop)
    return dop


def load_road():
    return [np.stack(utm32([p[1] for p in r["pts"]], [p[0] for p in r["pts"]]), 1) for r in json.load(open(SRC + "/b14.json"))]


class Terrain:
    def __init__(self):
        self.d = load_dgm()

    def __call__(self, x, y):
        fx = np.clip(np.asarray(x, float) - E0 - 0.5, 0, W_E - 1.001)
        fy = np.clip(np.asarray(y, float) - N0 - 0.5, 0, W_N - 1.001)
        i, j = fx.astype(int), fy.astype(int)
        u, v = fx - i, fy - j
        d = self.d
        return (d[j, i]*(1-u)*(1-v) + d[j, i+1]*u*(1-v) + d[j+1, i]*(1-u)*v + d[j+1, i+1]*u*v)
