"""Wall colour observations from many street photos. usage: python3 walls.py -> $ROAD_CACHE/observations.pkl
Needs tiles.py first. Per drive and 200 m of road the camera poses are shifted together until the LoD2 walls
fit the Mapillary segmentation (never single houses), then building pixels on the middle of each wall are read.
Houses without enough drives get the next best photos in further rounds. ROAD_WORKERS: processes (4)."""
import collections, multiprocessing, os, pickle, random
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor

from PIL import Image

from common import *
from mlyapi import download
from photos import load_photos, month
from tiles import photo_heights

os.environ.setdefault("ROAD_DATA", CACHE + "/rd")
from mly import classmask, SKY, BUILDING, VEG, ROAD, OBJECT, VEHICLE, EGO, WALL  # noqa: E402
from sfm import rodrigues  # noqa: E402

PREFERRED = {"2026-05": 1.6, "2025-09": 1.5, "2025-06": 1.5}     # months with good light come first
IMG = os.path.join(CACHE, "img")
COVER = np.isin(np.arange(10), (VEG, VEHICLE, OBJECT, EGO, WALL))   # mask classes that may stand in front of a house
REACH = 60.0        # farthest photo of a wall
DRIVES, PHOTOS, ROUNDS = 8, 6, 4    # per round and house: the next best drives, photos of each
WANTED = 8          # no further round for a house with this many good drives
LUMA = (50, 200)    # median grey of a usable drive
MIN_FIT = 0.5       # window score below which nothing is read
WORKERS = int(os.environ.get("ROAD_WORKERS", 4))
STEPS = ["no wall to measure", "no photo in reach", "walls hidden or too small", "dark drives only",
         "no segmentation (tunnel, old photo)", "drive does not fit the houses", "not in frame", "hidden by houses",
         "behind plants", "mask shows no house", "photo without road", "observed"]     # how far the best photo got
G = {}              # large read-only data for the forked workers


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
    if ph["kind"] == "fisheye":
        r = np.sqrt(np.maximum(r2, 1e-12))
        a = np.arctan(r)
        d = a * (1 + k1 * a * a + k2 * a ** 4) / r
    else:
        d = 1 + k1 * r2 + k2 * r2 * r2
        d = np.where((d > 0.5) & (r2 < 1.8), d, np.nan)
    m = max(w, h)
    u, v = w / 2 + f * d * xn * m, h / 2 + f * d * yn * m
    ok = (u >= 0) & (u < w - 0.5) & (v >= 0) & (v < h - 0.5)
    return np.where(ok, u, 0).astype(int), np.where(ok, v, 0).astype(int), ok


def align(job, starts=()):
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
                c = c[~COVER[c]]
                hit[k] += ((c == BUILDING) if k == 0 else (c != BUILDING)).sum()
                n[k] += len(c)
        if min(n) < 60:
            return -1.0
        s = 0.6 * hit[0] / n[0] + 0.4 * hit[1] / n[1]
        if prior:
            s -= 0.004 * (T[0] ** 2 + T[1] ** 2) ** 0.5 + 0.01 * abs(T[2]) + 0.1 * abs(T[3]) + 0.1 * abs(T[4])
        return s
    base = (0.0, 0.0, 0.0, 0.0, 0.0)
    grid = [(dx, dy, 0, math.radians(a), 0) for dx in (-6, -4, -2, 0, 2, 4, 6) for dy in (-6, -4, -2, 0, 2, 4, 6) for a in (-3, 0, 3)]
    best = max(((score(q), q) for q in grid + list(starts)), key=lambda c: c[0])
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


def load_cameras(ground):
    """Photos with a usable pose, without 360 degree cameras: few houses gained, colours worse."""
    photos = {}
    for i in load_photos():
        kind, cam = i.get("camera_type") or "perspective", i.get("camera_parameters")
        if kind == "brown" and cam:
            kind, cam = "perspective", [(cam[0] + cam[1]) / 2, 0, 0]     # its distortion is below 1 %
        if i["id"] not in ground or not i.get("computed_rotation") or not cam or kind not in ("perspective", "fisheye"):
            continue
        x, y = utm32(i["computed_geometry"]["coordinates"][1], i["computed_geometry"]["coordinates"][0])
        w, h = i["width"], i["height"]
        photos[i["id"]] = {"id": i["id"], "C": np.array([float(x), float(y), ground[i["id"]] + 1.7]),
                           "R": rodrigues(i["computed_rotation"]), "cam": cam, "kind": kind, "seq": i["sequence"],
                           "month": month(i), "t": i["captured_at"], "size": (512, int(round(512 * h / w))),
                           "half": 0.55 * w / max(w, h) / cam[0]}
    return photos


def find_views(bid, walls, photos, ids, cam, S):
    """Drive -> [(mask pixels of free wall, photo)] for one house. A fast test on wall centres picks the best photos
    of every drive, only those get the line of sight test."""
    XYZ, R, half = cam
    near = np.nonzero(np.linalg.norm(XYZ[:, :2] - np.mean([wl["P"][:, :2].mean(0) for wl in walls], 0), axis=1) < REACH + 15)[0]
    if not len(near):
        return {}, False
    mid = np.array([wl["P"].mean(0) for wl in walls])
    nrm = np.array([wl["n"] for wl in walls])
    area = np.array([len(wl["P"]) for wl in walls])
    d = mid[None] - XYZ[near][:, None]
    dist = np.maximum(np.linalg.norm(d[..., :2], axis=2), 1e-6)
    cos = -(d[..., :2] * nrm).sum(2) / dist
    c = np.einsum("nij,nmj->nmi", R[near], d)
    ahead = (c[..., 2] > 0.5) & (np.abs(c[..., 0]) < half[near][:, None] * c[..., 2])
    rough = (area * cos * np.minimum((18 / dist) ** 2, 2) * (ahead & (cos > 0.25) & (dist > 4) & (dist < REACH))).sum(1)
    per, tried = collections.defaultdict(list), collections.Counter()
    for k in np.argsort(-rough):
        if rough[k] <= 0:
            break
        ph = photos[ids[near[k]]]
        q = ph["seq"]
        if tried[q] >= 2 * PHOTOS or len(per[q]) >= PHOTOS or any(np.linalg.norm(ph["C"] - photos[j]["C"]) < 3 for _, j in per[q]):
            continue
        tried[q] += 1
        w, h = ph["size"]
        px = 0.0
        for m in np.nonzero((cos[k] > 0.25) & (dist[k] < REACH))[0]:
            P = walls[m]["P"][::7]
            _, _, ok = project(ph, (0,) * 5, P, w, h)
            if ok.sum() >= 2:
                px += visible(ph["C"], P[ok], S).sum() * 7 * cos[k, m] * (0.35 * ph["cam"][0] * max(w, h) / dist[k, m]) ** 2
        if px > 120:
            per[q].append((px, ph["id"]))
    return {q: v for q, v in per.items() if v}, True


def window_job(use, photos, masks, houses, S):
    """Wall points and points just above the roofs that the photos of one drive window should see."""
    job = []
    for i in use:
        ph, m = photos[i], masks(i)
        C = ph["C"]
        wp, ap = [], []
        for c, walls in houses:
            if np.linalg.norm(c - C[:2]) > 60:
                continue
            for wl in walls:
                if (C[:2] - wl["P"][0, :2]) @ wl["n"] > 0:
                    wp.append(wl["P"][::5]); ap.append(wl["above"])
        if not wp:
            continue
        wp, ap = np.vstack(wp), np.vstack(ap)
        ok = project(ph, (0,) * 5, wp, m.shape[1], m.shape[0])[2]
        wp, ap = (p[::max(len(p) // n, 1)] for p, n in ((wp[ok], 1500), (ap, 900)))
        wp, ap = (p[visible(C, p, S)] if len(p) else p for p in (wp, ap))
        job.append((ph, m, wp[::max(len(wp) // 500, 1)], ap[::max(len(ap) // 300, 1)]))
    return job


def look(ph, m, T, walls, S):
    """Geometry of one house in one photo: wall pixels to read and how well the mask agrees, or the reason why not."""
    C = pose(ph, T)[0]
    h, w = m.shape
    face = [(wl, (C[:2] - wl["P"][0, :2]) @ wl["n"] / max(np.linalg.norm(C[:2] - wl["P"][0, :2]), 1)) for wl in walls]
    face = [wl for wl, c in face if c > 0.25]
    if not face:
        return "not in frame"
    P = np.vstack([wl["P"] for wl in face])
    nrm = np.vstack([np.repeat(wl["n"][None], len(wl["P"]), 0) for wl in face])
    u, v, ok = project(ph, T, P, w, h)
    P, u, v, nrm = P[ok], u[ok], v[ok], nrm[ok]
    if len(P) < 30:
        return "not in frame"
    ok = visible(C, P, S)
    if ok.sum() < 30:
        return "hidden by houses"
    P, u, v, nrm = P[ok], u[ok], v[ok], nrm[ok]
    cls = m[v, u]
    free = ~COVER[cls]
    if free.sum() < 30 or free.mean() < 0.03:
        return "behind plants"
    core = m == BUILDING
    for ax, d in ((0, 2), (0, -2), (1, 2), (1, -2)):
        core = core & np.roll(m == BUILDING, d, ax)
    on = core[v, u]
    share = float((cls[free] == BUILDING).mean())
    key = np.unique(v[on] * w + u[on])
    if share < 0.4:
        return "mask shows no house"
    if len(key) < 40:
        return "behind plants"
    return {"key": key, "n": len(key), "share": share, "free": float(free.mean()), "side": nrm[on].mean(0),
            "dist": float(np.linalg.norm(P[on][:, :2] - C[:2], axis=1).mean())}


def read_colour(i, m, key):
    """Linear RGB of the wall pixels, of the road and of the sky in the same photo."""
    im = load_image(i)
    if im is None:
        return None
    h, w = m.shape
    rgb = np.asarray(im.resize((w, h), Image.BOX), float)
    yy = np.arange(h)[:, None] > 0.6 * h
    road, sky = linear(rgb[(m == ROAD) & yy]), linear(rgb[m == SKY])
    if len(road) < 300:
        return None
    return {"wall": robust(linear(rgb.reshape(-1, 3)[key]), 35, 97), "road": robust(road, 20, 80),
            "sky": robust(sky, 20, 80) if len(sky) > 300 else None}


def drive_quality(views, photos):
    """Brightness and sharpness per drive, from three of its photos."""
    by_seq = collections.defaultdict(set)
    for v in views.values():
        for q, l in v.items():
            by_seq[q].update(i for _, i in l)
    probe = {q: random.sample(sorted(v), min(3, len(v))) for q, v in sorted(by_seq.items())}
    thumbs([i for v in probe.values() for i in v])
    Q = {}
    for q, v in probe.items():
        r = [x for x in (quality(i) for i in v) if x]
        if r:
            Q[q] = tuple(np.median(r, 0))
    return Q


def _find(job):
    return find_views(job[0], job[1], *G["find"])


def _align(job):
    return align(window_job(*job[0], *G["align"]), job[1])


def fit_windows(fits, todo, members, fork):
    """Align new windows (drive, 200 m) and those that had few photos. Poor windows start a second time from their
    neighbours on the same drive; windows with too few houses take the neighbour's shift over."""
    todo = [k for k in todo if k not in fits or fits[k][3] < 6]
    for second in (False, True):
        jobs = []
        for k in todo:
            starts = [fits[q][0] for q in ((k[0], k[1] + j) for j in (-2, -1, 1, 2)) if q in fits and fits[q][1] >= 0.75]
            if second and (fits[k][1] >= 0.75 or not starts):
                continue
            v = sorted(members[k])
            jobs.append((k, (v if len(v) <= 12 else [v[j] for j in np.linspace(0, len(v) - 1, 12).astype(int)],), starts))
        with ProcessPoolExecutor(WORKERS, fork) as ex:
            for (k, (use,), starts), (T, fit, before) in zip(jobs, ex.map(_align, [j[1:] for j in jobs], chunksize=2)):
                if fit < 0 and starts:
                    T, fit = starts[0], MIN_FIT
                if k not in fits or fit > fits[k][1]:
                    fits[k] = (T, fit, before, len(use))


def _others(job):
    """All further houses in a photo that was read anyway: more views per house, more houses shared between drives."""
    i, T, done = job
    photos, mask_of, geo, mid, S = G["others"]
    ph, m = photos[i], mask_of(i)
    out = []
    for bid in np.nonzero(np.linalg.norm(mid[0] - ph["C"][:2], axis=1) < REACH + 10)[0]:
        bid = mid[1][bid]
        if bid in done:
            continue
        v = look(ph, m, T, geo[bid][1], S)
        c = None if isinstance(v, str) else read_colour(i, m, v.pop("key"))
        if c:
            out.append((bid, {**v, **c}))
    return i, out


def main():
    random.seed(1)
    D = pickle.load(open(CACHE + "/tiles.pkl", "rb"))
    B = {k: b for k, b in D["buildings"].items() if not b["function"].startswith("53001")}   # bridges are no houses
    geo = {k: building_geometry(b) for k, b in B.items()}
    S = np.array([s for g in geo.values() for s in g[0]])
    near = [k for k, b in B.items() if b["dist"] <= 50]
    targets = [k for k in near if geo[k][1]]
    reach = {k: STEPS.index("no photo in reach" if geo[k][1] else "no wall to measure") for k in near}

    def lost(bid, why):
        reach[bid] = max(reach[bid], STEPS.index(why))
    ground = cached("ground.json", lambda: photo_heights(D["ground"]))
    photos = load_cameras(ground)
    ids = list(photos)
    cam = tuple(np.array([photos[i][k] for i in ids]) for k in ("C", "R", "half"))
    route = Route()
    ch = np.concatenate([route.nearest(cam[0][k:k + 2000, :2])[4] for k in range(0, len(ids), 2000)])
    for i, c in zip(ids, ch):
        photos[i]["win"] = (photos[i]["seq"], int(c // 200))

    def mask_of(i):
        try:
            return classmask(i, *photos[i]["size"])
        except Exception:
            return None
    G["find"] = (photos, ids, cam, S)
    G["align"] = (photos, mask_of, [(B[k]["c"], g[1]) for k, g in geo.items() if g[1]], S)
    fork = multiprocessing.get_context("fork")
    with ProcessPoolExecutor(WORKERS, fork) as ex:
        found = list(ex.map(_find, [(b, geo[b][1]) for b in targets], chunksize=4))
    views = {}
    for bid, (v, any_photo) in zip(targets, found):
        if v:
            views[bid] = v
        if any_photo:
            lost(bid, "dark drives only" if v else "walls hidden or too small")
    print("targets", len(targets), "with a view", len(views), flush=True)
    Q = drive_quality(views, photos)
    mid = np.median([q[1] for q in Q.values()])
    factor = {s: PREFERRED.get(photos[i]["month"], 1.0) * min(sharp / mid, 1.3) for s, (luma, sharp) in Q.items()
              if LUMA[0] <= luma <= LUMA[1] for i in [next(i for v in views.values() for _, i in v.get(s, []))]}
    print("drives", len(Q), "usable", len(factor), flush=True)
    order = {bid: sorted((s for s in v if s in factor), key=lambda s: -factor[s] * sum(min(a, 3000) for a, _ in v[s]))
             for bid, v in views.items()}
    fits, obs = {}, []
    good, members = collections.defaultdict(set), collections.defaultdict(set)
    for r in range(ROUNDS):
        pairs = [(i, bid) for bid, o in order.items() if len(good[bid]) < WANTED
                 for s in o[r * DRIVES:(r + 1) * DRIVES] for _, i in views[bid][s]]
        new = sorted({i for i, _ in pairs})
        with ThreadPoolExecutor(12) as ex:
            has = {i for i, m in zip(new, ex.map(lambda i: mask_of(i) is not None, new)) if m}
        for i in has:
            members[photos[i]["win"]].add(i)
        fit_windows(fits, sorted({photos[i]["win"] for i in has}), members, fork)
        hits = []
        for i, bid in pairs:
            if i not in has:
                lost(bid, "no segmentation (tunnel, old photo)")
                continue
            T, fit = fits[photos[i]["win"]][:2]
            if fit < MIN_FIT:
                lost(bid, "drive does not fit the houses")
                continue
            v = look(photos[i], mask_of(i), T, geo[bid][1], S)
            if isinstance(v, str):
                lost(bid, v)
            else:
                hits.append((i, bid, fit, v))
        thumbs(sorted({i for i, _, _, _ in hits}))
        for i, bid, fit, v in hits:
            c = read_colour(i, mask_of(i), v.pop("key"))
            if c is None:
                lost(bid, "photo without road")
                continue
            lost(bid, "observed")
            obs.append({"house": bid, "photo": i, **v, **c})
            if fit >= 0.62 and v["share"] >= 0.6 and v["n"] >= 60:
                good[bid].add(photos[i]["seq"])
        sc = np.array([(f[1], f[2]) for f in fits.values() if f[1] >= 0])
        print("round %d: photos %d with mask %d, windows %d median fit %.2f before %.2f, observations %d, houses %d" % (
            r + 1, len(new), len(has), len(fits), *np.median(sc, 0), len(obs), len({o["house"] for o in obs})), flush=True)
    done = collections.defaultdict(set)
    for o in obs:
        done[o["photo"]].add(o["house"])
    every = [k for k, g in geo.items() if g[1]]
    G["others"] = (photos, mask_of, geo, (np.array([B[k]["c"] for k in every]), every), S)
    with ProcessPoolExecutor(WORKERS, fork) as ex:
        for i, l in ex.map(_others, [(i, fits[photos[i]["win"]][0], d) for i, d in sorted(done.items())], chunksize=16):
            for bid, v in l:
                obs.append({"house": bid, "photo": i, **v})
                if bid in reach:
                    lost(bid, "observed")
    for o in obs:
        ph = photos[o["photo"]]
        o.update(seq=ph["seq"], month=ph["month"], t=ph["t"], kind=ph["kind"], fit=float(fits[ph["win"]][1]), xy=ph["C"][:2])
    print("with all houses in these photos: observations %d, houses %d" % (len(obs), len({o["house"] for o in obs})), flush=True)
    pickle.dump({"obs": obs, "fits": fits, "quality": Q, "targets": targets, "reach": {k: STEPS[v] for k, v in reach.items()}},
                open(CACHE + "/observations.pkl", "wb"))
    print(collections.Counter(STEPS[v] for v in reach.values()).most_common())


if __name__ == "__main__":
    main()
