"""Per house: pick facades and photos, refine each chosen pose, rectify facades, cut out the view.
Everything is automatic; no per-house input."""
import json, math, os, sys, datetime
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import numpy as np
from PIL import Image
from common import *
from facade import *
from scene import Scene, silhouette
from mly import classmask, SKY, BUILDING, ROAD, TERRAIN, OBJECT
from photo import load_photo, creator
from houseinfo import lod2_attributes
from align import road_frame, rot_axis
from sfm import Rz

DATA = SP + "/data"
CUT = DATA + "/cutouts"
os.makedirs(CUT, exist_ok=True)
MIN_WINDOW_IOU = 0.62
CHECK_PPM = 12
PPM = 40

SEL = json.load(open(DATA + "/selection.json"))["houses"]
NEAR = {i["id"]: i for i in json.load(open(DATA + "/near.json"))["near"]}
ALIGN = json.load(open(DATA + "/align.json"))
META = json.load(open(DATA + "/near.json"))["meta"]


def sun_elevation(ms, lat=49.0, lon=9.49):
    t = datetime.datetime.fromtimestamp(ms / 1000, datetime.UTC)
    d = (t - datetime.datetime(2000, 1, 1, 12, tzinfo=datetime.UTC)).total_seconds() / 86400
    g = math.radians(357.529 + 0.98560028 * d)
    L = math.radians((280.459 + 0.98564736 * d + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g)) % 360)
    eps = math.radians(23.439)
    dec = math.asin(math.sin(eps) * math.sin(L)); ra = math.atan2(math.cos(eps) * math.sin(L), math.cos(L))
    gmst = (18.697374558 + 24.06570982441908 * d) % 24
    ha = math.radians(gmst * 15 + lon) - ra
    la = math.radians(lat)
    return math.degrees(math.asin(math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(ha)))


POSES = {}
for r in sorted(ALIGN, key=lambda r: r["iou_after"] + r["points"]):
    if r["iou_after"] < MIN_WINDOW_IOU:
        continue
    for iid, p in r["poses"].items():
        if iid in NEAR:
            POSES[iid] = dict(p, C=np.array(p["C"]), R=np.array(p["R"]), iou=r["iou_after"], pts=r["points"], cid=r["cid"],
                              seq=NEAR[iid]["sequence"], t=NEAR[iid]["captured_at"])
POSES = {k: v for k, v in POSES.items() if sun_elevation(v["t"]) > 6 and v["f"] > 0.2}


def proj(p, P, w, h):
    c = (P - p["C"]) @ p["R"].T
    z = c[:, 2]
    with np.errstate(all="ignore"):
        xn, yn = c[:, 0] / z, c[:, 1] / z
        r2 = xn * xn + yn * yn
        d = 1 + p["k1"] * r2 + p["k2"] * r2 * r2
    ok = (z > 0.5) & (r2 < 3.0) & (d > 0.45)
    m = max(w, h)
    u = np.stack([w / 2 + p["f"] * d * xn * m, h / 2 + p["f"] * d * yn * m], 1)
    u[~ok] = -1e6
    return u, z


def geometric(fc, bid, p, s3):
    cen = to3d(fc, fc["width"] / 2, (fc["ground"] + fc["zmax"]) / 2)
    v = p["C"][:2] - cen[:2]
    dist = float(np.linalg.norm(v))
    if dist < 5 or dist > 75:
        return None
    cos = float(v @ fc["n"]) / dist
    if cos < 0.25:
        return None
    u, z = proj(p, s3, 800, 600)
    inframe = (u[:, 0] > 2) & (u[:, 0] < 798) & (u[:, 1] > 2) & (u[:, 1] < 598)
    if inframe.mean() < 0.55:
        return None
    free = ~occluded(p["C"], s3, bid)
    if free.mean() < 0.2:
        return None
    ppm = p["f"] * max(p["w"], p["h"]) / dist * cos
    score = float((inframe & free).mean()) * min(ppm, 60.0) ** 0.8 * cos ** 0.5
    return {"score": score, "inframe": inframe, "free": free, "u": u, "cos": cos, "dist": dist, "ppm": ppm}


def with_mask(g, m):
    ok = g["inframe"] & g["free"]
    u = g["u"][ok]
    cls = m[u[:, 1].astype(int), u[:, 0].astype(int)]
    vis = float((cls == BUILDING).sum()) / len(ok)
    return vis


def small_mask(m, W, H):
    return m[((np.arange(H) + .5) * m.shape[0] / H).astype(int)][:, ((np.arange(W) + .5) * m.shape[1] / W).astype(int)]


def refine(p, mask, scene, house_pts):
    """Single-photo correction with tight priors: small shift and turn so the silhouette meets the segmentation."""
    W, H = 400, 300
    m = small_mask(mask, W, H)
    u, z = proj(p, house_pts, W, H)
    u = u[(z > 0) & (u[:, 0] > -1e5)]
    x0, y0 = np.clip(u.min(0), 0, [W, H]); x1, y1 = np.clip(u.max(0), 0, [W, H])
    mx, my = 0.5 * (x1 - x0) + 10, 0.5 * (y1 - y0) + 10
    roi = np.zeros((H, W), bool)
    roi[int(max(y0 - my, 0)):int(min(y1 + my, H)), int(max(x0 - mx, 0)):int(min(x1 + mx, W))] = True
    B_ = m == BUILDING
    hard = (m == SKY) | (m == ROAD) | (m == TERRAIN)
    fwd = np.array([p["R"][2][0], p["R"][2][1], 0]); fwd /= np.linalg.norm(fwd)
    left = np.array([-fwd[1], fwd[0], 0])

    def pose(q):
        al, cr, dz, yaw, pit, rol = q
        Q = Rz(yaw) @ rot_axis(left, pit) @ rot_axis(fwd, rol) if (yaw or pit or rol) else np.eye(3)
        return p["C"] + fwd * al + left * cr + [0, 0, dz], p["R"] @ Q.T

    SIG = np.array([1.5, 0.7, 0.3, math.radians(1.2), math.radians(0.8), math.radians(0.8)])

    def J(q):
        C, R = pose(q)
        sil = silhouette(scene, C, R, p["f"], p["k1"], p["k2"], W, H, 130.0)
        a = (sil & B_).sum() / max(B_.sum() + (sil & hard).sum(), 1)
        b = (sil & B_ & roi).sum() / max((B_ & roi).sum() + (sil & hard & roi).sum(), 1)
        return float(0.4 * a + 0.6 * b - 0.006 * np.sum((q / SIG) ** 2)), float(b)

    q = np.zeros(6)
    best, roi0 = J(q)
    roib = roi0
    step = np.array([0.8, 0.5, 0.2, math.radians(0.8), math.radians(0.6), math.radians(0.6)])
    for it in range(3):
        moved, rounds = True, 0
        while moved and rounds < 3:
            moved, rounds = False, rounds + 1
            for i in (3, 4, 0, 1, 5, 2):
                for sg in (1, -1):
                    t = q.copy(); t[i] += sg * step[i]
                    v, rb = J(t)
                    if v > best + 2e-4:
                        q, best, roib, moved = t, v, rb, True
                        break
        step *= 0.5
    C, R = pose(q)
    return dict(p, C=C, R=R), {"roi_iou_before": round(roi0, 3), "roi_iou_after": round(roib, 3),
                               "d_pos": round(float(np.hypot(q[0], q[1])), 2), "d_yaw": round(math.degrees(q[3]), 2), "d_pitch": round(math.degrees(q[4]), 2)}


def bilinear(img, u):
    h, w = img.shape[:2]
    x = np.clip(u[:, 0] - 0.5, 0, w - 1.001); y = np.clip(u[:, 1] - 0.5, 0, h - 1.001)
    i, j = x.astype(int), y.astype(int)
    a, b = (x - i)[:, None], (y - j)[:, None]
    return (img[j, i] * (1 - a) * (1 - b) + img[j, i + 1] * a * (1 - b) + img[j + 1, i] * (1 - a) * b + img[j + 1, i + 1] * a * b)


def rectify(fc, bid, p, iid, mask, img):
    """Fronto-parallel picture of a facade (metres x PPM) plus a class code per texel."""
    zlo = fc["ground"]
    W, H = max(int(fc["width"] * PPM), 8), max(int((fc["zmax"] - zlo) * PPM), 8)
    ss = (np.arange(W) + 0.5) / PPM
    zz = fc["zmax"] - (np.arange(H) + 0.5) / PPM
    S, Z = np.meshgrid(ss, zz)
    S, Z = S.ravel(), Z.ravel()
    ins = inside(fc["polys"], S, Z)
    P = to3d(fc, S, Z, 0.05)
    u, z = proj(p, P, img.shape[1], img.shape[0])
    vis = ins & (u[:, 0] > 0) & (u[:, 0] < img.shape[1] - 1) & (u[:, 1] > 0) & (u[:, 1] < img.shape[0] - 1)
    rgb = np.zeros((len(S), 3))
    rgb[vis] = bilinear(img, u[vis])
    cls = np.zeros(len(S), np.uint8)
    mx = np.clip((u[vis, 0] * mask.shape[1] / img.shape[1]).astype(int), 0, mask.shape[1] - 1)
    my = np.clip((u[vis, 1] * mask.shape[0] / img.shape[0]).astype(int), 0, mask.shape[0] - 1)
    cls[vis] = np.maximum(mask[my, mx], 1) if True else 0
    cls[vis & (cls == 0)] = 1
    # other buildings in front (coarse test every 0.25 m)
    gs, gz = np.meshgrid(np.arange(0.125, W / PPM + 0.25, 0.25), np.arange(0.125, H / PPM + 0.25, 0.25))
    occ = occluded(p["C"], to3d(fc, gs.ravel(), fc["zmax"] - gz.ravel(), 0.05), bid).reshape(gs.shape)
    ix = np.clip((S / 0.25).astype(int), 0, gs.shape[1] - 1); iy = np.clip(((fc["zmax"] - Z) / 0.25).astype(int), 0, gs.shape[0] - 1)
    cls[vis & occ[iy, ix]] = OBJECT
    return rgb.reshape(H, W, 3).astype(np.uint8), cls.reshape(H, W), int(ins.sum()), ins.reshape(H, W)


def check_image(fc, p, mask, img):
    """Coarse edge picture of a facade and where it is trustworthy, for comparing two drives."""
    W, H = max(int(fc["width"] * CHECK_PPM), 8), max(int((fc["zmax"] - fc["ground"]) * CHECK_PPM), 8)
    S, Z = np.meshgrid((np.arange(W) + .5) / CHECK_PPM, fc["zmax"] - (np.arange(H) + .5) / CHECK_PPM)
    S, Z = S.ravel(), Z.ravel()
    u, z = proj(p, to3d(fc, S, Z, 0.05), img.shape[1], img.shape[0])
    vis = inside(fc["polys"], S, Z) & (u[:, 0] > 0) & (u[:, 0] < img.shape[1] - 1) & (u[:, 1] > 0) & (u[:, 1] < img.shape[0] - 1)
    g = np.zeros(len(S))
    if vis.any():
        # average 3x3 samples per texel so that sharp and soft photos compare fairly
        acc = 0
        for ds in (-.33, 0, .33):
            for dz in (-.33, 0, .33):
                u2, _ = proj(p, to3d(fc, S[vis] + ds / CHECK_PPM, Z[vis] + dz / CHECK_PPM, 0.05), img.shape[1], img.shape[0])
                acc = acc + bilinear(img, u2) @ [0.3, 0.6, 0.1]
        g[vis] = acc / 9
    ok = np.zeros(len(S), bool)
    mx = np.clip((u[vis, 0] * mask.shape[1] / img.shape[1]).astype(int), 0, mask.shape[1] - 1)
    my = np.clip((u[vis, 1] * mask.shape[0] / img.shape[0]).astype(int), 0, mask.shape[0] - 1)
    ok[vis] = mask[my, mx] == BUILDING
    g, ok = g.reshape(H, W), ok.reshape(H, W)
    gy, gx = np.gradient(g)
    e = np.hypot(gx, gy)
    core = ok & np.roll(ok, 1, 0) & np.roll(ok, -1, 0) & np.roll(ok, 1, 1) & np.roll(ok, -1, 1)
    return e, core


def shift_between(a, b, reach=2.5):
    """Offset (metres) that best lines up two facade edge pictures, and the correlation there."""
    (ea, ma), (eb, mb) = a, b
    H, W = ea.shape
    R = int(reach * CHECK_PPM)
    need = max(0.35 * min(ma.sum(), mb.sum()), 250)
    best = (-1.0, 0, 0)
    pa = np.pad(ea, R); pm = np.pad(ma, R)

    def score(dx, dy):
        x = pa[R + dy:R + dy + H, R + dx:R + dx + W]
        m = pm[R + dy:R + dy + H, R + dx:R + dx + W] & mb
        if m.sum() < need:
            return -1.0
        u = x[m] - x[m].mean(); v = eb[m] - eb[m].mean()
        return float((u * v).sum() / max(math.sqrt((u * u).sum() * (v * v).sum()), 1e-9))
    for dy in range(-R, R + 1, 2):
        for dx in range(-R, R + 1, 2):
            c = score(dx, dy)
            if c > best[0]:
                best = (c, dx, dy)
    for dy in (best[2] - 1, best[2], best[2] + 1):
        for dx in (best[1] - 1, best[1], best[1] + 1):
            if abs(dx) <= R and abs(dy) <= R:
                c = score(dx, dy)
                if c > best[0]:
                    best = (c, dx, dy)
    return math.hypot(best[1], best[2]) / CHECK_PPM, best[0]


def view_camera(p, pts, W=720, H=540, margin=1.25):
    """Upright pinhole camera at the photo's position, aimed at the given world points."""
    C = p["C"]
    d = pts - C
    az = np.arctan2(d[:, 1], d[:, 0]); mean = math.atan2(np.sin(az).mean(), np.cos(az).mean())
    daz = (az - mean + math.pi) % (2 * math.pi) - math.pi
    mid = mean + (daz.max() + daz.min()) / 2
    el = np.arctan2(d[:, 2], np.linalg.norm(d[:, :2], axis=1))
    em = (el.max() + el.min()) / 2
    fwd = np.array([math.cos(mid) * math.cos(em), math.sin(mid) * math.cos(em), math.sin(em)])
    right = np.cross(fwd, [0, 0, 1.0]); right /= np.linalg.norm(right)
    down = np.cross(fwd, right)
    R = np.array([right, down, fwd])
    c = d @ R.T
    xn, yn = np.abs(c[:, 0] / c[:, 2]).max(), np.abs(c[:, 1] / c[:, 2]).max()
    f = min(0.5 * W / (xn * margin), 0.5 * H / (yn * margin))
    return {"C": C.tolist(), "R": R.tolist(), "f": float(f / max(W, H)), "k1": 0.0, "k2": 0.0, "w": W, "h": H}


def view_picture(p, img, cam):
    W, H = cam["w"], cam["h"]
    R = np.array(cam["R"]); f = cam["f"] * max(W, H)
    X, Y = np.meshgrid(np.arange(W) + .5, np.arange(H) + .5)
    ray = np.stack([(X - W / 2) / f, (Y - H / 2) / f, np.ones_like(X)], -1).reshape(-1, 3) @ R
    u, z = proj(p, p["C"] + ray * 10, img.shape[1], img.shape[0])
    ok = (u[:, 0] > 0) & (u[:, 0] < img.shape[1] - 1) & (u[:, 1] > 0) & (u[:, 1] < img.shape[0] - 1)
    out = np.full((len(u), 3), 40.0)
    out[ok] = bilinear(img, u[ok])
    return Image.fromarray(out.reshape(H, W, 3).astype(np.uint8))


def house_points(b):
    return np.vstack([p for k, p in b["surf"] if k in "WR"])


def main():
    print("poses usable", len(POSES))
    result = {}
    for h in SEL:
        b = BY_ID[h["id"]]
        fcs = [fc for fc in facades(b) if area(fc) >= 12]
        scene = Scene(b["c"], 220.0)
        cands = []
        for fi, fc in enumerate(fcs):
            s, z = samples(fc, 0.6)
            s3 = to3d(fc, s, z, 0.05)
            geo = []
            for iid, p in POSES.items():
                if np.linalg.norm(p["C"][:2] - b["c"]) > 90:
                    continue
                g = geometric(fc, h["id"], p, s3)
                if g:
                    geo.append((g["score"], iid, g))
            geo.sort(key=lambda t: -t[0])
            # keep at most 10 per sequence so that one drive cannot crowd out the rest
            per, top = {}, []
            for t in geo:
                q = POSES[t[1]]["seq"]
                if per.get(q, 0) < 10:
                    per[q] = per.get(q, 0) + 1; top.append(t)
                if len(top) == 80:
                    break
            with ThreadPoolExecutor(8) as ex:
                masks = list(ex.map(lambda t: classmask(t[1]), top))
            scored = []
            for (sc, iid, g), m in zip(top, masks):
                if m is None:
                    continue
                vis = with_mask(g, m)
                winter = datetime.datetime.fromtimestamp(POSES[iid]["t"] / 1000, datetime.UTC).month
                scored.append((vis * min(g["ppm"], 60.0) ** 0.8 * g["cos"] ** 0.5, vis, iid, g))
            scored.sort(key=lambda t: -t[0])
            if not scored or scored[0][1] < 0.08:
                cands.append({"fi": fi, "rank": 0.0, "list": []})
                continue
            pick, seqs = [], set()
            for t in scored:
                if POSES[t[2]]["seq"] not in seqs and t[1] > 0.12:
                    pick.append(t); seqs.add(POSES[t[2]]["seq"])
                if len(pick) == 5:
                    break
            cands.append({"fi": fi, "rank": max(t[1] for t in pick) * area(fc), "list": pick, "nvis": sum(t[1] > 0.3 for t in scored)})
        order = [c for c in sorted(cands, key=lambda c: -c["rank"]) if c["list"]]
        chosen = order[:1]
        for c in order[1:]:
            if float(fcs[c["fi"]]["n"] @ fcs[chosen[0]["fi"]]["n"]) < 0.8:
                chosen.append(c); break
        entry = {"facades": [], "n_facades": len(fcs)}
        for slot, c in zip(("front", "side"), chosen):
            fc = fcs[c["fi"]]
            pts3 = house_points(b)
            refined = []
            for sc, vis, iid, g in c["list"]:
                p2, info = refine(POSES[iid], classmask(iid), scene, pts3)
                s, z = samples(fc, 0.4)
                g2 = geometric(fc, h["id"], p2, to3d(fc, s, z, 0.05))
                if g2 is None:
                    continue
                vis2 = with_mask(g2, classmask(iid))
                refined.append((vis2 * min(g2["ppm"], 60.0) ** 0.8 * g2["cos"] ** 0.5 * (0.3 + info["roi_iou_after"]), vis2, iid, p2, g2, info))
            if not refined:
                continue
            # independent check: does another drive see the same facade picture at the same place?
            chk = [check_image(fc, t[3], classmask(t[2]), np.asarray(load_photo(t[2]), float)) for t in refined]
            agree = [[] for _ in refined]
            pairs = []
            for i in range(len(refined)):
                for j in range(i + 1, len(refined)):
                    off, cc = shift_between(chk[i], chk[j])
                    if cc < 0:
                        continue
                    pairs.append((round(off, 2), round(cc, 2)))
                    if cc >= 0.22 and off <= 0.7:
                        agree[i].append((j, off, cc)); agree[j].append((i, off, cc))
            order2 = sorted(range(len(refined)), key=lambda i: (-min(len(agree[i]), 2), -refined[i][0]))
            support = {refined[i][2]: agree[i] for i in range(len(refined))}
            refined = [refined[i] for i in order2]
            tag = f"{h['name']}_{slot}"
            used = []
            for rank, (sc, vis, iid, p2, g2, info) in enumerate(refined[:2]):
                img = np.asarray(load_photo(iid), float)
                mask = classmask(iid)
                rgb, cls, ins_n, ins = rectify(fc, h["id"], p2, iid, mask, img)
                road = img[::8, ::8][small_mask(mask, img[::8, ::8].shape[1], img[::8, ::8].shape[0]) == ROAD]
                suffix = tag if rank == 0 else tag + "_2nd"
                Image.fromarray(rgb).save(f"{CUT}/{suffix}.png")
                Image.fromarray(cls).save(f"{CUT}/{suffix}_cls.png")
                Image.fromarray((ins * 255).astype(np.uint8)).save(f"{CUT}/{suffix}_ins.png")
                gs, gz = samples(fc, 0.5)
                cam = view_camera(p2, np.vstack([to3d(fc, gs, gz), to3d(fc, [0, fc["width"]], [fc["ground"], fc["ground"]])]))
                view_picture(p2, img, cam).save(f"{CUT}/{suffix}_view.jpg", quality=92)
                lod2 = lod2_attributes(h["id"])
                meta = {"photo": iid, "creator": creator(iid), "date": str(datetime.datetime.fromtimestamp(p2["t"] / 1000, datetime.UTC))[:16],
                        "seq": p2["seq"], "width_m": fc["width"], "ppm": PPM, "ground": fc["ground"], "zmax": fc["zmax"], "eave": lod2["eave"],
                        "inside_px": ins_n, "visible": vis, "dist": g2["dist"], "cos": g2["cos"], "src_ppm": g2["ppm"], "refine": info,
                        "road_rgb": np.median(road, 0).tolist() if len(road) > 50 else None, "window_iou": p2["iou"], "cam": cam,
                        "n": fc["n"].tolist(), "u": fc["u"].tolist(), "o": fc["o"].tolist(), "facade_index": c["fi"],
                        "pose": {"C": p2["C"].tolist(), "R": p2["R"].tolist(), "f": p2["f"], "k1": p2["k1"], "k2": p2["k2"], "w": p2["w"], "h": p2["h"]}}
                json.dump(meta, open(f"{CUT}/{suffix}.json", "w"))
                used.append({"drives_agreeing": len(support[iid]), "offset_m": round(float(np.median([a[1] for a in support[iid]])), 2) if support[iid] else None,
                             "corr": round(float(np.median([a[2] for a in support[iid]])), 2) if support[iid] else None,
                             "tag": suffix, "visible": round(vis, 2), "dist": round(g2["dist"], 1), "cos": round(g2["cos"], 2),
                             "src_ppm": round(g2["ppm"], 1), "date": meta["date"], "creator": meta["creator"], "refine": info, "seq": p2["seq"][:6]})
            entry["facades"].append({"slot": slot, "facade_index": c["fi"], "width": round(fc["width"], 1), "n": np.round(fc["n"], 2).tolist(),
                                     "photos_with_30pct": c.get("nvis", 0), "drives_compared": len(refined), "pairs": pairs, "used": used})
        result[h["name"]] = entry
        print(h["name"], json.dumps(entry), flush=True)
        json.dump(result, open(DATA + "/extract.json", "w"), indent=1)


if __name__ == "__main__":
    main()
