"""Per-building attributes and their validation. usage: python3 attributes.py [--sheet contact.jpg]
-> data/$ROAD_NAME/attributes.json and validation.json. Colours are linear RGB albedo.
ROAD_POOL=cache1:cache2 adds the observations of neighbouring sections: the same drives pass there, so their colour
gains and the common white balance rest on more houses."""
import collections, hashlib, itertools, json, math, os, pickle, random, sys

from PIL import Image, ImageDraw

from common import *

LUM = np.array([0.2126, 0.7152, 0.0722])
MIN_HOUSES = 8       # a section with fewer houses than this in the held-out test keeps the palette
MIN_SHARE = 0.5      # of the wall points that no plant or car covers, this share must be building in the mask
MAX_ERROR = 10.0     # accept a photo colour when its expected error (dE) is at most this
E0, E_WEIGHT, E_SPREAD, E_SHARED = -0.5, 9.4, 0.23, 7.5     # expected error, see estimate()
PALETTE_ERROR = 20.0    # typical error of a palette colour, confidence 0
MIN_PHOTOS = 3
TRIP_GAP = 30 * 60e3    # drives less than 30 minutes apart are one trip: same light, same camera, not independent
GARDEN = ("2463", "2465", "2723", "1313")     # LoD2 functions: garages, sheds, summer houses
ASPHALT = 0.12      # linear albedo the road in each photo is normalised to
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


def hue(l):
    """log RGB -> log green, log red/green, log blue/green: brightness varies far more between photos than hue."""
    return np.stack([l[..., 1], l[..., 0] - l[..., 1], l[..., 2] - l[..., 1]], -1)


def rgb_of(h):
    return np.maximum(np.exp(np.stack([h[..., 1] + h[..., 0], h[..., 0], h[..., 2] + h[..., 0]], -1)), 0.004)


def sunlight(t, side, lat=48.9, lon=9.45):
    """How directly the sun would hit a wall with this outward normal (0..1) at a time in ms UTC."""
    d = t / 864e5 - 10957.5
    g = math.radians(357.529 + 0.98560028 * d)
    q = math.radians(280.459 + 0.98564736 * d + 1.915 * math.sin(g) + 0.02 * math.sin(2 * g))
    e, la = math.radians(23.439), math.radians(lat)
    dec = math.asin(math.sin(e) * math.sin(q))
    ha = math.radians((18.697374558 + 24.06570982441908 * d) % 24 * 15 + lon) - math.atan2(math.cos(e) * math.sin(q), math.cos(q))
    up = math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(ha)
    if up <= 0:
        return 0.0
    east, north = -math.sin(ha) * math.cos(dec), math.sin(dec) * math.cos(la) - math.cos(dec) * math.cos(ha) * math.sin(la)
    return max(float(side[0] * east + side[1] * north) / max(float(np.linalg.norm(side)), 1e-6), 0.0)


def trips_of(obs):
    span = {}
    for o in obs:
        a = span.setdefault(o["seq"], [o["t"], o["t"]])
        a[0], a[1] = min(a[0], o["t"]), max(a[1], o["t"])
    out, k, end = {}, 0, None
    for s, (a, b) in sorted(span.items(), key=lambda x: x[1]):
        k += end is not None and a - end > TRIP_GAP
        end = b if end is None else max(end, b)
        out[s] = k
    return out


def per_drive(obs, norm):
    """house -> drive -> (hue channels, sunlight on the wall, photos, pixels); large walls in a photo count more"""
    d = collections.defaultdict(lambda: collections.defaultdict(list))
    for o in obs:
        d[o["house"]][o["seq"]].append((hue(np.log(np.maximum(norm(o), 0.004))), sunlight(o["t"], o["side"]), o["n"]))

    def mean(v):
        w = np.minimum([n for *_, n in v], 500) / 500
        return (np.array([c for c, _, _ in v]) * w[:, None]).sum(0) / w.sum(), float(w @ [x for _, x, _ in v] / w.sum()), \
            len(v), sum(n for *_, n in v)
    return {h: {s: mean(v) for s, v in q.items()} for h, q in d.items()}


def calibrate(P, trip, rounds=15):
    """Make the drives agree on the houses they share: photo colour = wall + gain of the trip + gain of the drive +
    sunlight on the wall * slope of the trip. Everything shrinks to a prior, hue more than brightness: with few
    shared houses a drive keeps the plain normalised colour."""
    K_TRIP, K_DRIVE, K_SUN = np.array([1, 4, 4.]), np.array([3, 10, 10.]), np.array([1, 10, 10.])
    SUN, CAP = np.array([0.7, 0, 0]), np.array([0.7, 0.25, 0.25])
    trip_gain, gain = (collections.defaultdict(lambda: np.zeros(3)) for _ in range(2))
    slope = collections.defaultdict(lambda: SUN)

    def middle(R, k):
        m = np.median(R, 0)
        for _ in range(3):
            m = m + np.clip(R - m, -CAP, CAP).mean(0)
        return m * len(R) / (len(R) + k)
    for _ in range(rounds):
        rest = collections.defaultdict(list)
        for q in P.values():
            by = collections.defaultdict(list)
            for s, (c, x, *_) in q.items():
                by[trip[s]].append(c - trip_gain[trip[s]] - gain[s] - slope[trip[s]] * x)
            if len(by) > 1:
                wall = np.median([np.mean(v, 0) for v in by.values()], 0)
                for s, (c, x, *_) in q.items():
                    rest[trip[s]].append((s, x, c - wall))
        for t, r in rest.items():
            names, X, R = np.array([s for s, _, _ in r]), np.array([x for _, x, _ in r])[:, None], np.array([c for *_, c in r])
            trip_gain[t] = middle(R - X * slope[t] - [gain[s] for s in names], K_TRIP)
            for s in set(names):
                m = names == s
                gain[s] = middle(R[m] - X[m] * slope[t] - trip_gain[t], K_DRIVE)
            y = R - trip_gain[t] - [gain[s] for s in names]
            for _ in range(3):
                e = np.clip(y - X * slope[t], -CAP, CAP) + X * slope[t]
                slope[t] = ((X * e).sum(0) + K_SUN * SUN) / ((X * X).sum() + K_SUN)
        mean = np.median([trip_gain[t] for t in rest], 0) if rest else 0
        for t in rest:
            trip_gain[t] = trip_gain[t] - mean
    shared = collections.Counter(s for r in rest.values() for s, _, _ in r)
    return trip_gain, gain, slope, shared


def corrected(P, trip, cal, own=1):
    """house -> drive -> (RGB without light and camera, weight, other houses this drive shares with other trips, photos)"""
    trip_gain, gain, slope, shared = cal
    return {h: {s: (rgb_of(c - trip_gain[trip[s]] - gain[s] - slope[trip[s]] * x),
                    1 / (1 / min(n, 6) + 150 / min(px, 3000) + 0.15), max(shared[s] - own, 0), n)
                for s, (c, x, n, px) in q.items()} for h, q in P.items()}


def level(raw, P, section):
    """Give every section the same typical wall brightness. Between town and open country the exposure and the road
    differ in ways no photo tells: without this, walls in the country came out brighter than white paint."""
    by = collections.defaultdict(list)
    for h, q in P.items():
        by[section[h]].append(math.log(np.median([v[0] @ LUM for v in q.values()])))
    middle = float(np.median([x for v in by.values() for x in v]))
    shift = {k: (middle - float(np.median(v))) * len(v) / (len(v) + 5) for k, v in by.items()}
    return {h: {s: (c + np.array([shift[section[h]], 0, 0]), *rest) for s, (c, *rest) in q.items()} for h, q in raw.items()}


def group_of(b):
    if not b["function"].startswith("31001"):
        return "structure"          # bridges, canopies, towers
    return "small" if b["function"][-4:] in GARDEN or area_of(b) < 60 else "main"


def final(c):
    return np.clip(c / np.maximum(c.max(-1, keepdims=True) / 0.85, 1.0), 0.02, 0.85)


def estimate(q, scale):
    """q: drive -> entry of corrected(). Returns (colour, expected error in dE). The error formula is fitted to
    held-out trips: few photos or pixels, drives that disagree, drives that share few houses with others."""
    rgb, w, shared, photos = (np.array(v) for v in zip(*q.values()))
    C = np.log(rgb * scale)
    col = np.exp((C * w[:, None]).sum(0) / w.sum())
    if photos.sum() < MIN_PHOTOS:
        return col, math.inf
    L = lab(final(np.exp(C))) - lab(final(col))
    spread = math.sqrt(float((w * (L * L).sum(1)).sum() / w.sum()))
    return col, E0 + E_WEIGHT / math.sqrt(w.sum()) + E_SPREAD * spread + E_SHARED / math.sqrt(
        float((w * np.minimum(shared, 30)).sum() / w.sum()) + 1)


def agreement(P, trip, scale=1.0):
    """Median colour distance of two drives on different trips: same house against two different houses (control)."""
    L = {h: {s: lab(final(v[0] * scale))[0] for s, v in q.items()} for h, q in P.items()}
    same = [np.linalg.norm(q[a] - q[b]) for q in L.values() for a, b in itertools.combinations(q, 2) if trip[a] != trip[b]]
    if len(L) < 2 or not same:    # too few houses seen from two drives to compare
        return 0.0, 0.0, 0
    rnd, hs, other = random.Random(3), sorted(L), []
    for _ in range(4000):
        a, b = rnd.sample(hs, 2)
        x, y = rnd.choice(sorted(L[a])), rnd.choice(sorted(L[b]))
        if x != y:
            other.append(np.linalg.norm(L[a][x] - L[b][y]))
    return float(np.median(same)), float(np.median(other)), len(same)


def held_out(P, trip, scale):
    """Colours from one or two trips against the other trips (three or more) of the same house. Every house is
    calibrated without itself. Returns kind of colour -> [(house, expected error, measured dE)]."""
    hs, folds = sorted(P), {}
    random.Random(4).shuffle(hs)
    for i in range(6):
        test = set(hs[i::6])
        cal = calibrate({h: q for h, q in P.items() if h not in test}, trip)
        folds.update(corrected({h: P[h] for h in test}, trip, cal, 0))
    rnd, got, walls = random.Random(7), collections.defaultdict(list), {}
    for h, q in sorted(folds.items()):
        trips = sorted({trip[s] for s in q})
        for m in (1, 2):
            picks = list(itertools.combinations(trips, m))
            rnd.shuffle(picks)
            for c in picks[:8] if len(trips) >= m + 3 else []:
                col, err = estimate({s: v for s, v in q.items() if trip[s] in c}, scale)
                ref, _ = estimate({s: v for s, v in q.items() if trip[s] not in c}, scale)
                d = de(final(col), final(ref))
                got["one_trip" if m == 1 else "two_trips"].append((h, err, d))
                if m == 1:
                    walls[h] = final(ref)
                    got["palette"].append((h, 0, de(rule_colour(h, False)[0], final(ref))))
    for _ in range(2000 if len(walls) > 1 else 0):
        a, b = rnd.sample(sorted(walls), 2)
        got["another_house"].append((a, 0, de(walls[a], walls[b])))
    return got


def summary(got, houses):
    """The held-out tests of these houses, counting colours that would be accepted."""
    out = {}
    for k, v in got.items():
        v = [(h, x, d) for h, x, d in v if h in houses]
        e = [d for _, x, d in v if x <= MAX_ERROR]
        if e:
            out[k] = {"median_dE": round(float(np.median(e)), 1), "p90_dE": round(float(np.percentile(e, 90)), 1),
                      "tests": len(e), "houses": len({h for h, x, _ in v if x <= MAX_ERROR}), "accepted": round(len(e) / len(v), 2)}
    return out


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
    """Exposure and white balance from all houses with a photo colour: lift the typical wall to a plausible albedo
    (median of the regional palette); overcast light makes the many white and grey walls blue, make them a warm white."""
    cols = np.array(list(got.values()))
    lift = 0.46 / float(np.median(cols @ LUM))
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
    pool, section_of = {}, {}
    for c in dict.fromkeys([CACHE] + [c for c in os.environ.get("ROAD_POOL", "").split(":") if c]):
        for o in pickle.load(open(c + "/observations.pkl", "rb"))["obs"]:
            if o["share"] >= MIN_SHARE:
                pool.setdefault((o["house"], o["photo"]), o)
                section_of.setdefault(o["house"], c)
    obs, mine = list(pool.values()), set(ids)
    trip = trips_of(obs)
    section = lambda P: {h: q for h, q in P.items() if h in mine}
    plain = lambda P: {h: {s: (rgb_of(v[0]),) for s, v in q.items()} for h, q in P.items()}
    scale_of = lambda P: 0.46 / float(np.median([np.median([v[0] @ LUM for v in q.values()]) for q in P.values()]))
    stats, tables = {}, {}
    for name, f in NORMS.items():
        P = tables[name] = per_drive(obs, f)
        same, other, n = agreement(section(plain(P)), trip, scale_of(plain(P)))
        stats[name] = {"same_house_dE": round(same, 1), "different_house_dE": round(other, 1), "pairs": n}
    best = "road_half"     # after the calibration below all of them agree equally well
    raw = tables[best]
    cal = calibrate(raw, trip)
    raw = level(raw, corrected(raw, trip, cal), section_of)
    P = corrected(raw, trip, cal)
    scale = scale_of(P)
    guess = {h: estimate(q, scale) for h, q in P.items()}
    good = {h: c for h, (c, e) in guess.items() if e <= MAX_ERROR}
    tests = held_out(raw, trip, scale)
    tests_here, tests = summary(tests, mine), summary(tests, set(P))
    one = tests_here.get("one_trip", {"houses": 0})
    checked = one["houses"] >= MIN_HOUSES and one["median_dE"] < tests_here["palette"]["median_dE"]
    if not checked:
        print("the colours of this section cannot be checked or are no better than the palette: it keeps the palette", one)
    got = {h: c for h, c in good.items() if h in mine and checked}
    white, lift = balance(good) if got else (np.ones(3), 1.0)
    roof, gain, roof_scale = roofs(D, ids)
    out, count = {}, collections.Counter()
    for h in ids:
        b = B[h]
        area, group = area_of(b), group_of(b)
        rz = np.vstack([p for k, p in b["surf"] if k == "R"] or [np.zeros((1, 3)) + b["zmax"]])[:, 2]
        eaves = max(float(rz.min()) - b["zmin"], 2.0)
        fn = b.get("function", "")
        garage = fn.endswith("_2463") or (area < 45 and b["zmax"] - b["zmin"] < 4.0)
        hall = fn.split("_")[-1].startswith("2") and area > 500
        storeys = 1 if garage else max(1, int(round(eaves / (4.0 if hall else 2.9))))
        if h in got:
            col, conf = final(got[h] * white * lift), float(np.clip(1 - guess[h][1] / PALETTE_ERROR, 0.0, 0.9))
            r, g, bl = col
            mat = "metal_panel" if hall else "brick" if (r > 2.0 * bl and r > 1.5 * g and col @ LUM < 0.3) else "plaster"
            source, drives = "photo", len({trip[s] for s in P[h]})
        else:
            col, mat = rule_colour(h, hall)
            col, conf, source, drives = np.array(col), 0.0, "rule", 0
        rc = roof.get(h)
        if rc is None:
            rc = np.array((0.28, 0.09, 0.05) if not hall else (0.18, 0.18, 0.18))
        count[source] += 1
        count[group, source, min(drives, 2)] += 1
        out[h] = {"wall_color": [round(float(v), 3) for v in col], "wall_confidence": round(conf, 2),
                  "roof_color": [round(float(v), 3) for v in rc], "storeys": storeys, "material": mat, "source": source,
                  "drives": drives}
    with open(os.path.join(OUT, "attributes.json"), "w") as f:
        f.write("{\n" + ",\n".join("%s: %s" % (json.dumps(k), json.dumps(v)) for k, v in out.items()) + "\n}\n")
    before = agreement(section(plain(raw)), trip, scale_of(plain(raw)))
    same, other, n = agreement({h: P[h] for h in got}, trip, scale)
    seen = [h for h in ids if h in P]
    groups = {}
    for g, label in (("main", "main_houses"), ("small", "garages_and_sheds"), ("structure", "other_structures")):
        member = [h for h in ids if group_of(B[h]) == g]
        photo = sum(h in got for h in member)
        groups[label] = {"buildings": len(member), "photo": photo, "one_trip_only": count[g, "photo", 1],
                         "share_photo": round(photo / max(len(member), 1), 3)}
        if g != "structure":
            lost = collections.Counter(
                ("mask shows no house" if O["reach"][h] == "observed" else O["reach"][h]) if h not in P else
                "expected error too high" if h not in good else "section cannot be checked" for h in member if h not in got)
            groups[label]["lost"] = dict(lost.most_common())
    conf = [out[h]["wall_confidence"] for h in got]
    v = {"before_drive_alignment": {"same_house_dE": round(before[0], 1), "different_house_dE": round(before[1], 1)},
         "white_balance_rgb": [round(float(x), 3) for x in white], "buildings": len(ids), "seen_by_segmentation": len(seen),
         "with_two_drives": sum(len({trip[s] for s in P[h]}) > 1 for h in seen),
         "accepted_photo_colour": count["photo"], "rule": count["rule"], "share_photo": round(count["photo"] / len(ids), 3),
         "groups": groups, "confidence_p10_50_90": [round(float(x), 2) for x in np.percentile(conf, [10, 50, 90])] if conf else None,
         "normalisation": best, "normalisations_tried": stats,
         "accepted_same_house_dE": round(same, 1), "accepted_different_house_dE": round(other, 1),
         "roof_from_aerial": len(roof), "roof_gain_rgb": [round(float(x), 3) for x in gain], "roof_scale": round(float(roof_scale), 2),
         "held_out_drive_dE": one.get("median_dE"), "held_out": tests_here, "held_out_all_sections": tests}
    c = np.array([out[h]["wall_color"] for h in got])
    if len(c):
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
    from walls import building_geometry, load_cameras, load_image, project
    B, route = D["buildings"], Route()
    rnd = random.Random(5)
    pick = rnd.sample(sorted(got), min(40, len(got)))
    enc = lambda c: tuple(int(255 * (1.055 * max(x, 0.0031308) ** (1 / 2.4) - 0.055)) for x in c)
    cams = load_cameras(json.load(open(CACHE + "/ground.json")))
    img = Image.new("RGB", (5 * 400, 8 * 220), "white")
    d = ImageDraw.Draw(img)
    for n, h in enumerate(pick):
        x, y = n % 5 * 400, n // 5 * 220
        cand = sorted((o for o in O["obs"] if o["house"] == h), key=lambda o: -o["n"])
        p = cams[cand[0]["photo"]]
        im = load_image(cand[0]["photo"])
        if im is None:
            continue
        # outline the house in the photo with the fitted pose
        ch = route.nearest(p["C"][:2])[4][0]
        T = O["fits"][(p["seq"], int(ch // 200))][0]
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
