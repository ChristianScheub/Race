"""Desert Loop: fast sweepers through red rock country at sunset, in the photo look."""
import json
import os

import bpy
import numpy as np

import impostor
from alpine import Alpine, smooth, value_noise
from harbor import ROOT
from layouts import DESERT, DESERT_HEIGHTS
from path import Track, yaw_deg
from scene import B, Mesh, add, export, material, reset

ID = "desert_loop"
OUT = os.path.join(ROOT, "assets", "tracks", ID)
HALF, WALL = 7.5, 10.3


class Desert(Alpine):
    wall = WALL
    half = HALF

    def __init__(self, sources):
        tex = os.path.join(OUT, "tex")
        os.makedirs(tex, exist_ok=True)
        self.cards = {"quiver": impostor.render(sources, "quiver_tree_02", os.path.join(tex, "quiver.png"), 0, (1024, 1024)),
                      "shrub": impostor.render(sources, "shrub_04", os.path.join(tex, "shrub.png"), 0, (512, 512))}
        reset()
        self.sources = sources
        self.rng = np.random.default_rng(303)
        flat = [(0, 0), (1, 0)]
        probe = Track(DESERT, True, flat)
        south = probe.nearest([(0, 150)])[1][0]
        self.track = Track(DESERT, True, DESERT_HEIGHTS, start_offset=probe.s[south], smooth_m=120)
        self.length = self.track.length
        self.course = self.track.course
        self.chunks, self.lights, self.taken, self.prefabs, self.count = {}, [], [], {}, {}
        self.big = value_noise(61, 520.0)
        self.mid = value_noise(62, 130.0)

    def natural(self, x, z, d):
        p = self.track.p
        base = p[:, 1].mean()
        dunes = 14 * np.clip(self.big(x, z) - 0.45, 0, 1) * smooth((d - 30) / 120)
        ripple = 3.0 * (self.mid(x * 2.0, z * 2.0) - 0.5) * smooth((d - 20) / 40)
        return base - 1.5 + dunes * 2 + ripple

    def terrain(self):
        p = self.track.p
        lo, hi = p[:, [0, 2]].min(0) - 190, p[:, [0, 2]].max(0) + 190
        xs, zs = np.arange(lo[0], hi[0] + 8, 8.0), np.arange(lo[1], hi[1] + 8, 8.0)
        gx, gz, h, dist = self.heights(xs, zs, 0.6)
        self.grid = (xs, zs, h)
        cd = (dist[:-1, :-1] + dist[1:, 1:]) / 2
        near = cd < 50
        self.grid_object("Ground-col", gx, gz, h, near)
        for i in range(0, cd.shape[0], 30):
            for j in range(0, cd.shape[1], 30):
                self.grid_object(f"Terrain_{i}_{j}", gx[i:i + 31, j:j + 31], gz[i:i + 31, j:j + 31],
                                 h[i:i + 31, j:j + 31], ~near[i:i + 30, j:j + 30])
        # table mountains all around: plateaus with steep, ragged walls
        xs2 = np.arange(lo[0] - 1100, hi[0] + 1100, 26.0)
        zs2 = np.arange(lo[1] - 1100, hi[1] + 1100, 26.0)
        fx, fz = np.meshgrid(xs2, zs2)
        out = np.hypot(np.maximum(np.maximum(lo[0] - fx, fx - hi[0]), 0), np.maximum(np.maximum(lo[1] - fz, fz - hi[1]), 0))
        field = self.big(fx * 1.5 + 900, fz * 1.5 + 900, 5)
        plateau = smooth((field - 0.56) / 0.05) * 70 + smooth((field - 0.66) / 0.04) * 55
        plateau += (self.mid(fx * 3, fz * 3) - 0.5) * 14 * smooth((field - 0.54) / 0.05)
        fh = p[:, 1].mean() - 2.0 + plateau * smooth((out - 60) / 150) + 10 * (self.mid(fx, fz) - 0.5) * smooth(out / 80)
        ix = np.clip(((fx - xs[0]) / 8.0).astype(int), 0, len(xs) - 1)
        iz = np.clip(((fz - zs[0]) / 8.0).astype(int), 0, len(zs) - 1)
        k = smooth(out / 90)
        fh = (h[iz, ix] - 1.5) * (1 - k) + fh * k
        inside = (fx[:-1, :-1] > lo[0] + 30) & (fx[1:, 1:] < hi[0] - 30) & (fz[:-1, :-1] > lo[1] + 30) & (fz[1:, 1:] < hi[1] - 30)
        self.grid_object("Terrain_far", fx, fz, fh, ~inside)

    def road(self):
        t = self.track
        lat = [-WALL - 0.3, -HALF, 0, HALF, WALL + 0.3]
        lift = [-0.06, 0, 0, 0, -0.06]
        rows = [[t.offset(i, l, y) for l, y in zip(lat, lift)] for i in range(t.n)]
        whole = self.mesh("Road-col")
        for i in range(t.n):
            j = (i + 1) % t.n
            part = self.mesh(f"Roadvis_{int(t.s[i] // 60)}")
            ti, tj = ((t.t[n][0] * 0.5 + 0.5, t.t[n][2] * 0.5 + 0.5, 0.0) for n in (i, j))
            for k in range(len(lat) - 1):
                quad = [rows[i][k], rows[i][k + 1], rows[j][k + 1], rows[j][k]]
                uvs = [(lat[k], t.s[i]), (lat[k + 1], t.s[i]), (lat[k + 1], t.s[i] + t.step), (lat[k], t.s[i] + t.step)]
                for m in (whole, part):
                    m.face(quad, "road", [(u / 3.0, v / 3.0) for u, v in uvs], colour=[ti, ti, tj, tj])

    def walls(self):
        """Scanned concrete barriers on both sides, tyre stacks outside the corners."""
        for side in (-1, 1):
            for s in np.arange(0, self.length, 1.6):
                p = self.at(s + 0.8, side * (WALL + 0.33))
                d = self.at(s + 1.6, side * (WALL + 0.33)) - self.at(s, side * (WALL + 0.33))
                self.place("Jersey", p, float(np.arctan2(-d[2], d[0])) + (np.pi if self.rng.random() < 0.5 else 0))
            for s in np.arange(0, self.length, 5.0):
                a, b = self.at(s, side * (WALL + 0.33)), self.at(s + 5.0, side * (WALL + 0.33))
                m = self.chunk("FarWall", a)
                r = self.frame(s)[2] * 0.17
                for off in (-1, 1):
                    m.face([a + r * off, b + r * off, b + r * off + [0, 0.74, 0], a + r * off + [0, 0.74, 0]], "concrete")
        wall = self.mesh("Barrier-colonly")
        for side in (-1, 1):
            for s in np.arange(0, self.length, 5.0):
                a = self.at(s, side * WALL, -0.4)
                b = self.at(min(s + 5.0, self.length), side * WALL, -0.4)
                q = [a, b, b + [0, 2.2, 0], a + [0, 2.2, 0]]
                wall.face(q, "concrete")
                wall.face(q[::-1], "concrete")
        t = self.track
        for i in range(0, t.n, 2):
            if abs(t.curv[i]) > 1 / 120:
                side = -1 if t.curv[i] > 0 else 1
                q = self.at(t.s[i], side * (WALL + 1.3))
                for k in range(5):
                    n = self.count.get("Tyre", 0)
                    self.count["Tyre"] = n + 1
                    ob = add(self.prefabs["Tyre"], f"Tyre_{n:04d}", q + [0, 0.08 + k * 0.16, 0])
                    ob.rotation_euler = (np.pi / 2, 0, self.rng.uniform(0, 6.3))

    def nature(self):
        self.card("Quiver", "quiver")
        self.card("Bush", "shrub")
        p = self.track.p
        box = (p[:, 0].min() - 170, p[:, 0].max() + 170, p[:, 2].min() - 170, p[:, 2].max() + 170)
        for x, z in self.scatter(130, box, WALL + 30.0, 150):
            self.scaled("RockBig", (x, self.foot(x, z, 4.0) - 0.6, z), self.rng.uniform(0, 6.3), self.rng.uniform(2.0, 6.0))
        for x, z in self.scatter(550, box, WALL + 3.0, 90):
            self.scaled("RockSmall", (x, self.foot(x, z, 0.8) - 0.1, z), self.rng.uniform(0, 6.3), self.rng.uniform(0.3, 1.4))
        for x, z in self.scatter(500, box, WALL + 6.0, 130):
            self.scaled("Quiver", (x, self.height(x, z) - 0.2, z), self.rng.uniform(0, 6.3), self.rng.uniform(3.0, 7.5))
        for x, z in self.scatter(3500, box, WALL + 2.0, 60):
            self.scaled("Bush", (x, self.height(x, z) - 0.08, z), self.rng.uniform(0, 6.3), self.rng.uniform(0.5, 1.5))

    def rock_arch(self, s, name):
        """Natural stone gate over the road."""
        p, fwd, right, _ = self.frame(s)
        steps, sides = 90, 28
        big = WALL + 7.0
        noise = value_noise(7, 1.0)
        verts = []
        for k in range(steps + 1):
            a = np.pi * (1.1 * k / steps - 0.05)
            centre = np.array([np.cos(a) * big, np.sin(a) * big * 0.95])
            normal = np.array([np.cos(a), np.sin(a)])
            thick = 3.6 + 2.6 * abs(np.cos(a))
            for j in range(sides):
                t = 2 * np.pi * j / sides
                r = thick * (0.55 + 0.6 * float(noise(k * 0.21, j * 0.34, 3)) + 0.35 * float(noise(k * 0.83, j * 1.3 + 9, 2)))
                c = centre + normal * np.cos(t) * r * (1.0 if np.cos(t) > 0 else 0.7)
                verts.append(B(p + right * c[0] - fwd * (np.sin(t) * r * 1.3) + [0, c[1], 0]))
        faces = []
        for k in range(steps):
            for j in range(sides):
                n = (j + 1) % sides
                faces.append([k * sides + j, k * sides + n, (k + 1) * sides + n, (k + 1) * sides + j])
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        me.materials.append(material("cliff"))
        me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
        me.update()
        add(me, name)
        for side in (-1, 1):
            q = p + right * side * big
            self.taken.append((q[0], q[2], 14.0))
            for _ in range(26):   # fallen rock around the feet
                r = q + right * self.rng.uniform(-6, 7) - fwd * self.rng.uniform(-8, 8)
                if self.track.nearest([(r[0], r[2])])[0][0] > WALL + 1.6:
                    self.scaled("RockSmall", (r[0], r[1] - 0.2, r[2]), self.rng.uniform(0, 6.3), self.rng.uniform(0.3, 1.6))

    def landmarks(self):
        self.rock_arch(self.length * 0.34, "Arch_a")
        # a canyon: rock faces close on both sides, and two more stretches along one side
        for k, (f0, f1, side) in enumerate(((0.49, 0.55, -1), (0.49, 0.55, 1), (0.16, 0.22, 1), (0.71, 0.77, -1))):
            self.cutting(k, self.length * f0, self.length * f1, side)
        for s in (0.0, self.length * 0.62):
            self.gantry(s + 1.0, f"Gantry_{int(s)}", 0)
        for k, s in enumerate((-45.0, -15.0, 15.0)):
            self.grandstand(k, s)
            self.pits(k, s)
        # light masts and flags: something tall every 30 m beside the road
        mast = Mesh()
        mast.tube("steel", (0, 0, 0), (0, 9.5, 0), 0.14, 0.09, sides=8, colour=(0.7, 0.7, 0.72))
        for x in (-0.55, 0.0, 0.55):
            mast.box("steel", (x, 9.6, 0), (0.45, 0.32, 0.3), colour=(0.2, 0.2, 0.22))
            mast.box("emit", (x, 9.6, 0.16), (0.34, 0.22, 0.02), colour=(1.0, 0.8, 0.5))
        self.prefabs["Mast"] = mast.data("Mast")
        flags = []
        for k, tone in enumerate(((0.8, 0.12, 0.08), (0.95, 0.65, 0.05))):
            f = Mesh()
            f.tube("steel", (0, 0, 0), (0, 5.2, 0), 0.06, sides=5, colour=(0.8, 0.8, 0.8))
            for j in range(5):
                a0, a1 = j * 0.28, (j + 1) * 0.28
                w0, w1 = 0.1 * np.sin(j * 1.7), 0.1 * np.sin((j + 1) * 1.7)
                q = [(a0, 3.7 - j * 0.05, w0), (a1, 3.65 - j * 0.05, w1), (a1, 5.05 - j * 0.09, w1), (a0, 5.1 - j * 0.09, w0)]
                f.face(q, "steel", colour=tone)
            self.prefabs[f"Flag{k}"] = f.data(f"Flag{k}")
        for n, s in enumerate(np.arange(40.0, self.length - 40, 30.0)):
            side = 1 if n % 2 else -1
            q = self.at(s, side * (WALL + 1.5))
            yaw = self.frame(s)[3]
            if (n // 8) % 2:
                self.place(f"Flag{n % 2}", q, yaw + (np.pi if side < 0 else 0))
            else:
                self.place("Mast", q, yaw)

    def grandstand(self, key, s):
        p, fwd, right, yaw = self.frame(s % self.length)
        m = self.mesh(f"Stand_{key}")
        base = p + right * (WALL + 7.0)

        def at(x, h, z):
            return base + right * x + fwd * z + [0, h, 0]

        tones = [(0.6, 0.08, 0.06), (0.75, 0.75, 0.72), (0.07, 0.2, 0.45)]
        for row in range(8):
            m.box("concrete", at(row * 0.85, 0.3 + row * 0.22, 0), (0.85, 0.6 + row * 0.44, 26), yaw=yaw)
            for i, z in enumerate(np.arange(-12.2, 12.3, 0.62)):
                if (i % 11) == 10:
                    continue
                tone = tones[(i // 11 + key) % 3]
                h = 0.66 + row * 0.44
                m.box("steel", at(row * 0.85 - 0.05, h, z), (0.4, 0.07, 0.48), yaw=yaw, colour=tone)
                m.box("steel", at(row * 0.85 + 0.17, h + 0.24, z), (0.07, 0.45, 0.48), yaw=yaw, colour=tone)
        for z in np.arange(-12.9, 13.0, 6.45):
            m.tube("steel", at(7.1, -0.2, z), at(7.1, 8.4, z), 0.14, sides=8, colour=(0.65, 0.66, 0.68))
            self.lattice(m, at(7.1, 8.2, z), at(-0.6, 7.3, z), 0.35, (0.65, 0.66, 0.68), seg=0.9, chord=0.035, brace=0.018)
            m.tube("steel", at(7.1, 6.0, z), at(3.6, 7.6, z), 0.06, sides=4, colour=(0.65, 0.66, 0.68))
        for i in range(16):   # corrugated roof sheets
            z0, z1 = -13.2 + i * 1.65, -13.2 + (i + 1) * 1.65
            tone = (0.62, 0.2, 0.09) if i % 2 else (0.7, 0.25, 0.11)
            q = [at(-1.2, 7.5, z0), at(7.6, 8.75, z0), at(7.6, 8.75, z1), at(-1.2, 7.5, z1)]
            m.face(q, "steel", colour=tone)
            m.face([v + [0, 0.12, 0] for v in q][::-1], "steel", colour=tone)
        self.board(m, 1 + key * 2, at(-1.22, 6.85, 6), at(-1.22, 6.85, -6), 0.75, "tarp")
        m.box("concrete", at(7.2, 2.4, 0), (0.25, 4.8, 26), yaw=yaw, colour=(0.75, 0.7, 0.62))
        for z in np.arange(-13.0, 13.1, 2.0):   # safety fence
            m.tube("steel", at(-1.4, -0.2, z), at(-1.4, 1.5, z), 0.035, sides=4, colour=(0.5, 0.5, 0.52))
        for h in (0.8, 1.45):
            m.tube("steel", at(-1.4, h, -13), at(-1.4, h, 13), 0.025, sides=4, colour=(0.5, 0.5, 0.52))
        self.taken.append((base[0], base[2], 17.0))

    def pits(self, key, s):
        p, fwd, right, yaw = self.frame(s % self.length)
        m = self.mesh(f"Pits_{key}")
        base = p - right * (WALL + 11.0)

        def at(x, h, z):
            return base + right * x + fwd * z + [0, h, 0]

        def box(mat, x, h, z, sx, sh, sz, colour=(1, 1, 1)):
            m.box(mat, at(x, h, z), (sx, sh, sz), yaw=yaw, colour=colour)

        box("plaster", -0.6, 3.1, 0, 6.6, 6.2, 27.0, (1.0, 0.93, 0.82))
        for z in np.arange(-13.3, 13.4, 5.32):   # piers between the garages
            box("concrete", 3.0, 1.9, z, 0.9, 3.8, 0.55, (0.8, 0.77, 0.72))
        for z in np.arange(-10.64, 10.7, 5.32):
            for k in range(9):   # roller door slats
                box("steel", 2.74 + 0.04 * (k % 2), 0.22 + k * 0.36, z, 0.08, 0.33, 4.5, (0.42, 0.44, 0.48))
            box("steel", 2.8, 3.5, z, 0.2, 0.3, 4.7, (0.15, 0.15, 0.17))
        box("concrete", 3.1, 3.95, 0, 1.6, 0.35, 27.4, (0.85, 0.82, 0.78))
        for z in np.arange(-12.0, 12.1, 2.4):   # first floor windows
            box("steel", 2.73, 5.0, z, 0.08, 1.35, 1.9, (0.05, 0.08, 0.13))
            for dz in (-0.95, 0.0, 0.95):
                box("steel", 2.8, 5.0, z + dz, 0.06, 1.45, 0.07, (0.75, 0.75, 0.76))
            for dh in (-0.7, 0.7):
                box("steel", 2.8, 5.0 + dh, z, 0.06, 0.08, 1.98, (0.75, 0.75, 0.76))
        box("steel", -0.4, 6.35, 0, 7.6, 0.22, 27.8, (0.62, 0.2, 0.09))
        for z in np.arange(-13.0, 13.1, 2.0):
            m.tube("steel", at(3.3, 6.4, z), at(3.3, 7.45, z), 0.03, sides=4, colour=(0.6, 0.6, 0.62))
        m.tube("steel", at(3.3, 7.45, -13), at(3.3, 7.45, 13), 0.035, sides=4, colour=(0.6, 0.6, 0.62))
        for z in (-8.0, -1.0, 7.0):
            box("concrete", -1.5, 7.0, z, 2.2, 1.1, 2.8, (0.7, 0.68, 0.64))
        self.board(m, 1 + (key * 2 + 1) % 6, at(3.92, 3.82, -5), at(3.92, 3.82, 5), 0.3, "tarp")
        self.taken.append((base[0], base[2], 17.0))

    def boards(self):
        row = 1
        for k, s in enumerate(np.arange(120.0, self.length - 60, 170.0)):
            side = -1 if k % 2 else 1
            o = side * (WALL + 3.0)
            a, b = self.at(s - 3.8, o, 2.2), self.at(s + 3.8, o, 2.2)
            if side > 0:
                a, b = b, a
            if self.track.nearest([(a[0], a[2]), (b[0], b[2])])[0].min() < WALL + 1.5:
                continue
            m = self.chunk("Signs", a)
            for q in (a, b):
                m.tube("steel", q - [0, 3.0, 0], q + [0, 1.0, 0], 0.11, sides=5, colour=(0.2, 0.2, 0.22))
            row = row % 6 + 1
            self.board(m, row, a, b, float(np.linalg.norm(b - a)) / 8)

    def write_data(self):
        t = self.track
        line = t.p[::2]
        n = len(line)
        slots = []
        for k in range(8):
            s = (-8.0 - 6.5 * k) % self.length
            p = self.at(s, -2.8 if k % 2 == 0 else 2.8)
            fwd = self.frame(s)[1]
            slots.append({"pos": [round(float(p[0]), 3), round(float(p[1]) + 0.2, 3), round(float(p[2]), 3)],
                          "yaw_deg": round(yaw_deg(fwd), 2)})
        data = {"id": ID, "name": "Wüstenring", "type": "circuit", "model": f"res://assets/tracks/{ID}/{ID}.glb",
                "environment": "sunset", "length_m": int(round(self.length)), "road_width_m": HALF * 2,
                "centerline": [[round(float(v), 3) for v in p] for p in line],
                "checkpoints": list(range(0, n - 20, 40)), "start_grid": slots}
        with open(os.path.join(ROOT, "data", "tracks", ID + ".json"), "w") as f:
            f.write("{\n" + ",\n".join(f'  "{k}": {json.dumps(v)}' for k, v in data.items()) + "\n}\n")

    def build(self):
        self.scan("concrete_road_barrier", 80, "Jersey")
        self.scan("old_tyre", 200, "Tyre")
        self.scan("namaqualand_boulder_02", 900, "RockBig")
        self.scan("namaqualand_boulder_05", 220, "RockSmall")
        self.prefabs["Boulder"] = self.prefabs["RockSmall"]  # fallen rocks at the cuttings
        self.terrain()
        self.road()
        self.walls()
        self.landmarks()
        self.nature()
        self.boards()
        self.marks()
        for name, mesh in self.chunks.items():
            if mesh.f:
                origin = (0, 0, 0)
                if name.startswith("FarWall"):
                    v = np.array(mesh.v)
                    origin = (v.min(0) + v.max(0)) / 2
                    origin[1] = 0
                add(mesh.data(name, origin), name, origin)
        self.write_data()
        export(os.path.join(OUT, ID + ".glb"))
        tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.context.scene.collection.objects
                   if o.type == "MESH")
        print("triangles", tris, "length", round(self.length))
