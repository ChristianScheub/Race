"""Attributes that need no street photo at all: heights and roof shape from LoD2, roof colour from the aerial photo."""
import sys
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw
from common import *

ROOF_NAMES = {"1000": "flat", "2100": "shed", "3100": "gable", "3200": "hip", "5000": "mixed"}


def ground_height(b):
    pts = []
    for k, p in b["surf"]:
        if k == "G":
            for i in range(len(p)):
                a, c = p[i, :2], p[(i + 1) % len(p), :2]
                pts += [a + (c - a) * t for t in np.linspace(0, 1, max(int(np.linalg.norm(c - a)), 2))]
    pts = np.array(pts)
    return float(np.median(TER(pts[:, 0], pts[:, 1])))


def eave_height(b):
    lows, areas = [], []
    for k, p in b["surf"]:
        if k == "R" and len(p) >= 3:
            x, y = p[:, 0] - p[0, 0], p[:, 1] - p[0, 1]
            a = abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))) / 2
            lows.append(p[:, 2].min()); areas.append(a)
    o = np.argsort(lows); c = np.cumsum(np.array(areas)[o])
    return float(np.array(lows)[o][int(np.searchsorted(c, c[-1] * 0.5))])


def lod2_attributes(bid):
    b = BY_ID[bid]
    g, e = ground_height(b), eave_height(b)
    return {"ground": g, "eave": e, "ridge": b["zmax"], "storeys": max(1, int(round((e - g) / 2.8))),
            "roof_shape": ROOF_NAMES.get(b["roofType"], "mixed")}


def roof_colour_from_dop(bid):
    b = BY_ID[bid]
    dop = load_dop()
    px = []
    for k, p in b["surf"]:
        if k != "R" or len(p) < 3:
            continue
        q = np.stack([(p[:, 0] - E0) * 5, (N0 + W_N - p[:, 1]) * 5], 1)
        x0, y0 = np.floor(q.min(0)).astype(int); x1, y1 = np.ceil(q.max(0)).astype(int) + 1
        im = Image.new("1", (x1 - x0, y1 - y0))
        ImageDraw.Draw(im).polygon([tuple(v - [x0, y0]) for v in q], fill=1)
        m = np.array(im)
        m = m & np.roll(m, 2, 0) & np.roll(m, -2, 0) & np.roll(m, 2, 1) & np.roll(m, -2, 1)
        px.append(np.asarray(dop[y0:y1, x0:x1])[m])
    px = np.vstack(px).astype(float)
    lum = px @ [0.3, 0.6, 0.1]
    lo, hi = np.percentile(lum, [30, 90])
    col = np.median(px[(lum >= lo) & (lum <= hi)], 0)
    return "#%02x%02x%02x" % tuple(int(round(c)) for c in col)
