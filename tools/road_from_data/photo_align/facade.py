"""Facade planes of a LoD2 building and their 2D coordinates (s to the right seen from outside, z up)."""
import sys, math
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import numpy as np
from common import *


def facades(b, min_width=2.5):
    groups = []
    for p, n in walls_of(b):
        ang = math.atan2(n[1], n[0]); d = float(n @ p[:, :2].mean(0))
        for g in groups:
            if abs((ang - g["ang"] + math.pi) % (2 * math.pi) - math.pi) < math.radians(12) and abs(float(g["n"] @ p[:, :2].mean(0)) - g["d"]) < 0.8:
                g["polys"].append(p); break
        else:
            groups.append({"ang": ang, "d": d, "n": n, "polys": [p]})
    out = []
    for g in groups:
        n = g["n"]; u = np.array([-n[1], n[0]])
        allp = np.vstack(g["polys"])
        s = allp[:, :2] @ u
        o = allp[int(s.argmin()), :2]
        o = o + n * float(np.mean((allp[:, :2] - o) @ n))
        width = float(s.max() - s.min())
        if width < min_width:
            continue
        polys2 = [np.c_[(p[:, :2] - o) @ u, p[:, 2]] for p in g["polys"]]
        ss = np.linspace(0.2, width - 0.2, 12)
        base = TER(o[0] + u[0] * ss + n[0] * 0.3, o[1] + u[1] * ss + n[1] * 0.3)
        ground = float(max(np.median(base), allp[:, 2].min()))
        zmax = float(allp[:, 2].max())
        if zmax - ground < 2.2:
            continue
        out.append({"n": n, "u": u, "o": o, "width": width, "polys": polys2, "ground": ground, "zmin": float(allp[:, 2].min()), "zmax": zmax,
                    "base": (ss.tolist(), base.tolist())})
    return out


def inside(polys, s, z):
    """Point-in-polygon (even-odd) for the union of facade polygons."""
    res = np.zeros(len(s), bool)
    for p in polys:
        x, y = p[:, 0], p[:, 1]
        c = np.zeros(len(s), bool)
        j = len(p) - 1
        for i in range(len(p)):
            cond = (y[i] > z) != (y[j] > z)
            with np.errstate(divide="ignore", invalid="ignore"):
                xi = (x[j] - x[i]) * (z - y[i]) / (y[j] - y[i]) + x[i]
            c ^= cond & (s < xi)
            j = i
        res |= c
    return res


def to3d(fc, s, z, off=0.0):
    s = np.asarray(s, float); z = np.asarray(z, float)
    return np.stack([fc["o"][0] + fc["u"][0] * s + fc["n"][0] * off, fc["o"][1] + fc["u"][1] * s + fc["n"][1] * off, z], -1)


def samples(fc, step=0.35):
    s, z = np.meshgrid(np.arange(step / 2, fc["width"], step), np.arange(fc["ground"] + 0.2, fc["zmax"], step))
    s, z = s.ravel(), z.ravel()
    m = inside(fc["polys"], s, z)
    return s[m], z[m]


def area(fc):
    s, z = samples(fc, 0.25)
    return len(s) * 0.0625
