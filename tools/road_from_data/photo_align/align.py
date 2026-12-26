"""Automatic pose correction, stage 2: per cluster and road window, fit one rigid correction so that the
rendered LoD2 silhouette matches Mapillary's building/sky segmentation in all photos of the window.
Initial values come from raw GPS, the road line, the camera horizon and the terrain. No manual input."""
import json, math, sys, os, glob, datetime, multiprocessing as mp
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import numpy as np
from PIL import Image
from sfm import *
from scene import *
from mly import classmask, SKY, BUILDING, ROAD, TERRAIN, detections
import register as reg

BPTS = {}  # cluster id -> SfM points that the segmentation calls "building" (cluster coordinates)

SEL = json.load(open(DATA + "/selection.json"))
HX = np.array([BY_ID[c["id"]]["c"] for c in SEL["houses"]])
NEAR = json.load(open(DATA + "/near.json"))
CENTRES = [536245, 536325, 536405, 536485, 536560]
HALF = 55
W, H = 200, 150


def road_frame(xy):
    """Signed offset from the B14 centre line (positive left of the segment direction) and segment direction."""
    a, b = RSEG[:, :2], RSEG[:, 2:]
    ab = b - a
    out = []
    for p in np.atleast_2d(xy):
        t = np.clip(((p - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-9), 0, 1)
        q = a + t[:, None] * ab
        k = int(np.linalg.norm(q - p, axis=1).argmin())
        u = ab[k] / np.linalg.norm(ab[k])
        out.append((float((p - q[k]) @ np.array([-u[1], u[0]])), u))
    return out


def similarity_2d(src, dst):
    """Least squares scale, angle, translation with dst ~ s R (src - src_mean) + dst_mean."""
    ms, md = src.mean(0), dst.mean(0)
    a, b = src - ms, dst - md
    num = np.sum(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]); den = np.sum(a * b)
    ang = math.atan2(num, den)
    s = math.hypot(num, den) / max(np.sum(a * a), 1e-9)
    return s, ang, ms, md


def rot_axis(axis, a):
    return rodrigues(np.asarray(axis) / np.linalg.norm(axis) * a)


def initial(shots, gps, idx):
    C = np.array([shots[k]["C"] for k in idx])
    G = np.array([gps[k] for k in idx])
    span = float(np.linalg.norm(G.max(0) - G.min(0)))
    s, ang, ms, md = similarity_2d(C[:, :2], G)
    if span < 40:
        s, ang = 1.0, 0.0
    s = min(max(s, 0.9), 1.1)
    centre = np.array([ms[0], ms[1], C[:, 2].mean()])
    Q = Rz(ang)
    Cn = (C - centre) * s @ Q.T + [md[0], md[1], centre[2]]
    fwd = np.array([Q @ shots[k]["R"][2] for k in idx]); right = np.array([Q @ shots[k]["R"][0] for k in idx])
    t = fwd[:, :2].mean(0); t = np.array([t[0], t[1], 0]) / np.linalg.norm(t)
    r = right.mean(0)
    # turn about the driving direction until the camera's right axis is level
    roll = math.asin(np.clip(r[2] / np.linalg.norm(r), -1, 1))
    Q1 = min((rot_axis(t, roll), rot_axis(t, -roll)), key=lambda m: abs((m @ r)[2]))
    # turn about the cross axis until the camera track has the terrain's slope
    mid = Cn.mean(0)
    Cn = (Cn - mid) @ Q1.T + mid
    n = np.cross(t, [0, 0, 1.0])
    along = (Cn - mid) @ t
    Q2 = np.eye(3)
    if np.ptp(along) > 25:
        slope = np.polyfit(along, Cn[:, 2] - TER(Cn[:, 0], Cn[:, 1]), 1)[0]
        a = math.atan(slope)
        Q2 = min((rot_axis(n, a), rot_axis(n, -a)),
                 key=lambda m: abs(np.polyfit((((Cn - mid) @ m.T) @ t), ((Cn - mid) @ m.T)[:, 2] + mid[2] - TER(Cn[:, 0], Cn[:, 1]), 1)[0]))
    Cn = (Cn - mid) @ Q2.T + mid
    dz = float(np.median(TER(Cn[:, 0], Cn[:, 1]) + 1.45 - Cn[:, 2]))
    Qt = Q2 @ Q1 @ Q
    # keep the track in its lane (right hand traffic, about 1.7 m right of the centre line)
    lat = [road_frame(p)[0] for p in Cn[:, :2]]
    off = [d if (u @ t[:2]) > 0 else -d for d, u in lat]  # positive = left of travel direction
    nl = np.array([-t[1], t[0]])
    shift_left = -1.7 - float(np.median(off))
    if abs(shift_left) > 8:
        shift_left = 0.0
    Cn2 = Cn[:, :2] + nl * shift_left
    trans = np.array([Cn2[:, 0].mean(), Cn2[:, 1].mean(), Cn[:, 2].mean() + dz])
    newC0 = Cn.mean(0)
    return {"s": s, "Q": Qt, "centre": centre, "pivot": trans, "t": t[:2], "cen_c": C.mean(0)}


def correction(ini, p):
    """p = (along, cross, dz, yaw, pitch, roll) -> rotation, scale, and mapping of points."""
    al, cr, dz, yaw, pit, rol = p
    t = ini["t"]; nl = np.array([-t[1], t[0]])
    tv = np.array([t[0], t[1], 0.0]); nv = np.array([nl[0], nl[1], 0.0])
    Q = Rz(yaw) @ rot_axis(tv, rol) @ rot_axis(nv, pit) @ ini["Q"] if (yaw or pit or rol) else ini["Q"]
    piv = ini["pivot"] + np.array([t[0] * al + nl[0] * cr, t[1] * al + nl[1] * cr, dz])
    return Q, piv


def corrected_shot(shot, ini, p):
    Q, piv = correction(ini, p)
    C = (shot["C"] - ini["cen_c"]) * ini["s"] @ Q.T + piv
    return C, shot["R"] @ Q.T


def agreement(scene, views, ini, p):
    inter = union = 0
    for shot, mask in views:
        C, R = corrected_shot(shot, ini, p)
        sil = silhouette(scene, C, R, shot["f"], shot["k1"], shot["k2"], W, H, 130.0)
        B_ = mask == BUILDING
        hard = (mask == SKY) | (mask == ROAD) | (mask == TERRAIN)
        inter += int((sil & B_).sum()); union += int(B_.sum()) + int((sil & hard).sum())
    return inter / max(union, 1)


SIG = np.array([6.0, 1.2, 0.4, math.radians(2.0), math.radians(1.2), math.radians(1.2)])
SIG_LOCAL = np.array([3.0, 0.8, 0.25, math.radians(1.2), math.radians(0.8), math.radians(0.8)])


def point_fit(cid, ini, p, xr):
    """Share of the drive's building points that lie on LoD2 walls or roofs after correction."""
    P = BPTS.get(cid)
    if P is None or len(P) < 60:
        return 0.0
    Q, piv = correction(ini, p)
    X = (P - ini["cen_c"]) * ini["s"] @ Q.T + piv
    X = X[(X[:, 0] > xr[0]) & (X[:, 0] < xr[1])]
    if len(X) < 60:
        return 0.0
    hag = X[:, 2] - TER(X[:, 0], X[:, 1])
    X = X[(hag > 0.6) & (hag < 16)]
    if len(X) < 40:
        return 0.0
    return float(np.maximum(0, 1 - reg.residual(X, None) / 0.8).mean())


def objective(scene, views, ini, p, cid, xr, p0=None, sig=SIG):
    d = p if p0 is None else p - p0
    return agreement(scene, views, ini, p) + 1.0 * point_fit(cid, ini, p, xr) - 0.008 * float(np.sum((d / sig) ** 2))


def descend(f, p, step, levels=4):
    best = f(p)
    for it in range(levels):
        improved, rounds = True, 0
        while improved and rounds < 3:
            improved, rounds = False, rounds + 1
            for i in (3, 0, 1, 4, 2, 5):
                for sg in (1, -1):
                    q = p.copy(); q[i] += sg * step[i]
                    v = f(q)
                    if v > best + 1e-4:
                        p, best, improved = q, v, True
                        break
        step = step * 0.5
    return p, best


def optimise(scene, views, ini, cid, xr):
    """Coarse search over along-road / cross / heading, then descent from the two best distinct candidates."""
    half = views[::2]
    cand = []
    for al in np.arange(-24, 30.1, 3.0):
        for cr in (-1.5, 0.0, 1.5):
            for yaw in np.radians([-3, 0, 3]):
                q = np.array([al, cr, 0, yaw, 0, 0])
                cand.append((objective(scene, half, ini, q, cid, xr), al, q))
    cand.sort(key=lambda c: -c[0])
    starts = [cand[0]]
    for c in cand[1:]:
        if all(abs(c[1] - s[1]) > 6 for s in starts):
            starts.append(c)
        if len(starts) == 2:
            break
    f = lambda q: objective(scene, views, ini, q, cid, xr)
    out = [descend(f, c[2], np.array([1.5, 0.7, 0.3, math.radians(1.5), math.radians(0.8), math.radians(0.8)]), 3) for c in starts]
    out.sort(key=lambda o: -o[1])
    return out[0][0], out[0][1], out[0][1] - (out[1][1] if len(out) > 1 else 0.0)


def cluster_info(cid):
    shots, P = read_cluster(cid)
    ids = [i for i in NEAR["near"] if (NEAR["meta"].get(i["id"], {}).get("sfm_cluster") or {}).get("id") == cid]
    ts = np.array([s["time"] for s in shots])
    gps, imid = {}, {}
    for i in ids:
        k = int(np.abs(ts - i["captured_at"] / 1000).argmin())
        if abs(ts[k] - i["captured_at"] / 1000) <= 0.05:
            gps[k] = np.array(utm32(i["geometry"]["coordinates"][1], i["geometry"]["coordinates"][0]))
            imid[k] = i["id"]
    return shots, gps, imid


def drives():
    out = []
    for f in sorted(glob.glob(DATA + "/clusters/*.z")):
        cid = os.path.basename(f)[:-2]
        shots, gps, imid = cluster_info(cid)
        idx = [k for k in sorted(gps, key=lambda k: shots[k]["time"]) if CENTRES[0] - HALF <= gps[k][0] <= CENTRES[-1] + HALF
               and road_dist(gps[k])[0][0] < 9 and shots[k]["type"] == "perspective" and shots[k]["f"] > 0.2]
        if len(idx) < 6:
            continue
        # one driving direction only
        head = np.array([shots[k]["R"][2][:2] for k in idx])
        for ref in (np.array([1.0, 0.0]), np.array([-1.0, 0.0])):
            same = [k for k, h in zip(idx, head) if h @ ref > 0]
            if len(same) >= 6:
                out.append((cid, same, {k: imid[k] for k in same}))
    return out


def pick(idx, n):
    return idx if len(idx) <= n else [idx[i] for i in np.linspace(0, len(idx) - 1, n).round().astype(int)]


def make_views(shots, keys, imid):
    views = []
    for k in keys:
        m = classmask(imid[k])
        if m is None:
            continue
        small = m[((np.arange(H) + .5) * m.shape[0] / H).astype(int)][:, ((np.arange(W) + .5) * m.shape[1] / W).astype(int)]
        views.append((shots[k], small))
    return views


def poses_of(shots, ini, p, idx, imid):
    poses = {}
    for k in idx:
        C, R = corrected_shot(shots[k], ini, p)
        poses[imid[k]] = {"C": C.tolist(), "R": R.tolist(), "f": shots[k]["f"], "k1": shots[k]["k1"], "k2": shots[k]["k2"],
                          "w": shots[k]["w"], "h": shots[k]["h"]}
    return poses


def run_drive(job):
    cid, idx, imid = job
    shots, gps, _ = cluster_info(cid)
    views = make_views(shots, pick(idx, 10), imid)
    if len(views) < 5:
        return []
    cx_all = float(np.mean([gps[k][0] for k in idx]))
    scene = Scene(np.array([cx_all, 5428080]), 330.0)
    xr = (CENTRES[0] - HALF - 40, CENTRES[-1] + HALF + 40)
    trials = []
    for mode in ("gps", "sfm"):
        g = gps if mode == "gps" else {k: shots[k]["C"][:2] for k in idx}
        ini = initial(shots, g, idx)
        p, score, margin = optimise(scene, views, ini, cid, xr)
        trials.append((score, margin, mode, ini, p))
    trials.sort(key=lambda t: -t[0])
    score, margin, mode, ini, p0 = trials[0]
    glob_info = {"iou": agreement(scene, views, ini, p0), "points": point_fit(cid, ini, p0, xr), "margin": float(margin), "p": p0.tolist(), "mode": mode}
    res = []
    for cx in CENTRES:
        sub = [k for k in idx if abs(gps[k][0] - cx) <= HALF]
        if len(sub) < 4:
            continue
        v = make_views(shots, pick(sub, 8), imid)
        if len(v) < 4:
            continue
        sc = Scene(np.array([cx, 5428080]), 220.0)
        xw = (cx - 100, cx + 100)
        f = lambda q: objective(sc, v, ini, q, cid, xw, p0, SIG_LOCAL)
        p, _ = descend(f, p0.copy(), np.array([2.0, 0.6, 0.3, math.radians(1.0), math.radians(0.7), math.radians(0.7)]), 3)
        before = []
        for shot, mask in v:  # Mapillary's own computed pose, only the height set from the terrain
            C = shot["C"].copy(); C[2] = TER(C[0], C[1]) + 1.45
            sil = silhouette(sc, C, shot["R"], shot["f"], shot["k1"], shot["k2"], W, H, 130.0)
            hard = (mask == SKY) | (mask == ROAD) | (mask == TERRAIN)
            before.append(((sil & (mask == BUILDING)).sum(), (mask == BUILDING).sum() + (sil & hard).sum()))
        b = np.array(before).sum(0)
        poses = poses_of(shots, ini, p, sub, imid)
        C0 = np.array([shots[k]["C"][:2] for k in sub]); C1 = np.array([poses[imid[k]]["C"][:2] for k in sub])
        res.append({"cid": cid, "cx": cx, "p": p.tolist(), "n": len(v), "iou_before": float(b[0] / max(b[1], 1)),
                    "iou_after": agreement(sc, v, ini, p), "points": point_fit(cid, ini, p, xw), "drive": glob_info,
                    "moved": float(np.median(np.linalg.norm(C1 - C0, axis=1))), "poses": poses})
    return res


if __name__ == "__main__":
    only = sys.argv[1].split(",")
    jobs = sorted([j for j in drives() if j[0] in only], key=lambda j: only.index(j[0]))
    print("drives", len(jobs), flush=True)
    from concurrent.futures import ThreadPoolExecutor
    need = set()
    for cid, idx, imid in jobs:
        need |= {imid[k] for k in pick(idx, 10)}
        _, gps, _ = cluster_info(cid)
        for cx in CENTRES:
            need |= {imid[k] for k in pick([k for k in idx if abs(gps[k][0] - cx) <= HALF], 8)}
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(classmask, sorted(need)))
    print("masks", len(need), flush=True)
    for cid in sorted({j[0] for j in jobs}):
        shots, gps, imid = cluster_info(cid)
        _, P = read_cluster(cid)
        off = np.median([gps[k] - shots[k]["C"][:2] for k in gps], 0)
        Po = P[:, :2] + off
        P = P[(Po[:, 0] > reg.XMIN - 40) & (Po[:, 0] < reg.XMAX + 40) & (Po[:, 1] > reg.YMIN - 20) & (Po[:, 1] < reg.YMAX + 20)]
        if len(P) < 100:
            continue
        lab, used = reg.semantic_votes(shots, P, imid)
        if used >= 3:
            BPTS[cid] = P[lab == BUILDING]
    print("building points for", len(BPTS), "drives", flush=True)
    out = []
    t0 = datetime.datetime.now()
    with mp.get_context("fork").Pool(4) as pool:
        for res in pool.imap_unordered(run_drive, jobs):
            for r in res:
                out.append(r)
                al, cr, dz, yaw, pit, rol = r["p"]
                g = r["drive"]
                print(f'{len(out):3d} {r["cid"]} x{r["cx"]} drive iou {g["iou"]:.2f} pts {g["points"]:.2f} al {g["p"][0]:.1f} | local iou {r["iou_before"]:.2f} -> {r["iou_after"]:.2f} '
                      f'pts {r["points"]:.2f} p=({al:.1f},{cr:.1f},{dz:.1f},{math.degrees(yaw):.1f},{math.degrees(pit):.1f},{math.degrees(rol):.1f}) moved {r["moved"]:.1f}', flush=True)
            json.dump(out, open(DATA + (sys.argv[2] if len(sys.argv) > 2 else "/align.json"), "w"))
    print("seconds", (datetime.datetime.now() - t0).total_seconds())
