"""Plants and street furniture as instances (kind, position, yaw, scale, tint).

Trees and bushes come from surface model minus terrain minus buildings where the aerial photo is
green. Lamps, signs and lights come from measured data when present, else from rules."""
import json
import math
import os

import numpy as np
import shapely
from scipy.ndimage import maximum_filter, uniform_filter, label, find_objects
from scipy.spatial import cKDTree

import geodata
from .mesh import linear
from .road import HALF, RURAL_BARRIER, chunk_of

NOMINAL = {"tree_broad": 12.0, "tree_conifer": 14.0, "bush": 2.0}  # sizes of the kit meshes at scale 1
CAR_PAINT = ["#b9bcc0", "#b9bcc0", "#e8e8e6", "#e8e8e6", "#1c1e22", "#1c1e22", "#55585d", "#23406a", "#8c2722",
             "#2f5844", "#c9b48a"]
WHITE = (1.0, 1.0, 1.0)


def tiles_of(geom, size=40.0):
    """Cut a large geometry into square pieces."""
    out = []
    todo = [(geom, *geom.bounds)]
    while todo:
        g, x0, y0, x1, y1 = todo.pop()
        if max(x1 - x0, y1 - y0) <= size:
            out.append(g)
            continue
        if x1 - x0 > y1 - y0:
            halves = [(x0, y0, (x0 + x1) / 2, y1), ((x0 + x1) / 2, y0, x1, y1)]
        else:
            halves = [(x0, y0, x1, (y0 + y1) / 2), (x0, (y0 + y1) / 2, x1, y1)]
        for half in halves:
            part = shapely.clip_by_rect(g, *half)
            if not part.is_empty:
                todo.append((part, *half))
    return out


def heading_yaw(d):
    """Godot yaw that turns local -Z to the world direction d = (east, north)."""
    return math.atan2(-d[0], d[1])


class Scenery:
    def __init__(self, line, surf, data, houses, buildings_union, m, ground):
        self.ground = ground
        self.line, self.surf, self.data, self.houses, self.union, self.m = line, surf, data, houses, buildings_union, m
        self.items = []  # (kind, E, N, h, yaw, scale, r, g, b)
        shapely.prepare(surf.paved)
        self.rng = np.random.default_rng(11)
        self.buffers = {}

    def add(self, kind, x, y, yaw=0.0, scale=1.0, tint=WHITE, z=None):
        if z is None:
            z = self.ground(x, y) - 0.03
        self.items.append((kind, float(x), float(y), float(z), float(yaw), float(scale), *map(float, tint)))

    def clear_of_road(self, pts, margin, paved_margin=1.2):
        """True where nothing of the corridor is."""
        i, s, lat = self.line.project(pts)
        ok = (np.abs(lat) > self.surf.barrier[i] + margin) | (s < -5) | (s > self.line.s[-1] + 5)
        if paved_margin is not None:
            if paved_margin not in self.buffers:
                grown = self.surf.paved.simplify(0.1).buffer(paved_margin, quad_segs=2)
                # many small polygons are much faster to test against than one huge one
                self.buffers[paved_margin] = shapely.STRtree(tiles_of(grown))
            hit = self.buffers[paved_margin].query(shapely.points(pts), predicate="intersects")[0]
            ok[hit] = False
        return ok

    def green(self, pts):
        rgb = self.data.dop(pts[:, 0], pts[:, 1]).astype(float)
        r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
        lum = rgb.mean(1)
        return ((g >= r * 0.98) & (g >= b * 0.97)) | (lum < 60), rgb

    def vegetation(self):
        line, data = self.line, self.data
        lo = np.floor(line.xy.min(0) - 240)
        hi = np.ceil(line.xy.max(0) + 240)
        xs = np.arange(lo[0], hi[0], 1.0) + 0.5
        ys = np.arange(hi[1], lo[1], -1.0) - 0.5
        dgm, dom = data.dgm, data.dom
        c0, r0 = int(lo[0] - dgm.x0), int(dgm.y1 - hi[1])
        ndsm = dom.d[r0:r0 + len(ys), c0:c0 + len(xs)] - dgm.d[r0:r0 + len(ys), c0:c0 + len(xs)]
        ys, xs = ys[:ndsm.shape[0]], xs[:ndsm.shape[1]]
        ndsm = np.clip(ndsm, 0, 45).astype(np.float32)
        # buildings are not plants
        area = self.union.buffer(1.6)
        parts = list(area.geoms) if hasattr(area, "geoms") else [area]
        for g in parts:
            x0, y0, x1, y1 = g.bounds
            i0, i1 = np.searchsorted(xs, [x0, x1])
            j0, j1 = np.searchsorted(-ys, [-y1, -y0])
            if i1 > i0 and j1 > j0:
                gx, gy = np.meshgrid(xs[i0:i1], ys[j0:j1])
                ndsm[j0:j1, i0:i1][shapely.contains_xy(g, gx, gy)] = 0

        soft = uniform_filter(ndsm, 3)
        tall = (soft == maximum_filter(soft, 5)) & (soft > 4.0)
        jj, ii = np.nonzero(tall)
        pts = np.stack([xs[ii], ys[jj]], 1)
        h = maximum_filter(ndsm, 3)[jj, ii]
        dist, _ = cKDTree(line.xy).query(pts)
        green, rgb = self.green(pts)
        order = np.argsort(-h)
        pts, h, dist, green, rgb, jj, ii = (a[order] for a in (pts, h, dist, green, rgb, jj, ii))
        taken = cKDTree(pts)
        dead = np.zeros(len(pts), bool)
        pick = []
        clear = self.clear_of_road(pts, 1.6)
        for k in range(len(pts)):
            if dead[k] or not green[k] or not clear[k] or dist[k] > 230:
                continue
            pick.append(k)
            # one crown per tree
            for other in taken.query_ball_point(pts[k], 1.6 + 0.13 * h[k]):
                dead[other] = True
        mean = np.array([84.0, 98.0, 66.0])
        for n, k in enumerate(pick):
            far = dist[k] > 75
            if far and n % (2 if dist[k] < 140 else 4):
                continue
            j, i = jj[k], ii[k]
            ring = ndsm[max(j - 2, 0):j + 3, max(i - 2, 0):i + 3]
            peaked = (h[k] - np.median(ring)) / h[k]
            dark = rgb[k].mean() < 68
            kind = "tree_conifer" if (dark and h[k] > 7) or peaked > 0.28 else "tree_broad"
            tint = np.clip(1.0 + (linear(np.clip(rgb[k], 30, 190)) / linear(mean) - 1.0) * 0.35, 0.7, 1.35)
            scale = float(np.clip(h[k] / NOMINAL[kind], 0.45, 2.4))
            if far:
                scale *= 1.15 if dist[k] < 140 else 1.4
            self.add(kind, *pts[k], yaw=self.rng.uniform(0, 2 * math.pi), scale=scale, tint=tint)

        # bushes and hedges: low green volume
        low = (ndsm > 0.8) & (ndsm < 3.8) & (maximum_filter(ndsm, 5) < 4.5)
        marks, _ = label(low, np.ones((3, 3)))
        hedged = np.zeros(low.shape, bool)
        for lab, sl in enumerate(find_objects(marks), 1):
            cells = np.argwhere(marks[sl] == lab) + (sl[0].start, sl[1].start)
            if len(cells) < 8 or len(cells) > 220:
                continue
            p = np.stack([xs[cells[:, 1]], ys[cells[:, 0]]], 1)
            ev, evec = np.linalg.eigh(np.cov((p - p.mean(0)).T))
            length, width = math.sqrt(12 * max(ev[1], 0)), math.sqrt(12 * max(ev[0], 0.05))
            if length < 5 or length / width < 3.5 or width > 3.0:
                continue
            green, _ = self.green(p)
            if green.mean() < 0.6:
                continue
            hedged[cells[:, 0], cells[:, 1]] = True
            axis = evec[:, 1]
            hh = float(np.median(ndsm[cells[:, 0], cells[:, 1]]))
            t = np.arange(-length / 2 + 1, length / 2, 2.0)
            centres = p.mean(0) + axis * t[:, None]
            for q in centres[self.clear_of_road(centres, 0.6)]:
                self.add("hedge", *q, yaw=heading_yaw(axis), scale=float(np.clip(hh / 1.4, 0.6, 1.6)))
        gy, gx = np.mgrid[0:low.shape[0]:3, 0:low.shape[1]:3]
        jj, ii = gy.ravel(), gx.ravel()
        sel = low[jj, ii] & ~hedged[jj, ii]
        jj, ii = jj[sel], ii[sel]
        pts = np.stack([xs[ii], ys[jj]], 1) + self.rng.uniform(-1, 1, (len(ii), 2))
        dist, _ = cKDTree(line.xy).query(pts)
        green, rgb = self.green(pts)
        keep = green & (dist < 90) & self.clear_of_road(pts, 0.8) & (self.rng.random(len(pts)) < 0.6)
        for p, hh in zip(pts[keep], ndsm[jj, ii][keep]):
            self.add("bush", *p, yaw=self.rng.uniform(0, 6.3), scale=float(np.clip(hh / NOMINAL["bush"], 0.5, 1.6)))

        # grass tufts along the verges
        n = len(line)
        # a closed verge: one patch of the kit every 0.9 m along per 0.8 m of width, in rows beside the edge
        stations = np.arange(0.0, line.s[-1], 0.9)
        rows = np.array([0.45, 1.3, 2.2, 3.2, 4.5])
        for side in (-1, 1):
            idx = np.repeat(np.searchsorted(line.s, stations), len(rows))
            idx = np.clip(idx, 0, n - 1)
            reach = np.tile(rows, len(stations)) + self.rng.uniform(-0.35, 0.35, len(idx))
            off = side * (self.surf.edge[idx] + reach)
            pts = line.xy[idx] + line.right[idx] * off[:, None] + line.dir[idx] * self.rng.uniform(-0.6, 0.6, (len(idx), 1))
            green, _ = self.green(pts)
            ok = green & self.clear_of_road(pts, 0.2, 0.15) & ~line.bridge[idx]
            ok &= shapely.distance(shapely.points(pts), self.union) > 0.4
            for p in pts[ok]:
                self.add("grass", *p, yaw=self.rng.uniform(0, 6.3), scale=self.rng.uniform(0.6, 1.3))

    # ------------------------------------------------------------------ street furniture
    def along(self, s, offset):
        i = int(np.clip(np.searchsorted(self.line.s, s), 0, len(self.line) - 1))
        p = self.line.at(i, offset)
        return i, p

    def road_furniture(self, measured):
        line, surf = self.line, self.surf
        n = len(line)
        length = line.s[-1]
        kinds_present = {f["kind"] for f in measured}
        # guard rails outside towns, fences where a side road mouth is closed for the race
        for side in (-1, 1):
            s = 2.0
            while s < length - 2:
                i = int(np.searchsorted(line.s, s))
                mouth = not surf.keep[side][min(i, n - 2)]
                if line.bridge[i]:
                    pass
                elif mouth:
                    _, p = self.along(s, side * (surf.barrier[i] + 0.15))
                    self.add("fence", p[0], p[1], heading_yaw(line.dir[i]), z=p[2])
                    s += 2.0
                    continue
                elif not surf.town[i]:
                    _, p = self.along(s, side * (RURAL_BARRIER + 0.15))
                    # the beam of the kit's rail faces local -X: the road
                    self.add("guard_rail", p[0], p[1], heading_yaw(side * line.dir[i]), z=p[2])
                s += 4.0
        # lamps by rule only where nothing was measured
        if "lamp" not in kinds_present:
            side, s = 1, 10.0
            while s < length:
                i = int(np.searchsorted(line.s, s))
                if i < n and surf.town[i] and surf.keep[side][min(i, n - 2)]:
                    _, p = self.along(s, side * (surf.edge[i] - 0.35))
                    self.add("lamp", p[0], p[1], heading_yaw(-side * line.right[i]), z=p[2] + 0.1)
                    side = -side
                s += 32.0
        if "sign_town" not in kinds_present:
            change = np.nonzero(np.diff(surf.town.astype(int)))[0]
            for i in change:
                entering = surf.town[i + 1]
                p = line.at(i, surf.edge[i] + 0.9)
                self.add("sign_town", p[0], p[1], heading_yaw(line.dir[i]))
        self.measured(measured)

    def measured(self, items):
        """furniture.json from measured data: nearest sensible place outside the corridor.

        `heading` is the compass direction the front faces (sign face, lamp arm)."""
        if not items:
            return
        pts = np.array([(f["e"], f["n"]) for f in items])
        i, s, lat = self.line.project(pts)
        placed = {}
        for f, k, off, ss, p in zip(items, i, lat, s, pts):
            kind = f["kind"]
            if abs(off) > (25 if kind == "bin" else 60) or not -5 < ss < self.line.s[-1] + 5:
                continue
            edge = self.surf.barrier[k] + (1.5 if kind == "power_pole" else 0.75)
            z = None
            if abs(off) < edge:
                off = math.copysign(edge, off if off else 1.0)
                q = self.line.at(k, off)
                p, z = q[:2], q[2]
            # one pole for signs mounted together, and no crowds of detections of one object
            gap = {"traffic_light": 5.0, "lamp": 8.0, "bin": 3.0}.get(kind, 2.5)
            near = placed.setdefault(kind, [])
            if any(math.hypot(*(p - q)) < gap for q in near):
                continue
            near.append(p)
            face = None
            if f.get("heading") is not None:
                h = math.radians(f["heading"])
                face = np.array([math.sin(h), math.cos(h)])
            if kind == "lamp":
                yaw = heading_yaw(face if face is not None else -math.copysign(1.0, off) * self.line.right[k])
            elif face is not None and kind not in ("bin", "power_pole"):
                yaw = heading_yaw(-face)
            else:
                yaw = heading_yaw(self.line.dir[k])
            self.add(kind, p[0], p[1], yaw, z=z)

    def parked_cars(self):
        """Unbranded parked cars on paved yards beside houses, bins next to garages."""
        cars = []
        rng = np.random.default_rng(23)
        for h in self.houses:
            if h.kind not in ("house", "garage", "shop", "hall") or rng.random() > (0.55 if h.kind == "garage" else 0.25):
                continue
            ring = np.array(h.footprint.minimum_rotated_rectangle.exterior.coords)[:4]
            e = ring[1] - ring[0] if np.linalg.norm(ring[1] - ring[0]) > np.linalg.norm(ring[2] - ring[1]) \
                else ring[2] - ring[1]
            axis = e / (np.linalg.norm(e) + 1e-9)
            normal = np.array([-axis[1], axis[0]])
            c = np.array(h.c[:2])
            for sign in rng.permutation([-1, 1]):
                p = c + normal * sign * (math.sqrt(h.footprint.area) / 2 + 2.0)
                body = np.array([p + axis * a + normal * b for a in (-2.3, 0, 2.3) for b in (-1.0, 1.0)])
                rgb = self.data.dop(p[0], p[1]).astype(float)
                if (self.clear_of_road(body, 0.6, 0.4).all() and rgb[1] < max(rgb[0], rgb[2]) * 1.04
                        and shapely.distance(shapely.points(body), self.union).min() > 0.25
                        and all(np.linalg.norm(p - q) > 4.6 for q in cars)):
                    cars.append(p)
                    tint = linear(np.array([int(CAR_PAINT[int(rng.integers(len(CAR_PAINT)))][i:i + 2], 16)
                                            for i in (1, 3, 5)]) / 255.0)
                    self.add("car_parked", *p, yaw=heading_yaw(axis * rng.choice([-1, 1])), tint=tint)
                    break
            if h.kind == "garage" and rng.random() < 0.5:
                p = c + axis * (math.sqrt(h.footprint.area) / 2 + 0.7)
                if self.clear_of_road(p[None], 0.4, 0.2)[0] and shapely.distance(shapely.points(p), self.union) > 0.4:
                    self.add("bin", *p, yaw=heading_yaw(normal))


def load_measured(folder):
    """furniture.json of the data worker, tolerant about key names."""
    path = os.path.join(folder, "furniture.json")
    if not os.path.exists(path):
        return []
    raw = json.load(open(path))
    if isinstance(raw, dict):
        raw = raw.get("items") or raw.get("features") or raw.get("furniture") or []
    known = ("lamp", "traffic_light", "sign_round", "sign_triangle", "sign_rect", "sign_town", "power_pole", "bin")
    out = []
    for f in raw:
        kind = f.get("kind") or f.get("type")
        e = f.get("e", f.get("x", f.get("easting")))
        n = f.get("n", f.get("y", f.get("northing")))
        if e is None and "lat" in f:
            e, n = (float(v) for v in geodata.utm32(f["lat"], f["lon"]))
        if kind in known and e is not None:
            out.append({"kind": kind, "e": float(e), "n": float(n), "heading": f.get("heading")})
    return out
