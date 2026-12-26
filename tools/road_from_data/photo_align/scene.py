"""LoD2 polygons as flat arrays and a fast silhouette renderer for distorted cameras."""
import sys, math
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw
from common import *


class Scene:
    def __init__(self, centre, radius=230.0, seg=3.0):
        V, start, count, bld, kind, z0 = [], [], [], [], [], 0
        n = 0
        for bi, b in enumerate(B):
            if np.linalg.norm(b["c"] - centre) > radius:
                continue
            for k, p in b["surf"]:
                if k not in "WR" or len(p) < 3:
                    continue
                q = []
                for i in range(len(p)):
                    a, c = p[i], p[(i + 1) % len(p)]
                    m = max(int(np.linalg.norm(c - a) / seg), 1)
                    q += [a + (c - a) * t for t in np.arange(m) / m]
                V.append(np.array(q)); start.append(n); count.append(len(q)); bld.append(bi); kind.append(k)
                n += len(q)
        self.V = np.vstack(V); self.start = np.array(start); self.count = np.array(count)
        self.bld = np.array(bld); self.kind = np.array(kind)
        self.bc = np.array([B[i]["c"] for i in self.bld])
        self.p0 = self.V[self.start]
        nx = np.roll(self.V, -1, axis=0)
        last = self.start + self.count - 1
        nx[last] = self.V[self.start]
        o = np.repeat(self.p0, self.count, axis=0)
        nrm = np.add.reduceat(np.cross(self.V - o, nx - o), self.start, axis=0)
        self.n = nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)


def undist_limit(rd, k1, k2):
    """Largest undistorted radius that still lands within distorted radius rd (monotonic part only)."""
    r = np.linspace(0, 6.0, 1201)
    d = r * (1 + k1 * r**2 + k2 * r**4)
    mono = np.argmax(np.diff(d) <= 0) if (np.diff(d) <= 0).any() else len(r) - 1
    i = int(np.searchsorted(d[:mono + 1], rd))
    return float(r[min(i, mono)])


def clip(poly, planes):
    for n in planes:
        d = poly @ n[:3] + n[3]
        out = []
        for i in range(len(poly)):
            j = (i + 1) % len(poly)
            if d[i] > 0:
                out.append(poly[i])
            if (d[i] > 0) != (d[j] > 0):
                t = d[i] / (d[i] - d[j])
                out.append(poly[i] + t * (poly[j] - poly[i]))
        if len(out) < 3:
            return None
        poly = np.array(out)
    return poly


def camera_planes(f, k1, k2, w, h):
    m = max(w, h)
    xl = undist_limit(0.5 * w / m / f * 1.04, k1, k2); yl = undist_limit(0.5 * h / m / f * 1.04, k1, k2)
    return np.array([[0, 0, 1, -0.5], [-1, 0, xl, 0], [1, 0, xl, 0], [0, -1, yl, 0], [0, 1, yl, 0]], float)


def to_pixels(cam, f, k1, k2, W, H):
    xn, yn = cam[:, 0] / cam[:, 2], cam[:, 1] / cam[:, 2]
    r2 = xn * xn + yn * yn
    d = 1 + k1 * r2 + k2 * r2 * r2
    m = max(W, H)
    return np.stack([W / 2 + f * d * xn * m, H / 2 + f * d * yn * m], 1)


def silhouette(scene, C, R, f, k1, k2, W=320, H=240, maxd=170.0, ids=False):
    """Boolean image of all LoD2 surfaces (or, with ids, building index+1 painted far to near)."""
    near = (np.linalg.norm(scene.bc - C[:2], axis=1) < maxd) & (((C - scene.p0) * scene.n).sum(1) > -0.05)
    cam = (scene.V - C) @ R.T
    planes = camera_planes(f, k1, k2, W, H)
    d = cam @ planes[:, :3].T + planes[:, 3]
    lo = np.minimum.reduceat(d, scene.start); hi = np.maximum.reduceat(d, scene.start)
    inside = near & (lo > 0).all(1)
    partial = near & ~inside & (hi > 0).all(1)
    with np.errstate(all="ignore"):
        uv = to_pixels(np.where(cam[:, 2:3] > 0.3, cam, np.array([0.0, 0.0, 1.0])), f, k1, k2, W, H)
    im = Image.new("I" if ids else "L", (W, H), 0)
    dr = ImageDraw.Draw(im)
    todo = np.nonzero(inside | partial)[0]
    if ids:
        depth = np.array([cam[scene.start[i]:scene.start[i] + scene.count[i], 2].mean() for i in todo])
        todo = todo[np.argsort(-depth)]
    for i in todo:
        s, n = scene.start[i], scene.count[i]
        if inside[i]:
            q = uv[s:s + n]
        else:
            p = clip(cam[s:s + n], planes)
            if p is None:
                continue
            q = to_pixels(p, f, k1, k2, W, H)
        dr.polygon(q.ravel().tolist(), fill=int(scene.bld[i]) + 1 if ids else 1)
    a = np.array(im)
    return a if ids else a.astype(bool)
