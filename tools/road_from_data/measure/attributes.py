"""Per-building attributes and their validation. usage: python3 attributes.py [--sheet contact.jpg]
-> data/b14_sulzbach/attributes.json and validation.json. Colours are linear RGB albedo."""
import collections, hashlib, itertools, json, os, pickle, random, sys

from PIL import Image, ImageDraw

from common import *

LUM = np.array([0.2126, 0.7152, 0.0722])
MIN_HOUSES = 8       # fewer houses with a photo colour than this: use none of them
ASPHALT = 0.12      # linear albedo the road in each photo is normalised to
MAX_DE = 12.0       # drives farther than this from the common colour do not agree
PALETTE = [  # weight, linear RGB, material: common facade colours in the region
    (38, (0.66, 0.63, 0.56), "plaster"), (15, (0.75, 0.74, 0.70), "plaster"), (14, (0.55, 0.45, 0.31), "plaster"),
    (10, (0.42, 0.42, 0.41), "plaster"), (9, (0.66, 0.53, 0.25), "plaster"), (6, (0.48, 0.24, 0.16), "plaster"),
    (4, (0.38, 0.47, 0.55), "plaster"), (2, (0.40, 0.47, 0.33), "plaster"), (2, (0.28, 0.11, 0.07), "brick")]


def lab(rgb):
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    t = np.atleast_2d(rgb) @ m.T / [0.9505, 1.0, 1.089]
    f = np.where(t > 0.008856, np.cbrt(t), 7.787 * t + 16 / 116)
    return np.stack([116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])], 1)


def de(a, b):
    return float(np.linalg.norm(lab(a) - lab(b)))


# ways to remove exposure and light colour of a photo; the one where drives agree best is used
def norm_raw(o):
    return o["wall"]


def norm_road(o):
    gain = ASPHALT / max(float(o["road"] @ LUM), 0.02)
    white = (float(o["road"] @ LUM) / np.maximum(o["road"], 1e-3)) ** 0.7
    return o["wall"] * gain * white


def norm_road_half(o):
    """Only half of the road brightness: sunlit or shaded road says little about the wall."""
    gain = (ASPHALT / max(float(o["road"] @ LUM), 0.02)) ** 0.5 * 1.25
    white = (float(o["road"] @ LUM) / np.maximum(o["road"], 1e-3)) ** 0.5
    return o["wall"] * gain * white


def norm_sky(o):
    if o["sky"] is None:
        return norm_road_half(o)
    gain = (0.6 / max(float(o["sky"] @ LUM), 0.05)) ** 0.5
    white = (float(o["road"] @ LUM) / np.maximum(o["road"], 1e-3)) ** 0.5
    return o["wall"] * gain * white


NORMS = {"none": norm_raw, "road": norm_road, "road_half": norm_road_half, "sky": norm_sky}


def gmean(v):
    return np.exp(np.median(np.log(np.maximum(v, 0.004)), 0))


def per_drive(obs, norm):
    d = collections.defaultdict(lambda: collections.defaultdict(list))
    for o in obs:
        d[o["house"]][o["seq"]].append(norm(o))
    return {h: {s: (gmean(np.array(v)), len(v)) for s, v in q.items()} for h, q in d.items()}


def align_drives(P, rounds=8):
    """One colour gain per whole drive, so that drives agree on the houses they share (exposure, light, camera)."""
    gain = collections.defaultdict(lambda: np.zeros(3))
    for _ in range(rounds):
        res = collections.defaultdict(list)
        for q in P.values():
            if len(q) < 2:
                continue
            house = np.median([np.log(c) - gain[s] for s, (c, _) in q.items()], 0)
            for s, (c, _) in q.items():
                res[s].append(np.log(c) - house)
        for s, r in res.items():
            gain[s] = np.median(r, 0) * len(r) / (len(r) + 3.0)    # few shared houses: trust less
        mean = np.median([gain[s] for s in res], 0)
        for s in res:
            gain[s] = gain[s] - mean
    return {h: {s: (c * np.exp(-gain[s]), n) for s, (c, n) in q.items()} for h, q in P.items()}


def agreement(P):
    """Median colour distance between two drives: same house against two different houses (control)."""
    same = [de(a[0], b[0]) for q in P.values() for a, b in itertools.combinations(q.values(), 2)]
    rnd = random.Random(3)
    hs = list(P)
    if len(hs) < 2 or not same:    # too few houses seen from two drives to compare
        return 0.0, 0.0, 0
    other = []
    for _ in range(4000):
        a, b = rnd.sample(hs, 2)
        x, y = rnd.choice(sorted(P[a])), rnd.choice(sorted(P[b]))
        if x != y:
            other.append(de(P[a][x][0], P[b][y][0]))
    return float(np.median(same)), float(np.median(other)), len(same)


def accept(q):
    """q: drive -> (colour, photos). Returns (colour, confidence, photos used) or None."""
    if len(q) < 2:
        return None
    cols = np.array([c for c, _ in q.values()])
    L = lab(cols)
    dist = np.linalg.norm(L[:, None] - L[None, :], axis=2)
    centre = int(np.argmin(np.median(dist, 1) + dist.mean(1) * 1e-3))
    close = dist[centre] <= MAX_DE * (1.6 if len(q) == 2 else 1.0)
    if close.sum() < 2 or close.sum() < 0.5 * len(q):
        return None
    ns = np.array([n for _, n in q.values()])
    if ns[close].sum() < 3:
        return None
    col = gmean(cols[close])
    spread = float(np.median(np.linalg.norm(L[close] - lab(col), axis=1)))
    conf = min(0.35 + 0.1 * (close.sum() - 2) + 0.35 * max(0, 1 - spread / MAX_DE) + 0.1 * close.mean(), 0.9)
    return col, float(conf), int(ns[close].sum())


def rule_colour(bid, industrial):
    r = int(hashlib.sha1(bid.encode()).hexdigest()[:8], 16)
    if industrial:
        opts = [((0.60, 0.61, 0.62), "metal_panel"), ((0.72, 0.72, 0.70), "metal_panel"), ((0.40, 0.41, 0.41), "concrete")]
        return opts[r % 3]
    x = r % 100
    for w, c, m in PALETTE:
        x -= w
        if x < 0:
            return c, m
    return PALETTE[0][1], PALETTE[0][2]


def area_of(b):
    a = 0.0
    for k, p in b["surf"]:
        if k == "G":
            x, y = p[:, 0] - p[0, 0], p[:, 1] - p[0, 1]
            a += abs((x * np.roll(y, -1) - y * np.roll(x, -1)).sum()) / 2
    return a


def unpink(c):
    """The aerial photo renders red-brown tiles mauve (blue as high as green). Move red-dominant colours to
    brick hues: blue below green by a part of the red excess, same luminance. A rule, not a measurement."""
    s = np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
    red = max(float(s[0] - s[1]), 0.0)
    y = float(c @ LUM)
    s = np.clip(s - [0.0, 0.15 * red, 0.55 * red], 0.02, 1.0)
    c = np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4)
    return np.clip(c * y / float(c @ LUM), 0.01, 0.8)


def roofs(D, ids):
    srgb = lambda a: np.where(a / 255.0 <= 0.04045, a / 255.0 / 12.92, ((a / 255.0 + 0.055) / 1.055) ** 2.4)
    road = D["road"].astype(float)
    lum = road @ LUM
    ref = np.median(road[(lum > np.percentile(lum, 30)) & (lum < np.percentile(lum, 70))], 0)
    gain = (ref @ LUM) / ref          # asphalt must come out neutral: removes the pink cast
    ref_lin = float(srgb(ref @ LUM))
    scale = min((ASPHALT * 1.5 / ref_lin), 1.0)
    out = {}
    for h in ids:
        px = D["roof"].get(h)
        if px is None or len(px) < 30:
            continue
        p = srgb(np.clip(px * gain, 0, 255))
        l = p @ LUM
        green = (p[:, 1] > p[:, 0] * 1.06) & (p[:, 1] > p[:, 2] * 1.06)   # overhanging trees
        if green.mean() < 0.6:
            p, l = p[~green], l[~green]
        a, b = np.percentile(l, [35, 95])
        out[h] = unpink(np.clip(np.median(p[(l >= a) & (l <= b)], 0) * scale, 0.01, 0.8))
    return out, gain, scale


def balance(got):
    """White balance and exposure factor from all houses with a photo colour."""
    # common exposure: lift the typical wall to a plausible albedo (median of the regional palette)
    med = float(np.median([r[0] @ LUM for r in got.values()]))
    lift = 0.46 / med
    # white balance: overcast light makes the many white and grey walls blue; make their median a warm white
    cols = np.array([r[0] for r in got.values()])
    L = lab(cols)
    pale = cols[(np.hypot(L[:, 1], L[:, 2]) < 18) & (L[:, 0] > np.median(L[:, 0]))]
    ref = np.median(pale / (pale @ LUM)[:, None], 0)
    warm = np.array([1.02, 1.0, 0.93])
    return warm / (warm @ LUM) / ref, lift


def main():
    D = pickle.load(open(CACHE + "/tiles.pkl", "rb"))
    O = pickle.load(open(CACHE + "/observations.pkl", "rb"))
    B = D["buildings"]
    ids = sorted((k for k, b in B.items() if b["dist"] <= 50), key=str)
    stats = {}
    for name, f in NORMS.items():
        same, other, n = agreement(per_drive(O["obs"], f))
        stats[name] = {"same_house_dE": round(same, 1), "different_house_dE": round(other, 1), "pairs": n}
        print(name, stats[name])
    best = max(stats, key=lambda k: stats[k]["different_house_dE"] / max(stats[k]["same_house_dE"], 0.1))
    P = per_drive(O["obs"], NORMS[best])
    before = agreement(P)
    P = align_drives(P)
    got = {h: r for h, r in ((h, accept(P[h])) for h in ids if h in P) if r}
    if len(got) < MIN_HOUSES:      # exposure and white balance below need a group of houses
        print("only", len(got), "houses with a photo colour: all walls follow the palette")
        got = {}
    white, lift = np.ones(3), 1.0
    if got:
        white, lift = balance(got)
    roof, gain, scale = roofs(D, ids)
    out, src = {}, collections.Counter()
    for h in ids:
        b = B[h]
        area = area_of(b)
        rz = np.vstack([p for k, p in b["surf"] if k == "R"] or [np.zeros((1, 3)) + b["zmax"]])[:, 2]
        eaves = max(float(rz.min()) - b["zmin"], 2.0)
        fn = b.get("function", "")
        garage = fn.endswith("_2463") or (area < 45 and b["zmax"] - b["zmin"] < 4.0)
        hall = fn.split("_")[-1].startswith("2") and area > 500
        storeys = 1 if garage else max(1, int(round(eaves / (4.0 if hall else 2.9))))
        if h in got:
            col, conf, _ = got[h]
            col = col * white * lift
            col = np.clip(col / max(col.max() / 0.85, 1.0), 0.02, 0.85)
            r, g, bl = col
            mat = "metal_panel" if hall else "brick" if (r > 2.0 * bl and r > 1.5 * g and col @ LUM < 0.3) else "plaster"
            source = "photo"
        else:
            col, mat = rule_colour(h, hall)
            col, conf, source = np.array(col), 0.0, "rule"
        rc = roof.get(h)
        if rc is None:
            rc = np.array((0.28, 0.09, 0.05) if not hall else (0.18, 0.18, 0.18))
        src[source] += 1
        out[h] = {"wall_color": [round(float(v), 3) for v in col], "wall_confidence": round(conf, 2),
                  "roof_color": [round(float(v), 3) for v in rc], "storeys": storeys, "material": mat, "source": source}
    with open(os.path.join(OUT, "attributes.json"), "w") as f:
        f.write("{\n" + ",\n".join("%s: %s" % (json.dumps(k), json.dumps(v)) for k, v in out.items()) + "\n}\n")
    acc = {h: P[h] for h in got}
    same, other, n = agreement(acc)
    seen = {o["house"] for o in O["obs"]}
    multi = [h for h in ids if h in P and len(P[h]) >= 2]
    v = {"before_drive_alignment": {"same_house_dE": round(before[0], 1), "different_house_dE": round(before[1], 1)},
         "white_balance_rgb": [round(float(x), 3) for x in white], "buildings": len(ids), "seen_by_segmentation": len(seen & set(ids)), "with_two_drives": len(multi),
         "accepted_photo_colour": src["photo"], "rule": src["rule"], "share_photo": round(src["photo"] / len(ids), 3),
         "normalisation": best, "normalisations_tried": stats,
         "accepted_same_house_dE": round(same, 1), "accepted_different_house_dE": round(other, 1),
         "roof_from_aerial": len(roof), "roof_gain_rgb": [round(float(x), 3) for x in gain], "roof_scale": round(float(scale), 2)}
    # held-out test: the colour from all drives but one against that one drive
    held = []
    for h, q in P.items():
        if len(q) < 3:
            continue
        for s in q:
            r = accept({k: v_ for k, v_ in q.items() if k != s})
            if r:
                held.append(de(r[0], q[s][0]))
    v["held_out_drive_dE"] = round(float(np.median(held)), 1) if held else None
    c = np.array([out[h]["wall_color"] for h in ids if out[h]["source"] == "photo"])
    if not len(c):
        json.dump(v, open(os.path.join(OUT, "validation.json"), "w"), indent=1)
        print(json.dumps(v, indent=1))
        return
    L = lab(c)
    chroma = np.hypot(L[:, 1], L[:, 2])
    v["photo_palette"] = {"lightness_p10_50_90": [round(float(x)) for x in np.percentile(L[:, 0], [10, 50, 90])],
                          "chroma_p50_p90": [round(float(x), 1) for x in np.percentile(chroma, [50, 90])],
                          "share_chroma_over_35": round(float((chroma > 35).mean()), 3),
                          "share_green_or_violet": round(float((((L[:, 1] < -12) | ((L[:, 1] > 8) & (L[:, 2] < -8)))).mean()), 3)}
    json.dump(v, open(os.path.join(OUT, "validation.json"), "w"), indent=1)
    print(json.dumps(v, indent=1))
    if "--sheet" in sys.argv:
        sheet(sys.argv[sys.argv.index("--sheet") + 1], D, O, out, got)


def sheet(path, D, O, out, got):
    """Plausibility check: per house the best photo crop beside the wall and roof colour (keep out of the repository)."""
    from walls import building_geometry, project, load_image
    from photos import load_photos
    from sfm import rodrigues
    B, route = D["buildings"], Route()
    rnd = random.Random(5)
    pick = rnd.sample(sorted(got), min(40, len(got)))
    enc = lambda c: tuple(int(255 * (1.055 * max(x, 0.0031308) ** (1 / 2.4) - 0.055)) for x in c)
    seqs = {i["id"]: i for i in load_photos()}
    img = Image.new("RGB", (5 * 400, 8 * 220), "white")
    d = ImageDraw.Draw(img)
    for n, h in enumerate(pick):
        x, y = n % 5 * 400, n // 5 * 220
        cand = sorted((o for o in O["obs"] if o["house"] == h), key=lambda o: -o["n"])
        ph = seqs[cand[0]["photo"]]
        im = load_image(cand[0]["photo"])
        if im is None:
            continue
        # outline the house in the photo with the fitted pose
        cx, cy = utm32(ph["computed_geometry"]["coordinates"][1], ph["computed_geometry"]["coordinates"][0])
        p = {"C": np.array([float(cx), float(cy), D["ground"][ph["id"]] + 1.7]), "R": rodrigues(ph["computed_rotation"]),
             "cam": ph["camera_parameters"]}
        ch = route.nearest(p["C"][:2])[4][0]
        T = O["fits"][(ph["sequence"], int(ch // 200))][0]
        w, hh = im.size
        P = np.vstack([wl["P"] for wl in building_geometry(B[h])[1] if (p["C"][:2] - wl["P"][0, :2]) @ wl["n"] > 0])
        u, v, ok = project(p, T, P, w, hh)
        if ok.sum() > 5:
            u, v = u[ok], v[ok]
            cu, cv = (u.min() + u.max()) // 2, (v.min() + v.max()) // 2
            side = max(u.max() - u.min(), (v.max() - v.min()) * 1.4, 120) * 0.75
            crop = im.crop((int(cu - side), int(cv - side / 1.4), int(cu + side), int(cv + side / 1.4)))
            dd = ImageDraw.Draw(crop)
            s = [int(cu - side), int(cv - side / 1.4)]
            for a, b_ in zip(u[::6], v[::6]):
                dd.point((int(a - s[0]), int(b_ - s[1])), fill=(255, 0, 255))
            img.paste(crop.resize((280, 200)), (x, y))
        d.rectangle([x + 284, y, x + 396, y + 130], fill=enc(out[h]["wall_color"]))
        d.rectangle([x + 284, y + 134, x + 396, y + 200], fill=enc(out[h]["roof_color"]))
        d.text((x + 4, y + 202), "%d %s conf %.2f" % (n, h[-8:], out[h]["wall_confidence"]), fill="black")
    img.save(path, quality=88)


if __name__ == "__main__":
    main()
