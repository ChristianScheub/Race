"""Alpine Pass: a climbing sprint with switchbacks, in the photo look."""
import json
import math
import os

import bpy
import numpy as np

import impostor
import showcase
from harbor import ROOT, Harbor
from layouts import ALPINE, ALPINE_HEIGHTS
from path import Track, yaw_deg
from scene import B, Mesh, add, export, material, reset

ID = "alpine_pass"
OUT = os.path.join(ROOT, "assets", "tracks", ID)
HALF, WALL = 5.5, 8.3


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def value_noise(seed, scale):
    table = np.random.default_rng(seed).random((64, 64))

    def f(x, z, octaves=4):
        total, amp, norm = 0.0, 1.0, 0.0
        for o in range(octaves):
            u, v = np.asarray(x) / scale * 2 ** o, np.asarray(z) / scale * 2 ** o
            i, j = np.floor(u).astype(int), np.floor(v).astype(int)
            a, b = smooth(u - i), smooth(v - j)
            p = lambda di, dj: table[(j + dj) % 64, (i + di) % 64]  # noqa: E731
            total += amp * ((p(0, 0) * (1 - a) + p(1, 0) * a) * (1 - b) + (p(0, 1) * (1 - a) + p(1, 1) * a) * b)
            norm += amp
            amp *= 0.5
        return total / norm

    return f


class Alpine(Harbor):
    wall = WALL
    half = HALF

    def __init__(self, sources):
        # the fir cards are rendered first: rendering uses its own Blender scene
        tex = os.path.join(OUT, "tex")
        os.makedirs(tex, exist_ok=True)
        self.cards = {"fir_a": impostor.render(sources, "fir_sapling_medium", os.path.join(tex, "fir_a.png"), 0),
                      "fir_b": impostor.render(sources, "fir_sapling_medium", os.path.join(tex, "fir_b.png"), 1),
                      "tuft": impostor.render(sources, "grass_medium_02", os.path.join(tex, "tuft.png"), 0, (512, 256))}
        if type(self) is Alpine:
            self.cards["leaf_a"] = impostor.render(sources, "tree_small_02", os.path.join(tex, "leaf_a.png"), 0, (1024, 1024))
            self.cards["pine_a"] = impostor.render(sources, "pine_sapling_small", os.path.join(tex, "pine_a.png"), 0)
            for key, model in (("fern", "fern_02"), ("bush_a", "shrub_01"), ("bush_b", "shrub_02")):
                self.cards[key] = impostor.render(sources, model, os.path.join(tex, key + ".png"), 0, (512, 512))
        self.cards["grove"] = impostor.grove([os.path.join(tex, n + ".png") for n in ("fir_a", "fir_b")],
                                             os.path.join(tex, "grove.png"))
        reset()
        self.sources = sources
        self.rng = np.random.default_rng(202)
        self.track = Track(ALPINE, False, ALPINE_HEIGHTS, smooth_m=90, runout=320.0)
        self.length = self.track.length
        # features are placed along the course itself, not along the roll-out behind it
        self.course = self.track.course
        self.start, self.finish = 70.0, self.course - 80.0
        self.chunks, self.lights, self.taken, self.prefabs, self.count = {}, [], [], {}, {}
        self.houses_trees = []
        self.big = value_noise(31, 620.0)
        self.mid = value_noise(32, 140.0)

    # ------------------------------------------------------------- terrain
    def natural(self, x, z, d):
        p = self.track.p
        order = np.argsort(p[:, 2])
        base = np.interp(z, p[order, 2], p[order, 1]) - 1.0
        rise = smooth((d - 20) / 230) * (25 + 330 * np.clip(self.big(x, z, 6) - 0.3, 0, 1))
        valley = -smooth((d - 16) / 110) * 95 * smooth((x - 215) / 90)
        rough = smooth((d - 14) / 50) * (self.mid(x, z) - 0.5) * 26
        return base + rise * (1 - smooth((x - 215) / 110)) + valley + rough

    def heights(self, xs, zs, drop):
        """Terrain height grid that always stays below the road."""
        gx, gz = np.meshgrid(xs, zs)
        pts = np.stack([gx.ravel(), gz.ravel()], 1)
        dist, _ = self.track.nearest(pts)
        flat = self.half + (xs[1] - xs[0]) + 3.0
        ref = np.empty(len(pts))
        c, cy = self.track.p[:, [0, 2]], self.track.p[:, 1]
        for a in range(0, len(pts), 3000):
            d = np.sqrt(((pts[a:a + 3000, None, :] - c[None]) ** 2).sum(-1))
            w = 1.0 / np.maximum(d - flat, 0.4) ** 4
            ref[a:a + 3000] = (w * cy).sum(1) / w.sum(1)
        k = smooth((dist - flat) / 34.0)  # flat beside the road, natural further out
        h = (ref - drop) * (1 - k) + self.natural(pts[:, 0], pts[:, 1], dist) * k
        _, near = self.track.nearest(pts)
        s0, s1, side = self.drop_stretch()
        off = pts - self.track.p[near][:, [0, 2]]
        lateral = (off * self.track.right[near][:, [0, 2]]).sum(1) * side
        along = self.track.s[near]
        fade = smooth((along - s0 + 40) / 60) * smooth((s1 + 40 - along) / 60)
        # the start straight lies on flat ground, so that trees and sky fill the view
        h -= 16.0 * fade * smooth((lateral - self.wall - 1.0) / 16.0) * smooth((95.0 - dist) / 40.0) * smooth((dist - self.half - 2.0) / 9.0)
        h = self.open_start(pts, h, dist, flat)
        # steep steps of the grid show as saw teeth: smooth them away, never near the road
        h = h.reshape(gx.shape)
        free = smooth((dist.reshape(gx.shape) - flat) / 8.0)
        for _ in range(4):
            wide = np.pad(h, 1, mode="edge")
            mean = sum(wide[1 + i:wide.shape[0] - 1 + i, 1 + j:wide.shape[1] - 1 + j]
                       for i in (-1, 0, 1) for j in (-1, 0, 1)) / 9.0
            h = h + (mean - h) * free
        return gx, gz, h, dist.reshape(gx.shape)

    def open_start(self, pts, h, dist, flat):
        """Keeps the land around the start straight low, so trees and sky fill the view there, not
        walls of rock. Measured from that straight only: higher parts of the road lie nearby."""
        if self.track.closed:
            return h  # only the alpine sprint has a start straight to open up
        first = self.track.s < 420.0
        c, cy = self.track.p[first][:, [0, 2]], self.track.p[first][:, 1]
        away, road = np.empty(len(pts)), np.empty(len(pts))
        for a in range(0, len(pts), 3000):
            d = np.sqrt(((pts[a:a + 3000, None, :] - c[None]) ** 2).sum(-1))
            nearest = d.argmin(1)
            away[a:a + 3000], road[a:a + 3000] = d.min(1), cy[nearest]
        ceiling = road - 0.5 + np.maximum(away - 50.0, 0.0) * 0.1
        # other parts of the road keep their own ground
        keep = smooth((420.0 - away) / 150.0) * smooth((dist - flat) / 25.0)
        return h - np.maximum(h - ceiling, 0.0) * keep

    def drop_stretch(self):
        """Stretch whose downhill side opens onto the valley: (from, to, side)."""
        s0, s1 = self.course * 0.70, self.course * 0.77
        right = self.track.at((s0 + s1) / 2)[2]
        return s0, s1, 1 if right[2] > 0 else -1

    def retaining_wall(self):
        s0, s1, side = self.drop_stretch()
        for s in np.arange(s0 - 10, s1 + 10, 4.0):
            a, b = self.at(s, side * (self.wall + 0.7)), self.at(s + 4.0, side * (self.wall + 0.7))
            out_a, out_b = self.frame(s)[2] * side, self.frame(s + 4.0)[2] * side
            m = self.chunk("Retain", a)
            low_a, low_b = a + out_a * 2.2 - [0, 15, 0], b + out_b * 2.2 - [0, 15, 0]
            m.face([a + [0, 0.25, 0], b + [0, 0.25, 0], low_b, low_a], "stone",
                   [(s / 4, 4), ((s + 4) / 4, 4), ((s + 4) / 4, 0), (s / 4, 0)])
            m.face([a - out_a * 0.5 + [0, 0.02, 0], b - out_b * 0.5 + [0, 0.02, 0], b + [0, 0.25, 0], a + [0, 0.25, 0]],
                   "concrete")

    def grid_object(self, name, gx, gz, h, keep):
        """Smooth mesh from the cells of a height grid selected by `keep`."""
        rows, cols = h.shape
        used = {}
        verts, faces = [], []

        def vertex(i, j):
            if (i, j) not in used:
                used[(i, j)] = len(verts)
                verts.append(B((gx[i, j], h[i, j], gz[i, j])))
            return used[(i, j)]

        for i in range(rows - 1):
            for j in range(cols - 1):
                if keep[i, j]:
                    faces.append([vertex(i + 1, j), vertex(i + 1, j + 1), vertex(i, j + 1), vertex(i, j)])
        if not faces:
            return
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        me.materials.append(material("terrain"))
        me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
        me.update()
        add(me, name)

    def terrain(self):
        p = self.track.p
        lo, hi = p[:, [0, 2]].min(0) - 190, p[:, [0, 2]].max(0) + 190
        xs, zs = np.arange(lo[0], hi[0] + 7, 7.0), np.arange(lo[1], hi[1] + 7, 7.0)
        gx, gz, h, dist = self.heights(xs, zs, 0.55)
        self.grid = (xs, zs, h)
        self.skirt(gx, gz, h)
        cd = (dist[:-1, :-1] + dist[1:, 1:]) / 2
        near = cd < 45
        self.grid_object("Ground-col", gx, gz, h, near)
        block = 30
        for i in range(0, cd.shape[0], block):
            for j in range(0, cd.shape[1], block):
                part = ~near[i:i + block, j:j + block]
                self.grid_object(f"Terrain_{i}_{j}", gx[i:i + block + 1, j:j + block + 1],
                                 gz[i:i + block + 1, j:j + block + 1], h[i:i + block + 1, j:j + block + 1], part)
    def skirt(self, gx, gz, h):
        """Coarse ground from the edge of the terrain out to the horizon. It only ever falls, so it
        closes the world below the horizon without raising model hills into the sky photo."""
        lo_x, hi_x, lo_z, hi_z = gx[0, 0], gx[0, -1], gz[0, 0], gz[-1, 0]
        step, reach = 30.0, 2700.0
        xs = np.concatenate([np.arange(lo_x - reach, lo_x, step * 3), np.arange(lo_x, hi_x, step), [hi_x],
                             np.arange(hi_x + step, hi_x + reach, step * 3)])
        zs = np.concatenate([np.arange(lo_z - reach, lo_z, step * 3), np.arange(lo_z, hi_z, step), [hi_z],
                             np.arange(hi_z + step, hi_z + reach, step * 3)])
        fx, fz = np.meshgrid(xs, zs)
        ix = np.clip(np.searchsorted(gx[0], fx), 0, gx.shape[1] - 1)
        iz = np.clip(np.searchsorted(gz[:, 0], fz), 0, gz.shape[0] - 1)
        out = np.hypot(np.maximum(np.maximum(lo_x - fx, fx - hi_x), 0), np.maximum(np.maximum(lo_z - fz, fz - hi_z), 0))
        # further out it comes back up to just below the nearest road, so that no band of empty
        # air opens between the ground and the horizon
        near = self.track.nearest(np.stack([fx.ravel(), fz.ravel()], 1))[1]
        road = self.track.p[near, 1].reshape(fx.shape)
        k = smooth(out / 350.0)
        fh = (h[iz, ix] - 0.4) * (1 - k) + (road - 5.0) * k
        inside = (fx[:-1, :-1] >= lo_x) & (fx[1:, 1:] <= hi_x) & (fz[:-1, :-1] >= lo_z) & (fz[1:, 1:] <= hi_z)
        self.grid_object("Skirt", fx, fz, fh, ~inside)

    def height(self, x, z):
        xs, zs, h = self.grid
        fx = np.clip((x - xs[0]) / (xs[1] - xs[0]), 0, len(xs) - 1.001)
        fz = np.clip((z - zs[0]) / (zs[1] - zs[0]), 0, len(zs) - 1.001)
        i, j = int(fx), int(fz)
        fx, fz = fx - i, fz - j
        return float((h[j, i] * (1 - fx) + h[j, i + 1] * fx) * (1 - fz) + (h[j + 1, i] * (1 - fx) + h[j + 1, i + 1] * fx) * fz)

    # ------------------------------------------------------- road and rails
    def road(self):
        t = self.track
        lat = [-WALL - 0.3, -HALF - 0.6, -HALF, 0, HALF, HALF + 0.6, WALL + 0.3]
        lift = [-0.06, 0, 0, 0, 0, 0, -0.06]
        rows = [[t.offset(i, l, y) for l, y in zip(lat, lift)] for i in range(t.n)]
        whole = self.mesh("Road-col")
        for i in range(t.n - 1):
            part = self.mesh(f"Roadvis_{int(t.s[i] // 60)}")
            ti, tj = ((t.t[n][0] * 0.5 + 0.5, t.t[n][2] * 0.5 + 0.5, 0.0) for n in (i, i + 1))
            for k in range(len(lat) - 1):
                quad = [rows[i][k], rows[i][k + 1], rows[i + 1][k + 1], rows[i + 1][k]]
                uvs = [(lat[k], t.s[i]), (lat[k + 1], t.s[i]), (lat[k + 1], t.s[i + 1]), (lat[k], t.s[i + 1])]
                for m in (whole, part):
                    m.face(quad, "road", [(u / 3.0, v / 3.0) for u, v in uvs], colour=[ti, ti, tj, tj])

    def rails(self):
        """Galvanised W-beam guardrail with posts, and the collision walls behind it."""
        profile = [(0.0, 0.45), (-0.07, 0.52), (0.0, 0.60), (-0.07, 0.68), (0.0, 0.76)]
        wall = self.mesh("Barrier-colonly")
        for side in (-1, 1):
            for s in np.arange(0, self.length - 1, 4.0):
                s1 = min(s + 4.0, self.length)
                a, b = self.at(s, side * WALL), self.at(s1, side * WALL)
                ra, rb = self.frame(s)[2] * side, self.frame(s1)[2] * side
                m = self.chunk("Rail", a)
                for (d0, y0), (d1, y1) in zip(profile, profile[1:]):
                    m.face([a + ra * d0 + [0, y0, 0], b + rb * d0 + [0, y0, 0], b + rb * d1 + [0, y1, 0],
                            a + ra * d1 + [0, y1, 0]], "steel")
                post = a + ra * 0.07
                m.box("steel", post + [0, 0.35, 0], (0.1, 0.95, 0.1), yaw=self.frame(s)[3], colour=(0.55, 0.57, 0.6))
                m.box("emit", post + [0, 0.66, 0] - ra * 0.16, (0.05, 0.09, 0.05), colour=(0.5, 0.2, 0.02))
                q = [a + [0, -0.4, 0], b + [0, -0.4, 0], b + [0, 1.8, 0], a + [0, 1.8, 0]]
                wall.face(q, "steel")
                wall.face(q[::-1], "steel")
        for s in (0.0, self.length):
            a, b = self.at(s, -WALL, -0.4), self.at(s, WALL, -0.4)
            q = [a, b, b + [0, 2.2, 0], a + [0, 2.2, 0]]
            wall.face(q, "steel")
            wall.face(q[::-1], "steel")

    # ------------------------------------------------------------- nature
    def card(self, name, key, planes=3):
        """Crossed planes with the rendered tree; 1 m tall, scaled per copy."""
        width, frame = self.cards[key]
        w = width / frame / 2
        m = Mesh()
        for k in range(planes):
            a = k * np.pi / planes
            dx, dz = np.cos(a) * w, -np.sin(a) * w
            m.face([(-dx, 0, -dz), (dx, 0, dz), (dx, 1, dz), (-dx, 1, -dz)], key, [(0, 0), (1, 0), (1, 1), (0, 1)])
        me = m.data(name)
        # light the planes like a soft crown, not like three walls
        normals = [B((0, 1, 0.001))] * len(me.vertices)
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
        me.normals_split_custom_set_from_vertices(normals)
        self.prefabs[name] = me

    def scatter(self, count, box, dmin, dmax):
        x0, x1, z0, z1 = box
        pts = self.rng.random((count * 4, 2)) * [x1 - x0, z1 - z0] + [x0, z0]
        d, _ = self.track.nearest(pts)
        return pts[(d > dmin) & (d < dmax)][:count]

    def scaled(self, name, pos, yaw, scale):
        n = self.count.get(name, 0)
        self.count[name] = n + 1
        ob = add(self.prefabs[name], f"{name}_{n:04d}", pos, yaw)
        ob.scale = (scale, scale, scale)

    def foot(self, x, z, reach):
        """The lowest ground around a spot, so that nothing hovers on the downhill side."""
        return min(self.height(x + dx, z + dz) for dx, dz in ((0, 0), (reach, 0), (-reach, 0), (0, reach), (0, -reach)))

    def forest(self):
        self.card("TreeA", "fir_a")
        self.card("TreeB", "fir_b")
        self.card("Shrub", "fir_b")
        for x, z in self.houses_trees:
            if self.track.nearest([(x, z)])[0][0] > WALL + 6:
                self.scaled("TreeA", (x, self.height(x, z) - 0.4, z), self.rng.uniform(0, 6.3), self.rng.uniform(7, 11))
        self.card("Tuft", "tuft")
        side_band = (self.track.p[:, 0].min() - 40, self.track.p[:, 0].max() + 40,
                     self.track.p[:, 2].min() - 40, self.track.p[:, 2].max() + 40)
        for x, z in self.scatter(3200, side_band, WALL + 1.0, 30):
            self.scaled("Tuft", (x, self.height(x, z) - 0.05, z), self.rng.uniform(0, 6.3), self.rng.uniform(0.45, 1.1))
        # tufts also in the strip between the gravel and the guardrail
        for s in np.arange(3.0, self.length - 3, 4.5):
            for side in (-1, 1):
                q = self.at(s + self.rng.uniform(-1, 1), side * self.rng.uniform(WALL + 0.35, WALL + 0.95), -0.45)
                self.scaled("Tuft", q, self.rng.uniform(0, 6.3), self.rng.uniform(0.3, 0.6))
        p = self.track.p
        box = (p[:, 0].min() - 170, p[:, 0].max() + 170, p[:, 2].min() - 150, p[:, 2].max() + 120)
        wood = value_noise(41, 150.0)
        placed = 0
        for x, z in self.scatter(9000, box, WALL + 5.0, 75):
            y = self.height(x, z)
            if wood(x, z) < 0.45 or y > 170 or any((x - a) ** 2 + (z - b) ** 2 < r * r for a, b, r in self.taken):
                continue
            self.scaled(("TreeA", "TreeB")[placed % 2], (x, y - 0.5, z), self.rng.uniform(0, 6.3), self.rng.uniform(8, 17))
            placed += 1
            if placed >= 2600:
                break
        for x, z in self.scatter(1500, box, WALL + 2.0, 30):
            self.scaled("Shrub", (x, self.height(x, z) - 0.15, z), self.rng.uniform(0, 6.3), self.rng.uniform(0.7, 2.2))

    def woods(self):
        """Forest on the slopes away from the road: cards that each show a group of firs (four
        triangles a group, batched in large cells, no shadows)."""
        self.card("Woods", "grove", 2)
        stands, fine = value_noise(73, 230.0), value_noise(74, 70.0)
        xs, zs, _ = self.grid  # only where the fine ground is, the far skirt lies differently
        box = (xs[0] + 20, xs[-1] - 20, zs[0] + 20, zs[-1] - 20)
        placed = 0
        for x, z in self.scatter(60000, box, 55.0, 650.0):
            if stands(x, z) * 0.45 + fine(x, z) * 0.55 < 0.46 + 0.12 * self.rng.uniform():
                continue
            y = self.height(x, z)
            if y > 215 or any((x - a) ** 2 + (z - b) ** 2 < (r + 12) ** 2 for a, b, r in self.taken):
                continue
            tall = self.rng.uniform(10, 19)
            reach = tall * 0.4
            # stood on the ground under its middle: sunk to the lowest point, a card on a steep
            # slope showed only its tips. Where the ground drops too sharply no group stands.
            if y - self.foot(x, z, reach) > 0.45 * tall:
                continue
            self.scaled("Woods", (x, y - 0.07 * tall, z), self.rng.uniform(0, 6.3), tall)
            placed += 1
            if placed >= 6500:
                break

    def rocks(self):
        self.walls = []
        self.scan("boulder_01", 420, "Boulder", sharp=38.0)
        self.scan("rock_moss_set_01", 320, "Stones", sharp=38.0)
        p = self.track.p
        box = (p[:, 0].min() - 100, p[:, 0].max() + 100, p[:, 2].min() - 80, p[:, 2].max() + 80)
        for x, z in self.scatter(260, box, WALL + 4.0, 70):
            size = self.rng.uniform(0.8, 2.6)
            self.scaled("Boulder", (x, self.foot(x, z, 1.6) - 0.3 * size, z), self.rng.uniform(0, 6.3), size)
        for x, z in self.scatter(120, box, WALL + 6.0, 55):
            self.scaled("Stones", (x, self.foot(x, z, 1.2) - 0.2, z), self.rng.uniform(0, 6.3), self.rng.uniform(0.6, 1.3))
        for k, (f0, f1, side) in enumerate(((0.13, 0.2, -1), (0.37, 0.44, 1), (0.62, 0.66, -1),
                                            (0.79, 0.84, -1), (0.79, 0.84, 1))):
            self.cutting(k, self.course * f0, self.course * f1, side)

    def cliff_growth(self):
        """Scree, grass and bushes where the rock walls meet the ground, growth along their rim."""
        for side, s0, step, steps, levels, grid, ok in self.walls:
            for i in range(2, steps - 2):
                for name, near, far, small, big in (("Stones", 2.9, 3.6, 0.3, 0.7), ("Tuft", 1.3, 2.4, 0.9, 1.7),
                                                    ("BushA" if i % 3 else "BushB", 1.9, 3.0, 0.4, 0.9)):
                    if self.rng.uniform() < (0.45 if name.startswith("Bush") else 0.85):
                        q = self.at(s0 + i * step + self.rng.uniform(-0.6, 0.6), side * (self.wall + self.rng.uniform(near, far)))
                        self.scaled(name, (q[0], min(q[1], self.foot(q[0], q[2], 0.8)) - 0.1, q[2]),
                                    self.rng.uniform(0, 6.3), self.rng.uniform(small, big))
                if ok[i] and self.rng.uniform() < 0.4:  # growth along the rim
                    top = grid[i, levels] + (grid[i, levels + 1] - grid[i, levels]) * self.rng.uniform(0.05, 0.25)
                    self.scaled("BushA", (top[0], top[1] - 0.3, top[2]), self.rng.uniform(0, 6.3), self.rng.uniform(0.6, 1.3))

    def cutting(self, key, s0, s1, side):
        """A rock face right beside the road: buttresses and clefts, scree and boulders at its foot."""
        step, levels = 1.3, 18
        steps = int((s1 - s0) / step)
        grid = np.zeros((steps + 1, levels + 3, 3))
        ok = np.ones(steps + 1, bool)
        for i in range(steps + 1):
            s = s0 + i * step
            ramp = smooth(min(i, steps - i) / 14.0)
            tall = (5.0 + 16.0 * self.mid(s * 2.3, key * 40.0, 4)) * (0.12 + 0.88 * ramp)
            base = self.at(s, side * (self.wall + 2.4))
            out = self.frame(s)[2] * side
            cleft = max(0.0, 1.0 - abs(float(self.mid(s * 17.0, key * 91.0, 2)) - 0.5) * 16.0)
            for j in range(levels + 1):
                f = j / levels
                lump = (self.mid(s * 7.0 + j * 9.0, j * 23.0 + key, 4) - 0.45) * 2.0
                # broad buttresses and bays of uneven width under the small relief
                lump += (float(self.mid(s * 2.1, key * 13.0 + j * 1.5, 3)) - 0.5) * 4.5
                fine = (self.mid(s * 31.0, j * 71.0 + key, 3) - 0.5) * 1.3
                # beds of unequal thickness that dip along the wall; here and there a whole block
                # has broken out of one
                level = f * tall + (float(self.mid(s * 2.0, key * 7.0, 2)) - 0.5) * 6.0
                bed = int(np.searchsorted((1.4, 4.9, 6.1, 9.8, 14.6, 16.0), level))
                ledge = (0.0, 0.8, 0.2, 1.3, 0.4, 1.6, 0.7)[bed]
                broken = 1.3 if float(self.mid(s * 23.0, bed * 37.0 + key * 5.0, 2)) > 0.6 else 0.0
                depth = f * 3.2 + max(lump + fine + ledge + broken, -1.2) + cleft * 2.6 * (1.0 - 0.3 * f)
                lift = (self.mid(s * 13.0, j * 41.0, 3) - 0.5) * 0.7 if 0 < j < levels else 0.0
                if j == 0:
                    lift = -3.0  # well into the ground, so no daylight shows under the wall
                grid[i, j] = base + out * depth + [0, f * tall - 0.8 + lift, 0]
            for j, (back, drop) in enumerate(((7.0, 0.25), (17.0, 1.0)), levels + 1):
                rough = float(self.mid(s * 11.0, j * 53.0 + key, 3)) - 0.5
                q = grid[i, levels] + out * (back + rough * 7.0)
                q[1] = grid[i, levels][1] * (1 - drop) + (self.height(q[0], q[2]) - 1.0) * drop + (1.0 - drop) * (0.8 + rough * 5.0)
                grid[i, j] = q
            ok[i] = self.track.nearest(grid[i][:, [0, 2]])[0].min() > self.wall + 0.6
        verts = [B(v) for v in grid.reshape(-1, 3)]
        columns = levels + 3
        faces = []
        for i in range(steps):
            if not (ok[i] and ok[i + 1]):
                continue
            for j in range(columns - 1):
                a, b, c, d = i * columns + j, (i + 1) * columns + j, (i + 1) * columns + j + 1, i * columns + j + 1
                faces.append([a, b, c, d] if side > 0 else [d, c, b, a])
        me = bpy.data.meshes.new(f"Cutting_{key}")
        me.from_pydata(verts, [], faces)
        me.materials.append(material("cliff"))
        me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
        me.update()
        add(me, f"Cutting_{key}")
        self.walls.append((side, s0, step, steps, levels, grid, ok))
        for i in range(3, steps - 3, 2):
            q = self.at(s0 + i * step, side * (self.wall + self.rng.uniform(1.6, 2.6)))
            self.scaled("Boulder", (q[0], min(q[1], self.foot(q[0], q[2], 1.0)) - 0.3, q[2]),
                        self.rng.uniform(0, 6.3), self.rng.uniform(0.2, 0.75))
            if i % 6 == 3 and ok[i]:
                # behind the rim and bedded into it, never hanging over the edge
                top = grid[i, levels] + (grid[i, levels + 1] - grid[i, levels]) * 0.45
                self.scaled("Boulder", (top[0], top[1] - 0.8, top[2]), self.rng.uniform(0, 6.3), self.rng.uniform(0.6, 1.5))
            if i % 4 == 1:
                self.taken.append((q[0], q[2], 10.0))

    # ------------------------------------------------------------ landmarks
    def gallery(self, s0, length=56.0):
        m = self.mesh("Gallery")
        w = WALL + 0.9
        stain = [(1.0, 1.0, 1.0), (0.82, 0.8, 0.76), (0.92, 0.9, 0.87)]
        pieces = int(length / 3.5)
        for k in range(pieces):
            a, b = s0 + k * 3.5, s0 + (k + 1) * 3.5
            q = self.at
            tone = stain[(k * 7) % 3]
            m.face([q(a, -w - 1, 7.2), q(a, w + 1.3, 7.2), q(b, w + 1.3, 7.2), q(b, -w - 1, 7.2)], "tunnel", colour=tone)
            m.face([q(a, -w - 1, 6.5), q(b, -w - 1, 6.5), q(b, w + 1.3, 6.5), q(a, w + 1.3, 6.5)], "tunnel", colour=(0.6, 0.58, 0.55))
            for x in (-w - 1, w + 1.3):
                m.face([q(a, x, 6.4), q(b, x, 6.4), q(b, x, 7.5), q(a, x, 7.5)], "tunnel", colour=tone)
            m.face([q(a, -w, -0.4), q(b, -w, -0.4), q(b, -w, 6.5), q(a, -w, 6.5)], "tunnelstone")
            beam_at = (q(a, 0) + q(a, 0)) / 2
            m.box("tunnel", beam_at + [0, 6.25, 0], (w * 2 + 2.0, 0.55, 0.45), yaw=self.frame(a)[3], colour=(0.72, 0.7, 0.66))
            if k % 2 == 0:
                foot = q(a, w)
                m.box("tunnel", foot + [0, 0.35, 0], (1.3, 0.9, 1.3), yaw=self.frame(a)[3], colour=(0.75, 0.73, 0.7))
                m.tube("tunnel", foot + [0, 0.7, 0], foot + [0, 5.7, 0], 0.46, 0.36, sides=14)
                m.tube("tunnel", foot + [0, 5.7, 0], foot + [0, 6.5, 0], 0.36, 0.8, sides=14)
                m.box("emit", q(a + 1.7, 0, 6.2), (0.5, 0.1, 1.4), yaw=self.frame(a)[3], colour=(1.0, 0.75, 0.4))
        for s in (s0, s0 + pieces * 3.5):
            p, fwd, right, yaw = self.frame(s)
            m.box("stone", p + [0, 7.0, 0], (w * 2 + 2.8, 1.4, 0.8), yaw=yaw)
            m.box("tunnel", p + [0, 7.85, 0], (w * 2 + 3.2, 0.3, 1.1), yaw=yaw)

    def chalet(self, s, side, off, wide):
        p, fwd, right, yaw = self.frame(s)
        q = p + right * side * off
        if self.track.nearest([(q[0], q[2])])[0][0] < WALL + 7:
            return
        y = self.height(q[0], q[2])
        self.taken.append((q[0], q[2], 14.0))
        m = self.mesh(f"Chalet_{int(s)}_{side}")
        c = np.array([q[0], y, q[2]])
        front = -side  # the face towards the road

        def at(x, h, z):
            return c + right * x + fwd * z + [0, h, 0]

        def box(mat, x, h, z, sx, sh, sz, colour=(1, 1, 1)):
            m.box(mat, at(x, h, z), (sx, sh, sz), yaw=yaw, colour=colour)

        kind = int(self.count.get("houses", 0))
        self.count["houses"] = kind + 1
        wall_tone = [(1, 1, 1), (1.0, 0.9, 0.7), (0.78, 0.84, 0.9), (1.0, 0.82, 0.72)][kind % 4]
        wood_tone = [(1, 1, 1), (0.6, 0.45, 0.35), (0.85, 0.72, 0.6)][kind % 3]
        roof_tone = [(1, 1, 1), (1.25, 0.6, 0.45), (0.6, 0.65, 0.7)][(kind + 1) % 3]
        timber = kind % 3 == 1
        depth, eave, ridge = [8.0, 9.0, 7.2][kind % 3], 5.9, [8.6, 9.4, 8.2][kind % 3]
        # stone apron, fence, stacked firewood and a tree or two
        box("stone", 0, -0.55, 0, depth + 3.0, 1.0, wide + 3.0, (0.62, 0.6, 0.56))
        for z in np.arange(-wide / 2 - 3.0, wide / 2 + 3.1, 1.6):
            box("planks", front * (depth / 2 + 3.4), 0.4, z, 0.12, 1.1, 0.12, (0.5, 0.4, 0.3))
        for h in (0.45, 0.85):
            box("planks", front * (depth / 2 + 3.4), h, 0, 0.07, 0.1, wide + 6.0, (0.55, 0.45, 0.35))
        for row in range(4):
            for k in range(7):
                m.tube("planks", at(-2.0 + k * 0.3, 0.2 + row * 0.27, -wide / 2 - 0.9), at(-2.0 + k * 0.3, 0.2 + row * 0.27, -wide / 2 - 0.15),
                       0.14, sides=7, colour=(0.75, 0.55, 0.35))
        for end in (-1, 1):
            tree = at(-2.5, 0, end * (wide / 2 + 4.5))
            self.houses_trees.append((tree[0], tree[2]))
        box("stone", 0, 0.1, 0, depth + 0.3, 2.2, wide + 0.3)
        box("planks" if timber else "plaster", 0, 2.45, 0, depth, 2.5, wide, wood_tone if timber else wall_tone)
        box("planks", 0, 4.8, 0, depth + 0.25, 2.2, wide + 0.25, wood_tone)
        box("concrete", 0, 1.22, 0, depth + 0.06, 0.12, wide + 0.06, (0.3, 0.28, 0.26))
        for end in (-wide / 2 - 0.12, wide / 2 + 0.12):
            m.face([at(-depth / 2 - 0.12, eave, end), at(depth / 2 + 0.12, eave, end), at(0, ridge - 0.05, end)], "planks", colour=wood_tone)
            box("planks", 0, eave + 0.05, end, depth + 0.6, 0.2, 0.14, (0.6, 0.55, 0.5))
        reach = depth / 2 + 1.2
        for sx in (-1, 1):
            low, high = eave - 0.35, ridge + 0.1
            top = [at(sx * reach, low + 0.22, -wide / 2 - 1.1), at(sx * reach, low + 0.22, wide / 2 + 1.1),
                   at(0, high + 0.22, wide / 2 + 1.1), at(0, high + 0.22, -wide / 2 - 1.1)]
            under = [v - [0, 0.22, 0] for v in top]
            m.face(top, "rooftile", colour=roof_tone)
            m.face(under[::-1], "planks", colour=(0.55, 0.5, 0.45))
            for i, j in ((0, 1), (1, 2), (3, 0)):
                m.face([under[i], under[j], top[j], top[i]], "planks", colour=(0.45, 0.4, 0.36))
        box("stone", 1.6, ridge + 0.1, wide * 0.25, 0.8, 1.9, 0.8)
        box("concrete", 1.6, ridge + 1.15, wide * 0.25, 1.0, 0.18, 1.0)

        def window(x, h, z, along_x):
            # frame, recessed glass with glazing bars, shutters and a sill
            nx = np.sign(x) if not along_x else 0
            nz = np.sign(z) if along_x else 0

            def part(mat, du, dh, out, su, sh, st, colour=(1, 1, 1)):
                if along_x:
                    box(mat, x + du, h + dh, z + nz * out, su, sh, st, colour)
                else:
                    box(mat, x + nx * out, h + dh, z + du, st, sh, su, colour)

            part("steel", 0, 0, 0.02, 0.9, 1.1, 0.05, (0.05, 0.07, 0.1))
            for du in (-0.5, 0.0, 0.5):
                part("plaster", du, 0, 0.07, 0.09 if du else 0.05, 1.2, 0.09)
            for dh in (-0.6, 0.05, 0.6):
                part("plaster", 0, dh, 0.07, 1.09, 0.09 if dh != 0.05 else 0.05, 0.09)
            for du in (-0.85, 0.85):
                part("planks", du, 0, 0.09, 0.55, 1.2, 0.07, (0.25, 0.55, 0.35))
            part("concrete", 0, -0.7, 0.12, 1.25, 0.1, 0.24)

        for h, half_d in ((2.5, depth / 2), (4.75, depth / 2 + 0.13)):
            for z in np.arange(-wide / 2 + 1.6, wide / 2 - 1.0, 2.6):
                window(front * half_d, h, z, False)
            for end in (-1, 1):
                for x in (-2.0, 2.0):
                    window(x, h, end * (wide / 2 + (0.13 if h > 3 else 0.0)), True)
        box("planks", front * (depth / 2 + 0.75), 3.75, 0, 1.3, 0.16, wide + 0.3, (0.7, 0.62, 0.55))
        for z in np.arange(-wide / 2, wide / 2 + 0.1, 0.45):
            box("planks", front * (depth / 2 + 1.34), 4.25, z, 0.07, 0.9, 0.14, (0.75, 0.66, 0.58))
        box("planks", front * (depth / 2 + 1.34), 4.74, 0, 0.14, 0.1, wide + 0.3, (0.5, 0.42, 0.35))
        box("planks", front * (depth / 2 + 0.04), 2.2, wide / 2 - 0.9, 0.1, 2.1, 1.1, (0.45, 0.3, 0.22))

    def cable_car(self, s):
        m = self.mesh("CableCar")
        p, fwd, right, yaw = self.frame(s)
        ends = []
        dark = (0.12, 0.12, 0.14)
        for side in (-1, 1):
            q = p + right * side * 95
            ground = self.height(q[0], q[2])
            top = np.array([q[0], max(ground + 20, p[1] + 36), q[2]])
            legs = [(dx, dz) for dx in (-1, 1) for dz in (-1, 1)]

            def leg(k, f):
                dx, dz = legs[k]
                w = 3.2 * (1 - f) + 0.9 * f
                return np.array([q[0] + dx * w, ground - 1 + (top[1] - ground + 1) * f, q[2] + dz * w])

            for k in range(4):
                m.tube("steel", leg(k, 0), leg(k, 1), 0.22, sides=6)
            for n in range(5):
                for a_, b_ in ((0, 1), (1, 3), (3, 2), (2, 0)):
                    m.tube("steel", leg(a_, n / 5), leg(b_, (n + 1) / 5), 0.08, sides=3)
                    m.tube("steel", leg(a_, (n + 1) / 5), leg(b_, (n + 1) / 5), 0.08, sides=3)
            m.box("steel", top + [0, 0.3, 0], (4.0, 0.5, 4.0), yaw=yaw, colour=(0.55, 0.55, 0.58))
            for o in (-1.6, 1.6):
                m.tube("steel", top + fwd * o - right * 0.6 + [0, 0.8, 0], top + fwd * o + right * 0.6 + [0, 0.8, 0],
                       0.5, sides=12, colour=(0.6, 0.45, 0.05))
            ends.append(top + [0, 1.1, 0])
        a_, b_ = ends

        def rope(t, o):
            return a_ + (b_ - a_) * t + fwd * o - np.array([0, 9.0 * 4 * t * (1 - t), 0])

        for o in (-1.6, 1.6):
            for k in range(20):
                m.tube("steel", rope(k / 20, o), rope((k + 1) / 20, o), 0.07, sides=4, colour=dark)
        for t, o in ((0.3, -1.6), (0.62, 1.6)):
            hook = rope(t, o)
            floor = hook - [0, 5.4, 0]
            m.box("steel", hook, (1.0, 0.3, 0.5), yaw=yaw, colour=dark)
            m.tube("steel", hook, floor + [0, 3.0, 0], 0.11, sides=5, colour=dark)
            for h, w, d, colour in ((0.25, 2.5, 2.1, (0.55, 0.05, 0.04)), (0.75, 2.8, 2.35, (0.6, 0.06, 0.05)),
                                    (2.45, 2.8, 2.35, (0.6, 0.06, 0.05)), (2.85, 2.5, 2.1, (0.75, 0.75, 0.74))):
                m.box("steel", floor + [0, h, 0], (w, 0.5, d), yaw=yaw, colour=colour)
            m.box("steel", floor + [0, 1.6, 0], (2.72, 1.25, 2.28), yaw=yaw, colour=(0.04, 0.06, 0.09))
            for x in (-1.36, -0.45, 0.45, 1.36):
                for z in (-1.15, 1.15):
                    m.box("steel", floor + right * x + fwd * z + [0, 1.6, 0], (0.1, 1.3, 0.1), yaw=yaw, colour=(0.7, 0.7, 0.72))

    def landmarks(self):
        self.gallery(self.course * 0.335)
        self.retaining_wall()
        self.cable_car(self.course * 0.56)
        for s, side, off, wide in ((95, -1, 19, 9), (125, 1, 21, 11), (165, -1, 23, 8), (210, 1, 18, 9),
                                   (self.finish - 60, 1, 19, 12), (self.finish + 30, -1, 20, 9)):
            self.chalet(s, side, off, wide)
        for f in (0.335, 0.36, 0.56):
            q = self.at(self.course * f)
            self.taken.append((q[0], q[2], 24.0))

    def marks(self):
        t, previous = self.track, -100
        for i in range(t.n):
            if abs(t.curv[i]) > 1 / 70 and i - previous > 7:
                previous = i
                side = -1 if t.curv[i] > 0 else 1
                a = self.at(t.s[i] - 2.2, side * (self.wall - 0.12), 0.95)
                b = self.at(t.s[i] + 2.2, side * (self.wall - 0.12), 0.95)
                m = self.chunk("Signs", a)
                if side < 0:
                    self.board(m, 7, a, b, 0.75)
                else:
                    up = np.array([0, 0.75, 0])
                    m.face([b, a, a + up, b + up], "signs", [(1, 0), (0, 0), (0, 0.125), (1, 0.125)])

    # ------------------------------------------------------------ data
    def write_data(self):
        t = self.track
        line = t.p[::2]
        start, end = int(round(self.start / (2 * t.step))), int(round(self.finish / (2 * t.step)))
        cps = list(range(start, end - 20, 40)) + [end]
        slots = []
        for k in range(8):
            s = self.start - 8.0 - 6.5 * k
            p = self.at(s, -2.4 if k % 2 == 0 else 2.4)
            fwd = self.frame(s)[1]
            slots.append({"pos": [round(float(p[0]), 3), round(float(p[1]) + 0.2, 3), round(float(p[2]), 3)],
                          "yaw_deg": round(yaw_deg(fwd), 2)})
        data = {"id": ID, "name": "Alpenpass", "type": "sprint", "model": f"res://assets/tracks/{ID}/{ID}.glb",
                "environment": "day", "length_m": int(round(self.finish - self.start)), "road_width_m": HALF * 2,
                "centerline": [[round(float(v), 3) for v in p] for p in line], "checkpoints": cps, "start_grid": slots}
        with open(os.path.join(ROOT, "data", "tracks", ID + ".json"), "w") as f:
            f.write("{\n" + ",\n".join(f'  "{k}": {json.dumps(v)}' for k, v in data.items()) + "\n}\n")

    def build(self):
        self.terrain()
        self.road()
        self.rails()
        self.landmarks()
        showcase.dress(self)
        self.rocks()
        self.forest()
        showcase.grass(self)
        self.cliff_growth()
        self.woods()
        self.marks()
        for s, name in ((self.start + 1, "Gantry_start"), (self.finish, "Gantry_finish")):
            self.gantry(s, name, 0)
        for name, mesh in self.chunks.items():
            if mesh.f:
                add(mesh.data(name), name)
        self.write_data()
        showcase.bake_occlusion(self, OUT)
        export(os.path.join(OUT, ID + ".glb"))
        tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.context.scene.collection.objects
                   if o.type == "MESH")
        print("triangles", tris, "length", round(self.length))
