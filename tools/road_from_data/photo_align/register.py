"""Automatic pose correction: fit every Mapillary SfM cluster onto LoD2 walls/roofs and the 1 m terrain.
No per-photo or per-house input. usage: python3 register.py"""
import json, math, sys, os, glob, datetime
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw
from sfm import *
from mly import classmask, SKY, BUILDING, ROAD, TERRAIN, VEG, VEHICLE, OBJECT, WALL, EGO
from common import ROAD as ROAD_L

SEL = json.load(open(DATA + "/selection.json"))
HX = np.array([BY_ID[c["id"]]["c"] for c in SEL["houses"]])
NEAR = json.load(open(DATA + "/near.json"))
XMIN, XMAX = HX[:, 0].min() - 70, HX[:, 0].max() + 70
YMIN, YMAX = HX[:, 1].min() - 70, HX[:, 1].max() + 70
RES = 0.2
GW, GH = int((XMAX - XMIN + 80) / RES), int((YMAX - YMIN + 80) / RES)
GX0, GY0 = XMIN - 40, YMIN - 40


def build_rasters():
    """2D distance to the nearest LoD2 wall (capped 2 m) and roof height field."""
    lines = Image.new("L", (GW, GH), 0)
    d = ImageDraw.Draw(lines)
    for (x1, y1, x2, y2) in SEG:
        d.line([((x1 - GX0) / RES, (y1 - GY0) / RES), ((x2 - GX0) / RES, (y2 - GY0) / RES)], fill=1)
    m = np.array(lines) > 0
    cap = int(2.0 / RES)
    dist = np.full((GH, GW), 2.0, np.float32)
    ys, xs = np.nonzero(m)
    off = [(dy, dx, math.hypot(dx, dy) * RES) for dy in range(-cap, cap + 1) for dx in range(-cap, cap + 1) if math.hypot(dx, dy) <= cap]
    for dy, dx, r in sorted(off, key=lambda o: -o[2]):
        yy, xx = ys + dy, xs + dx
        ok = (yy >= 0) & (yy < GH) & (xx >= 0) & (xx < GW)
        dist[yy[ok], xx[ok]] = r
    roof = np.full((GH, GW), -1e4, np.float32)
    for b in B:
        if not (GX0 - 30 < b["c"][0] < GX0 + GW * RES + 30 and GY0 - 30 < b["c"][1] < GY0 + GH * RES + 30):
            continue
        for k, p in b["surf"]:
            if k != "R" or len(p) < 3:
                continue
            q = (p[:, :2] - [GX0, GY0]) / RES
            x0, y0 = np.floor(q.min(0)).astype(int); x1, y1 = np.ceil(q.max(0)).astype(int) + 1
            x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, GW), min(y1, GH)
            if x1 <= x0 or y1 <= y0:
                continue
            im = Image.new("1", (x1 - x0, y1 - y0))
            ImageDraw.Draw(im).polygon([tuple(v - [x0, y0]) for v in q], fill=1)
            inside = np.array(im)
            A = np.c_[p[:, 0] - p[0, 0], p[:, 1] - p[0, 1], np.ones(len(p))]
            coef = np.linalg.lstsq(A, p[:, 2], rcond=None)[0]
            yy, xx = np.nonzero(inside)
            z = coef[0] * ((xx + x0 + 0.5) * RES + GX0 - p[0, 0]) + coef[1] * ((yy + y0 + 0.5) * RES + GY0 - p[0, 1]) + coef[2]
            np.maximum.at(roof, (yy + y0, xx + x0), z.astype(np.float32))
    return dist, roof


DIST, ROOF = build_rasters()


def residual(P, hag):
    """Distance of building points to the LoD2 surfaces (walls in plan, roofs in height), capped at 2 m."""
    i = ((P[:, 0] - GX0) / RES).astype(int); j = ((P[:, 1] - GY0) / RES).astype(int)
    ok = (i >= 0) & (i < GW) & (j >= 0) & (j < GH)
    r = np.full(len(P), 2.0, np.float32)
    ii, jj = i[ok], j[ok]
    d = DIST[jj, ii].copy()
    z = ROOF[jj, ii]
    dz = np.abs(P[ok, 2] - z)
    d = np.where(z > -1e3, np.minimum(d, dz), d)
    # a wall point cannot be above the roof next to it
    r[ok] = np.minimum(d, 2.0)
    return r


def gps_offset(cid, shots):
    ids = [i for i in NEAR["near"] if (NEAR["meta"].get(i["id"], {}).get("sfm_cluster") or {}).get("id") == cid]
    ts = np.array([s["time"] for s in shots])
    off, match = [], {}
    for i in ids:
        k = int(np.abs(ts - i["captured_at"] / 1000).argmin())
        if abs(ts[k] - i["captured_at"] / 1000) > 0.05:
            continue
        match[i["id"]] = k
        g = np.array(utm32(i["geometry"]["coordinates"][1], i["geometry"]["coordinates"][0]))
        off.append(g - shots[k]["C"][:2])
    return (np.median(off, 0) if off else np.zeros(2)), match


def semantic_votes(shots, P, ids_by_shot):
    """Majority class of each SfM point over the photos of its cluster that see it."""
    votes = np.zeros((len(P), 10), np.float32)
    keys = sorted(ids_by_shot)
    C = np.array([shots[k]["C"] for k in keys])
    keys = [k for k, c in zip(keys, C) if XMIN - 30 < c[0] < XMAX + 30]
    keys = keys[::max(len(keys) // 28, 1)]
    with ThreadPoolExecutor(6) as ex:
        masks = list(ex.map(lambda k: classmask(ids_by_shot[k]), keys))
    used = 0
    for k, m in zip(keys, masks):
        if m is None:
            continue
        used += 1
        uv, z = project(shots[k], P)
        ok = (z > 2) & (z < 70) & np.isfinite(uv[:, 0])
        ok &= (uv[:, 0] >= 0) & (uv[:, 0] < 800) & (uv[:, 1] >= 0) & (uv[:, 1] < 600)
        idx = np.nonzero(ok)[0]
        cls = m[uv[idx, 1].astype(int), uv[idx, 0].astype(int)]
        votes[idx, cls] += 1.0 / np.maximum(z[idx], 8.0)
    votes[:, EGO] = 0; votes[:, SKY] *= 0.2
    lab = votes.argmax(1)
    lab[votes.sum(1) == 0] = -1
    return lab, used


def apply(P, T, centre):
    """T = (dx, dy, dz, yaw, a, b): tilt (a,b are height slopes), then turn about the centre, then shift."""
    dx, dy, dz, yaw, a, b = T
    Q = P - centre
    z = Q[:, 2] + a * Q[:, 0] + b * Q[:, 1]
    c, s = math.cos(yaw), math.sin(yaw)
    x = c * Q[:, 0] - s * Q[:, 1]; y = s * Q[:, 0] + c * Q[:, 1]
    return np.stack([x + centre[0] + dx, y + centre[1] + dy, z + centre[2] + dz], 1)


def fit_vertical(G, C, T, centre):
    """Plane correction so that road points lie on the terrain and cameras ride 1.0-2.2 m above it."""
    dx, dy, dz, yaw, a, b = T
    pts = np.vstack([G, C])
    h = np.r_[np.zeros(len(G)), np.full(len(C), 1.45)]
    w0 = np.r_[np.ones(len(G)), np.full(len(C), max(len(G) / max(len(C), 1) * 0.5, 1.0))]
    Q = apply(pts, (dx, dy, 0, yaw, 0, 0), centre)
    rhs = TER(Q[:, 0], Q[:, 1]) + h - pts[:, 2]
    X = np.c_[np.ones(len(pts)), pts[:, 0] - centre[0], pts[:, 1] - centre[1]]
    coef = np.array([np.median(rhs), 0.0, 0.0])
    for s in (8.0, 4.0, 2.0, 1.0, 0.6, 0.4, 0.3, 0.3, 0.3):
        r = rhs - X @ coef
        w = w0 / (1 + (r / s) ** 2)
        A = X * w[:, None]
        coef = np.linalg.solve(X.T @ A + np.diag([1e-6, 1e-1, 1e-1]), A.T @ rhs)
    res = float(np.median(np.abs(rhs - X @ coef)[:len(G)])) if len(G) else 99.0
    return coef, res


def fit_horizontal(Bp, hag, T, centre, span, step, yspan, ystep):
    dx0, dy0, dz, yaw0, a, b = T
    best = []
    for yaw in np.arange(yaw0 - yspan, yaw0 + yspan + 1e-9, ystep):
        Q = apply(Bp, (0, 0, dz, yaw, a, b), centre)
        for dx in np.arange(dx0 - span, dx0 + span + 1e-9, step):
            for dy in np.arange(dy0 - span, dy0 + span + 1e-9, step):
                r = residual(Q + [dx, dy, 0], hag)
                sc = float(np.maximum(0, 1 - r / 0.8).sum())
                best.append((sc, dx, dy, yaw))
    best.sort(reverse=True)
    top = best[0]
    second = next((s for s in best if math.hypot(s[1] - top[1], s[2] - top[2]) > 2.5), (0,))
    return top, second[0]


def register(cid):
    shots, P = read_cluster(cid)
    off, match = gps_offset(cid, shots)
    ids_by_shot = {k: i for i, k in match.items()}
    C = np.array([s["C"] for s in shots])
    inshot = (C[:, 0] > XMIN - 20) & (C[:, 0] < XMAX + 20) & (C[:, 1] + off[1] > YMIN) & (C[:, 1] + off[1] < YMAX)
    if inshot.sum() < 6 or len(match) < 6 or len(P) < 200:
        return None
    Po = P[:, :2] + off
    inr = (Po[:, 0] > XMIN) & (Po[:, 0] < XMAX) & (Po[:, 1] > YMIN) & (Po[:, 1] < YMAX)
    P = P[inr]
    lab, used = semantic_votes(shots, P, ids_by_shot)
    if used < 3:
        return None
    G = P[(lab == ROAD)]
    Bp = P[lab == BUILDING]
    if len(Bp) < 80:
        return None
    Ci = C[inshot]
    centre = np.array([Ci[:, 0].mean(), Ci[:, 1].mean(), Ci[:, 2].mean()])
    T = (off[0], off[1], 0.0, 0.0, 0.0, 0.0)
    for it in range(2):
        coef, vres = fit_vertical(G, Ci, T, centre)
        T = (T[0], T[1], coef[0], T[3], coef[1], coef[2])
        Q = apply(Bp, T, centre)
        hag = Q[:, 2] - TER(Q[:, 0], Q[:, 1])
        keep = (hag > 0.6) & (hag < 16)
        if keep.sum() < 60:
            return None
        Bk = Bp[keep]; hk = hag[keep]
        if it == 0:
            sub = Bk[::max(len(Bk) // 900, 1)]
            top, second = fit_horizontal(sub, None, T, centre, 14.0, 1.0, math.radians(7), math.radians(1.0))
            T = (top[1], top[2], T[2], top[3], T[4], T[5])
        top, _ = fit_horizontal(Bk[::max(len(Bk) // 2500, 1)], None, T, centre, 1.2, 0.2, math.radians(1.0), math.radians(0.25))
        T = (top[1], top[2], T[2], top[3], T[4], T[5])
    coef, vres = fit_vertical(G, Ci, T, centre)
    T = (T[0], T[1], coef[0], T[3], coef[1], coef[2])

    def inl(T):
        r = residual(apply(Bk, T, centre), None)
        return float((r < 0.4).mean())
    raw = (0.0, 0.0, T[2], 0.0, T[4], T[5])
    gps = (off[0], off[1], T[2], 0.0, T[4], T[5])
    info = {"cid": cid, "T": [float(v) for v in T], "centre": centre.tolist(), "gps_off": off.tolist(), "nB": int(len(Bk)), "nG": int(len(G)),
            "masks": used, "inl_mapillary": inl(raw), "inl_gps": inl(gps), "inl_fit": inl(T), "peak_ratio": float(second / max(top[0], 1e-6)) if second else 0.0,
            "vres": vres, "match": match, "x": [float(Ci[:, 0].min()), float(Ci[:, 0].max())]}
    return info


if __name__ == "__main__":
    cl = json.load(open(DATA + "/clusters_index.json"))
    out = {}
    for f in sorted(glob.glob(DATA + "/clusters/*.z")):
        cid = os.path.basename(f)[:-2]
        try:
            r = register(cid)
        except Exception as e:
            print(cid, "ERROR", repr(e)[:200]); continue
        if r is None:
            continue
        out[cid] = r
        t = r["T"]
        print(f'{cid} {datetime.datetime.fromtimestamp(cl[cid][2]/1000, datetime.UTC).date()} {cl[cid][4]:12s} B={r["nB"]:5d} G={r["nG"]:5d} '
              f'shift=({t[0]:6.1f},{t[1]:6.1f}) yaw={math.degrees(t[3]):5.2f} tilt={t[4]*100:6.2f}%/{t[5]*100:6.2f}% '
              f'inlier map={r["inl_mapillary"]:.2f} gps={r["inl_gps"]:.2f} fit={r["inl_fit"]:.2f} peak2={r["peak_ratio"]:.2f} zres={r["vres"]:.2f}', flush=True)
        json.dump(out, open(DATA + "/registration.json", "w"))
