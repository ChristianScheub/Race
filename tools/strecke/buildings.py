"""LoD2 building -> detailed mesh: recessed windows with frames and glass, door, shutters, plinth,
roof overhang with thickness, gutters, downpipes, chimney. No per-house code; everything comes from
the LoD2 shape, the attribute dict and a random generator seeded by the building id."""
import math, zlib
import numpy as np
from meshlib import g

WALL_PALETTE = ["#e8e2d4", "#efe9dc", "#d8cfbd", "#e3d3ae", "#cfd4d2", "#d9c2a7", "#f0ede6", "#c9b79a"]
SHUTTER_PALETTE = ["#5d6b4e", "#6b4a35", "#7a7466", "#41525e", "#8a3d32"]


def hexrgb(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)) + (1.0,)


def newell(p):
    q = np.roll(p, -1, 0)
    n = np.array([((p[:, 1] - q[:, 1]) * (p[:, 2] + q[:, 2])).sum(), ((p[:, 2] - q[:, 2]) * (p[:, 0] + q[:, 0])).sum(),
                  ((p[:, 0] - q[:, 0]) * (p[:, 1] + q[:, 1])).sum()])
    return n / (np.linalg.norm(n) + 1e-12)


def poly_area(q):
    return 0.5 * float(np.dot(q[:, 0], np.roll(q[:, 1], -1)) - np.dot(q[:, 1], np.roll(q[:, 0], -1)))


def ears(q):
    """Ear clipping of a simple 2D polygon, returns index triples."""
    idx = list(range(len(q)))
    sg = 1 if poly_area(q) > 0 else -1
    cr = lambda a, b, c: (q[b, 0]-q[a, 0])*(q[c, 1]-q[a, 1]) - (q[b, 1]-q[a, 1])*(q[c, 0]-q[a, 0])
    out = []
    while len(idx) > 3:
        for k in range(len(idx)):
            a, b, c = idx[k-1], idx[k], idx[(k+1) % len(idx)]
            if sg * cr(a, b, c) <= 1e-10:
                continue
            if any(sg*cr(a, b, m) >= 0 and sg*cr(b, c, m) >= 0 and sg*cr(c, a, m) >= 0 for m in idx if m not in (a, b, c)):
                continue
            out.append((a, b, c)); idx.pop(k); break
        else:
            idx.pop(0)
    if len(idx) == 3:
        out.append(tuple(idx))
    return out


def clip_rect(q, u0, u1, v0, v1):
    """Sutherland-Hodgman: any polygon against a rectangle."""
    for axis, val, keep in ((0, u0, 1), (0, u1, -1), (1, v0, 1), (1, v1, -1)):
        out = []
        for i in range(len(q)):
            a, b = q[i], q[(i + 1) % len(q)]
            ia, ib = (a[axis] - val) * keep >= 0, (b[axis] - val) * keep >= 0
            if ia:
                out.append(a)
            if ia != ib:
                out.append(a + (b - a) * ((val - a[axis]) / (b[axis] - a[axis])))
        q = out
        if len(q) < 3:
            return None
    return np.array(q)


def inside(q, pts):
    """Even-odd test of 2D points against polygon q."""
    res = np.zeros(len(pts), bool)
    for i in range(len(q)):
        a, b = q[i], q[(i + 1) % len(q)]
        m = (a[1] > pts[:, 1]) != (b[1] > pts[:, 1])
        x = a[0] + (pts[:, 1] - a[1]) / (b[1] - a[1] + 1e-12) * (b[0] - a[0])
        res ^= m & (pts[:, 0] < x)
    return res


class Facade:
    """Local frame of one wall: u along the wall, v up, w outwards."""
    def __init__(self, p):
        n = newell(p); n[2] = 0; n /= np.linalg.norm(n)
        self.n = n
        self.t = np.array([-n[1], n[0], 0.0])
        s = (p - p[0]) @ self.t
        self.o = p[0] + self.t * s.min()
        self.o[2] = p[:, 2].min()
        self.q = np.stack([(p - self.o) @ self.t, p[:, 2] - self.o[2]], 1)
        self.width = float(self.q[:, 0].max())

    def pt(self, u, v, w=0.0):
        return g(self.o + self.t * u + np.array([0, 0, v]) + self.n * w)

    def dirs(self):
        t = np.array([self.t[0], 0, -self.t[1]]); n = np.array([self.n[0], 0, -self.n[1]])
        return t, np.array([0, 1.0, 0]), n

    def rect(self, m, mat, u0, u1, v0, v1, w, col=(1, 1, 1, 1), uv01=False):
        _, _, n = self.dirs()
        uv = [(0, 1), (1, 1), (1, 0), (0, 0)] if uv01 else [(u0, -v0), (u1, -v0), (u1, -v1), (u0, -v1)]
        m.quad(mat, [self.pt(u0, v0, w), self.pt(u1, v0, w), self.pt(u1, v1, w), self.pt(u0, v1, w)], n, uv, col)

    def box(self, m, mat, u0, u1, v0, v1, w0, w1, col=(1, 1, 1, 1)):
        t, up, n = self.dirs()
        m.box(mat, self.pt((u0 + u1) / 2, (v0 + v1) / 2, (w0 + w1) / 2), t * (u1 - u0) / 2, up * (v1 - v0) / 2,
              n * (w1 - w0) / 2, col)


def wall_surfaces(b):
    out = []
    for k, p in b["surf"]:
        if k == "W" and len(p) >= 3 and abs(newell(p)[2]) < 0.3:
            f = Facade(p)
            if f.width > 0.3 and f.q[:, 1].max() > 0.5:
                out.append(f)
    return out


def house_info(b, ground):
    walls = [p for k, p in b["surf"] if k == "W"]
    roofs = [p for k, p in b["surf"] if k == "R"]
    eave = min((p[:, 2].min() for p in roofs), default=b["zmax"])
    pitch = max((math.degrees(math.acos(min(abs(newell(p)[2]), 1))) for p in roofs), default=0)
    return {"ground": ground, "eave": float(eave), "ridge": b["zmax"], "pitch": pitch,
            "storeys": max(1, int(round((eave - ground) / 2.8))), "walls": len(walls)}


def openings(f, info, rng, street, blocked):
    """Window/door rectangles (u0, u1, v0, v1, kind) in wall coordinates."""
    base = info["ground"] - f.o[2]
    floor_h = min(max((info["eave"] - info["ground"]) / info["storeys"], 2.4), 3.3)
    ww, wh = float(rng.uniform(0.95, 1.1)), float(rng.uniform(1.2, 1.4))
    step = float(rng.uniform(2.3, 2.9))
    n = int((f.width - 0.6) // step)
    if n < 1 and f.width > ww + 0.7:
        n = 1
    if n < 1:
        return []
    cols = [f.width / 2 + (i - (n - 1) / 2) * step for i in range(n)]
    door_col = int(rng.integers(0, n)) if street else -1
    out = []
    for floor in range(0, 6):
        v0 = base + floor * floor_h + 0.95
        for i, c in enumerate(cols):
            if floor == 0 and i == door_col:
                r = (c - 0.55, c + 0.55, base + 0.12, base + 2.27, "door")
            else:
                h = wh if floor < info["storeys"] else wh * 0.82
                w = ww if floor < info["storeys"] else ww * 0.8
                r = (c - w / 2, c + w / 2, v0, v0 + h, "window")
            grown = np.array([(u, v) for u in (r[0] - 0.3, r[1] + 0.3) for v in (r[2], r[3] + 0.3)])
            if r[2] < base or not inside(f.q, grown).all() or blocked((r[0] + r[1]) / 2, (r[2] + r[3]) / 2):
                continue
            out.append(r)
    top = float(f.q[:, 1].max())
    if top - (info["eave"] - f.o[2]) > 2.2:  # gable end: one small attic window under the apex
        u = float(f.q[f.q[:, 1] > top - 0.1, 0].mean())
        r = (u - 0.35, u + 0.35, top - 1.9, top - 1.05, "window")
        grown = np.array([(a, b) for a in (r[0] - 0.12, r[1] + 0.12) for b in (r[2] - 0.1, r[3] + 0.15)])
        if inside(f.q, grown).all() and not blocked(u, r[2]) and all(r[2] > o[3] + 0.2 or r[0] > o[1] or r[1] < o[0] for o in out):
            out.append(r)
    return out


def detailed_wall(m, f, info, attr, rng, street, blocked, wall_mat, col):
    holes = openings(f, info, rng, street, blocked)
    us = sorted({0.0, f.width, *[h[0] for h in holes], *[h[1] for h in holes]})
    vs = sorted({0.0, float(f.q[:, 1].max()), *[h[2] for h in holes], *[h[3] for h in holes]})
    t, up, n = f.dirs()
    for u0, u1 in zip(us, us[1:]):
        for v0, v1 in zip(vs, vs[1:]):
            if any(h[0] < (u0 + u1) / 2 < h[1] and h[2] < (v0 + v1) / 2 < h[3] for h in holes):
                continue
            c = clip_rect(list(f.q), u0, u1, v0, v1)
            if c is None:
                continue
            for tri in ears(c):
                q = c[list(tri)]
                m.tri(wall_mat, [f.pt(*p) for p in q], n, q * (1, -1), col)
    frame = hexrgb(attr["frame_color"])
    D = 0.17  # depth of the reveal
    for u0, u1, v0, v1, kind in holes:
        for a, b, nn in (((u0, v0), (u0, v1), t), ((u1, v1), (u1, v0), -t), ((u0, v1), (u1, v1), -up), ((u1, v0), (u0, v0), up)):
            m.quad(wall_mat, [f.pt(*a, 0), f.pt(*b, 0), f.pt(*b, -D), f.pt(*a, -D)], nn, col=col)
        if kind == "door":
            f.rect(m, "door", u0, u1, v0, v1, -D, hexrgb(attr["door_color"]))
            for k in range(3):  # panels
                y = v0 + 0.15 + k * 0.66
                f.box(m, "door", u0 + 0.17, u1 - 0.17, y, y + 0.5, -D, -D + 0.025, hexrgb(attr["door_color"]))
            f.rect(m, "glass", u0 + 0.3, u1 - 0.3, v1 - 0.55, v1 - 0.25, -D + 0.03, uv01=True)
            f.box(m, "metal", u1 - 0.2, u1 - 0.14, v0 + 1.0, v0 + 1.05, -D + 0.03, -D + 0.08)
            f.box(m, "stone", u0 - 0.2, u1 + 0.2, v0 - 0.3, v0, 0.0, 0.45)
            f.box(m, "zinc", u0 - 0.25, u1 + 0.25, v1 + 0.2, v1 + 0.27, 0.0, 0.7)
            continue
        f.rect(m, "glass", u0, u1, v0, v1, -D + 0.01, uv01=True)
        fw, c = 0.07, (u0 + u1) / 2
        for a, b, lo, hi in ((u0, u1, v0, v0 + fw), (u0, u1, v1 - fw, v1), (u0, u0 + fw, v0, v1), (u1 - fw, u1, v0, v1),
                             (c - 0.035, c + 0.035, v0, v1), (u0, u1, v1 - (v1 - v0) * 0.3, v1 - (v1 - v0) * 0.3 + 0.045)):
            f.box(m, "paint", a, b, lo, hi, -D + 0.012, -D + 0.075, frame)
        f.box(m, "stone", u0 - 0.08, u1 + 0.08, v0 - 0.09, v0, -D, 0.07)
        for a, b, lo, hi in ((u0 - 0.09, u1 + 0.09, v1, v1 + 0.1), (u0 - 0.09, u0, v0, v1), (u1, u1 + 0.09, v0, v1)):
            f.box(m, "paint", a, b, lo, hi, 0.0, 0.025, tuple(x * 0.93 for x in frame[:3]) + (1,))
        if attr["shutters"]:
            sw, sc = (u1 - u0) / 2, hexrgb(attr["shutter_color"])
            for a in (u0 - 0.11 - sw, u1 + 0.11):
                if a < 0.05 or a + sw > f.width - 0.05:
                    continue
                for lo, hi, x0, x1 in ((v0, v1, a, a + 0.07), (v0, v1, a + sw - 0.07, a + sw), (v0, v0 + 0.09, a, a + sw),
                                       (v1 - 0.09, v1, a, a + sw)):
                    f.box(m, "paint", x0, x1, lo, hi, 0.01, 0.055, sc)
                y = v0 + 0.1
                while y < v1 - 0.11:
                    f.box(m, "paint", a + 0.06, a + sw - 0.06, y, y + 0.055, 0.008, 0.036, sc)
                    y += 0.085
    # plinth, clipped to the wall polygon
    base = info["ground"] - f.o[2]
    c = clip_rect(list(f.q), 0, f.width, 0, max(base + 0.55, 0.3))
    if c is not None and base > -0.5:  # not on upper wall parts (gables, dormers)
        solid = [h for h in holes if h[4] == "door"]
        cuts = sorted({0.0, f.width, *[h[0] - 0.02 for h in solid], *[h[1] + 0.02 for h in solid]})
        for u0, u1 in zip(cuts, cuts[1:]):
            if not any(h[0] < (u0 + u1) / 2 < h[1] for h in solid):
                f.box(m, "plinth", u0, u1, c[:, 1].min(), c[:, 1].max(), 0.0, 0.035)
    return len(holes)


def plain_wall(m, f, info, rng, wall_mat, col):
    """Backdrop walls: flat polygon plus window quads."""
    _, _, n = f.dirs()
    for tri in ears(f.q):
        q = f.q[list(tri)]
        m.tri(wall_mat, [f.pt(*p) for p in q], n, q * (1, -1), col)
    for u0, u1, v0, v1, kind in openings(f, info, rng, False, lambda u, v: False):
        f.rect(m, "paint", u0 - 0.07, u1 + 0.07, v0 - 0.07, v1 + 0.07, 0.02, (0.85, 0.83, 0.8, 1))
        f.rect(m, "glass", u0, u1, v0, v1, 0.035, uv01=True)


def roof(m, b, info, attr, detail, wall_mat, col):
    polys = [p for k, p in b["surf"] if k == "R" and len(p) >= 3]
    edges = {}
    key = lambda a, c: tuple(sorted([tuple(np.round(a, 1)), tuple(np.round(c, 1))]))
    for p in polys:
        for i in range(len(p)):
            edges[key(p[i], p[(i + 1) % len(p)])] = edges.get(key(p[i], p[(i + 1) % len(p)]), 0) + 1
    roofcol = hexrgb(attr["roof_color"])
    eaves = []
    for p in polys:
        n = newell(p)
        if n[2] < 0:
            n = -n
        flat = n[2] > 0.97
        e1 = np.cross([0, 0, 1.0], n) if not flat else np.array([1.0, 0, 0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(n, e1)  # up the slope
        q = np.stack([(p - p[0]) @ e1, (p - p[0]) @ e2], 1)
        sg = 1 if poly_area(q) > 0 else -1
        lines, kinds = [], []
        for i in range(len(q)):
            a, c = q[i], q[(i + 1) % len(q)]
            d = c - a
            L = np.linalg.norm(d)
            if L < 1e-4:
                continue
            d /= L
            out = np.array([d[1], -d[0]]) * sg
            pa, pc = p[i], p[(i + 1) % len(p)]
            horizontal = abs(pa[2] - pc[2]) < 0.15
            if edges[key(pa, pc)] > 1:
                kind, off = "shared", 0.0
            elif horizontal and out[1] < -0.7:
                kind, off = "eave", 0.45
            else:
                kind, off = "verge", 0.28 if out[1] < 0.5 else 0.0
            lines.append((a + out * off, d)); kinds.append(kind)
        if len(lines) < 3:
            continue
        v = []
        for i in range(len(lines)):
            (a, d), (c, e) = lines[i - 1], lines[i]
            den = d[0] * e[1] - d[1] * e[0]
            x = c if abs(den) < 0.05 else a + d * (((c - a)[0] * e[1] - (c - a)[1] * e[0]) / den)
            v.append(x if np.linalg.norm(x - c) < 2.5 else c)
        v = np.array(v)
        world = p[0] + v[:, :1] * e1 + v[:, 1:] * e2
        top = g(world + n * 0.09)
        ng = g(p[0] + n) - g(p[0])
        mat = "flatroof" if flat else "roof"
        under = g(world - n * 0.06)
        for tri in ears(v):
            tri = list(tri)
            m.tri(mat, top[tri], ng, v[tri] * (1, -1), (0.45, 0.45, 0.45, 1) if flat else roofcol)
            m.tri("wood", under[tri], -ng)
        for i, kind in enumerate(kinds):
            j = (i + 1) % len(v)
            a, c = top[i], top[j]
            m.quad("paint", [under[i], under[j], c, a], np.cross(c - a, ng) * sg, col=(0.45, 0.36, 0.3, 1))
            if kind == "eave" and np.linalg.norm(c - a) > 0.8:
                eaves.append((world[i], world[j]))
    if not detail:
        return
    walls = wall_surfaces(b)
    piped = []
    for a, c in eaves:  # gutter along each eave, downpipe at one end
        t = (c - a) / np.linalg.norm(c - a)
        out = np.array([t[1], -t[0], 0]) 
        mid = (a + c) / 2
        if np.dot(out[:2], mid[:2] - b["c"]) < 0:
            out = -out
        ga, gc = a + out * 0.06 - (0, 0, 0.05), c + out * 0.06 - (0, 0, 0.05)
        m.tube("zinc", g(ga), g(gc), 0.075, sides=8)
        best = None
        for f in walls:
            if np.dot(f.n[:2], out[:2]) < 0.9:
                continue
            for u in (0.12, f.width - 0.12):
                base = f.o + f.t * u
                d = min(np.linalg.norm(base[:2] - a[:2]), np.linalg.norm(base[:2] - c[:2]))
                if d < 1.3 and (best is None or d < best[0]):
                    best = (d, base, f)
        if best and all(np.linalg.norm(best[1][:2] - x) > 3 for x in piped):
            _, base, f = best
            piped.append(base[:2])
            wp = base + f.n * 0.07
            z_top = ga[2] - 0.5
            end = a if np.linalg.norm(a[:2] - base[:2]) < np.linalg.norm(c[:2] - base[:2]) else c
            m.tube("zinc", g(end + out * 0.06 - (0, 0, 0.1)), g([wp[0], wp[1], z_top]), 0.05)
            m.tube("zinc", g([wp[0], wp[1], z_top]), g([wp[0], wp[1], info["ground"]]), 0.05)
    # chimneys near the ridge of pitched roofs
    if info["pitch"] > 20 and polys:
        rng = np.random.default_rng(zlib.crc32(b["id"].encode()) + 7)
        big = max(polys, key=lambda p: np.linalg.norm(np.cross(p[1] - p[0], p[2] - p[0])))
        high = big[big[:, 2] > big[:, 2].max() - 0.2]
        if len(high) >= 2:
            a, c = high[0], high[-1]
            for t in (rng.uniform(0.2, 0.35), rng.uniform(0.65, 0.8))[: 1 + int(rng.integers(0, 2))]:
                top = a + (c - a) * t
                inward = big.mean(0) - top; inward[2] = 0
                inward /= np.linalg.norm(inward) + 1e-9
                pos = top + inward * 0.55
                cc = g([pos[0], pos[1], top[2]])
                m.box("brick", cc, (0.27, 0, 0), (0, 0.75, 0), (0, 0, 0.27))
                m.box("stone", cc + (0, 0.8, 0), (0.34, 0, 0), (0, 0.05, 0), (0, 0, 0.34))
                m.tube("zinc", cc + (0, 0.85, 0), cc + (0, 1.15, 0), 0.09)


def attributes(b, info, roof_color, wall_color=None, override=None):
    """Attribute record from the program alone; `override` (e.g. from a classifier) wins."""
    rng = np.random.default_rng(zlib.crc32(b["id"].encode()))
    a = {"wall_color": wall_color or WALL_PALETTE[rng.integers(len(WALL_PALETTE))], "roof_color": roof_color,
         "shutter_color": SHUTTER_PALETTE[rng.integers(len(SHUTTER_PALETTE))], "frame_color": "#ecebe6",
         "door_color": ["#5a3a26", "#d8d6d0", "#37454f"][rng.integers(3)],
         # regional typology: steep gabled houses with two or more storeys are the old stock with shutters
         "shutters": bool(info["pitch"] >= 40 and info["storeys"] >= 2)}
    a.update({k: v for k, v in (override or {}).items() if v is not None})
    return a


def build(m, b, info, attr, detail, road_side, blocked_fn):
    rng = np.random.default_rng(zlib.crc32(b["id"].encode()) + 1)
    wall_mat = attr.get("material", "plaster")
    wall_mat = wall_mat if wall_mat in ("plaster", "brick", "stone", "wood") else "plaster"
    col = hexrgb(attr["wall_color"])
    walls = wall_surfaces(b)
    facing = {id(f): road_side(f) for f in walls if f.width > 3 and f.o[2] < info["ground"] + 1.0}
    street = min((k for k, v in facing.items() if v is not None), key=lambda k: facing[k], default=None)
    for f in walls:
        if detail:
            detailed_wall(m, f, info, attr, rng, id(f) == street, lambda u, v, f=f: blocked_fn(b, f, u, v), wall_mat, col)
        else:
            plain_wall(m, f, info, rng, wall_mat, col)
    roof(m, b, info, attr, detail, wall_mat, col)
