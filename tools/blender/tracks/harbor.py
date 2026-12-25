"""Harbor Night: the whole circuit in the photo look, plus its baked light map and data files.

Usage: build.py <work dir with downloaded sources>
"""
import json
import math
import os

import bmesh
import bpy
import numpy as np
from PIL import Image

from layouts import HARBOR
from path import Track, yaw_deg
from scene import Mesh, add, export, material, reset

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
ID = "harbor_night"
OUT = os.path.join(ROOT, "assets", "tracks", ID)
HALF, WALL = 7.0, 9.8          # road half width, distance of the barrier faces
QUAY, BASIN = -30.0, (105.0, 245.0)


def edge(z):
    """x of the quay edge west of the start straight; the basin cuts in behind the fence."""
    return -12.6 if BASIN[0] < z < BASIN[1] else QUAY


class Harbor:
    wall = WALL

    def __init__(self, sources):
        reset()
        self.sources = sources
        self.rng = np.random.default_rng(101)
        flat = [(0, 0), (1, 0)]
        probe = Track(HARBOR, True, flat)
        south = probe.nearest([(0, 210)])[1][0]
        self.track = Track(HARBOR, True, flat, start_offset=probe.s[south])
        self.length = self.track.length
        xz = self.track.p[:, [0, 2]]
        self.lo, self.hi = xz.min(0) - 70, xz.max(0) + 70
        self.chunks = {}
        self.lights = []      # for the light map and, on the highest tier, in real time
        self.taken = []
        self.prefabs, self.count = {}, {}

    # ------------------------------------------------------------- helpers
    def at(self, s, lateral=0.0, y=0.0):
        t = self.track
        f = (s % self.length if t.closed else min(max(s, 0.0), self.length)) / t.step
        i = t.index(int(f))
        j, f = t.index(i + 1), f - int(f)
        p = t.p[i] * (1 - f) + t.p[j] * f
        r = t.right[i] * (1 - f) + t.right[j] * f
        return p + r / np.linalg.norm(r) * lateral + [0, y, 0]

    def frame(self, s):
        p, fwd, right = self.track.at(s % self.length if self.track.closed else s)
        return self.at(s), fwd, right, np.radians(yaw_deg(fwd))

    def mesh(self, name):
        return self.chunks.setdefault(name, Mesh())

    def chunk(self, kind, pos, size=150.0):
        return self.mesh(f"{kind}_{int(np.floor(pos[0] / size))}_{int(np.floor(pos[2] / size))}")

    def clear(self, x, z, margin):
        d, _ = self.track.nearest([(x, z)])
        return d[0] > WALL + margin and (x > edge(z) + margin or x > 8)

    def place(self, name, pos, yaw=0.0):
        n = self.count.get(name, 0)
        self.count[name] = n + 1
        add(self.prefabs[name], f"{name}_{n:04d}", pos, yaw)

    # ------------------------------------------------------- road and ground
    def road_and_ground(self):
        t = self.track
        lat = [-WALL - 0.4, -HALF, 0, HALF, WALL + 0.4]
        rows = [[t.offset(i, l) for l in lat] for i in range(t.n)]
        whole = self.mesh("Road-col")
        for i in range(t.n):
            j = (i + 1) % t.n
            part = self.mesh(f"Roadvis_{int(t.s[i] // 50)}")
            for k in range(len(lat) - 1):
                quad = [rows[i][k], rows[i][k + 1], rows[j][k + 1], rows[j][k]]
                uvs = [(lat[k], t.s[i]), (lat[k + 1], t.s[i]), (lat[k + 1], t.s[i] + t.step), (lat[k], t.s[i] + t.step)]
                ti, tj = ((t.t[n][0] * 0.5 + 0.5, t.t[n][2] * 0.5 + 0.5, 0.0) for n in (i, j))
                for m in (whole, part):
                    m.face(quad, "road", [(u / 3.0, v / 3.0) for u, v in uvs], colour=[ti, ti, tj, tj])
        ground = self.mesh("Ground-col")
        breaks = sorted(set(np.arange(self.lo[1], self.hi[1], 10.0)) | {BASIN[0], BASIN[1], self.hi[1]})
        for z0, z1 in zip(breaks, breaks[1:]):
            x0 = edge((z0 + z1) / 2)
            xs = np.linspace(x0, self.hi[0], int((self.hi[0] - x0) / 12) + 1)
            for a, b in zip(xs, xs[1:]):
                ground.face([(a, -0.03, z1), (b, -0.03, z1), (b, -0.03, z0), (a, -0.03, z0)], "apron")
        water = self.mesh("Water")
        water.face([(-700, -0.8, self.hi[1] + 300), (-12.5, -0.8, self.hi[1] + 300),
                    (-12.5, -0.8, self.lo[1] - 300), (-700, -0.8, self.lo[1] - 300)], "water")

    def quay(self):
        for z in np.arange(self.lo[1], self.hi[1], 6.0):
            x = edge(z + 3)
            m = self.chunk("Quay", (x, 0, z))
            m.box("concrete", (x - 0.45, -0.95, z + 3), (0.9, 1.9, 5.96))
            m.box("steel", (x - 0.12, 0.06, z + 3), (0.16, 0.13, 5.4), colour=(1.0, 0.75, 0.1))
        for side in BASIN:
            self.chunk("Quay", (-21, 0, side)).box("concrete", ((QUAY - 12.6) / 2, -0.95, side), (-12.6 - QUAY, 1.9, 0.9))
        for z in np.arange(self.lo[1] + 4, self.hi[1], 10.0):
            x = edge(z) + 0.6
            m = self.chunk("Quay", (x, 0, z))
            m.tube("steel", (x, 0, z), (x, 0.45, z), 0.18, sides=8, colour=(0.16, 0.17, 0.2))
            m.tube("steel", (x, 0.45, z), (x, 0.56, z), 0.28, 0.2, sides=8, colour=(0.16, 0.17, 0.2))

    # ------------------------------------------------------------ barriers
    def barriers(self):
        for side in (-1, 1):
            for s in np.arange(0, self.length, 1.6):
                p = self.at(s + 0.8, side * (WALL + 0.33))
                d = self.at(s + 1.6, side * (WALL + 0.33)) - self.at(s, side * (WALL + 0.33))
                self.place("Jersey", p, float(np.arctan2(-d[2], d[0])) + (np.pi if self.rng.random() < 0.5 else 0))
            for s in np.arange(0, self.length, 5.0):   # seen instead of the scans from far away
                a, b = self.at(s, side * (WALL + 0.33)), self.at(s + 5.0, side * (WALL + 0.33))
                m = self.chunk("FarWall", a)
                for off in (-0.17, 0.17):
                    r = self.frame(s)[2] * off
                    m.face([a + r, b + r, b + r + [0, 0.74, 0], a + r + [0, 0.74, 0]], "concrete")
        # collision: double sided walls on both sides
        wall = self.mesh("Barrier-colonly")
        for side in (-1, 1):
            for s in np.arange(0, self.length, 5.0):
                a = self.at(s, side * WALL, -0.4)
                b = self.at(min(s + 5.0, self.length), side * WALL, -0.4)
                q = [a, b, b + [0, 2.2, 0], a + [0, 2.2, 0]]
                wall.face(q, "concrete")
                wall.face(q[::-1], "concrete")

    def fence(self):
        for side in (-1, 1):
            for s in np.arange(0, self.length, 3.0):
                a = self.at(s, side * (WALL + 0.95))
                b = self.at(s + 3.0, side * (WALL + 0.95))
                right = self.frame(s)[2]
                m = self.chunk("Fence", a)
                dark = (0.22, 0.23, 0.26)
                m.tube("steel", a, a + [0, 3.2, 0], 0.045, sides=4, colour=dark)
                m.tube("steel", a + [0, 3.2, 0], a + [0, 3.75, 0] - right * side * 0.35, 0.035, sides=4, colour=dark)
                for y in (1.2, 3.18):
                    m.tube("steel", a + [0, y, 0], b + [0, y, 0], 0.022, sides=3, colour=dark)
                m.face([a + [0, 0.2, 0], b + [0, 0.2, 0], b + [0, 3.18, 0], a + [0, 3.18, 0]], "fence",
                       [(0, 0), (3.3, 0), (3.3, 3.3), (0, 3.3)])

    # ------------------------------------------------------------ lamps
    def lamps(self):
        pole = Mesh()
        pole.tube("steel", (0, 0, 0), (0, 0.5, 0), 0.24, 0.2, sides=8, colour=(0.3, 0.32, 0.36))
        pole.tube("steel", (0, 0.5, 0), (0, 8.6, 0), 0.14, 0.085, sides=8, colour=(0.45, 0.47, 0.5))
        arm = [(0, 8.6, 0), (0.25, 9.05, 0), (0.8, 9.36, 0), (2.4, 9.45, 0)]
        for a, b in zip(arm, arm[1:]):
            pole.tube("steel", a, b, 0.07, sides=6, colour=(0.45, 0.47, 0.5))
        pole.box("steel", (2.75, 9.45, 0), (0.85, 0.14, 0.42), colour=(0.25, 0.26, 0.3))
        pole.face([(2.4, 9.372, -0.17), (3.1, 9.372, -0.17), (3.1, 9.372, 0.17), (2.4, 9.372, 0.17)], "emit",
                  colour=(1.0, 0.75, 0.45))
        self.prefabs["Lamp"] = pole.data("Lamp")
        for k, s in enumerate(np.arange(10.0, self.length - 5, 24.0)):
            side = 1 if k % 2 else -1
            p = self.at(s, side * (WALL + 1.5))
            inward = self.at(s, 0) - p
            self.place("Lamp", p, float(np.arctan2(-inward[2], inward[0])))
            head = self.at(s, side * (WALL - 1.3), 9.25)
            self.lights.append({"kind": "lamp", "pos": head.tolist(),
                                "color": (1.0, 0.66, 0.36) if k % 7 else (0.75, 0.85, 1.0), "power": 900.0})

    # ------------------------------------------------------------ containers
    def container(self, centre, yaw, paint, far):
        """12.19 x 2.59 x 2.44 m box with corrugated walls; `centre` is the middle of its floor."""
        L, H, W = 12.19, 2.59, 2.44
        c, s = np.cos(yaw), np.sin(yaw)
        cx, cy, cz = centre

        def p(x, y, z):
            return (cx + x * c + z * s, cy + y, cz - x * s + z * c)

        def uv(u, y):  # one sixth of the atlas per paint, first paint at the top
            return (u, (5 - paint + np.clip(y / H, 0.02, 0.98)) / 6)

        flat = self.chunk("BoxesFar", centre)
        for side in (1, -1):
            z = side * W / 2
            q = [p(-L / 2 * side, 0, z), p(L / 2 * side, 0, z), p(L / 2 * side, H, z), p(-L / 2 * side, H, z)]
            flat.face(q, "containers", [uv(0, 0), uv(1, 0), uv(1, H), uv(0, H)])
        for end in (1, -1):
            x = end * L / 2
            q = [p(x, 0, W / 2 * end), p(x, 0, -W / 2 * end), p(x, H, -W / 2 * end), p(x, H, W / 2 * end)]
            flat.face(q, "containers", [uv(0.02, 0), uv(0.2, 0), uv(0.2, H), uv(0.02, H)])
        flat.face([p(-L / 2, H, W / 2), p(L / 2, H, W / 2), p(L / 2, H, -W / 2), p(-L / 2, H, -W / 2)], "containers",
                  [uv(0.02, 0), uv(0.2, 0), uv(0.2, 0.5), uv(0.02, 0.5)])
        if far:
            return
        m = self.chunk("Boxes", centre)
        before = len(m.f)
        y0, y1, period = 0.16, H - 0.12, 0.62
        for side in (1, -1):
            pts, x = [(-L / 2 + 0.16, 0.0)], -L / 2 + 0.16
            while x + period <= L / 2 - 0.16:
                pts += [(x + 0.13, 0.0), (x + 0.20, -0.05), (x + 0.39, -0.05), (x + 0.46, 0.0)]
                x += period
            pts.append((L / 2 - 0.16, 0.0))
            for (xa, da), (xb, db) in zip(pts, pts[1:]):
                q = [p(xa, y0, side * (W / 2 + da)), p(xb, y0, side * (W / 2 + db)),
                     p(xb, y1, side * (W / 2 + db)), p(xa, y1, side * (W / 2 + da))]
                uvs = [uv(xa * side / L + 0.5, y0), uv(xb * side / L + 0.5, y0),
                       uv(xb * side / L + 0.5, y1), uv(xa * side / L + 0.5, y1)]
                if side < 0:
                    q, uvs = q[::-1], uvs[::-1]
                m.face(q, "containers", uvs)
        for k in range(8):   # end walls
            za, zb = -W / 2 + k * W / 8, -W / 2 + (k + 1) * W / 8
            for end in (1, -1):
                xa = end * (L / 2 - (0.05 if k % 2 else 0.01))
                xb = end * (L / 2 - (0.05 if (k + 1) % 2 else 0.01))
                m.face([p(xa, y0, za), p(xb, y0, zb), p(xb, y1, zb), p(xa, y1, za)], "containers",
                       [uv(0.04 + k * 0.02, y0), uv(0.06 + k * 0.02, y0), uv(0.06 + k * 0.02, y1), uv(0.04 + k * 0.02, y1)])
        m.face([p(-L / 2, H - 0.06, W / 2), p(L / 2, H - 0.06, W / 2), p(L / 2, H - 0.06, -W / 2),
                p(-L / 2, H - 0.06, -W / 2)], "containers", [uv(0, 0), uv(1, 0), uv(1, H), uv(0, H)])
        dark = (0.2, 0.21, 0.24)
        for z in (-W / 2 + 0.05, W / 2 - 0.05):
            for y, h in ((0.08, 0.16), (H - 0.06, 0.12)):
                m.box("steel", p(0, y, z), (L, h, 0.12), yaw=yaw, colour=dark)
            for x in (-L / 2 + 0.08, L / 2 - 0.08):
                m.box("steel", p(x, H / 2, z), (0.16, H, 0.14), yaw=yaw, colour=dark)
        for z in (-0.8, -0.35, 0.35, 0.8):   # lock rods on the doors
            m.tube("steel", p(L / 2 + 0.03, 0.1, z), p(L / 2 + 0.03, H - 0.08, z), 0.025, sides=4)
        # darker towards the ground and in the gaps between stacked boxes
        for n in range(before, len(m.f)):
            base = m.col[n]
            shade = [0.35 + 0.65 * min(1.0, max(0.0, (m.v[i][1] - cy) / H) * 1.3 + 0.12 + 0.2 * min(cy / 5.0, 1.0))
                     for i in m.f[n]]
            m.col[n] = [tuple(c * k for c in base) for k in shade]

    def stack(self, x, z, yaw, levels, far=False):
        for level in range(levels):
            self.container((x + self.rng.uniform(-.5, .5) * (level > 0), level * 2.6, z + self.rng.uniform(-.9, .9) * (level > 0)),
                           yaw + self.rng.uniform(-.012, .012) + (np.pi if self.rng.random() < 0.5 else 0),
                           int(self.rng.integers(6)), far)

    def room(self, x, z, radius):
        if any((x - a) ** 2 + (z - b) ** 2 < (radius + r) ** 2 for a, b, r in self.taken):
            return False
        self.taken.append((x, z, radius))
        return True

    def yards(self):
        rows = ((WALL + 3.4, 0.62, 3), (WALL + 6.3, 0.45, 4), (WALL + 19.0, 0.4, 5))
        for off, chance, high in rows:
            for s in np.arange(6.0, self.length, 13.4):
                for side in (-1, 1):
                    p = self.at(s, side * off)
                    yaw = self.frame(s)[3] + np.pi / 2
                    ax, az = np.cos(yaw) * 6.2, -np.sin(yaw) * 6.2
                    ok = all(self.clear(p[0] + ax * k, p[2] + az * k, 1.9) for k in (-1, -0.5, 0, 0.5, 1))
                    if not ok or self.rng.random() > chance or not self.room(p[0], p[2], 4.2):
                        continue
                    self.stack(p[0], p[2], yaw, int(self.rng.integers(1, high + 1)), off > WALL + 10)

    # --------------------------------------------------------- steel work
    def lattice(self, m, a, b, width, colour, seg=2.4, chord=0.16, brace=0.07):
        a, b = np.asarray(a, float), np.asarray(b, float)
        d = b - a
        n = max(int(np.linalg.norm(d) / seg), 1)
        d = d / np.linalg.norm(d)
        ref = np.array([0.0, 1, 0]) if abs(d[1]) < 0.9 else np.array([1.0, 0, 0])
        u = np.cross(d, ref)
        u /= np.linalg.norm(u)
        v = np.cross(d, u)
        corner = [u + v, -u + v, -u - v, u - v]
        h = width / 2
        for c in corner:
            m.tube("steel", a + c * h, b + c * h, chord, sides=6, colour=colour)
        for i in range(n):
            p, q = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
            for k in range(4):
                m.tube("steel", p + corner[k] * h, q + corner[(k + 1) % 4] * h, brace, sides=4, colour=colour)

    def cranes(self):
        yellow, dark = (0.95, 0.66, 0.08), (0.2, 0.21, 0.24)
        for k, z in enumerate((70.0, -45.0, -170.0, -290.0)):
            m = self.mesh(f"Crane_{k}")
            cx = -19.0
            for x in (cx - 6, cx + 6):
                for dz in (-8.0, 8.0):
                    self.lattice(m, (x, 0.6, z + dz), (x, 30, z + dz), 1.3, yellow)
                    m.box("steel", (x, 0.45, z + dz), (1.8, 0.9, 3.0), colour=dark)
                self.lattice(m, (x, 30.4, z - 8), (x, 30.4, z + 8), 1.0, yellow)
            for dz in (-3.5, 3.5):
                self.lattice(m, (cx - 30, 31, z + dz), (cx + 16, 31, z + dz), 1.5, yellow)
                self.lattice(m, (cx, 31, z + dz), (cx, 44, z + dz), 0.9, yellow)
                for x in (-29, -16, 14):
                    m.tube("steel", (cx, 44, z + dz), (cx + x, 31.8, z + dz), 0.05, sides=3, colour=dark)
            m.box("steel", (cx + 10, 33.6, z), (6, 3.4, 8), colour=(0.8, 0.8, 0.78))
            for px, py, pz in ((-30, 32.2, -3.5), (-30, 32.2, 3.5), (0, 44.6, -3.5), (0, 44.6, 3.5), (16, 32.2, 3.5)):
                m.box("emit", (cx + px, py, z + pz), (0.35, 0.35, 0.35), colour=(1.0, 0.1, 0.05))
            self.lights.append({"kind": "flood", "pos": [cx + 7, 27.0, z], "color": (0.8, 0.87, 1.0), "power": 5000.0})

    def gantry(self, s, name, sign_row):
        p, fwd, right, yaw = self.frame(s)
        m = self.mesh(name)

        def q(x, y, z=0.0):
            return p + right * x - fwd * z + [0, y, 0]

        grey = (0.55, 0.57, 0.6)
        for x in (-self.wall - 0.5, self.wall + 0.5):
            self.lattice(m, q(x, 0), q(x, 7.0), 0.6, grey, seg=1.0, chord=0.1, brace=0.045)
        self.lattice(m, q(-self.wall - 0.8, 7.4), q(self.wall + 0.8, 7.4), 0.8, grey, seg=1.0, chord=0.1, brace=0.045)
        for z in (0.45, -0.45):
            a, b = (-5.0, 5.0) if z > 0 else (5.0, -5.0)
            self.board(m, sign_row, q(a, 5.7, z), q(b, 5.7, z), 1.25)
        for k in range(-6, 7):
            m.box("steel", q(k * 1.25, 5.5, 0.3), (0.42, 0.3, 0.24), yaw=yaw, colour=(0.2, 0.2, 0.22))
            m.box("emit", q(k * 1.25, 5.5, 0.44), (0.24, 0.14, 0.02), yaw=yaw, colour=(0.85, 0.92, 1.0))
        self.lights.append({"kind": "flood", "pos": q(0, 5.2, 1.0).tolist(), "color": (0.85, 0.92, 1.0), "power": 600.0})

    def board(self, m, row, a, b, height, mat="signs"):
        """Sign from a to b (left to right for the viewer)."""
        v0, v1 = 1 - (row + 1) / 8, 1 - row / 8
        up = np.array([0, height, 0])
        m.face([a, b, b + up, a + up], mat, [(0, v0), (1, v0), (1, v1), (0, v1)])

    def signs(self):
        glow = {1: (1.0, 0.1, 0.2), 2: (1.0, 0.15, 0.8), 3: (0.1, 0.75, 1.0), 4: (1.0, 0.7, 0.05),
                5: (0.15, 1.0, 0.7), 6: (1.0, 0.75, 0.1)}
        # small boards on the barriers, never the same brand twice in a row
        last = 0
        for k, s in enumerate(np.arange(8.0, self.length - 8, 17.0)):
            side = 1 if (k * 5) % 3 else -1
            row = int(self.rng.integers(1, 7))
            row = row % 6 + 1 if row == last else row
            last = row
            if self.rng.random() < 0.3:
                continue
            o = side * (WALL - 0.04)
            a, b = self.at(s - 1.9, o, 0.22), self.at(s + 1.9, o, 0.22)
            if side > 0:   # left to right as seen from the road
                a, b = b, a
            self.board(self.chunk("Signs", a), row, a, b, 0.5, "tarp" if self.rng.random() < 0.55 else "signs")
        for k, s in enumerate(np.arange(55.0, self.length - 40, 140.0)):
            side = -1 if k % 2 else 1
            row = 1 + (k * 5) % 6
            o = side * (WALL + 2.4)
            a, b = self.at(s - 3.8, o, 4.4), self.at(s + 3.8, o, 4.4)
            if side > 0:
                a, b = b, a
            if not all(self.clear(q[0], q[2], 1.0) for q in (a, b)):
                continue
            m = self.chunk("Signs", a)
            for q in (a, b):
                m.tube("steel", [q[0], 0, q[2]], q + [0, 1.0, 0], 0.11, sides=5, colour=(0.2, 0.21, 0.24))
            self.board(m, row, a, b, float(np.linalg.norm(b - a)) / 8)
            self.lights.append({"kind": "neon", "pos": self.at(s, side * (WALL + 0.2), 4.0).tolist(),
                                "color": glow[row], "power": 260.0})
        # chevrons on the outside of tight corners
        t, previous = self.track, -100
        for i in range(t.n):
            if abs(t.curv[i]) > 1 / 75 and i - previous > 6:
                previous = i
                side = -1 if t.curv[i] > 0 else 1
                a, b = self.at(t.s[i] - 2.2, side * (WALL - 0.06), 1.0), self.at(t.s[i] + 2.2, side * (WALL - 0.06), 1.0)
                m = self.chunk("Signs", a)
                if side < 0:
                    self.board(m, 7, a, b, 0.75)
                else:  # mirrored so that the arrows still point the way the road goes
                    up = np.array([0, 0.75, 0])
                    m.face([b, a, a + up, b + up], "signs", [(1, 0), (0, 0), (0, 0.125), (1, 0.125)])

    # ------------------------------------------------------------ landmarks
    def landmarks(self):
        # a gate of containers over the road
        s = self.length * 0.30
        p, fwd, right, yaw = self.frame(s)
        for side in (-1, 1):
            q = p + right * side * (WALL + 2.7)
            self.taken.append((q[0], q[2], 8.0))
            for level in range(3):
                self.container((q[0], level * 2.6, q[2]), yaw + np.pi / 2, (level * 2 + side) % 6, False)
        for x, paint in ((-6.2, 1), (6.2, 0)):
            q = p + right * x
            self.container((q[0], 7.8, q[2]), yaw, paint, False)
        m = self.mesh("Gate")
        for z, colour in ((1.4, (0.1, 0.8, 1.0)), (-1.4, (1.0, 0.15, 0.8))):
            m.box("emit", p - fwd * z + [0, 7.72, 0], (WALL * 2 + 3, 0.12, 0.12), yaw=yaw, colour=colour)
        for x in (-5, 5):
            self.lights.append({"kind": "neon", "pos": (p + right * x + [0, 6.8, 0]).tolist(),
                                "color": (0.5, 0.45, 1.0), "power": 500.0})
        # a road bridge
        p, fwd, right, yaw = self.frame(self.length * 0.62)
        m = self.mesh("Overpass")
        m.box("concrete", p + [0, 7.9, 0], (WALL * 2 + 46, 1.5, 11.0), yaw=yaw)
        for x in (-WALL - 18, -WALL - 1.4, WALL + 1.4, WALL + 18):
            q = p + right * x
            m.box("concrete", q + [0, 3.6, 0], (1.4, 7.2, 8.0), yaw=yaw)
            if abs(x) > WALL + 2:
                self.taken.append((q[0], q[2], 7.0))
        for z in (-5.55, 5.55):
            for k in range(int((WALL * 2 + 46) / 3)):
                m.box("steel", p + right * (-WALL - 22 + k * 3) - fwd * z + [0, 9.3, 0], (0.12, 1.3, 0.12), yaw=yaw)
            m.box("steel", p - fwd * z + [0, 9.95, 0], (WALL * 2 + 46, 0.12, 0.12), yaw=yaw)
            m.box("emit", p - fwd * z + [0, 7.12, 0], (WALL * 2 + 46, 0.1, 0.1), yaw=yaw, colour=(0.1, 0.8, 1.0))
        for x in (-5, 5):
            self.lights.append({"kind": "neon", "pos": (p + right * x + [0, 6.6, 0]).tolist(),
                                "color": (1.0, 0.8, 0.55), "power": 500.0})

    def ship(self):
        m = self.mesh("Ship")
        cx, base = -54.0, 190.0
        zs, xs = [base + 70, base + 54, base + 30, base - 80, base - 102, base - 116], [7, 10.5, 11.5, 11.5, 8, 0.2]
        for y0, y1, colour in ((-1.0, 1.2, (0.45, 0.1, 0.06)), (1.2, 5.4, (0.14, 0.15, 0.18))):
            for (za, a), (zb, b) in zip(zip(zs, xs), zip(zs[1:], xs[1:])):
                for side in (-1, 1):
                    m.face([(cx + side * a * 0.85, y0, za), (cx + side * b * 0.85, y0, zb),
                            (cx + side * b, y1, zb), (cx + side * a, y1, za)], "steel", colour=colour)
                m.face([(cx - a, y1, za), (cx + a, y1, za), (cx + b, y1, zb), (cx - b, y1, zb)], "steel",
                       colour=(0.2, 0.2, 0.22))
        for z in np.arange(base + 20, base - 75, -13.0):
            for x in (cx - 6, cx, cx + 6):
                for level in range(int(self.rng.integers(1, 4))):
                    self.container((x, 5.4 + level * 2.6, z), np.pi / 2, int(self.rng.integers(6)), True)
        m.box("steel", (cx, 13.0, base + 56), (15, 15, 9), colour=(0.8, 0.8, 0.78))
        for y in (8.0, 11.0, 14.0, 17.0, 19.5):
            for k in range(9):
                if self.rng.random() < 0.7:
                    m.box("emit", (cx + (k - 4) * 1.55, y, base + 51.45), (0.8, 0.55, 0.05), colour=(1.0, 0.8, 0.5))
                    m.box("emit", (cx + 7.55, y, base + 56 + (k - 4) * 0.85), (0.05, 0.55, 0.45), colour=(1.0, 0.8, 0.5))
        for z in (base + 30, base - 20, base - 70):
            self.lights.append({"kind": "flood", "pos": [cx + 17, 11.0, z], "color": (1.0, 0.85, 0.65), "power": 2500.0})
        for z in np.arange(self.hi[1] + 100, self.lo[1] - 200, -9.0):   # lamps along the far shore
            m.box("emit", (-340 + self.rng.uniform(-30, 10), self.rng.uniform(1, 6), z), (0.9, 0.9, 0.9),
                  colour=(1.0, 0.75, 0.45) if self.rng.random() < 0.7 else (0.7, 0.85, 1.0))

    def tower(self, x, z, w, h, d):
        m = self.chunk("Tower", (x, 0, z), 300)
        yaw = self.rng.uniform(-0.3, 0.3)
        c, s = np.cos(yaw), np.sin(yaw)
        off = (self.rng.integers(16) / 16, self.rng.integers(16) / 16)
        tiers = int(self.rng.integers(1, 4))
        parts, low, pw, pd = [], 0.0, w, d
        for k in range(tiers):
            high = h if k == tiers - 1 else low + (h - low) * self.rng.uniform(0.45, 0.7)
            parts.append((low, high, pw, pd))
            low, pw, pd = high, pw * self.rng.uniform(0.62, 0.85), pd * self.rng.uniform(0.62, 0.85)
        for y0, y1, pw, pd in parts:
            corners = [(-pw / 2, pd / 2), (pw / 2, pd / 2), (pw / 2, -pd / 2), (-pw / 2, -pd / 2)]
            for k in range(4):
                (ax, az), (bx, bz) = corners[k], corners[(k + 1) % 4]
                pa = (x + ax * c + az * s, z - ax * s + az * c)
                pb = (x + bx * c + bz * s, z - bx * s + bz * c)
                u, v = np.hypot(bx - ax, bz - az) / 48, (y1 - y0) / 56
                m.face([(pa[0], y0, pa[1]), (pb[0], y0, pb[1]), (pb[0], y1, pb[1]), (pa[0], y1, pa[1])], "facade",
                       [(off[0], off[1]), (off[0] + u, off[1]), (off[0] + u, off[1] + v), (off[0], off[1] + v)])
            m.box("steel", (x, y1 + 0.4, z), (pw + .5, .8, pd + .5), yaw=yaw, colour=(0.12, 0.13, 0.15))
            for _ in range(3):
                ox, oz = self.rng.uniform(-pw, pw) * 0.3, self.rng.uniform(-pd, pd) * 0.3
                m.box("steel", (x + ox * c + oz * s, y1 + 1.8, z - ox * s + oz * c),
                      (self.rng.uniform(2, 5), self.rng.uniform(1.6, 3.2), self.rng.uniform(2, 5)), yaw=yaw,
                      colour=(0.2, 0.21, 0.24))
        if h > 60:
            m.tube("steel", (x, h, z), (x, h + 12, z), 0.12, sides=4)
            m.box("emit", (x, h + 12, z), (0.7, 0.7, 0.7), colour=(1.0, 0.1, 0.05))

    def skyline(self):
        lo, hi = self.lo, self.hi
        count = 0
        for _ in range(3000):
            x = self.rng.uniform(-60, hi[0] + 320)
            z = self.rng.uniform(lo[1] - 330, hi[1] + 270)
            d = self.track.nearest([(x, z)])[0][0]
            if d < 55 or (x < 8 and lo[1] < z < hi[1]):
                continue
            w = self.rng.uniform(14, 34)
            if not self.room(x, z, w * 0.75):
                continue
            inside = lo[0] + 70 < x < hi[0] - 70 and lo[1] + 70 < z < hi[1] - 70
            self.tower(x, z, w, self.rng.uniform(14, 34) if inside else self.rng.uniform(22, 100),
                       w * self.rng.uniform(0.6, 0.9))
            count += 1
            if count >= 170:
                break

    # ------------------------------------------------------------ scans
    def scan(self, model, triangles, name, sharp=None):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(self.sources, "models", model, model + ".gltf"))
        new = [o for o in bpy.data.objects if o not in before]
        meshes = [o for o in new if o.type == "MESH"]
        bpy.ops.object.select_all(action="DESELECT")
        for o in meshes:
            o.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        if len(meshes) > 1:
            bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        weld = bmesh.new()   # seams split by the importer would stop the reduction early
        weld.from_mesh(ob.data)
        bmesh.ops.remove_doubles(weld, verts=weld.verts, dist=0.001)
        weld.to_mesh(ob.data)
        weld.free()
        count = sum(len(p.vertices) - 2 for p in ob.data.polygons)
        if count > triangles:
            mod = ob.modifiers.new("decimate", "DECIMATE")
            mod.ratio = triangles / count
            bpy.ops.object.modifier_apply(modifier=mod.name)
        data = ob.data
        if sharp is not None:  # rock: keep its edges instead of one smooth lump
            if data.has_custom_normals:
                bpy.ops.mesh.customdata_custom_splitnormals_clear()
            data.set_sharp_from_angle(angle=math.radians(sharp))
        data.materials.clear()
        data.materials.append(material("scan_" + model))
        for p in data.polygons:
            p.material_index = 0
        for o in list(bpy.data.objects):
            if o not in before:
                bpy.data.objects.remove(o)
        self.prefabs[name] = data

    def clutter(self):
        for n, s in enumerate(np.arange(20.0, self.length - 10, 31.0)):
            side = 1 if n % 2 else -1
            yaw = self.frame(s)[3]

            def spot(ds, off):
                return self.at(s + ds, side * (WALL + off))

            if not self.clear(*spot(0, 1.9)[[0, 2]], 0.4):
                continue
            for k in range(int(self.rng.integers(2, 6))):
                self.place(("Barrel", "Drum")[int(self.rng.integers(2))], spot(k * 0.7, 1.9 + self.rng.uniform(-.2, .3)),
                           self.rng.uniform(0, 6.3))
            for k in range(int(self.rng.integers(1, 4))):
                self.place("Crate", spot(-1.5 - k * 0.65, 2.0), yaw + self.rng.uniform(-.5, .5))
            if n % 3 == 0:
                for k in range(6):
                    q = spot(-5.0, 1.9)
                    ob_name = f"Tyre_{self.count.get('Tyre', 0):04d}"
                    ob = add(self.prefabs["Tyre"], ob_name, q + [0, 0.08 + k * 0.16, 0], 0)
                    ob.rotation_euler = (np.pi / 2, 0, self.rng.uniform(0, 6.3))
                    self.count["Tyre"] = self.count.get("Tyre", 0) + 1

    # ------------------------------------------------------------ light map
    def bake(self):
        """Cycles bakes the light of all lamps and signs onto the ground plane (world x/z = texture)."""
        scene = bpy.context.scene
        size = self.hi - self.lo
        res = [int(2 ** np.round(np.log2(v / 0.45))) for v in size]
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 48
        scene.cycles.seed = 3
        scene.world = bpy.data.worlds.new("black")
        scene.world.use_nodes = True
        scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0
        hidden = []
        for ob in scene.collection.objects:
            if ob.name.startswith(("Road", "Ground", "Water", "Barrier-", "BoxesFar", "FarWall", "Fence")):
                ob.hide_render = True
                hidden.append(ob)
        lamps = []
        for k, light in enumerate(self.lights):
            data = bpy.data.lights.new(f"L{k}", "AREA" if light["kind"] == "lamp" else "POINT")
            data.energy = light["power"]
            data.color = light["color"]
            if data.type == "AREA":
                data.size = 0.8
                data.spread = np.radians(150)
            else:
                data.shadow_soft_size = 0.6
            ob = add(data, f"L{k}", light["pos"])
            lamps.append(ob)
        (x0, z0), (x1, z1) = self.lo, self.hi
        me = bpy.data.meshes.new("bake")
        me.from_pydata([(x0, -z0, 0.02), (x0, -z1, 0.02), (x1, -z1, 0.02), (x1, -z0, 0.02)], [], [[0, 1, 2, 3]])
        uv = me.uv_layers.new(name="UVMap")
        uv.data.foreach_set("uv", np.array([0, 1, 0, 0, 1, 0, 1, 1], np.float32))
        image = bpy.data.images.new("lightmap", res[0], res[1], float_buffer=True)
        mat = bpy.data.materials.new("bake")
        mat.use_nodes = True
        node = mat.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = image
        mat.node_tree.nodes.active = node
        me.materials.append(mat)
        plane = add(me, "bake")
        bpy.ops.object.select_all(action="DESELECT")
        plane.select_set(True)
        bpy.context.view_layer.objects.active = plane
        bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, margin=2)
        px = np.empty(res[0] * res[1] * 4, np.float32)
        image.pixels.foreach_get(px)
        rgb = px.reshape(res[1], res[0], 4)[::-1, :, :3]
        print("lightmap", res, "percentiles", np.percentile(rgb, [50, 90, 99.5]).round(3))
        encoded = np.sqrt(np.clip(rgb / 4.0, 0, 1))
        Image.fromarray((encoded * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, "lightmap.png"), optimize=True)
        for ob in lamps + [plane]:
            bpy.data.objects.remove(ob)
        for ob in hidden:
            ob.hide_render = False

    # ------------------------------------------------------------ data
    def write_data(self):
        t = self.track
        line = t.p[::2]
        n = len(line)
        cps = list(range(0, n - 20, 40))
        slots = []
        for k in range(8):
            s = (-8.0 - 6.5 * k) % self.length
            p = self.at(s, -2.6 if k % 2 == 0 else 2.6)
            fwd = self.frame(s)[1]
            slots.append({"pos": [round(float(p[0]), 3), 0.2, round(float(p[2]), 3)], "yaw_deg": round(yaw_deg(fwd), 2)})
        data = {"id": ID, "name": "Hafen bei Nacht", "type": "circuit",
                "model": f"res://assets/tracks/{ID}/{ID}.glb", "environment": "night",
                "length_m": int(round(self.length)), "road_width_m": 14.0,
                "centerline": [[round(float(v), 3) for v in p] for p in line], "checkpoints": cps, "start_grid": slots}
        os.makedirs(os.path.join(ROOT, "data", "tracks"), exist_ok=True)
        with open(os.path.join(ROOT, "data", "tracks", ID + ".json"), "w") as f:
            f.write("{\n" + ",\n".join(f'  "{k}": {json.dumps(v)}' for k, v in data.items()) + "\n}\n")
        world = {"origin": [float(v) for v in self.lo], "size": [float(v) for v in self.hi - self.lo],
                 "lamps": [[round(float(v), 2) for v in l["pos"]] + [round(float(c), 2) for c in l["color"]]
                           for l in self.lights if l["kind"] == "lamp"]}
        with open(os.path.join(OUT, "lights.json"), "w") as f:
            json.dump(world, f)

    def build(self):
        os.makedirs(OUT, exist_ok=True)
        self.scan("concrete_road_barrier", 80, "Jersey")
        self.scan("Barrel_01", 260, "Barrel")
        self.scan("barrel_03", 220, "Drum")
        self.scan("wooden_crate_02", 200, "Crate")
        self.scan("old_tyre", 200, "Tyre")
        self.road_and_ground()
        self.quay()
        self.barriers()
        self.fence()
        self.lamps()
        self.landmarks()
        self.cranes()
        self.gantry(1.0, "Gantry_0", 0)
        self.gantry(self.length * 0.17, "Gantry_1", 1)
        self.gantry(self.length * 0.77, "Gantry_2", 3)
        self.signs()
        self.ship()
        self.yards()
        self.clutter()
        self.skyline()
        for name, mesh in self.chunks.items():
            if not mesh.f:
                continue
            origin = (0, 0, 0)
            if name.startswith(("Boxes", "Signs", "Fence", "FarWall", "Quay")):
                v = np.array(mesh.v)
                origin = (v.min(0) + v.max(0)) / 2   # view distances are measured from here
                origin[1] = 0
                key = name.replace("BoxesFar", "Boxes")
                if name.startswith("BoxesFar") and key in self.chunks:
                    w = np.array(self.chunks[key].v)
                    origin = (w.min(0) + w.max(0)) / 2
                    origin[1] = 0
            add(mesh.data(name, origin), name, origin)
        self.bake()
        self.write_data()
        export(os.path.join(OUT, ID + ".glb"))
        tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.context.scene.collection.objects
                   if o.type == "MESH")
        print("triangles", tris, "length", round(self.length))
