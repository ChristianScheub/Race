"""Shared geometry: footprints, road line, distances, simple occlusion test against LoD2 walls."""
import sys, math
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import numpy as np
from geo import *

B = load_buildings()
BY_ID = {b["id"]: b for b in B}
ROAD = load_road()
RSEG = np.array([(a[0], a[1], b[0], b[1]) for l in ROAD for a, b in zip(l, l[1:])])
TER = Terrain()
EXCLUDE = {"31001_2463", "31001_2723", "51009_1610", "53001_1800", "31001_1313", "31001_2523", ""}


def road_dist(p):
    """Distance of points (n,2) to the B14 centre line, and the nearest road point."""
    p = np.atleast_2d(p)
    a, b = RSEG[:, :2], RSEG[:, 2:]
    ab = b - a
    t = np.clip(((p[:, None, :] - a) * ab).sum(2) / np.maximum((ab * ab).sum(1), 1e-9), 0, 1)
    q = a + t[..., None] * ab
    d = np.linalg.norm(q - p[:, None, :], axis=2)
    k = d.argmin(1)
    i = np.arange(len(p))
    return d[i, k], q[i, k]


def road_points(step=4.0):
    pts = []
    for l in ROAD:
        for a, b in zip(l, l[1:]):
            n = max(int(np.linalg.norm(b - a) / step), 1)
            for t in np.arange(n) / n:
                pts.append(a + (b - a) * t)
    return np.array(pts)


def walls_of(b):
    """Vertical wall polygons of a building with outward 2D normal."""
    out = []
    ground = [p for k, p in b["surf"] if k == "G"]
    for kind, p in b["surf"]:
        if kind != "W" or len(p) < 3:
            continue
        nrm = np.zeros(3)
        for i in range(len(p)):
            nrm += np.cross(p[i] - p[0], p[(i + 1) % len(p)] - p[0])
        ln = np.linalg.norm(nrm)
        if ln < 1e-6 or abs(nrm[2]) / ln > 0.3:
            continue
        n2 = nrm[:2] / np.linalg.norm(nrm[:2])
        out.append((p, n2))
    return out


def footprint_area(b):
    a = 0.0
    for k, p in b["surf"]:
        if k == "G" and len(p) >= 3:
            x, y = p[:, 0] - p[0, 0], p[:, 1] - p[0, 1]
            a += abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))) / 2
    return a


# every wall as a 2D segment with height range, for occlusion rays
_seg, _own, _zt = [], [], []
for bi, b in enumerate(B):
    for p, n2 in walls_of(b):
        t = np.array([-n2[1], n2[0]])
        s = (p[:, :2] - p[0, :2]) @ t
        a = p[int(s.argmin()), :2]; c = p[int(s.argmax()), :2]
        if np.linalg.norm(c - a) < 0.3:
            continue
        _seg.append((a[0], a[1], c[0], c[1])); _own.append(bi); _zt.append(p[:, 2].max())
SEG, OWN, ZT = np.array(_seg), np.array(_own), np.array(_zt)
BIDX = {b["id"]: i for i, b in enumerate(B)}


def occluded(eye, targets, own_id=None, near=None):
    """For 3D targets (n,3): True where another building's wall (or own, if nearer) blocks the ray from eye."""
    eye = np.asarray(eye, float); targets = np.atleast_2d(targets)
    d = targets[:, :2] - eye[:2]
    reach = np.linalg.norm(d, axis=1).max() + 1
    mid = (SEG[:, :2] + SEG[:, 2:]) / 2
    sel = np.linalg.norm(mid - eye[:2], axis=1) < reach + 40
    s, zt = SEG[sel], ZT[sel]
    if len(s) == 0:
        return np.zeros(len(targets), bool)
    a, ab = s[:, :2], s[:, 2:] - s[:, :2]
    den = d[:, None, 0] * ab[None, :, 1] - d[:, None, 1] * ab[None, :, 0]
    den = np.where(np.abs(den) < 1e-9, 1e-9, den)
    w = a[None, :, :] - eye[:2]
    t = (w[..., 0] * ab[None, :, 1] - w[..., 1] * ab[None, :, 0]) / den
    u = (w[..., 0] * d[:, None, 1] - w[..., 1] * d[:, None, 0]) / den
    z = eye[2] + t * (targets[:, None, 2] - eye[2])
    dist = t * np.linalg.norm(d, axis=1)[:, None]
    full = np.linalg.norm(d, axis=1)[:, None]
    hit = (t > 0.01) & (dist < full - 0.4) & (u >= 0) & (u <= 1) & (z < zt[None, :] - 0.1)
    return hit.any(1)
