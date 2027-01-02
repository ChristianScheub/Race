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
from . import signs as G
from .road import HALF, RURAL_BARRIER, chunk_of

NOMINAL = {"tree_broad": 12.0, "tree_conifer": 14.0, "bush": 2.0}  # sizes of the kit meshes at scale 1
CAR_PAINT = ["#b9bcc0", "#b9bcc0", "#e8e8e6", "#e8e8e6", "#1c1e22", "#1c1e22", "#55585d", "#23406a", "#8c2722",
             "#2f5844", "#c9b48a"]
WHITE = (1.0, 1.0, 1.0)
REACH_TOWN = 20.0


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
        self.texts, self.towns = {}, None
        self.islands, self.stations, self.posts_at, self.corners = [], [], [], []
        self.walls = []  # (end, end, base height, height, stretch number) of garden walls
        self.start_s = 70.0
        self.crown_gap = 1.0  # wider for sections that are mostly forest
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
            for other in taken.query_ball_point(pts[k], (2.2 + 0.15 * h[k]) * self.crown_gap):
                dead[other] = True
        mean = np.array([84.0, 98.0, 66.0])
        for n, k in enumerate(pick):
            far = dist[k] > 70
            if far and n % (2 if dist[k] < 150 else 3):
                continue
            j, i = jj[k], ii[k]
            ring = ndsm[max(j - 2, 0):j + 3, max(i - 2, 0):i + 3]
            peaked = (h[k] - np.median(ring)) / h[k]
            dark = rgb[k].mean() < 68
            kind = "tree_conifer" if (dark and h[k] > 7) or peaked > 0.28 else "tree_broad"
            tint = np.clip(1.0 + (linear(np.clip(rgb[k], 30, 190)) / linear(mean) - 1.0) * 0.35, 0.7, 1.35)
            scale = float(np.clip(h[k] / NOMINAL[kind], 0.45, 1.35))
            if far:
                scale = min(scale * 1.2, 1.45)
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
            # far from the road the ground is coarse, and hedges would hover above it
            near = cKDTree(self.line.xy).query(centres)[0] < 150
            for q in centres[self.clear_of_road(centres, 0.6) & near]:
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

        self.verges(ndsm, xs, ys)
        self.field_hedges()

    def field_hedges(self):
        """Along some open stretches a hedge beyond the ditch."""
        line, surf = self.line, self.surf
        rng = np.random.default_rng(41)
        for side in (-1, 1):
            chosen = rng.random(int(line.s[-1] // 40) + 2) < 0.18
            s = np.arange(0.0, line.s[-1], 2.0)
            i = np.clip(np.searchsorted(line.s, s), 0, len(line) - 1)
            sel = surf.open[i] & chosen[(s // 40).astype(int)]
            pts = line.xy[i] + line.right[i] * (side * (surf.edge[i] + 3.6))[:, None]
            sel &= self.clear_of_road(pts, 0.8) & (shapely.distance(shapely.points(pts), self.union) > 3)
            for k in np.nonzero(sel)[0]:
                self.add("hedge", *pts[k], yaw=heading_yaw(line.dir[i[k]]), scale=rng.uniform(0.8, 1.25))

    def verges(self, ndsm, xs, ys):
        """Grass in three rows beside the road, and a closed edge where the road runs through a wood."""
        line, n = self.line, len(self.line)
        stations = np.arange(0.0, line.s[-1], 1.5)
        idx = np.clip(np.searchsorted(line.s, stations), 0, n - 1)
        for side in (-1, 1):
            for row, reach in enumerate((0.35, 1.8, 3.3)):
                off = side * (self.surf.edge[idx] + reach + self.rng.uniform(-0.25, 0.25, len(idx)))
                pts = line.xy[idx] + line.right[idx] * off[:, None] + line.dir[idx] * self.rng.uniform(-0.5, 0.5, (len(idx), 1))
                green, _ = self.green(pts)
                ok = green & self.clear_of_road(pts, 0.2, 0.15) & ~line.bridge[idx]
                if not hasattr(self, "by_side_roads"):
                    self.by_side_roads = shapely.STRtree(tiles_of(self.surf.side_union.buffer(1.0, quad_segs=2)))
                ok[self.by_side_roads.query(shapely.points(pts), predicate="intersects")[0]] = False
                if row == 0:
                    ok &= ~self.surf.town[idx]  # pavement there
                ok &= shapely.distance(shapely.points(pts), self.union) > 0.4
                for p in pts[ok]:
                    # the first row is the mown strip (the kit draws scale < 0.75 short)
                    scale = self.rng.uniform(0.6, 0.74) if row == 0 else self.rng.uniform(0.8, 1.2)
                    self.add("grass", *p, yaw=self.rng.uniform(0, 6.3), scale=scale)

        def canopy(pts):
            i = np.clip((pts[:, 0] - xs[0]).astype(int), 0, len(xs) - 1)
            j = np.clip((ys[0] - pts[:, 1]).astype(int), 0, len(ys) - 1)
            return ndsm[j, i]

        # where the surface model shows a wood close by: bushes, young trees and some firs in front of it
        for side in (-1, 1):
            for step, reach, kind, lo, hi in ((3.4, 1.2, "bush", 0.8, 1.5), (10.0, 3.2, "tree_broad", 0.55, 0.85),
                                              (19.0, 4.5, "tree_conifer", 0.5, 0.8)):
                stations = np.arange(self.rng.uniform(0, step), line.s[-1], step)
                idx = np.clip(np.searchsorted(line.s, stations), 0, n - 1)
                edge = side * self.surf.edge[idx]
                wood = np.mean([canopy(line.xy[idx] + line.right[idx] * (edge + side * d)[:, None])
                                for d in (4.0, 8.0, 13.0)], axis=0) > 5.0
                off = edge + side * (reach + self.rng.uniform(-0.5, 0.8, len(idx)))
                pts = line.xy[idx] + line.right[idx] * off[:, None] + line.dir[idx] * self.rng.uniform(-1, 1, (len(idx), 1))
                ok = wood & self.clear_of_road(pts, 0.8) & ~line.bridge[idx]
                ok &= shapely.distance(shapely.points(pts), self.union) > 1.5
                for p in pts[ok]:
                    self.add(kind, *p, yaw=self.rng.uniform(0, 6.3), scale=self.rng.uniform(lo, hi))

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
        from shapely.strtree import STRtree
        homes = STRtree([h.footprint for h in self.houses])
        for side in (-1, 1):
            stations = np.arange(2.0, length - 2, 4.0)
            idx = np.clip(np.searchsorted(line.s, stations), 0, n - 2)
            # a house close to this side of the road: a garden boundary belongs there, not a guard rail
            beside = line.xy[idx] + line.right[idx] * (side * (surf.edge[idx] + 7.0))[:, None]
            near = np.zeros(len(idx), bool)
            near[homes.query(shapely.points(beside), predicate="dwithin", distance=9.0)[0]] = True
            near = np.convolve(near.astype(float), np.ones(5), "same") > 0
            mouth = ~surf.keep[side][idx]
            rail = surf.rail[side][idx] & ~near & ~mouth
            # rails shorter than 24 m look lost
            k = 0
            while k < len(rail):
                e = k
                while e < len(rail) and rail[e] == rail[k]:
                    e += 1
                if rail[k] and e - k < 5:
                    rail[k:e] = False
                k = e
            for k, (i, s) in enumerate(zip(idx, stations)):
                if mouth[k] and not line.bridge[i]:
                    if not mouth[max(k - 1, 0)] or not mouth[min(k + 1, len(mouth) - 1)]:
                        _, p = self.along(s, side * (surf.barrier[i] + 0.05))
                        self.add("delineator", p[0], p[1], heading_yaw(line.dir[i]), z=p[2])
                elif rail[k]:
                    _, p = self.along(s, side * (RURAL_BARRIER + 0.15))
                    # the beam of the kit's rail faces local -X: the road
                    self.add("guard_rail", p[0], p[1], heading_yaw(side * line.dir[i]), z=p[2])
            self.gardens(side, stations, idx, near & ~mouth & ~line.bridge[idx], homes)
            # delineator posts every 50 m outside villages, just where no car can reach
            for s in np.arange(25.0 if side > 0 else 0.0, length, 50.0):
                i = int(np.clip(np.searchsorted(line.s, s), 0, n - 2))
                if not surf.town[i] and surf.keep[side][i] and not line.bridge[i]:
                    p = line.at(i, side * (surf.barrier[i] + 0.05))
                    self.add("delineator", p[0], p[1], heading_yaw(line.dir[i]), z=p[2])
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
        self.signs(measured)
        self.measured(measured)

    def gardens(self, side, stations, idx, wanted, homes):
        """Fence, hedge or low wall along properties, one choice per stretch of about 20 m."""
        line, surf = self.line, self.surf
        rng = np.random.default_rng(31 + side)
        choice = rng.choice(["fence", "hedge", "wall", "open"], size=int(line.s[-1] // 20) + 2, p=[0.34, 0.26, 0.26, 0.14])
        for s, i, ok in zip(stations, idx, wanted):
            what = choice[int(s // 20)]
            if not ok or what == "open":
                continue
            off = side * (surf.edge[i] + 0.7)
            ends = np.array([line.at(i, off)[:2] + line.dir[i] * d for d in (-2.0, 0.0, 2.0)])
            if not self.clear_of_road(ends, 0.2, 0.5).all() or len(homes.query(shapely.points(ends), predicate="dwithin",
                                                                               distance=0.5)[0]):
                continue
            if what == "wall":
                z = min(self.ground(*ends[0]), self.ground(*ends[2])) - 0.15
                self.walls.append((ends[0], ends[2], z, float(rng.uniform(0.55, 0.9)), int(s // 20)))
            else:
                for d in (-1.0, 1.0):
                    p = line.at(i, off)[:2] + line.dir[i] * d
                    self.add(what, p[0], p[1], heading_yaw(line.dir[i]), scale=1.0)

    def signs(self, measured):
        """Sign posts by the rules of trackgen/signs.py."""
        line, surf = self.line, self.surf

        def place(kind, p, drive, text):
            z = self.ground(*p)
            self.texts[(kind, round(float(p[0]), 2), round(float(p[1]), 2))] = text
            self.add(kind, p[0], p[1], heading_yaw(drive), z=z - 0.03)

        posts = G.posts(line, surf, [f for f in measured if f["kind"].startswith("sign") and f["kind"] != "sign_town"],
                        self.start_s)
        for q in posts:
            i = int(np.clip(np.searchsorted(line.s, q["s"]), 0, len(line) - 1))
            place("sign", q["p"], line.dir[i] * q["forward"], "\n".join(q["values"]))
        taken = self.posts_at = [float(q["s"]) for q in posts]
        # town signs where real ones were seen: entering where the houses lie ahead
        done = []
        for f in measured:
            if f["kind"] != "sign_town":
                continue
            i, s, lat = line.project(np.array([(f["e"], f["n"])]))
            k, ss = int(i[0]), float(s[0])
            if abs(lat[0]) > REACH_TOWN or not 20 < ss < line.s[-1] - 20 or line.bridge[k]:
                continue
            span = int(200 / 2)
            ahead, behind = surf.town[k:k + span].mean(), surf.town[max(k - span, 0):k + 1].mean()
            if abs(ahead - behind) < 0.25:
                continue  # no town limit to be seen in the houses
            inward = 1 if ahead > behind else -1
            name = self.towns.name_at(line.xy[int(np.clip(k + inward * 150, 0, len(line) - 1))])
            for forward in (1, -1):
                if not name or any(abs(ss - o[0]) < 300 and o[1] == forward for o in done) or not G.fits(taken, ss):
                    continue
                done.append((ss, forward))
                kind = "sign_town" if forward == inward else "sign_town_end"
                place(kind, line.at(k, forward * (surf.barrier[k] + 0.6))[:2], line.dir[k] * forward, name)
                taken.append(ss)
        # a yellow direction sign before real junctions with another classified road
        junctions = []
        for side in surf.net.sides:
            if side["class"] not in ("primary", "secondary", "tertiary"):
                continue
            i, s, lat = line.project(side["xy"])
            at = s[(np.abs(lat) < 7) & (s > 150) & (s < line.s[-1] - 50)]
            if len(at) and np.abs(lat).max() > 20:
                junctions.append(float(at[0]))
        last = -1e9
        for at in sorted(junctions):
            if at - last < 250:
                continue
            last = at
            k = int(np.searchsorted(line.s, at - 70))
            text = self.towns.ahead(line.xy[k], 1)
            if text and not line.bridge[k] and all(abs(line.s[k] - o) > 15 for o in taken) and G.fits(taken, line.s[k]):
                taken.append(float(line.s[k]))
                place("sign_way", line.at(k, surf.barrier[k] + 0.8)[:2], line.dir[k], "\n".join("ahead|" + t for t in text))

    def measured(self, items):
        """furniture.json from measured data: at least 1 m behind the barrier or kerb line, on its side.

        `heading` is the compass direction the front faces (sign face, lamp arm). Detections of one
        object are merged, traffic lights are thinned to a plausible number of poles per junction."""
        if not items:
            return
        items = [f for f in items if not f["kind"].startswith("sign")
                 and not any(w in str(f.get("value", "")) for w in ("roadworks", "temporary"))]
        pts = np.array([(f["e"], f["n"]) for f in items])
        i, s, lat = self.line.project(pts)
        placed, lights, lamps = {}, [], []
        for f, k, off, ss, p in zip(items, i, lat, s, pts):
            kind = f["kind"]
            # measured bins stood where cars or walls are now; bins come from the houses instead
            if kind == "bin" or abs(off) > 60 or not -5 < ss < self.line.s[-1] + 5:
                continue
            edge = self.surf.barrier[k] + (1.6 if kind == "power_pole" else 1.05)
            z = None
            if abs(off) < edge:
                off = math.copysign(edge, off if off else 1.0)
                p = self.line.at(k, off)[:2]
            if self.line.bridge[k]:
                continue  # nothing to stand on beside a bridge deck
            # nothing in front of the start grid, inside a house or on a side road
            if self.start_s - 60 < ss < self.start_s + 20:
                continue
            if shapely.contains_xy(self.union, p[0], p[1]) or shapely.contains_xy(self.surf.paved, p[0], p[1]) and abs(off) > self.surf.edge[k]:
                continue
            gap = {"traffic_light": 8.0, "lamp": 8.0}.get(kind, 3.0)
            near = placed.setdefault(kind, [])
            if any(math.hypot(*(p - q)) < gap for q in near):
                continue
            if kind == "lamp":
                side = 1 if off > 0 else -1
                if any(s_ == side and abs(a - ss) < 27 for s_, a in lamps):
                    continue
                lamps.append((side, ss))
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
            if kind == "traffic_light":
                lights.append((p, yaw, z, float(ss)))
            else:
                self.add(kind, p[0], p[1], yaw, z=z)
        # junctions: lights within 60 m of each other; keep at most 6, spread out as far as possible
        lights.sort(key=lambda l: l[3])
        groups = []
        for light in lights:
            if groups and light[3] - groups[-1][0][3] < 150.0:
                groups[-1].append(light)
            else:
                groups.append([light])
        mouths = self.line.s[:-1][~(self.surf.keep[-1] & self.surf.keep[1])]
        for group in groups:
            # only at a real junction, and only the poles of one crossing
            at = [g for g in group if len(mouths) and np.abs(mouths - g[3]).min() < 30.0]
            if not at:
                continue
            group = [g for g in at if g[3] - at[0][3] < 45.0]
            keep = [group[0]]
            while len(keep) < min(4, len(group)):
                far = max(group, key=lambda g: min(math.hypot(*(g[0] - k[0])) for k in keep))
                if min(math.hypot(*(far[0] - k[0])) for k in keep) < 11.0:
                    break
                keep.append(far)
            for p, yaw, z, _ in keep:
                self.add("traffic_light", p[0], p[1], yaw, z=z)

    def junction_furniture(self):
        """Keep-right signs on the islands and petrol stations where open data knows one."""
        line, surf = self.line, self.surf
        for isle in self.islands:
            ring = np.array(isle.exterior.coords)[:-1]
            i, s, lat = line.project(ring)
            far = np.nonzero(np.abs(lat) > surf.barrier[i] + 0.7)[0]
            if not len(far):
                continue
            k = far[np.argmin(s[far])]  # the tip that the driver meets first
            p = ring[k] * 0.85 + np.array(isle.centroid.coords[0]) * 0.15
            i2, _, lat2 = line.project(p)
            at = float(line.s[i2[0]])
            if abs(lat2[0]) > surf.barrier[i2[0]] + 0.6 and G.fits(self.posts_at, at):
                self.posts_at.append(at)
                self.texts[("sign", round(float(p[0]), 2), round(float(p[1]), 2))] = "regulatory--keep-right--g1"
                self.add("sign", p[0], p[1], heading_yaw(line.dir[i[k]]))
        self.guides()
        self.single_plates()
        self.petrol_stations()

    def guides(self):
        """At the sharp corners: arrows and a yield line on the approach, a yellow plate before them and a
        guard rail along the far side of the through road."""
        line, surf = self.line, self.surf

        def put(kind, p, d, text="", lift=0.005, z=None):
            if text:
                self.texts[(kind, round(float(p[0]), 2), round(float(p[1]), 2))] = text
            self.add(kind, p[0], p[1], heading_yaw(d), z=z)

        for lay in self.corners:
            node, v, near = lay["node"], lay["v"], lay["near"]
            # where our approach reaches the edge line of the crossing road
            stop = lay["k"]
            while stop > 0 and float((line.xy[stop] - node) @ near) < 6.6:
                stop -= 1
            right = lay["turn"] < 0
            for back, kind, text in ((0.0, "mark_yield", ""), (15.0, "mark_arrow", "2" if right else "1"),
                                     (35.0, "mark_arrow", "2" if right else "1")):
                i = int(np.searchsorted(line.s, line.s[stop] - back))
                p = line.at(i, 2.6 if right else 1.8)
                put(kind, p[:2], line.dir[i], text, z=p[2] + 0.008)
            i = int(np.searchsorted(line.s, line.s[stop] - 70.0))
            towns = self.main_goals.ahead(line.xy[lay["k"]], 1, 1) if self.main_goals else []
            if towns:
                self.items = [it for it in self.items
                              if not (it[0] == "sign_way" and math.hypot(it[1] - line.xy[i][0], it[2] - line.xy[i][1]) < 60)]
                p = line.at(i, surf.barrier[i] + 0.9)
                self.items = [it for it in self.items
                              if not (it[0].startswith("sign") and math.hypot(it[1] - p[0], it[2] - p[1]) < 30)]
                other = G.toward(self.towns_named, node, -v)  # where the road we leave goes
                text = ("right|" if right else "left|") + towns[0]
                if other:
                    text += "\n" + ("left|" if right else "right|") + other
                # nothing grows between the driver and the plate
                for j in range(max(i - 20, 0), i):
                    q = line.at(j, surf.barrier[j] + 0.9)
                    self.items = [it for it in self.items
                                  if it[0].startswith("sign") or math.hypot(it[1] - q[0], it[2] - q[1]) > 3.5]
                put("sign_way", p[:2], line.dir[i], text)
            # rows of red and white boards on the rail, exactly where we look on the way in
            u = lay["u"]
            ahead = node + u * (7.0 / max(float(-u @ near), 0.35))
            for t in (-5.0, 0.0, 5.0):
                p = node - near * 7.0 + v * (float((ahead - node) @ v) + t)
                put("curve_board", p[:2], u, "right-row" if right else "left-row",
                    z=float(surf.height(p[None])[0]))
            d = np.array([near[1], -near[0]])  # the rail's beam then faces the road
            # nothing else stands on the far side, then the rail
            for t in np.arange(-18.0, 22.0, 4.0):
                p = node - near * 7.2 + v * t
                self.items = [it for it in self.items
                              if it[0].startswith("sign") or it[0] == "curve_board" or math.hypot(it[1] - p[0], it[2] - p[1]) > 3.0]
                put("guard_rail", p, d, z=float(surf.height(p[None])[0]))
            # and the road we do not drive is closed, 18 m from the node
            d = np.array([v[1], -v[0]])
            for t in (-4.0, 0.0, 4.0):
                p = node - v * 18.0 + near * t
                self.items = [it for it in self.items if math.hypot(it[1] - p[0], it[2] - p[1]) > 2.5]
                put("guard_rail", p, d, z=float(surf.height(p[None])[0]))

    def single_plates(self):
        kept = []
        for it in list(self.items):
            if it[0] not in ("sign_way", "sign_town", "sign_town_end"):
                continue
            if any(math.hypot(it[1] - o[1], it[2] - o[2]) < 9.0 for o in kept):
                self.items.remove(it)
            else:
                kept.append(it)

    def petrol_stations(self):
        """The model on the levelled forecourt; nothing else stands on it."""
        for n, st in enumerate(self.stations):
            at, axis, across = st["at"], st["axis"], st["across"]

            def off_forecourt(it):
                rel = np.array([it[1], it[2]]) - at
                if abs(rel @ axis) > 14.5 or rel @ across > 12.0:
                    return True
                # no hedge or bush between the forecourt and the road either
                return rel @ across < (-18.0 if it[0] in ("hedge", "bush", "fence", "tree_broad") else -12.0)

            self.items = [it for it in self.items if off_forecourt(it)]
            self.texts[("petrol_station", round(float(at[0]), 2), round(float(at[1]), 2))] = str(n % 2)
            self.add("petrol_station", at[0], at[1], heading_yaw(-across), z=st["z"] + 0.02)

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
                i, _, lat = self.line.project(p)
                if self.clear_of_road(p[None], 2.5, 0.5)[0] and 0.5 < shapely.distance(shapely.points(p), self.union) < 3.0:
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
            out.append({"kind": kind, "e": float(e), "n": float(n), "heading": f.get("heading"), "value": f.get("value")})
    return out
