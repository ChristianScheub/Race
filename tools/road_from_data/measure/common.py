"""Shared helpers: route geometry, cached Mapillary requests.
Environment: MAPILLARY_TOKEN, ROAD_CACHE (download folder outside the repository), ROAD_ROUTE (route.json),
ROAD_NAME (output folder below ../data, default b14_sulzbach)."""
import hashlib, json, math, os, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "photo_align")]
from geodata import utm32, latlon, tiles_for  # noqa: E402
from mlyapi import get  # noqa: E402

CACHE = os.environ["ROAD_CACHE"]
OUT = os.path.join(os.path.dirname(HERE), "data", os.environ.get("ROAD_NAME", "b14_sulzbach"))


def cached(name, fn):
    f = os.path.join(CACHE, name)
    if os.path.exists(f):
        return json.load(open(f))
    os.makedirs(os.path.dirname(f), exist_ok=True)
    j = fn()
    json.dump(j, open(f + ".part", "w"))
    os.replace(f + ".part", f)
    return j


class Route:
    def __init__(self):
        pts = np.array(json.load(open(os.environ["ROAD_ROUTE"]))[0]["pts"])
        self.xy = np.stack(utm32(pts[:, 1], pts[:, 0]), 1)
        self.a, self.b = self.xy[:-1], self.xy[1:]
        seg = np.linalg.norm(self.b - self.a, axis=1)
        self.s = np.r_[0, np.cumsum(seg)]
        self.length = self.s[-1]

    def nearest(self, p):
        """For points (n,2): distance, signed lateral offset (+ = left), nearest point, direction, chainage."""
        p = np.atleast_2d(p)
        ab = self.b - self.a
        L2 = np.maximum((ab * ab).sum(1), 1e-9)
        t = np.clip(((p[:, None, :] - self.a) * ab).sum(2) / L2, 0, 1)
        q = self.a + t[..., None] * ab
        d = np.linalg.norm(q - p[:, None, :], axis=2)
        k, i = d.argmin(1), np.arange(len(p))
        u = ab[k] / np.sqrt(L2[k])[:, None]
        v = p - q[i, k]
        side = np.sign(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0])
        return d[i, k], d[i, k] * np.where(side == 0, 1, side), q[i, k], u, self.s[k] + t[i, k] * np.sqrt(L2[k])

    def samples(self, step):
        s = np.arange(0, self.length + step / 2, step)
        return np.stack([np.interp(s, self.s, self.xy[:, 0]), np.interp(s, self.s, self.xy[:, 1])], 1)


def bbox_around(x, y, r):
    la0, lo0 = latlon(x - r, y - r)
    la1, lo1 = latlon(x + r, y + r)
    return "%.6f,%.6f,%.6f,%.6f" % (lo0, la0, lo1, la1)
