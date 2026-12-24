"""Parts every track needs: road, curbs, barriers, terrain, start area, props, data files."""
import json
import os

import numpy as np

import textures as tx
from path import yaw_deg
from scene import C, Materials, Mesh, Prefab, export, grid_surface, palette_uv, reset

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
VERGE = 2.8  # barrier distance beyond the road edge


def smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


class Builder:
    def __init__(self, tid, track, width, seed):
        reset()
        self.id, self.track, self.width = tid, track, width
        self.half = width / 2
        self.barrier = self.half + VERGE
        self.rng = np.random.default_rng(seed)
        self.mats = Materials()
        self.props = self.mats.props()
        self.neon = self.mats.lamps()
        self.signs = self.mats.make("Signs", albedo=tx.signs(), rough=0.5)
        self.glow = None
        self.static = {}

    # ------------------------------------------------------------- helpers
    def mesh(self, name):
        """Named one-off meshes, written out at the end."""
        if name not in self.static:
            self.static[name] = Mesh()
        return self.static[name]

    def chunk(self, kind, pos, size=200.0):
        return self.mesh(f"{kind}_{int(np.floor(pos[0] / size))}_{int(np.floor(pos[2] / size))}")

    def free(self, x, z, radius):
        d, _ = self.track.nearest([(x, z)])
        return d[0] > self.barrier + radius + 1.0

    def scatter(self, count, box, radius, dmin=0.0, dmax=1e9, accept=None):
        """Random spots outside the barriers; dmin/dmax measured from the centreline."""
        x0, x1, z0, z1 = box
        pts = self.rng.random((count * 6, 2)) * [x1 - x0, z1 - z0] + [x0, z0]
        d, _ = self.track.nearest(pts)
        ok = (d > max(self.barrier + radius + 1.0, dmin)) & (d < dmax)
        pts = pts[ok]
        if accept is not None:
            pts = pts[[bool(accept(p[0], p[1])) for p in pts]] if len(pts) else pts
        return pts[:count]

    def sign_quad(self, mesh, sign, a, b, height, lift=0.0, mat=None):
        """Board from a to b (left to right as seen by the viewer), standing on those points."""
        rows = len(tx.SIGNS)
        v0, v1 = 1 - (sign + 1) / rows, 1 - sign / rows
        a, b = np.asarray(a, float) + [0, lift, 0], np.asarray(b, float) + [0, lift, 0]
        up = np.array([0, height, 0])
        mesh.poly([a, b, b + up, a + up], mat or self.signs, [(0, v0), (1, v0), (1, v1), (0, v1)])

    def pool(self, centre, rx, rz, yaw, colour, mesh=None):
        """Additive light patch lying on the ground (turned into a glow by the import script)."""
        if self.glow is None:
            self.glow = self.mats.make("Glow", albedo=tx.radial_glow(), vertex=True, rough=1.0)
        mesh = mesh or self.chunk("Glow", centre, 150)
        c, s = np.cos(yaw), np.sin(yaw)
        ax, az = np.array([c, 0, -s]) * rx, np.array([s, 0, c]) * rz
        o = np.asarray(centre, float)
        col = tuple(tx.rgb(colour))
        mesh.poly([o - ax + az, o + ax + az, o + ax - az, o - ax - az], self.glow,
                  [(0, 0), (1, 0), (1, 1), (0, 1)], [col] * 4)

    # ---------------------------------------------------------------- road
    def _rows(self, laterals, lifts, idx=None):
        t = self.track
        idx = range(t.n) if idx is None else idx
        return np.array([[t.offset(i, l, h) for l, h in zip(laterals, lifts)] for i in idx])

    def _uvs(self, us, scale, count, idx0=0):
        t = self.track
        return [[(u, (idx0 + i) * t.step / scale) for u in us] for i in range(count + 1)]

    def road(self, road_tex, curb_tex, shoulder_color, verge_mat, verge_col):
        t = self.track
        albedo, mr, bumps = road_tex
        asphalt = self.mats.make("Asphalt", albedo=albedo, mr=mr, rough=1.0, normal=bumps)
        curbs = self.mats.make("Curb", albedo=curb_tex, rough=0.6)
        gravel, gravel_bumps = tx.detail(3, 0.7, 0.55)
        shoulder = self.mats.make("Shoulder", albedo=gravel, normal=gravel_bumps, rough=0.95, vertex=True)
        road = self.mesh("Road-col")
        h = self.half
        lat = [-h, -h / 2, 0, h / 2, h]
        grid_surface(road, asphalt, self._rows(lat, [0] * 5),
                     self._uvs([0, .25, .5, .75, 1], 28.0, t.n), closed_rows=t.closed)
        tight = np.abs(t.curv) > 1 / 170
        grow = tight.copy()
        for k in range(-6, 7):
            moved = np.roll(tight, k)
            if not t.closed:
                if k > 0:
                    moved[:k] = False
                elif k < 0:
                    moved[k:] = False
            grow |= moved
        self.curbed = grow
        col = tuple(tx.rgb(shoulder_color))
        for side in (-1, 1):
            lats = sorted([side * h, side * (h + 1.3)])
            inner = 0 if side > 0 else 1
            lifts = [0.0, 0.0]
            lifts[1 - inner] = 0.045
            rows = self._rows(lats, lifts)
            flat = self._rows(lats, [0, 0])
            keep = [[bool(grow[i])] for i in range(t.n)]
            grid_surface(road, curbs, rows, self._uvs([0, 1], 3.0, t.n),
                         closed_rows=t.closed, keep=keep)
            grid_surface(road, shoulder, flat, self._uvs([0, .3], 6.0, t.n),
                         cols=[[col, col]] * t.n, closed_rows=t.closed,
                         keep=[[not k[0]] for k in keep])
        ground = self.mesh("Ground-col")
        vcol = tuple(tx.rgb(verge_col))
        shades = [vcol, tuple(0.6 * c for c in vcol), vcol]
        for side in (-1, 1):
            off = [h + 1.3, self.barrier + 0.6, self.barrier + 5.0]
            lift = [-0.01, -0.03, -1.6]
            if side < 0:
                off = [-o for o in off[::-1]]
                lift = lift[::-1]
            else:
                lift[0] = 0.0
            if side < 0:
                lift[-1] = 0.0
            grid_surface(ground, verge_mat, self._rows(off, lift), self._uvs([0, .15, .35], 6.0, t.n),
                         cols=[shades[::-1] if side < 0 else shades] * t.n, closed_rows=t.closed)

    def barrier_collision(self):
        """Invisible, double sided walls: the only thing cars can hit."""
        t = self.track
        m = self.mesh("Barrier-colonly")
        mat = self.props

        def wall(a, b):
            up = np.array([0, 1.8, 0])
            low = np.array([0, -0.4, 0])
            q = [a + low, b + low, b + up, a + up]
            m.poly(q, mat)
            m.poly(q[::-1], mat)

        step = 2
        ids = list(range(0, t.n, step))
        if not t.closed and ids[-1] != t.n - 1:
            ids.append(t.n - 1)
        pairs = list(zip(ids, ids[1:] + ([ids[0]] if t.closed else [])))
        if not t.closed:
            pairs = pairs[:len(ids) - 1]
        for side in (-1, 1):
            for i, j in pairs:
                wall(t.offset(i, side * self.barrier), t.offset(j, side * self.barrier))
        if not t.closed:
            for i in (0, t.n - 1):
                wall(t.offset(i, -self.barrier), t.offset(i, self.barrier))

    def _segments(self, step):
        t = self.track
        last = t.n if t.closed else t.n - 1
        for i in range(0, last, step):
            j = i + step
            if not t.closed:
                j = min(j, t.n - 1)
            yield i, t.index(j)

    def concrete_wall(self, body="lightgrey", cap_a="red", cap_b="white", sign_every=6,
                      sides=(-1, 1), sign_ids=(0, 1, 2, 3, 4, 5), neon_every=0):
        t = self.track
        for side in sides:
            for n, (i, j) in enumerate(self._segments(4)):
                o = side * (self.barrier + 0.15)
                a, b = t.offset(i, o), t.offset(j, o)
                m = self.chunk("Wall", a)
                ai, bi = t.offset(i, side * self.barrier), t.offset(j, side * self.barrier)
                ao, bo = t.offset(i, side * (self.barrier + 0.6)), t.offset(j, side * (self.barrier + 0.6))
                up = np.array([0, 0.95, 0])
                cap = cap_a if n % 2 else cap_b
                inner = [ai, bi, bi + up, ai + up]
                outer = [bo, ao, ao + up, bo + up]
                top = [ai + up, bi + up, bo + up, ao + up]
                if side > 0:  # make every face look away from the wall
                    inner, outer, top = inner[::-1], outer[::-1], top[::-1]
                m.solid(self.props, body, [inner, outer])
                m.solid(self.props, cap, [top])
                if sign_every and n % sign_every == 0:
                    sid = sign_ids[(n // sign_every + (side > 0)) % len(sign_ids)]
                    p, q = t.offset(i, side * (self.barrier - 0.02)), t.offset(j, side * (self.barrier - 0.02))
                    if side > 0:  # left to right as seen from the road
                        p, q = q, p
                    self.sign_quad(m, sid, p, q, 0.72, lift=0.1)
                if neon_every and n % neon_every == 0:
                    colour = "cyan" if side > 0 else "magenta"
                    lift = np.array([0, 0.98, 0])
                    strip = [t.offset(i, side * (self.barrier + 0.02)) + lift,
                             t.offset(j, side * (self.barrier + 0.02)) + lift]
                    face = [strip[0], strip[1], strip[1] + [0, 0.1, 0], strip[0] + [0, 0.1, 0]]
                    if side < 0:
                        face = face[::-1]
                    m.solid(self.neon, colour, [face, face[::-1]])

    def guardrail(self, sides=(-1, 1)):
        t = self.track
        post = Mesh()
        post.box(self.props, "grey", (0, 0.4, 0), (0.12, 0.9, 0.12), bottom=False)
        post.box(self.props, "flame", (0, 0.78, 0), (0.14, 0.1, 0.14), bottom=False)
        post = Prefab("Post", post)
        for side in sides:
            for i, j in self._segments(4):
                a = t.offset(i, side * (self.barrier + 0.2))
                b = t.offset(j, side * (self.barrier + 0.2))
                post.place(a, np.radians(yaw_deg(t.t[i])))
                m = self.chunk("Rail", a)
                lo, hi = np.array([0, 0.45, 0]), np.array([0, 0.82, 0])
                q = [a + lo, b + lo, b + hi, a + hi]
                if side < 0:
                    q = q[::-1]
                m.solid(self.props, "silver", [q, q[::-1]])

    def start_line(self, s, body="dark"):
        t = self.track
        m = self.mesh("StartArea")
        i = t.index(int(round(s / t.step)))
        p, fwd, right = t.p[i], t.t[i], t.right[i]
        cells = int(self.width / 0.8)
        size = self.width / cells
        for row in range(3):
            for k in range(cells):
                a = p + right * (-self.half + k * size) + fwd * (row * 0.8 - 1.2) + [0, 0.02, 0]
                q = [a, a + right * size, a + right * size + fwd * 0.8, a + fwd * 0.8]
                m.solid(self.props, "purewhite" if (row + k) % 2 else "black", [q])
        post_x = self.barrier + 0.5
        for side in (-1, 1):
            base = p + right * side * post_x
            m.box(self.props, body, (base[0], base[1] + 3.6, base[2]), (0.6, 7.4, 0.6),
                  yaw=np.radians(yaw_deg(fwd)))
        yaw = np.radians(yaw_deg(fwd))
        mid = p + [0, 6.7, 0]
        m.box(self.props, body, tuple(mid), (post_x * 2 + 0.6, 1.6, 0.5), yaw=yaw)
        half_sign = right * min(7.0, post_x - 1)
        # facing the drivers coming from behind, and the other way round
        self.sign_quad(m, 6, p - half_sign - fwd * 0.27, p + half_sign - fwd * 0.27, 1.2, lift=6.1)
        self.sign_quad(m, 6, p + half_sign + fwd * 0.27, p - half_sign + fwd * 0.27, 1.2, lift=6.1)
        for k in range(-3, 4):
            c = p + right * k * 1.2 - fwd * 0.3 + [0, 5.65, 0]
            m.box(self.neon, "flame", tuple(c), (0.35, 0.35, 0.1), yaw=yaw)

    def grid_slots(self, s_start, first=8.0, spacing=6.5):
        t = self.track
        m = self.mesh("StartArea")
        slots = []
        for k in range(8):
            s = s_start - first - spacing * k
            if t.closed:
                s %= t.length
            i = t.index(int(round(s / t.step)))
            lateral = -2.6 if k % 2 == 0 else 2.6
            p = t.offset(i, lateral)
            fwd, right = t.t[i], t.right[i]
            front = p + fwd * 2.6 + [0, 0.02, 0]
            for a, w, l in ((front - right * 1.2, 2.4, 0.18), (front - right * 1.2 - fwd * 1.0, 0.18, 1.0),
                            (front + right * 1.02 - fwd * 1.0, 0.18, 1.0)):
                m.solid(self.props, "white", [[a, a + right * w, a + right * w + fwd * l, a + fwd * l]])
            slots.append({"pos": [round(float(p[0]), 3), round(float(p[1]) + 0.2, 3), round(float(p[2]), 3)],
                          "yaw_deg": round(yaw_deg(fwd), 2)})
        return slots

    def corner_arrows(self, min_curv=1 / 75):
        """Chevron boards on the outside of tight corners."""
        t = self.track
        post = 0
        i = 0
        while i < t.n:
            if abs(t.curv[i]) > min_curv and i - post > 7:
                side = -1 if t.curv[i] > 0 else 1  # outside of the corner
                a = t.offset(i - 1, side * (self.barrier + 0.1))
                b = t.offset(i + 1, side * (self.barrier + 0.1))
                m = self.chunk("Arrows", a)
                left, rgt = (a, b) if side < 0 else (b, a)
                # arrows always point towards the direction of travel
                if side < 0:
                    self.sign_quad(m, 7, left, rgt, 0.9, lift=1.15)
                else:
                    rows = len(tx.SIGNS)
                    v0, v1 = 0.0, 1 / rows
                    up = np.array([0, 0.9, 0])
                    p, q = left + [0, 1.15, 0], rgt + [0, 1.15, 0]
                    m.poly([p, q, q + up, p + up], self.signs, [(1, v0), (0, v0), (0, v1), (1, v1)])
                post = i
            i += 1

    # -------------------------------------------------------------- terrain
    def terrain(self, natural, colour, cell=7.0, margin=350.0, blend=45.0, mat=None,
                drop=0.6, near=55.0):
        t = self.track
        if mat is None:
            albedo, bumps = tx.detail()
            mat = self.mats.make("Land", albedo=albedo, normal=bumps, rough=0.95, vertex=True)
        lo = t.p[:, [0, 2]].min(0) - margin
        hi = t.p[:, [0, 2]].max(0) + margin
        xs = np.arange(lo[0], hi[0] + cell, cell)
        zs = np.arange(lo[1], hi[1] + cell, cell)
        gx, gz = np.meshgrid(xs, zs)
        pts = np.stack([gx.ravel(), gz.ravel()], 1)
        dist, _ = t.nearest(pts)
        flat = self.half + cell + 2.0
        ref = np.empty(len(pts))
        c = t.p[:, [0, 2]]
        cy = t.p[:, 1]
        for a in range(0, len(pts), 3000):
            d = np.sqrt(((pts[a:a + 3000, None, :] - c[None]) ** 2).sum(-1))
            w = 1.0 / np.maximum(d - flat, 0.4) ** 4
            ref[a:a + 3000] = (w * cy).sum(1) / w.sum(1)
        k = smoothstep((dist - flat) / blend)
        nat = natural(pts[:, 0], pts[:, 1], dist)
        hgt = (ref - drop) * (1 - k) + nat * k
        height = hgt.reshape(gz.shape)
        self.ground_grid = (xs, zs, height)
        # rows along +z, columns along +x gives downward faces, so flip the row order
        P = np.stack([gx, height, gz], axis=2)[::-1]
        dzdx = np.gradient(height, cell, axis=1)
        dzdz = np.gradient(height, cell, axis=0)
        slope = np.sqrt(dzdx ** 2 + dzdz ** 2)
        around = height.copy()
        for axis in (0, 1):
            pad = [(3, 3) if a == axis else (0, 0) for a in (0, 1)]
            wide = np.pad(around, pad, mode="edge")
            around = sum(np.take(wide, range(k, k + height.shape[axis]), axis=axis) for k in range(7)) / 7
        occlusion = np.clip(1.0 + (height - around) / cell * 0.55, 0.62, 1.12)
        cols = np.clip(colour(gx, gz, height, slope, dist.reshape(gz.shape)) * occlusion[..., None], 0, 1)[::-1]
        uv = [[(x / 18.0, z / 18.0) for x in xs] for z in zs[::-1]]
        uv.append(uv[-1])
        dgrid = dist.reshape(gz.shape)[::-1]
        rows, columns = dgrid.shape
        cd = (dgrid[:-1, :-1] + dgrid[1:, 1:]) / 2
        is_near = cd < near
        grid_surface(self.mesh("Ground-col"), mat, P, uv, cols=cols, keep=is_near.tolist())
        block = max(int(260 / cell), 4)
        for r in range(0, rows - 1, block):
            for q in range(0, columns - 1, block):
                part = ~is_near[r:r + block, q:q + block]
                if not part.any():
                    continue
                sub = P[r:r + part.shape[0] + 1, q:q + part.shape[1] + 1]
                suv = [row[q:q + part.shape[1] + 1] for row in uv[r:r + part.shape[0] + 1]]
                suv.append(suv[-1])
                grid_surface(self.mesh(f"Terrain_{r}_{q}"), mat, sub, suv,
                             cols=cols[r:r + part.shape[0] + 1, q:q + part.shape[1] + 1],
                             keep=part.tolist())

    def height(self, x, z):
        xs, zs, h = self.ground_grid
        fx = np.clip((x - xs[0]) / (xs[1] - xs[0]), 0, len(xs) - 1.001)
        fz = np.clip((z - zs[0]) / (zs[1] - zs[0]), 0, len(zs) - 1.001)
        i, j = int(fx), int(fz)
        fx, fz = fx - i, fz - j
        return float((h[j, i] * (1 - fx) + h[j, i + 1] * fx) * (1 - fz)
                     + (h[j + 1, i] * (1 - fx) + h[j + 1, i + 1] * fx) * fz)

    # ---------------------------------------------------------------- output
    def save(self, name, kind, environment, s_start, slots, s_finish=None, cp_every=40):
        t = self.track
        for key, mesh in self.static.items():
            if mesh.f:
                mesh.object(key)
        line = t.p[::2]
        n = len(line)
        start = int(round(s_start / (2 * t.step)))
        if t.closed:
            cps = list(range(start, start + n - cp_every // 2, cp_every))
            cps = [c % n for c in cps]
        else:
            end = int(round(s_finish / (2 * t.step)))
            cps = list(range(start, end - cp_every // 2, cp_every)) + [end]
        length = t.length if t.closed else s_finish - s_start
        model = f"res://assets/tracks/{self.id}/{self.id}.glb"
        data = {"id": self.id, "name": name, "type": kind, "model": model,
                "environment": environment, "length_m": int(round(length)),
                "road_width_m": self.width,
                "centerline": [[round(float(v), 3) for v in p] for p in line],
                "checkpoints": cps, "start_grid": slots}
        os.makedirs(os.path.join(ROOT, "data", "tracks"), exist_ok=True)
        with open(os.path.join(ROOT, "data", "tracks", self.id + ".json"), "w") as f:
            f.write("{\n" + ",\n".join(f'  "{k}": {json.dumps(v)}' for k, v in data.items()) + "\n}\n")
        out = os.path.join(ROOT, "assets", "tracks", self.id)
        os.makedirs(out, exist_ok=True)
        export(os.path.join(out, self.id + ".glb"))
