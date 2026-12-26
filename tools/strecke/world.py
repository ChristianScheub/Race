"""Ground, road, pavement, walls, vegetation and street furniture generated from the geodata."""
import math
import numpy as np
from PIL import Image, ImageDraw
from meshlib import Mesh, g

WALK = 1.9  # pavement width
KERB = 0.11


class Road:
    def __init__(self, lines, dgm, bbox, half):
        self.half = half
        self.lines = []
        for l in lines:
            seg = np.linalg.norm(np.diff(l, axis=0), axis=1)
            s = np.concatenate([[0], np.cumsum(seg)])
            t = np.arange(0, s[-1], 1.0)
            p = np.stack([np.interp(t, s, l[:, 0]), np.interp(t, s, l[:, 1])], 1)
            keep = (p[:, 0] > bbox[0]) & (p[:, 0] < bbox[2]) & (p[:, 1] > bbox[1]) & (p[:, 1] < bbox[3])
            p = p[keep]
            if len(p) < 3:
                continue
            z = dgm(p[:, 0], p[:, 1])
            k = np.ones(15) / 15
            z = np.convolve(np.pad(z, 7, mode="edge"), k, "valid")
            d = np.gradient(p, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]
            self.lines.append((p, z, d, np.stack([d[:, 1], -d[:, 0]], 1)))  # p, z, direction, right normal
        assert self.lines, "no road inside the area"
        self.p = np.vstack([l[0] for l in self.lines]); self.z = np.concatenate([l[1] for l in self.lines])
        self.dir = np.vstack([l[2] for l in self.lines])

    def nearest(self, pts):
        pts = np.atleast_2d(pts)
        idx = np.empty(len(pts), int); dist = np.empty(len(pts))
        for i in range(0, len(pts), 2000):
            d = np.linalg.norm(pts[i:i + 2000, None] - self.p[None], axis=2)
            idx[i:i + 2000] = d.argmin(1); dist[i:i + 2000] = d.min(1)
        return dist, idx


def footprint_mask(buildings, bbox, grow):
    w, h = int(bbox[2] - bbox[0]), int(bbox[3] - bbox[1])
    im = Image.new("1", (w, h)); d = ImageDraw.Draw(im)
    for b in buildings:
        for k, p in b["surf"]:
            if k == "G" and len(p) >= 3:
                q = [(x - bbox[0], bbox[3] - y) for x, y in p[:, :2]]
                d.polygon(q, fill=1)
                if grow:
                    d.line(q + [q[0]], fill=1, width=int(2 * grow))
    return np.array(im)


def classify(dop_rgb):
    """0 grass, 1 paved, 2 soil from aerial pixel colour."""
    r, gr, b = (dop_rgb[..., i].astype(float) for i in range(3))
    green = (2 * gr - r - b > 10) & (gr >= b)
    soil = ~green & (r - b > 28) & (r < 190)
    return np.where(green, 0, np.where(soil, 2, 1))


def ground(m, road, dgm, dop, centre, detail_r, far_r, walk_sides):
    cx, cy = centre
    # ---- detail ground with splat weights
    step = 0.4
    n = int(2 * detail_r / step)
    xs = cx - detail_r + np.arange(n + 1) * step
    ys = cy - detail_r + np.arange(n + 1) * step
    X, Y = np.meshgrid(xs, ys)
    Z = dgm(X, Y)
    d, i = road.nearest(np.stack([X.ravel(), Y.ravel()], 1))
    d, i = d.reshape(X.shape), i.reshape(X.shape)
    side = ((X - road.p[i, 0]) * road.dir[i, 1] - (Y - road.p[i, 1]) * road.dir[i, 0]) > 0  # right of line direction
    walk = np.where(side, walk_sides[1][i], walk_sides[0][i])
    limit = road.half + np.where(walk, WALK, 0.0)
    under = d < limit + 0.15
    Z = np.where(under, np.minimum(Z, road.z[i]) - 0.08, Z)
    blend = np.clip((d - limit - 0.15) / 1.2, 0, 1)
    wall = dgm(X, Y) - road.z[i] > 0.6
    Z = np.where(under | wall, Z, road.z[i] + KERB * walk - 0.02 + (Z - road.z[i] - KERB * walk + 0.02) * blend)
    cls = classify(dop(X, Y))
    col = np.zeros(X.shape + (4,))
    for k in range(3):
        col[..., k] = cls == k
    col[..., 3] = 1
    for _ in range(2):
        col = (col * 2 + np.roll(col, 1, 0) + np.roll(col, -1, 0) + np.roll(col, 1, 1) + np.roll(col, -1, 1)) / 6
    P = g(np.stack([X, Y, Z], -1))
    N = np.stack([-np.gradient(Z, step, axis=1), np.ones_like(Z), np.gradient(Z, step, axis=0)], -1)
    N /= np.linalg.norm(N, axis=-1)[..., None]
    UV = np.stack([X, -Y], -1) - (cx, -cy)
    q = lambda a: np.stack([a[:-1, :-1], a[:-1, 1:], a[1:, 1:], a[:-1, :-1], a[1:, 1:], a[1:, :-1]], 2).reshape((-1, 3) + a.shape[2:])
    m.add("ground", q(P), q(N), q(UV), q(col))
    # ---- far ground draped with the aerial photo
    step = 5.0
    n = int(2 * far_r / step)
    xs = cx - far_r + np.arange(n + 1) * step
    ys = cy - far_r + np.arange(n + 1) * step
    X, Y = np.meshgrid(xs, ys)
    Z = dgm(X, Y) - 0.05
    d, i = road.nearest(np.stack([X.ravel(), Y.ravel()], 1))
    Z = np.where(d.reshape(X.shape) < road.half + 6, np.minimum(Z, road.z[i].reshape(X.shape) - 0.35), Z)
    inner = (np.abs(X - cx) < detail_r - step) & (np.abs(Y - cy) < detail_r - step)
    Z = np.where(inner, Z - 1.5, Z)
    P = g(np.stack([X, Y, Z], -1))
    UV = np.stack([(X - dop.x0) / (dop.x1 - dop.x0), (dop.y1 - Y) / (dop.y1 - dop.y0)], -1)
    m.add("aerial", q(P), (0, 1, 0), q(UV))


def pavement_sides(road, dop, buildings):
    """Per road station: is there a pavement on the left / right? (paved in the aerial photo or built-up)."""
    c = np.array([b["c"] for b in buildings]) if buildings else np.zeros((1, 2))
    out = []
    for sign in (-1, 1):
        normal = np.stack([road.dir[:, 1], -road.dir[:, 0]], 1) * sign
        a = road.p + normal * (road.half + 1.0)
        paved = classify(dop(a[:, 0], a[:, 1])) == 1
        built = (np.linalg.norm(c[None] - (road.p + normal * 14)[:, None], axis=2) < 16).any(1)
        v = (paved | built).astype(float)
        out.append(np.convolve(np.pad(v, 10, mode="edge"), np.ones(21) / 21, "valid") > 0.45)
    return out


def road_and_walks(m, road, dgm, walk_sides):
    offset = 0
    for p, z, d, right in road.lines:
        h = road.half
        for i in range(len(p) - 1):
            a, b = p[i], p[i + 1]
            pt = lambda q, n, o, zz: g([q[0] + n[0] * o, q[1] + n[1] * o, zz])
            za, zb = z[i] + 0.02, z[i + 1] + 0.02
            head = tuple((d[i] * (1, -1) + 1) / 2) + (0, 1)
            m.quad("road", [pt(a, right[i], -h, za), pt(a, right[i], h, za), pt(b, right[i + 1], h, zb),
                            pt(b, right[i + 1], -h, zb)], (0, 1, 0),
                   [(-h / 3, i / 3), (h / 3, i / 3), (h / 3, (i + 1) / 3), (-h / 3, (i + 1) / 3)], head)
            for k, sign in enumerate((-1, 1)):
                walk = walk_sides[k][offset + i]
                o0, o1 = sign * h, sign * (h + WALK)
                edge = a + right[i] * sign * (h + WALK + 0.3)
                top = za + (KERB if walk else 0)
                if walk:
                    # kerb stones, one per metre, with a narrow gutter joint
                    mid, t = (a + b) / 2 + right[i] * sign * (h + 0.07), d[i]
                    m.box("kerb", g([mid[0], mid[1], za + KERB / 2 - 0.01]), (t[0] * 0.49, 0, -t[1] * 0.49),
                          (0, KERB / 2 + 0.012, 0), (right[i][0] * 0.075, 0, -right[i][1] * 0.075))
                    m.quad("pavement", [pt(a, right[i], o0 + sign * 0.14, za + KERB), pt(a, right[i], o1, za + KERB),
                                        pt(b, right[i + 1], o1, zb + KERB), pt(b, right[i + 1], o0 + sign * 0.14, zb + KERB)],
                           (0, 1, 0))
                else:
                    edge = a + right[i] * sign * (h + 0.6)
                # retaining wall where the terrain behind is clearly higher than the street
                rise = float(dgm(edge[0], edge[1])) - z[i]
                if rise > 0.45:
                    wo = sign * (h + (WALK if walk else 0.5))
                    hgt = min(rise + 0.1, 1.8)
                    m.quad("retaining", [pt(a, right[i], wo, top), pt(b, right[i + 1], wo, zb + (KERB if walk else 0)),
                                         pt(b, right[i + 1], wo, zb + hgt), pt(a, right[i], wo, za + hgt)],
                           (-sign * right[i][0], 0, sign * right[i][1]))
                    m.quad("kerb", [pt(a, right[i], wo, za + hgt), pt(b, right[i + 1], wo, zb + hgt),
                                    pt(b, right[i + 1], wo + sign * 0.35, zb + hgt), pt(a, right[i], wo + sign * 0.35, za + hgt)],
                           (0, 1, 0))
        offset += len(p)


# ---------------------------------------------------------------- vegetation
def _cards(m, mat, rng, centre, radii, count, size, col=(1, 1, 1, 1), shell=0.45):
    """Leaf cards in an ellipsoid; normals point away from the middle so the crown shades as one body."""
    centre, radii = np.array(centre, float), np.array(radii, float)
    for _ in range(count):
        v = rng.normal(size=3); v /= np.linalg.norm(v)
        p = centre + v * radii * rng.random() ** shell
        a = rng.normal(size=3); a /= np.linalg.norm(a)
        b = np.cross(a, rng.normal(size=3)); b /= np.linalg.norm(b)
        s = size * rng.uniform(0.7, 1.3) / 2
        n = (p - centre) / radii + (0, 0.35, 0); n /= np.linalg.norm(n)
        light = 0.62 + 0.38 * min(np.linalg.norm((p - centre) / radii), 1) * (0.7 + 0.3 * max(n[1], 0))
        c = (col[0] * light, col[1] * light, col[2] * light, 1)
        quad = [p - a * s - b * s, p + a * s - b * s, p + a * s + b * s, p - a * s + b * s]
        m.quad(mat, quad, n, [(0, 0), (1, 0), (1, 1), (0, 1)], c)


def prototypes():
    """Unit plants: trees 10 m tall, hedge and bush 1 m, grass tuft 0.3 m."""
    out = {}
    for k in range(3):
        rng = np.random.default_rng(100 + k)
        for far in (False, True):
            m = Mesh()
            m.tube("bark", (0, 0, 0), (0, 4.2, 0), 0.24, 0.16, sides=5 if far else 10)
            cy, ry = 6.0, 4.0
            if far:
                _cards(m, "leaf%d" % (k % 2), rng, (0, cy, 0), (3.3, ry, 3.3), 36, 2.7, shell=0.3)
            else:
                lobes = [(0, cy + 0.4, 0, 2.5)]
                for j in range(10 + k):
                    a = j * 2.4 + rng.uniform(-0.4, 0.4)
                    h = 2.7 + 6.3 * ((j * 0.618 + 0.1 * k) % 1.0)
                    r = rng.uniform(1.6, 2.7) * (1 - 0.35 * abs(h - 5.6) / 3.4)
                    lobes.append((math.cos(a) * r, h, math.sin(a) * r, rng.uniform(0.95, 1.6)))
                    m.tube("bark", (0, rng.uniform(2.4, 4.2), 0), (math.cos(a) * r, h, math.sin(a) * r), 0.09, 0.02, sides=5)
                for x, y, z, r in lobes:
                    _cards(m, "leaf%d" % (k % 2), rng, (x, y, z), (r, r * 0.85, r), int(48 * r * r), 0.66, shell=0.4)
            out["tree%d%s" % (k, "_far" if far else "")] = m
    for far in (False, True):
        rng = np.random.default_rng(7)
        m = Mesh()
        m.tube("bark", (0, 0, 0), (0, 9.0, 0), 0.2, 0.03, sides=6)
        for j in range(30 if far else 330):
            h = 1.0 + 8.8 * (j / (30 if far else 330))
            r = 2.3 * (1 - (h - 1.0) / 9.2) + 0.25
            a = rng.uniform(0, 2 * math.pi)
            u = np.array([math.cos(a), 0, math.sin(a)])
            s = np.array([-u[2], 0, u[0]])
            w = r * (1.0 if far else 0.45)
            base, tip = np.array([0, h + r * 0.18, 0]), u * r + (0, h - r * 0.28, 0)
            quad = [base - s * w * 0.35, tip - s * w, tip + s * w, base + s * w * 0.35]
            m.quad("needles", quad, u * 0.6 + (0, 0.8, 0), [(0, 0), (1, 0), (1, 1), (0, 1)],
                   (0.85, 0.9, 0.85, 1) if j % 3 else (0.65, 0.72, 0.66, 1))
        out["conifer" + ("_far" if far else "")] = m
    rng = np.random.default_rng(3)
    m = Mesh(); _cards(m, "leaf0", rng, (0, 0.52, 0), (0.62, 0.52, 0.62), 70, 0.4, shell=0.25); out["bush"] = m
    m = Mesh(); _cards(m, "leaf0", rng, (0, 0.5, 0), (0.75, 0.5, 0.75), 14, 0.75, shell=0.3); out["bush_far"] = m
    m = Mesh()
    for _ in range(9):
        a = rng.uniform(0, math.pi)
        c = np.array([rng.uniform(-0.16, 0.16), 0, rng.uniform(-0.16, 0.16)])
        u = np.array([math.cos(a), 0, math.sin(a)]) * 0.13
        h = rng.uniform(0.6, 1.0) * 0.16
        m.quad("tuft", [c - u, c + u, c + u * 1.2 + (0, h, 0), c - u * 1.2 + (0, h, 0)], (0, 1, 0),
               [(0, 1), (1, 1), (1, 0), (0, 0)])
    out["tuft"] = m
    return out


def vegetation(road, dgm, dom, dop, buildings, bbox, centre, detail_r, far_r, walk_sides, seed=11):
    """Instances {proto: [[x,y,z, yaw, sx,sy,sz, r,g,b]]} from surface minus terrain height and aerial colour."""
    rng = np.random.default_rng(seed)
    inst = {}
    nd = dom.d - dgm.d
    rgb = dop.d[2::5, 2::5].astype(float)[: nd.shape[0], : nd.shape[1]]
    green = (2 * rgb[..., 1] - rgb[..., 0] - rgb[..., 2] > 6) & (rgb[..., 1] >= rgb[..., 2])
    mask = footprint_mask(buildings, bbox, 1.5)
    veg = green & ~mask & (nd > 0.5) & (nd < 40)
    yy, xx = np.mgrid[0:nd.shape[0], 0:nd.shape[1]]
    wx, wy = bbox[0] + xx + 0.5, bbox[3] - yy - 0.5
    near = (np.abs(wx - centre[0]) < far_r) & (np.abs(wy - centre[1]) < far_r)
    dist, idx = road.nearest(np.stack([wx[veg & near], wy[veg & near]], 1))
    rows, cols = np.nonzero(veg & near)
    clear = dist > road.half + 1.0
    rows, cols, dist = rows[clear], cols[clear], dist[clear]
    heights = nd[rows, cols]
    taken = np.zeros(nd.shape, bool)

    def put(name, x, y, sx, sy, col, z=None):
        z = float(dgm(x, y)) if z is None else z
        p = g([x, y, z])
        inst.setdefault(name, []).append([*p, rng.uniform(0, 6.28), sx, sy, sx, *col])

    def tint(r, c, base=1.0):
        k = rng.uniform(0.85, 1.15) * base
        warm = rng.random() < 0.12
        return (k * (1.35 if warm else 1.0), k * (1.12 if warm else 1.0), k * (0.75 if warm else 0.95))

    order = np.argsort(-heights)
    for j in order:  # tree tops, tallest first
        r, c, h = rows[j], cols[j], heights[j]
        if h < 3.0 or taken[r, c]:
            continue
        rad = float(np.clip(h * 0.3, 1.3, 4.2))
        ri = int(rad * 0.85) + 1
        taken[max(r - ri, 0):r + ri + 1, max(c - ri, 0):c + ri + 1] |= \
            (yy[max(r - ri, 0):r + ri + 1, max(c - ri, 0):c + ri + 1] - r) ** 2 + \
            (xx[max(r - ri, 0):r + ri + 1, max(c - ri, 0):c + ri + 1] - c) ** 2 <= (rad * 0.85) ** 2
        x, y = bbox[0] + c + 0.5, bbox[3] - r - 0.5
        far = math.hypot(x - centre[0], y - centre[1]) > detail_r
        dark = rgb[r, c, 1] < 70 and h > 6
        name = "conifer" if dark else "tree%d" % rng.integers(3)
        put(name + ("_far" if far else ""), x, y, rad / (2.3 if dark else 3.4) * rng.uniform(0.85, 1.15), h / 10.0,
            tint(r, c, 0.9 if dark else rng.uniform(0.75, 1.1)))
        if h > 5 and math.hypot(x - centre[0], y - centre[1]) < detail_r + 15:  # undergrowth the surface model cannot see
            for _ in range(2):
                ux, uy = x + rng.uniform(-rad, rad) * 0.7, y + rng.uniform(-rad, rad) * 0.7
                if road.nearest([[ux, uy]])[0][0] > road.half + WALK + 0.6 and not mask[int(bbox[3] - uy), int(ux - bbox[0])]:
                    put("bush" if not far else "bush_far", ux, uy, rng.uniform(1.0, 1.8), rng.uniform(0.9, 2.2), tint(r, c, 0.8))
    for j in order:  # hedges and shrubs: low green volume not covered by a tree
        r, c, h = rows[j], cols[j], heights[j]
        if h >= 3.0 or taken[r, c]:
            continue
        x, y = bbox[0] + c + 0.5, bbox[3] - r - 0.5
        far = math.hypot(x - centre[0], y - centre[1]) > detail_r
        if math.hypot(x - centre[0], y - centre[1]) > detail_r + 60 or (far and (r + c) % 3):
            continue  # beyond that low plants are only colour in the aerial backdrop
        for _ in range(1 if far else 2):
            put("bush_far" if far else "bush", x + rng.uniform(-0.3, 0.3), y + rng.uniform(-0.3, 0.3),
                rng.uniform(0.85, 1.15) * (1.5 if far else 1.0), float(h) * rng.uniform(0.85, 1.05), tint(r, c))
    # grass tufts where the aerial photo is green and nothing stands
    for radius, density in ((13.0, 22.0), (detail_r * 0.7, 3.0)):
        n = int(math.pi * radius ** 2 * density)
        a, rr = rng.uniform(0, 6.28, n), radius * np.sqrt(rng.random(n))
        x, y = centre[0] + rr * np.cos(a), centre[1] + rr * np.sin(a)
        col = dop(x, y)
        d, i = road.nearest(np.stack([x, y], 1))
        side = ((x - road.p[i, 0]) * road.dir[i, 1] - (y - road.p[i, 1]) * road.dir[i, 0]) > 0
        walk = np.where(side, walk_sides[1][i], walk_sides[0][i])
        ok = (classify(col) == 0) & (d > road.half + np.where(walk, WALK + 0.15, 0.1))
        bi = (x - bbox[0]).astype(int); bj = (bbox[3] - y).astype(int)
        ok &= ~mask[bj, bi]
        z = dgm(x, y)
        for k in np.nonzero(ok)[0]:
            tall = 1.0 + 0.8 * (d[k] < road.half + 3.0 and not walk[k])
            s = rng.uniform(0.7, 1.3)
            put("tuft", x[k], y[k], s, s * tall, tint(0, 0, 1.0), z=float(z[k]) - 0.01)
    return inst


# ---------------------------------------------------------------- street furniture from map features
def cluster_features(feats, centre, radius):
    """Map features are detections good to a few metres, often several per object: merge them.
    kind: (merge radius, detections needed)."""
    rules = {"lamp": (8.0, 1), "light": (10.0, 3), "pole": (10.0, 1), "sign": (8.0, 1)}
    groups = []
    works = [(x, y) for value, x, y in feats if "roadworks" in value]
    for value, x, y in feats:
        if value.startswith("warning--") and any(math.hypot(x - a, y - b) < 4 for a, b in works):
            continue  # stands with a roadworks sign: temporary as well
        if math.hypot(x - centre[0], y - centre[1]) > radius or "roadworks" in value:  # temporary signs
            continue
        if value.startswith(("regulatory--", "warning--", "information--")):
            kind, sub = "sign", value
        elif value.startswith("object--traffic-light") and "pedestrians" not in value:
            kind, sub = "light", ""
        elif value == "object--street-light":
            kind, sub = "lamp", ""
        elif value == "object--support--utility-pole":
            kind, sub = "pole", ""
        else:
            continue
        for gr in groups:
            if gr[0] == kind and gr[1] == sub and math.hypot(x - np.mean(gr[2]), y - np.mean(gr[3])) < rules[kind][0]:
                gr[2].append(x); gr[3].append(y)
                break
        else:
            groups.append([kind, sub, [x], [y]])
    out = []
    order = {"lamp": 0, "light": 1, "sign": 2, "pole": 3}
    for kind, sub, xs, ys in sorted(groups, key=lambda g_: (order[g_[0]], -len(g_[2]))):
        x, y = float(np.median(xs)), float(np.median(ys))
        if len(xs) >= rules[kind][1] and all(math.hypot(x - a, y - b) > 5.0 for _, _, a, b in out):
            out.append((kind, sub, x, y))
    return out


def furniture(m, feats, road, dgm, centre, radius, walk_sides):
    used = []
    for kind, value, x, y in cluster_features(feats, centre, radius):
        sign, light, lamp, pole = (kind == k for k in ("sign", "light", "lamp", "pole"))
        d, i = road.nearest([[x, y]])
        d, i = float(d[0]), int(i[0])
        away = np.array([x, y]) - road.p[i]
        away = away / (np.linalg.norm(away) + 1e-9)
        right = ((x - road.p[i, 0]) * road.dir[i, 1] - (y - road.p[i, 1]) * road.dir[i, 0]) > 0
        back = road.half + (WALK - 0.15 if walk_sides[int(right)][i] else 0.7)
        if d < back:  # never on the road; with a pavement, at its back edge
            x, y = road.p[i] + away * back
        used.append((x, y, kind))
        z = float(dgm(x, y))
        base = g([x, y, z])
        to_road = np.array([-away[0], 0, away[1]])
        t = np.array([road.dir[i, 0], 0, -road.dir[i, 1]])
        if lamp:
            top = base + (0, 6.8, 0)
            m.tube("zinc", base, top, 0.1, 0.065, sides=10)
            end = top + to_road * 1.5 + (0, 0.35, 0)
            m.tube("zinc", top, end, 0.05)
            m.box("metal", end + to_road * 0.28, to_road * 0.34, (0, 0.07, 0), np.cross(to_road, (0, 1, 0)) * 0.16)
        elif light:
            top = base + (0, 3.6, 0)
            m.tube("metal", base, top, 0.065)
            face = -t if np.dot(to_road, np.cross(t, (0, 1, 0))) < 0 else t
            s = np.cross(face, (0, 1, 0))
            m.box("black", top + (0, 0.45, 0), s * 0.17, (0, 0.47, 0), face * 0.14)
            for k, c in enumerate(("lamp_red", "lamp_off", "lamp_off")):
                m.tube(c, top + (0, 0.75 - k * 0.3, 0) + face * 0.14, top + (0, 0.75 - k * 0.3, 0) + face * 0.19, 0.1, 0.1, sides=12)
        elif pole:
            m.tube("bark", base, base + (0, 7.5, 0), 0.13, 0.1)
        else:
            top = base + (0, 2.25, 0)
            m.tube("zinc", base, top + (0, 0.6, 0), 0.035)
            face = t if np.dot(to_road, np.cross(t, (0, 1, 0))) > 0 else -t
            s = np.cross(face, (0, 1, 0))
            c = top + (0, 0.3, 0) + face * 0.05

            def disc(mat, sides, r, push, turn=0.0):
                a = np.linspace(0, 2 * math.pi, sides + 1) + turn
                for k in range(sides):
                    m.tri(mat, [c + face * push, c + face * push + (s * math.cos(a[k]) + np.array([0, math.sin(a[k]), 0])) * r,
                                c + face * push + (s * math.cos(a[k+1]) + np.array([0, math.sin(a[k+1]), 0])) * r], face)

            if value.startswith("warning--"):
                disc("sign_red", 3, 0.55, 0.0, math.pi / 2); disc("sign_white", 3, 0.4, 0.004, math.pi / 2)
            elif value.startswith("information--"):
                disc("sign_white", 4, 0.48, 0.0, math.pi / 4); disc("sign_blue", 4, 0.43, 0.004, math.pi / 4)
            elif any(k in value for k in ("maximum", "no-", "prohibit")):
                disc("sign_red", 24, 0.32, 0.0); disc("sign_white", 24, 0.25, 0.004)
            else:
                disc("sign_white", 24, 0.32, 0.0); disc("sign_blue", 24, 0.29, 0.004)
    return used
