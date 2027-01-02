"""Wall colour observations from many street photos. usage: python3 walls.py -> $ROAD_CACHE/observations.pkl
Needs tiles.py first. Per drive and 200 m of road the camera poses are shifted together until the LoD2 walls
fit the Mapillary segmentation (never single houses), then building pixels on the middle of each wall are read."""
import collections, io, os, pickle, random, urllib.request
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor

from PIL import Image

from common import *
from mlyapi import CTX, download
from photos import load_photos, month

os.environ.setdefault("ROAD_DATA", CACHE + "/rd")
from mly import classmask, SKY, BUILDING, VEG, ROAD, OBJECT, VEHICLE  # noqa: E402
from sfm import rodrigues  # noqa: E402

PREFERRED = {"2026-05": 1.6, "2025-09": 1.5, "2025-06": 1.5}
IMG = os.path.join(CACHE, "img")


def building_geometry(b):
    """Wall segments (for occlusion) and sample points on the walls, in UTM."""
    segs, walls = [], []
    for kind, p in b["surf"]:
        if kind != "W" or len(p) < 3:
            continue
        n = sum(np.cross(p[i] - p[0], p[(i + 1) % len(p)] - p[0]) for i in range(len(p)))
        ln = np.linalg.norm(n)
        if ln < 1e-6 or abs(n[2]) / ln > 0.3:
            continue
        n2 = n[:2] / np.linalg.norm(n[:2])
        t = np.array([-n2[1], n2[0]])
        s = (p[:, :2] - p[0, :2]) @ t
        width = s.max() - s.min()
        a, z = p[0, :2] + t * s.min(), p[0, :2] + t * s.max()
        segs.append((a[0], a[1], z[0], z[1], p[:, 2].max()))
        if width < 2.5 or p[:, 2].max() - p[:, 2].min() < 2.0:
            continue
        ss = np.arange(s.min() + .08 * width, s.max() - .08 * width, 0.35)
        zz = np.arange(max(p[:, 2].min(), b["zmin"]) + 1.0, p[:, 2].max() - 0.4, 0.35)
        if not len(ss) or not len(zz):
            continue
        gs, gz = (v.ravel() for v in np.meshgrid(ss, zz))
        inside = np.zeros(len(gs), bool)
        for i in range(len(p)):
            s1, z1, s2, z2 = s[i], p[i, 2], s[(i + 1) % len(p)], p[(i + 1) % len(p), 2]
            if z1 != z2:
                cross = ((z1 > gz) != (z2 > gz))
                inside ^= cross & (gs < s1 + (s2 - s1) * (gz - z1) / (z2 - z1))
        if inside.sum() < 6:
            continue
        xy = p[0, :2] + t * gs[inside, None]
        up = p[0, :2] + t * ss[::3, None]
        walls.append({"n": n2, "P": np.c_[xy, gz[inside]],
                      "above": np.c_[up, np.full(len(up), b["zmax"] + 1.2)]})
    return segs, walls


def visible(C, P, S):
    """True where the ray camera->point is not blocked by a wall segment S = (x1,y1,x2,y2,top)."""
    mid = (S[:, :2] + S[:, 2:4]) / 2
    reach = np.linalg.norm(P[:, :2] - C[:2], axis=1).max() + 15
    S = S[np.linalg.norm(mid - C[:2], axis=1) < reach]
    if not len(S):
        return np.ones(len(P), bool)
    d = P[:, :2] - C[:2]
    e = S[:, 2:4] - S[:, :2]
    w = S[:, :2] - C[:2]
    den = d[:, None, 0] * e[None, :, 1] - d[:, None, 1] * e[None, :, 0]
    den = np.where(np.abs(den) < 1e-9, 1e-9, den)
    t = (w[:, 0] * e[:, 1] - w[:, 1] * e[:, 0])[None, :] / den
    u = (w[None, :, 0] * d[:, None, 1] - w[None, :, 1] * d[:, None, 0]) / den
    h = C[2] + t * (P[:, None, 2] - C[2])
    return ~((t > 0.02) & (t < 0.97) & (u >= 0) & (u <= 1) & (S[None, :, 4] > h)).any(1)


def pose(ph, T):
    """T = (dx, dy, dz, yaw, pitch) applied to a photo of a drive."""
    dx, dy, dz, yaw, pitch = T
    c, s = math.cos(yaw), math.sin(yaw)
    turn = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1.0]])    # world rotation seen from the camera
    c, s = math.cos(pitch), math.sin(pitch)
    tilt = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    return ph["C"] + [dx, dy, dz], tilt @ ph["R"] @ turn


def project(ph, T, P, w, h):
    C, R = pose(ph, T)
    c = (P - C) @ R.T
    z = c[:, 2]
    zz = np.where(z > 0.5, z, np.nan)
    xn, yn = c[:, 0] / zz, c[:, 1] / zz
    r2 = xn * xn + yn * yn
    f, k1, k2 = ph["cam"]
    d = 1 + k1 * r2 + k2 * r2 * r2
    d = np.where((d > 0.5) & (r2 < 1.8), d, np.nan)
    m = max(w, h)
    u, v = w / 2 + f * d * xn * m, h / 2 + f * d * yn * m
    ok = (u >= 0) & (u < w - 0.5) & (v >= 0) & (v < h - 0.5)
    return np.where(ok, u, 0).astype(int), np.where(ok, v, 0).astype(int), ok


def align(job):
    """Shift one drive window; job = list of (photo, mask, wall points, above points)."""
    def score(T, prior=True):
        hit = [0.0, 0.0]; n = [0, 0]
        for ph, mask, wp, ap in job:
            h, w = mask.shape
            for k, P in enumerate((wp, ap)):
                if not len(P):
                    continue
                u, v, ok = project(ph, T, P, w, h)
                c = mask[v[ok], u[ok]]
                c = c[(c != VEG) & (c != VEHICLE) & (c != OBJECT)]
                hit[k] += ((c == BUILDING) if k == 0 else (c != BUILDING)).sum()
                n[k] += len(c)
        if min(n) < 60:
            return -1.0
        s = 0.6 * hit[0] / n[0] + 0.4 * hit[1] / n[1]
        if prior:
            s -= 0.004 * (T[0] ** 2 + T[1] ** 2) ** 0.5 + 0.01 * abs(T[2]) + 0.1 * abs(T[3]) + 0.1 * abs(T[4])
        return s
    base = (0.0, 0.0, 0.0, 0.0, 0.0)
    best = max(((score((dx, dy, 0, math.radians(a), 0)), (dx, dy, 0, math.radians(a), 0))
                for dx in (-6, -4, -2, 0, 2, 4, 6) for dy in (-6, -4, -2, 0, 2, 4, 6) for a in (-3, 0, 3)), key=lambda c: c[0])
    val, T = best[0], list(best[1])
    for step in ((1.0, 1.0, 0.6, 2.0, 2.0), (0.5, 0.5, 0.3, 1.0, 1.0), (0.25, 0.25, 0.15, 0.4, 0.4)):
        step = [step[0], step[1], step[2], math.radians(step[3]), math.radians(step[4])]
        moved = True
        while moved:
            moved = False
            for i in range(5):
                for sg in (-1, 1):
                    q = list(T); q[i] += sg * step[i]
                    if abs(q[2]) > 2 or abs(q[4]) > 0.09:
                        continue
                    v = score(q)
                    if v > val + 1e-4:
                        val, T, moved = v, q, True
    return T, score(T, False), score(base, False)


def thumbs(ids):
    urls = {}
    for k in range(0, len(ids), 50):
        for d in get("images", image_ids=",".join(ids[k:k + 50]), fields="id,thumb_1024_url").get("data", []):
            urls[d["id"]] = d.get("thumb_1024_url")

    def one(i):
        f = "%s/%s.jpg" % (IMG, int(i))
        if not os.path.exists(f) and urls.get(i):
            try:
                download(urls[i], f + ".part"); os.replace(f + ".part", f)
            except Exception:
                return
    os.makedirs(IMG, exist_ok=True)
    todo = [i for i in ids if not os.path.exists("%s/%s.jpg" % (IMG, int(i)))]
    if todo:
        with ThreadPoolExecutor(12) as ex:
            list(ex.map(one, todo))


def load_image(i):
    f = "%s/%s.jpg" % (IMG, int(i))
    if not os.path.exists(f):
        return None
    im = Image.open(f).convert("RGB")
    return im.resize((im.width // 2, im.height // 2), Image.BOX)


def quality(i):
    im = load_image(i)
    if im is None:
        return None
    g = np.asarray(im.convert("L"), float)
    g = g[: int(g.shape[0] * 0.8)]
    lap = np.abs(4 * g[1:-1, 1:-1] - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:])
    return float(np.median(g)), float(lap.mean())


def linear(a):
    a = a / 255.0
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def robust(px, lo, hi):
    lum = px @ [0.2126, 0.7152, 0.0722]
    a, b = np.percentile(lum, [lo, hi])
    return np.median(px[(lum >= a) & (lum <= b)], 0)


def main():
    random.seed(1)
    D = pickle.load(open(CACHE + "/tiles.pkl", "rb"))
    B, ground = D["buildings"], D["ground"]
    geo = {k: building_geometry(b) for k, b in B.items()}
    S = np.array([s for g in geo.values() for s in g[0]])
    targets = [k for k, b in B.items() if b["dist"] <= 50 and geo[k][1]]
    route = Route()
    photos = {}
    for i in load_photos():
        if (i.get("is_pano") or i.get("camera_type") not in ("perspective", None) or i["id"] not in ground
                or not i.get("computed_rotation") or not i.get("camera_parameters")):
            continue
        x, y = utm32(i["computed_geometry"]["coordinates"][1], i["computed_geometry"]["coordinates"][0])
        photos[i["id"]] = {"id": i["id"], "C": np.array([float(x), float(y), ground[i["id"]] + 1.7]),
                           "R": rodrigues(i["computed_rotation"]), "cam": i["camera_parameters"],
                           "seq": i["sequence"], "month": month(i), "t": i["captured_at"],
                           "aspect": i["height"] / i["width"]}
    ids = list(photos)
    XY = np.array([photos[i]["C"][:2] for i in ids])
    ch = route.nearest(XY[:1])[4]
    ch = np.concatenate([route.nearest(XY[k:k + 2000])[4] for k in range(0, len(XY), 2000)])
    for i, c in zip(ids, ch):
        photos[i]["win"] = (photos[i]["seq"], int(c // 200))
    # which photos see which house (size of the unoccluded wall area in the frame)
    views = collections.defaultdict(list)   # house -> (score, photo)
    for bid in targets:
        walls = geo[bid][1]
        near = np.nonzero(np.linalg.norm(XY - B[bid]["c"], axis=1) < 55)[0]
        if len(near) > 500:
            near = near[np.linspace(0, len(near) - 1, 500).astype(int)]
        for k in near:
            ph = photos[ids[k]]
            area = 0.0
            for wl in walls:
                P = wl["P"][::7]
                to = ph["C"][:2] - P[:, :2].mean(0)
                dist = np.linalg.norm(to)
                cos = float(to @ wl["n"]) / max(dist, 1e-6)
                if not 5 < dist < 45 or cos < 0.3:
                    continue
                w, h = 512, int(512 * ph["aspect"])
                u, v, ok = project(ph, (0,) * 5, P, w, h)
                if ok.sum() < 3:
                    continue
                ok &= visible(ph["C"], P, S)
                area += ok.sum() * 7 * cos * min((18.0 / dist) ** 2, 2.0)
            if area > 40:
                views[bid].append((area, ph["id"]))
    print("targets", len(targets), "seen", len(views), flush=True)
    # brightness and sharpness per drive, from three of its photos
    by_seq = collections.defaultdict(set)
    for v in views.values():
        for _, i in v:
            by_seq[photos[i]["seq"]].add(i)
    probe = {s: random.sample(sorted(v), min(3, len(v))) for s, v in by_seq.items()}
    thumbs([i for v in probe.values() for i in v])
    Q = {}
    for s, v in probe.items():
        q = [x for x in (quality(i) for i in v) if x]
        if q:
            Q[s] = tuple(np.median(q, 0))
    sharp_min = np.percentile([q[1] for q in Q.values()], 25)
    factor = {}
    for s, (luma, sharp) in Q.items():
        if 70 <= luma <= 185 and sharp >= sharp_min:
            factor[s] = PREFERRED.get(photos[probe[s][0]]["month"], 1.0) * min(sharp / np.median([q[1] for q in Q.values()]), 1.3)
    print("drives", len(Q), "usable", len(factor), flush=True)
    chosen = collections.defaultdict(set)   # photo -> houses
    for bid, v in views.items():
        per = collections.defaultdict(list)
        for a, i in sorted(v, reverse=True):
            s = photos[i]["seq"]
            if s in factor and all(np.linalg.norm(photos[i]["C"] - photos[j]["C"]) > 3 for _, j in per[s]) and len(per[s]) < 7:
                per[s].append((a, i))
        for s in sorted(per, key=lambda s: -factor[s] * sum(min(a, 400) for a, _ in per[s]) if per[s] else 0)[:10]:
            for _, i in per[s]:
                chosen[i].add(bid)
    print("photos chosen", len(chosen), flush=True)
    thumbs(sorted(chosen))

    def mask_of(i):
        ph = photos[i]
        try:
            return classmask(i, 512, int(round(512 * ph["aspect"])))
        except Exception:
            return None
    with ThreadPoolExecutor(10) as ex:
        masks = dict(zip(sorted(chosen), ex.map(mask_of, sorted(chosen))))
    print("masks", sum(m is not None for m in masks.values()), flush=True)
    # align drive windows
    wins = collections.defaultdict(list)
    for i in sorted(chosen):
        if masks[i] is not None:
            wins[photos[i]["win"]].append(i)
    jobs, keys = [], []
    for k, v in wins.items():
        use = v if len(v) <= 12 else [v[j] for j in np.linspace(0, len(v) - 1, 12).astype(int)]
        job = []
        for i in use:
            ph = photos[i]
            C = ph["C"]
            wp, ap = [], []
            for bid in B:
                if np.linalg.norm(B[bid]["c"] - C[:2]) > 60:
                    continue
                for wl in geo[bid][1]:
                    if (C[:2] - wl["P"][0, :2]) @ wl["n"] > 0:
                        wp.append(wl["P"][::5]); ap.append(wl["above"])
            if not wp:
                continue
            wp, ap = np.vstack(wp), np.vstack(ap)
            m = masks[i]
            u, v2, ok = project(ph, (0,) * 5, wp, m.shape[1], m.shape[0])
            wp = wp[ok]; wp = wp[visible(C, wp, S)] if len(wp) else wp
            ap = ap[visible(C, ap, S)]
            job.append((ph, m, wp[::max(len(wp) // 500, 1)], ap[::max(len(ap) // 300, 1)]))
        if job:
            jobs.append(job); keys.append(k)
    with ProcessPoolExecutor(4) as ex:
        fits = dict(zip(keys, ex.map(align, jobs, chunksize=2)))
    sc = np.array([(f[1], f[2]) for f in fits.values() if f[1] >= 0])
    print("windows", len(fits), "scored", len(sc), "median fit %.2f before %.2f" % tuple(np.median(sc, 0)), flush=True)
    obs, why = [], collections.Counter()
    for i in sorted(chosen):
        ph, m = photos[i], masks[i]
        if m is None or ph["win"] not in fits:
            why["no mask or window"] += 1
            continue
        T, fit, _ = fits[ph["win"]]
        im = load_image(i)
        if fit < 0.62 or im is None:
            why["poor fit"] += 1
            continue
        h, w = m.shape
        rgb = np.asarray(im.resize((w, h), Image.BOX), float)
        core = m == BUILDING
        for ax, d in ((0, 2), (0, -2), (1, 2), (1, -2)):
            core &= np.roll(m == BUILDING, d, ax)
        yy = np.arange(h)[:, None] > 0.6 * h
        road = linear(rgb[(m == ROAD) & yy])
        sky = linear(rgb[m == SKY])
        if len(road) < 300:
            why["no road"] += 1
            continue
        road = robust(road, 20, 80)
        sky = robust(sky, 20, 80) if len(sky) > 300 else None
        C = pose(ph, T)[0]
        for bid in chosen[i]:
            pts = [wl["P"] for wl in geo[bid][1] if (C[:2] - wl["P"][0, :2]) @ wl["n"] / max(np.linalg.norm(C[:2] - wl["P"][0, :2]), 1) > 0.25]
            if not pts:
                why["facing away"] += 1
                continue
            P = np.vstack(pts)
            u, v, ok = project(ph, T, P, w, h)
            P, u, v = P[ok], u[ok], v[ok]
            if len(P) < 40:
                why["out of frame"] += 1
                continue
            ok = visible(C, P, S) & core[v, u]
            if ok.sum() < 50 or ok.mean() < 0.18:
                why["hidden" if visible(C, P, S).sum() < 50 else "not building pixels"] += 1
                continue
            key = np.unique(v[ok] * w + u[ok])
            if len(key) < 40:
                why["few pixels"] += 1
                continue
            px = linear(rgb.reshape(-1, 3)[key])
            obs.append({"house": bid, "photo": i, "seq": ph["seq"], "month": ph["month"], "fit": float(fit),
                        "n": len(key), "wall": robust(px, 35, 97), "road": road, "sky": sky})
    pickle.dump({"obs": obs, "fits": fits, "quality": Q, "targets": targets}, open(CACHE + "/observations.pkl", "wb"))
    print(why)
    print("observations", len(obs), "houses observed", len({o["house"] for o in obs}))


if __name__ == "__main__":
    main()
