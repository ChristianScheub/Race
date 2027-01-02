"""LoD2 buildings as meshes in three levels of detail.

near: recessed windows with frame, sill and shutters, door, eaves with gutter and downpipe, chimney
mid:  walls, flat windows, roof with overhang
far:  walls and roof"""
import math
import zlib

import numpy as np
import shapely
from shapely.geometry import Polygon
from shapely.ops import unary_union

from buildings import clip_rect, ears, inside, newell, poly_area
from .mesh import hexlin, linear

# rendered plaster and paint as seen in Swabian villages, with how often each occurs
PLASTER = [("#e9e4d8", 10), ("#f1eee6", 8), ("#e6d6b0", 7), ("#d9c3a0", 5), ("#cfc6b8", 5), ("#e3c9b1", 4),
           ("#d6a98c", 3), ("#b9c4c6", 3), ("#c7cfb9", 3), ("#e8cf8f", 3), ("#c98f73", 2), ("#a9b4bd", 2),
           ("#b7aa98", 3), ("#d8d2c4", 6), ("#93a3a8", 1), ("#a6584a", 1), ("#dcb06a", 2), ("#8f9b85", 1)]
TIMBER = ["#6e5138", "#5b4432", "#7d6248", "#8a735a", "#4f4036"]
CLADDING = ["#c9ccce", "#aeb4b8", "#d9d7cf", "#8f9aa3", "#b9b0a0", "#e4e4e0", "#6f7f8c"]
BRICK = ["#96503c", "#a65f45", "#854a3a", "#b07358"]
STONE = ["#a89c88", "#b5aa96", "#968a78"]
SHUTTER = ["#5d6b4e", "#6b4a35", "#7a7466", "#41525e", "#8a3d32", "#3f5f4a", "#d8d4c8"]
DOORS = ["#5a3a26", "#d8d6d0", "#37454f", "#6b2f2a", "#2f4a3b", "#8a8d90"]
ROOF_FALLBACK = ["#8a4634", "#6f3b30", "#4d4a4a", "#9b5a40", "#3f3f44"]
PLASTER_P = np.array([w for _, w in PLASTER], float)
PLASTER_P /= PLASTER_P.sum()


def pick(rng, seq):
    return seq[int(rng.integers(len(seq)))]


def kind_of(b, area, height):
    f = b["function"][-4:]
    if f in ("2463", "2460", "2461", "2465") or (area < 38 and height < 4.2):
        return "garage"
    if f in ("3041", "3043", "3044"):
        return "church"
    if f.startswith("27") or f in ("2721", "2724", "2726"):
        return "barn"
    if f.startswith("21") or f.startswith("2140") or f.startswith("25"):
        return "hall" if area > 220 else "shed"
    if f.startswith("1"):
        return "house"
    if f.startswith("20"):
        return "hall" if area > 450 else "shop"
    if f.startswith("30"):
        return "public"
    if height < 3.8:
        return "shed"
    if area > 600:
        return "hall"
    return "house"


class House:
    def __init__(self, b, dgm, measured):
        self.b = b
        self.seed = zlib.crc32(b["id"].encode())
        rng = np.random.default_rng(self.seed)
        walls = [p for k, p in b["surf"] if k == "W"]
        roofs = [p for k, p in b["surf"] if k == "R" and len(p) >= 3]
        self.roofs = roofs
        polys = [Polygon(p[:, :2]).buffer(0) for p in roofs]
        self.footprint = unary_union([p for p in polys if p.area > 0.5]) if polys else Polygon()
        if self.footprint.is_empty and walls:
            self.footprint = shapely.convex_hull(shapely.multipoints(np.concatenate(walls)[:, :2]))
        o = np.concatenate([p for _, p in b["surf"]])
        # the lowest terrain around the house; LoD2 walls reach down to it
        ring = o[:, :2]
        self.ground = float(np.median(dgm(ring[:, 0], ring[:, 1])))
        self.eave = float(min((p[:, 2].min() for p in roofs), default=b["zmax"]))
        self.ridge = b["zmax"]
        self.pitch = max((math.degrees(math.acos(min(abs(newell(p)[2]), 1))) for p in roofs), default=0)
        area = self.footprint.area
        self.kind = kind_of(b, area, self.eave - self.ground)
        if area < 130 and self.eave - self.ground > 17 and self.kind != "church":
            self.kind = "stack"  # a chimney or silo
        self.storeys = int((measured or {}).get("storeys") or max(1, round((self.eave - self.ground) / 2.85)))
        self.rand = float(rng.random())
        self.c = b["c"]
        self.walls = [w for w in (self._wall(p) for p in walls) if w]
        # LoD2 walls start at one height per house: those at that height stand on the ground
        for w in self.walls:
            w["grounded"] = w["o"][2] <= b["zmin"] + 0.3
        self.style(rng, measured or {})

    def _wall(self, p):
        n = newell(p)
        if len(p) < 3 or abs(n[2]) > 0.3:
            return None
        n = np.array([n[0], n[1], 0]) / math.hypot(n[0], n[1])
        t = np.array([-n[1], n[0], 0.0])
        s = (p - p[0]) @ t
        o = p[0] + t * s.min()
        o[2] = p[:, 2].min()
        q = np.stack([(p - o) @ t, p[:, 2] - o[2]], 1)
        w = {"n": n, "t": t, "o": o, "q": q, "width": float(q[:, 0].max()), "top": float(q[:, 1].max())}
        return w if w["width"] > 0.3 and w["top"] > 0.5 else None

    def settle(self, ground):
        """Carries the walls that stand on the ground down to at least half a metre below it."""
        for w in self.walls:
            if not w["grounded"]:
                continue
            u = np.linspace(0, w["width"], max(2, int(math.ceil(w["width"] / 3.0)) + 1))
            at = w["o"][:2] + w["t"][:2] * u[:, None] + w["n"][:2] * 0.15
            g = np.array([ground(x, y) for x, y in at])
            drop = w["o"][2] - (float(g.min()) - 0.5)
            if drop > 0:
                w["o"] = w["o"] - (0, 0, drop)
                low = w["q"][:, 1] < 0.1
                w["q"] = w["q"] + (0, drop)
                w["q"][low, 1] = 0.0
                w["top"] += drop
            w["ground"] = (u, g - w["o"][2])
            w["base"] = float(np.median(g)) - w["o"][2]

    def style(self, rng, measured):
        k = self.kind
        self.slot = "plaster"
        self.large = False
        colour = PLASTER[rng.choice(len(PLASTER), p=PLASTER_P)][0]
        if k == "hall":
            self.slot, colour = "frame", pick(rng, CLADDING)  # smooth panels
        elif k == "barn":
            self.slot, colour = ("timber", pick(rng, TIMBER)) if rng.random() < 0.7 else ("brick", pick(rng, BRICK))
        elif k == "shed":
            self.slot, colour = [("timber", pick(rng, TIMBER)), ("cladding", pick(rng, CLADDING)),
                                 ("plaster", colour)][int(rng.integers(3))]
        elif k == "church":
            self.slot, colour = ("stone", pick(rng, STONE)) if rng.random() < 0.3 else ("plaster", "#e9e4d8")
        elif k == "garage":
            if rng.random() < 0.15:
                self.slot, colour = "concrete", "#b4b2aa"
        elif k == "house" and rng.random() < 0.07:
            self.slot, colour = "brick", pick(rng, BRICK)
        value = float(rng.uniform(0.9, 1.06))
        self.wall_col = np.clip(hexlin(colour) * value * (1 + rng.uniform(-0.03, 0.03, 3)), 0.01, 0.85)
        if measured.get("wall_color"):
            # the less the data knows, the more our own pick per house counts, so no row looks alike
            trust = 0.35 if measured.get("source") == "rule" else 0.6 + 0.4 * float(measured.get("wall_confidence", 0.0))
            data = np.array(measured["wall_color"], float) * (value if trust < 0.5 else 1.0)
            self.wall_col = np.clip(data * trust + self.wall_col * (1.0 - trust), 0.01, 0.85)
        slot = {"metal_panel": "cladding"}.get(measured.get("material"), measured.get("material"))
        if slot in ("brick", "stone", "timber", "cladding", "concrete") and k not in ("church", "barn"):
            self.slot = slot
        if self.slot == "brick" and self.seed % 12:
            self.slot = "timber" if k in ("barn", "shed") else "plaster"
        if k == "stack":
            self.slot, self.wall_col = ("brick", hexlin("#8d4f3c")) if self.seed % 2 else ("concrete", hexlin("#c4c2bc"))
        self.measured_roof = measured.get("roof_color")
        if k == "hall":
            self.slot = "frame"
        light = self.wall_col.mean()
        self.frame_col = hexlin(pick(rng, ["#f0efe9", "#f0efe9", "#e8e4d8", "#7a5a40", "#55585c"]))
        if light > 0.6 and rng.random() < 0.3:
            self.frame_col = hexlin("#6b5040")
        self.shutter_col = hexlin(pick(rng, SHUTTER))
        self.door_col = hexlin(pick(rng, DOORS))
        self.shutters = k == "house" and self.pitch >= 38 and self.storeys >= 2 and rng.random() < 0.55
        self.upper_timber = k == "house" and self.storeys >= 2 and rng.random() < 0.08
        self.window = (float(rng.uniform(0.9, 1.25)), float(rng.uniform(1.15, 1.45)), float(rng.uniform(2.2, 3.1)))
        if k == "public":
            self.window = (1.4, 1.7, 2.4)
        if k == "shop":
            self.window = (1.9, 1.5, 2.7)


def base_of(h, w):
    """Height of the ground floor above the foot of a wall."""
    return w.get("base", h.ground - w["o"][2])


def openings(h, w, street, blocked):
    """Window and door rectangles (u0, u1, v0, v1, kind) in wall coordinates."""
    rng = np.random.default_rng(h.seed + int(abs(w["o"][0] * 7 + w["o"][1] * 13)) % 100000)
    base = base_of(h, w)
    floor_h = min(max((h.eave - h.ground) / h.storeys, 2.4), 3.4)
    ww, wh, step = h.window
    out = []
    width, top = w["width"], w["top"]
    if h.kind == "stack":
        return out

    def fits(r, grow=0.2):
        g = np.array([(u, v) for u in (r[0] - grow, r[1] + grow) for v in (r[2], r[3] + grow)])
        return r[2] >= base and inside(w["q"], g).all() and not blocked((r[0] + r[1]) / 2, (r[2] + r[3]) / 2)

    if h.kind == "garage":
        if street and width > 2.6:
            gw = min(width - 0.5, 2.5 if width < 5.4 else 4.6)
            r = (width / 2 - gw / 2, width / 2 + gw / 2, base + 0.05, base + 2.15, "gate")
            if fits(r, 0.05):
                out.append(r)
        return out
    if h.kind in ("hall", "barn", "shed"):
        if street and width > 4:
            gw = min(3.6, width * 0.5)
            r = (width * 0.3 - gw / 2, width * 0.3 + gw / 2, base + 0.05, base + min(3.4, top - 0.4), "gate")
            if fits(r, 0.05):
                out.append(r)
        if h.kind == "hall" and width > 8:
            for floor in range(h.storeys):
                v0 = base + floor * floor_h + 1.3
                r = (1.2, width - 1.2, v0, v0 + 1.0, "band")
                if fits(r, 0.1) and all(r[2] > o[3] or r[0] > o[1] or r[1] < o[0] for o in out):
                    out.append(r)
        return out
    if h.kind == "church":
        n = int((width - 1.5) // 4.0)
        for i in range(n):
            c = width / 2 + (i - (n - 1) / 2) * 4.0
            hh = min(4.2, top - base - 3.0)
            r = (c - 0.6, c + 0.6, base + 2.2, base + 2.2 + hh, "window")
            if hh > 1.5 and fits(r):
                out.append(r)
        if street and width > 3:
            r = (width / 2 - 1.0, width / 2 + 1.0, base + 0.1, base + 3.2, "door")
            if fits(r, 0.05):
                out = [o for o in out if o[0] > r[1] or o[1] < r[0]] + [r]
        return out
    n = int((width - 0.6) // step)
    if n < 1 and width > ww + 0.7:
        n = 1
    if n < 1:
        return []
    cols = [width / 2 + (i - (n - 1) / 2) * step for i in range(n)]
    door = int(rng.integers(0, n)) if street else -1
    for floor in range(min(h.storeys + 1, 7)):
        v0 = base + floor * floor_h + 0.9
        for i, c in enumerate(cols):
            if floor == 0 and i == door:
                dw = 1.8 if h.kind == "shop" else 1.05
                r = (c - dw / 2, c + dw / 2, base + 0.12, base + 2.27, "door")
            else:
                hh = wh if floor < h.storeys else wh * 0.8
                wv = ww if floor < h.storeys else ww * 0.8
                if h.kind == "shop" and floor == 0:
                    wv, hh, r0 = step - 0.4, 1.9, base + 0.4
                    r = (c - wv / 2, c + wv / 2, r0, r0 + hh, "window")
                else:
                    r = (c - wv / 2, c + wv / 2, v0, v0 + hh, "window")
                if floor >= 1 and rng.random() < 0.06:
                    continue
            if fits(r):
                out.append(r)
    if top - (h.eave - w["o"][2]) > 2.2:  # gable end: a small attic window under the apex
        u = float(w["q"][w["q"][:, 1] > top - 0.1, 0].mean())
        r = (u - 0.4, u + 0.4, top - 1.95, top - 1.05, "window")
        if fits(r, 0.1) and all(r[2] > o[3] + 0.2 or r[0] > o[1] or r[1] < o[0] for o in out):
            out.append(r)
    return out


class Writer:
    """Adds geometry of one house to one node."""

    def __init__(self, m, chunk, node, h):
        self.m, self.chunk, self.node, self.h = m, chunk, node, h

    def uv2(self, z):
        z = np.asarray(z, float)
        return np.stack([np.full(z.shape, self.h.rand), z - self.h.ground], -1)

    def tris(self, slot, pts, nrm, uv, col, ao=1.0):
        pts = np.asarray(pts, float).reshape(-1, 3, 3)
        if not len(pts):
            return
        col = np.asarray(col, float)[:3]
        ao = np.broadcast_to(np.asarray(ao, float), pts.shape[:2])
        c = np.concatenate([np.broadcast_to(col, pts.shape[:2] + (3,)), ao[..., None]], -1)
        self.m.add(self.chunk, self.node, slot, pts, nrm, uv, self.uv2(pts[..., 2]), c)

    def point(self, w, u, v, d=0.0):
        return w["o"] + w["t"] * u + np.array([0, 0, v]) + w["n"] * d

    def rect(self, w, slot, u0, u1, v0, v1, d, col, ao=1.0, uvbase=None):
        """Rectangle parallel to a wall, facing out."""
        p = [self.point(w, u0, v0, d), self.point(w, u1, v0, d), self.point(w, u1, v1, d), self.point(w, u0, v1, d)]
        bu, bv = uvbase if uvbase else (0.0, 0.0)
        uv = [(u0 - bu, v0 - bv), (u1 - bu, v0 - bv), (u1 - bu, v1 - bv), (u0 - bu, v1 - bv)]
        if slot == "glass":  # the kit hangs curtains by the window size
            col = ((u1 - u0) / 4.0, (v1 - v0) / 4.0, col[2])
        idx = [0, 1, 2, 0, 2, 3]
        self.tris(slot, np.array(p)[idx], w["n"], np.array(uv)[idx].reshape(2, 3, 2), col, ao)

    def face(self, slot, p, nrm, col, ao=1.0, uv=None):
        idx = [0, 1, 2, 0, 2, 3]
        p = np.asarray(p, float)
        if uv is None:
            a, b = np.linalg.norm(p[1] - p[0]), np.linalg.norm(p[3] - p[0])
            uv = [(0, 0), (a, 0), (a, b), (0, b)]
        self.tris(slot, p[idx], nrm, np.asarray(uv)[idx].reshape(2, 3, 2), col, ao)

    def slab(self, w, slot, u0, u1, v0, v1, d0, d1, col, ends=True):
        """A box standing out of a wall (no back face)."""
        P = self.point
        self.rect(w, slot, u0, u1, v0, v1, d1, col)
        up = np.array([0, 0, 1.0])
        self.face(slot, [P(w, u0, v1, d0), P(w, u1, v1, d0), P(w, u1, v1, d1), P(w, u0, v1, d1)], up, col)
        self.face(slot, [P(w, u0, v0, d0), P(w, u1, v0, d0), P(w, u1, v0, d1), P(w, u0, v0, d1)], -up, col, 0.6)
        if ends:
            for u, s in ((u0, -1), (u1, 1)):
                self.face(slot, [P(w, u, v0, d0), P(w, u, v0, d1), P(w, u, v1, d1), P(w, u, v1, d0)], w["t"] * s, col)


def wall_polygon(x, w, q, slot, col):
    """Triangulate a 2D wall polygon with ambient occlusion towards the ground."""
    h = x.h
    tris = ears(q)
    if not len(tris):
        return
    p2 = q[np.array(tris)]
    pts = w["o"] + p2[..., :1] * w["t"] + p2[..., 1:] * np.array([0, 0, 1.0])
    ao = np.clip(0.62 + (pts[..., 2] - h.ground) / 1.6 * 0.38, 0.62, 1.0)
    x.tris(slot, pts, w["n"], p2, col, ao)


def panels(x, w):
    """Halls: joints between cladding panels and the edge of the flat roof."""
    h = x.h
    base = base_of(h, w)
    top = w["top"]
    for u in np.arange(3.0, w["width"] - 1.0, 3.0):
        if inside(w["q"], np.array([(u, base + 0.3), (u, top - 0.5)])).all():
            x.rect(w, "metal", u - 0.035, u + 0.035, base, top - 0.4, 0.012, h.wall_col * 0.55)
    if inside(w["q"], np.array([(0.3, top - 0.4), (w["width"] - 0.3, top - 0.4)])).all():
        x.slab(w, "metal", 0.0, w["width"], top - 0.4, top + 0.02, 0.0, 0.08, h.wall_col * 0.45, ends=False)


def cap(x, w):
    """The dark rim at the top of a chimney or silo."""
    top = w["top"]
    if inside(w["q"], np.array([(w["width"] / 2, top - 0.8)])).all():
        x.slab(w, "metal", 0.0, w["width"], top - 0.9, top + 0.15, 0.0, 0.2, hexlin("#4a4744"), ends=False)


def near_wall(x, w, holes):
    h = x.h
    base = base_of(h, w)
    q = w["q"]
    upper = base + 2.75 if h.upper_timber else None
    us = sorted({0.0, w["width"], *[o[0] for o in holes], *[o[1] for o in holes]})
    vs = sorted({0.0, w["top"], base + 1.3, *([upper] if upper else []), *[o[2] for o in holes], *[o[3] for o in holes]})
    vs = [v for v in vs if -0.01 <= v <= w["top"] + 0.01]
    # wall pieces around the openings, merged into vertical runs per column
    for u0, u1 in zip(us, us[1:]):
        runs = []
        for v0, v1 in zip(vs, vs[1:]):
            um, vm = (u0 + u1) / 2, (v0 + v1) / 2
            if any(o[0] < um < o[1] and o[2] < vm < o[3] for o in holes):
                continue
            timber = upper is not None and vm > upper
            low = vm < base + 1.3
            if runs and runs[-1][1] == v0 and runs[-1][2] == timber and not low and not runs[-1][3]:
                runs[-1][1] = v1
            else:
                runs.append([v0, v1, timber, low])
        for v0, v1, timber, _ in runs:
            c = clip_rect(list(q), u0, u1, v0, v1)
            if c is not None:
                wall_polygon(x, w, c, "cladding" if timber else h.slot,
                             hexlin(TIMBER[h.seed % len(TIMBER)]) if timber else h.wall_col)
    D = 0.16  # depth of the window and door reveals
    up = np.array([0, 0, 1.0])
    P = x.point
    t, n = w["t"], w["n"]
    for u0, u1, v0, v1, kind in holes:
        # reveals
        x.face(h.slot, [P(w, u0, v0), P(w, u0, v1), P(w, u0, v1, -D), P(w, u0, v0, -D)], t, h.wall_col, 0.75)
        x.face(h.slot, [P(w, u1, v0), P(w, u1, v1), P(w, u1, v1, -D), P(w, u1, v0, -D)], -t, h.wall_col, 0.75)
        x.face(h.slot, [P(w, u0, v1), P(w, u1, v1), P(w, u1, v1, -D), P(w, u0, v1, -D)], -up, h.wall_col, 0.6)
        x.face("concrete", [P(w, u0, v0), P(w, u1, v0), P(w, u1, v0, -D), P(w, u0, v0, -D)], up, h.wall_col, 0.85)
        if kind == "gate":
            x.rect(w, "metal" if h.kind != "barn" else "timber", u0, u1, v0, v1, -D,
                   h.door_col, 0.85, (u0, v0))
            continue
        if kind == "door":
            x.rect(w, "door", u0, u1, v0, v1, -D, h.door_col, 0.8, (u0, v0))
            x.rect(w, "glass", u0 + 0.25, u1 - 0.25, v1 - 0.55, v1 - 0.18, -D + 0.015, (0.05, 0.06, 0.07), 0.8,
                   (u0, v0))
            # frame, handle and the step in front
            for a, b, lo, hi in ((u0 - 0.09, u0 + 0.04, v0, v1 + 0.09), (u1 - 0.04, u1 + 0.09, v0, v1 + 0.09),
                                 (u0 + 0.04, u1 - 0.04, v1 - 0.04, v1 + 0.09)):
                x.slab(w, "frame", a, b, lo, hi, -D, 0.025, h.frame_col)
            x.slab(w, "metal", u1 - 0.2, u1 - 0.12, v0 + 1.0, v0 + 1.05, -D, -D + 0.07, hexlin("#b9bdc0"))
            x.rect(w, "door", u0 + 0.18, u1 - 0.18, v0 + 0.2, v0 + 0.85, -D + 0.012, h.door_col * 0.75, 0.8, (u0, v0))
            x.slab(w, "concrete", u0 - 0.2, u1 + 0.2, v0 - 0.35, v0, 0.0, 0.5, hexlin("#a5a29a"))
            x.slab(w, "metal", u0 - 0.3, u1 + 0.3, v1 + 0.18, v1 + 0.26, 0.0, 0.75, hexlin("#8d9296"))
            continue
        x.rect(w, "glass", u0, u1, v0, v1, -D + 0.012, (0.04, 0.05, 0.06), 0.85, (u0, v0))
        fw = 0.075
        bars = [(u0, u1, v0, v0 + fw), (u0, u1, v1 - fw, v1), (u0, u0 + fw, v0 + fw, v1 - fw),
                (u1 - fw, u1, v0 + fw, v1 - fw)]
        if kind == "band":
            bars += [(u, u + 0.06, v0 + fw, v1 - fw) for u in np.arange(u0 + 1.6, u1 - 0.5, 1.6)]
        else:
            c = (u0 + u1) / 2
            bars.append((c - 0.04, c + 0.04, v0 + fw, v1 - fw))
            if v1 - v0 > 1.2:
                y = v1 - (v1 - v0) * 0.3
                bars.append((u0 + fw, u1 - fw, y, y + 0.05))
        for a, b, lo, hi in bars:
            x.rect(w, "frame", a, b, lo, hi, -D + 0.05, h.frame_col, 0.9)
        x.slab(w, "concrete", u0 - 0.08, u1 + 0.08, v0 - 0.08, v0, -0.02, 0.08, hexlin("#b9b5ab"), ends=False)
        if h.shutters:
            sw = (u1 - u0) / 2
            for a in (u0 - 0.06 - sw, u1 + 0.06):
                if a < 0.05 or a + sw > w["width"] - 0.05:
                    continue
                x.slab(w, "timber", a, a + sw, v0, v1, 0.0, 0.045, h.shutter_col)
                for y in (v0 + 0.22, (v0 + v1) / 2, v1 - 0.3):
                    x.rect(w, "timber", a + 0.07, a + sw - 0.07, y, y + 0.09, 0.05, h.shutter_col * 0.65)
    if h.kind == "hall":
        panels(x, w)
    if h.kind == "stack":
        cap(x, w)
    plinth(x, w, holes)


def plinth(x, w, holes):
    """One plinth, only at the foot of walls on the ground, following the slope."""
    h = x.h
    if "ground" not in w:
        return
    u, g = w["ground"]
    slot, col = ("stone", hexlin("#8f8776")) if h.seed % 5 == 0 else ("concrete", hexlin("#8d8a83"))
    high = 0.3 + (h.seed % 6) * 0.1
    doors = [(o[0], o[1]) for o in holes if o[4] in ("door", "gate")]
    cuts = sorted({*u.tolist(), *[d[0] for d in doors], *[d[1] for d in doors]})
    cuts = [c for c in cuts if 0 <= c <= w["width"]]
    for a, b in zip(cuts, cuts[1:]):
        if b - a < 0.05 or any(d[0] < (a + b) / 2 < d[1] for d in doors):
            continue
        ga, gb = float(np.interp(a, u, g)), float(np.interp(b, u, g))
        P = x.point
        x.face(slot, [P(w, a, max(ga - 0.4, 0), 0.04), P(w, b, max(gb - 0.4, 0), 0.04), P(w, b, gb + high, 0.04),
                      P(w, a, ga + high, 0.04)], w["n"], col, 0.85)
        x.face(slot, [P(w, a, ga + high, 0.0), P(w, b, gb + high, 0.0), P(w, b, gb + high, 0.04),
                      P(w, a, ga + high, 0.04)], np.array([0, 0, 1.0]), col)


def mid_wall(x, w, holes):
    wall_polygon(x, w, w["q"], x.h.slot, x.h.wall_col)
    if x.h.kind == "stack":
        cap(x, w)
    if x.h.kind == "hall":
        panels(x, w)
    for u0, u1, v0, v1, kind in holes:
        if kind in ("window", "band"):
            x.rect(w, "frame", u0 - 0.08, u1 + 0.08, v0 - 0.08, v1 + 0.08, 0.02, x.h.frame_col)
            x.rect(w, "glass", u0, u1, v0, v1, 0.04, (0.04, 0.05, 0.06), 0.9, (u0, v0))
        else:
            x.rect(w, "door", u0, u1, v0, v1, 0.02, x.h.door_col, 0.9, (u0, v0))


def roof_colour(h, p, dop):
    if h.measured_roof:
        return np.array(h.measured_roof, float)
    c = p.mean(0)
    pts = np.concatenate([p[:, :2] * 0.5 + c[:2] * 0.5, p[:, :2] * 0.2 + c[:2] * 0.8, c[None, :2]])
    rgb = np.median(dop(pts[:, 0], pts[:, 1]), axis=0)
    if rgb.sum() < 40:
        rgb = np.array([int(ROOF_FALLBACK[h.seed % 5][i:i + 2], 16) for i in (1, 3, 5)], float)
    grey = rgb.mean()
    return np.clip(linear(grey + (rgb - grey) * 1.1) * 0.85, 0.015, 0.55)


def roofs(x, dop, level):
    """level 0 near (underside, fascia, gutters), 1 mid (overhang), 2 far (plain)."""
    h = x.h
    key = lambda a, c: tuple(sorted([tuple(np.round(a, 1)), tuple(np.round(c, 1))]))
    edges = {}
    for p in h.roofs:
        for i in range(len(p)):
            edges[key(p[i], p[(i + 1) % len(p)])] = edges.get(key(p[i], p[(i + 1) % len(p)]), 0) + 1
    eaves = []
    for p in h.roofs:
        n = newell(p)
        if n[2] < 0:
            n = -n
        flat = n[2] > 0.97
        slot = "roof_flat" if flat else "roof_tile"
        col = roof_colour(h, p, dop)
        e1 = np.cross([0, 0, 1.0], n) if not flat else np.array([1.0, 0, 0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(n, e1)
        q = np.stack([(p - p[0]) @ e1, (p - p[0]) @ e2], 1)
        if level == 2:
            tri = ears(q)
            if tri:
                x.tris(slot, p[np.array(tri)], n, q[np.array(tri)], col)
            continue
        sg = 1 if poly_area(q) > 0 else -1
        lines, kinds = [], []
        for i in range(len(q)):
            a, c = q[i], q[(i + 1) % len(q)]
            d = c - a
            length = np.linalg.norm(d)
            if length < 1e-4:
                continue
            d /= length
            out = np.array([d[1], -d[0]]) * sg
            pa, pc = p[i], p[(i + 1) % len(p)]
            if edges[key(pa, pc)] > 1:
                kind, off = "shared", 0.0
            elif abs(pa[2] - pc[2]) < 0.15 and out[1] < -0.7:
                kind, off = "eave", 0.45
            else:
                kind, off = "verge", 0.28 if out[1] < 0.5 else 0.0
            if flat:
                off = min(off, 0.15)
            lines.append((a + out * off, d))
            kinds.append(kind)
        if len(lines) < 3:
            continue
        v = []
        for i in range(len(lines)):
            (a, d), (c, e) = lines[i - 1], lines[i]
            den = d[0] * e[1] - d[1] * e[0]
            y = c if abs(den) < 0.05 else a + d * (((c - a)[0] * e[1] - (c - a)[1] * e[0]) / den)
            v.append(y if np.linalg.norm(y - c) < 2.5 else c)
        v = np.array(v)
        world = p[0] + v[:, :1] * e1 + v[:, 1:] * e2
        top = world + n * 0.09
        tri = ears(v)
        if not tri:
            continue
        tri = np.array(tri)
        x.tris(slot, top[tri], n, v[tri], col)
        if level > 0:
            continue
        under = world - n * 0.06
        trim = hexlin(["#e6e2d8", "#6d5240", "#8a8580", "#5c3f30"][h.seed % 4])
        x.tris("timber", under[tri], -n, v[tri] * (1, -1), trim * 0.8, 0.55)
        for i, kind in enumerate(kinds):
            j = (i + 1) % len(v)
            a, c = top[i], top[j]
            if kind != "shared" and np.linalg.norm(c - a) > 0.05:
                x.face("timber" if not flat else "metal", [under[i], under[j], c, a], np.cross(c - a, n) * sg, trim, 0.85)
            if kind == "eave" and np.linalg.norm(c - a) > 0.8 and not flat:
                eaves.append((world[i], world[j]))
    return eaves


def tube(x, slot, a, b, r, col, sides=5):
    d = b - a
    length = np.linalg.norm(d)
    if length < 0.05:
        return
    d = d / length
    s = np.cross(d, [0, 0, 1.0] if abs(d[2]) < 0.9 else [1.0, 0, 0])
    s /= np.linalg.norm(s)
    t = np.cross(d, s)
    ang = np.linspace(0, 2 * np.pi, sides + 1)
    ring = np.cos(ang)[:, None] * s + np.sin(ang)[:, None] * t
    for i in range(sides):
        p = [a + ring[i] * r, a + ring[i + 1] * r, b + ring[i + 1] * r, b + ring[i] * r]
        x.face(slot, p, (ring[i] + ring[i + 1]) / 2, col, uv=[(0, 0), (0.1, 0), (0.1, length), (0, length)])


def gutters_and_chimney(x, eaves):
    h = x.h
    zinc = hexlin("#8f969b")
    piped = []
    for a, c in eaves[:4]:
        t = (c - a) / np.linalg.norm(c - a)
        out = np.array([t[1], -t[0], 0])
        out /= np.linalg.norm(out)
        if np.dot(out[:2], ((a + c) / 2)[:2] - h.c) < 0:
            out = -out
        tube(x, "metal", a + out * 0.06 - (0, 0, 0.05), c + out * 0.06 - (0, 0, 0.05), 0.07, zinc)
        best = None
        for w in h.walls:
            if np.dot(w["n"][:2], out[:2]) < 0.9:
                continue
            for u in (0.12, w["width"] - 0.12):
                foot = w["o"] + w["t"] * u
                d = min(np.linalg.norm(foot[:2] - a[:2]), np.linalg.norm(foot[:2] - c[:2]))
                if d < 1.3 and (best is None or d < best[0]):
                    best = (d, foot, w)
        if best and all(np.linalg.norm(best[1][:2] - y) > 3 for y in piped):
            _, foot, w = best
            piped.append(foot[:2])
            p = foot + w["n"] * 0.07
            end = a if np.linalg.norm(a[:2] - foot[:2]) < np.linalg.norm(c[:2] - foot[:2]) else c
            z = end[2] - 0.55
            tube(x, "metal", end + out * 0.06 - (0, 0, 0.1), np.array([p[0], p[1], z]), 0.045, zinc)
            tube(x, "metal", np.array([p[0], p[1], z]), np.array([p[0], p[1], h.ground]), 0.045, zinc)
    if h.pitch > 20 and h.roofs and h.kind in ("house", "shop", "public"):
        rng = np.random.default_rng(h.seed + 7)
        big = max(h.roofs, key=lambda p: np.linalg.norm(np.cross(p[1] - p[0], p[2] - p[0])))
        high = big[big[:, 2] > big[:, 2].max() - 0.2]
        if len(high) >= 2:
            a, c = high[0], high[-1]
            for t in (rng.uniform(0.2, 0.35), rng.uniform(0.65, 0.8))[: 1 + int(rng.integers(0, 2))]:
                top = a + (c - a) * t
                inward = big.mean(0) - top
                inward[2] = 0
                inward /= np.linalg.norm(inward) + 1e-9
                cc = top + inward * 0.55
                col = hexlin(BRICK[h.seed % 4]) if h.seed % 3 else hexlin("#6a6a6c")
                x.m.box(x.chunk, x.node, "brick", cc, (0.28, 0, 0), (0, 0.28, 0), (0, 0, 0.75), x.uv2(cc[2]), col,
                        skip=("-z",))
                x.m.box(x.chunk, x.node, "concrete", cc + (0, 0, 0.8), (0.34, 0, 0), (0, 0.34, 0), (0, 0, 0.05),
                        x.uv2(cc[2]), hexlin("#9a978f"), skip=("-z",))


def infill(x):
    """LoD2 sometimes lacks the wall below a raised roof edge; it is closed down to the eaves."""
    h = x.h
    key = lambda a, c: tuple(sorted([tuple(np.round(a, 1)), tuple(np.round(c, 1))]))
    edges = {}
    for p in h.roofs:
        for i in range(len(p)):
            edges[key(p[i], p[(i + 1) % len(p)])] = edges.get(key(p[i], p[(i + 1) % len(p)]), 0) + 1
    for p in h.roofs:
        for i in range(len(p)):
            a, c = p[i], p[(i + 1) % len(p)]
            along = c - a
            length = math.hypot(along[0], along[1])
            if edges[key(a, c)] > 1 or length < 0.8 or max(a[2], c[2]) - h.eave < 0.6:
                continue
            mid = (a + c) / 2
            covered = False
            for w in h.walls:
                rel = mid - w["o"]
                u = float(rel @ w["t"])
                if abs(float(rel @ w["n"])) < 0.6 and -0.3 < u < w["width"] + 0.3:
                    if inside(w["q"], np.array([(min(max(u, 0.05), w["width"] - 0.05), rel[2] - 0.35)])).all():
                        covered = True
                        break
            if covered:
                continue
            n = np.array([along[1], -along[0], 0.0]) / length
            if np.dot(n[:2], mid[:2] - h.c[:2]) < 0:
                n = -n
            low = max(h.eave - 0.3, h.ground)
            quad = [(a[0], a[1], low), (c[0], c[1], low), (c[0], c[1], c[2]), (a[0], a[1], a[2])]
            x.face(h.slot, np.array(quad) - n * 0.03, n, h.wall_col, 0.9,
                   uv=[(0, 0), (length, 0), (length, c[2] - low), (0, a[2] - low)])


def build(m, chunk, node, h, level, dop, street_wall, blocked):
    x = Writer(m, chunk, node, h)
    infill(x)
    for k, w in enumerate(h.walls):
        if level == 2:
            wall_polygon(x, w, w["q"], h.slot, h.wall_col)
            if h.kind == "stack":
                cap(x, w)
            continue
        holes = openings(h, w, k == street_wall, lambda u, v, w=w: blocked(h, w, u, v))
        (near_wall if level == 0 else mid_wall)(x, w, holes)
    eaves = roofs(x, dop, level)
    if level == 0:
        gutters_and_chimney(x, eaves)
