"""Triangle collector: world (E, N, up) in, Godot (x=E, y=up, z=-N) binary buffers out."""
import numpy as np

ORIGIN = np.zeros(3)


def g(p):
    """(E, N, z) -> Godot coordinates relative to ORIGIN."""
    q = np.asarray(p, float) - ORIGIN
    return np.stack([q[..., 0], q[..., 2], -q[..., 1]], -1)


class Mesh:
    def __init__(self):
        self.parts = {}

    def add(self, mat, pos, nrm, uv, col=(1, 1, 1, 1)):
        """pos, nrm (n,3,3) and uv (n,3,2) in Godot space; winding is fixed to Godot's clockwise front."""
        pos = np.array(pos, float).reshape(-1, 3, 3)
        n = len(pos)
        nrm = np.broadcast_to(np.asarray(nrm, float), (n, 3, 3)).copy()
        uv = np.broadcast_to(np.asarray(uv, float), (n, 3, 2)).copy()
        col = np.broadcast_to(np.asarray(col, float), (n, 3, 4)).copy()
        flip = (np.cross(pos[:, 1] - pos[:, 0], pos[:, 2] - pos[:, 0]) * nrm.mean(1)).sum(1) > 0
        for a in (pos, nrm, uv, col):
            a[flip] = a[flip][:, [0, 2, 1]]
        self.parts.setdefault(mat, []).append(np.concatenate([pos, nrm, uv, col], 2).reshape(-1, 12).astype(np.float32))

    def tri(self, mat, pts, normal=None, uv=None, col=(1, 1, 1, 1)):
        """One triangle in Godot space, flat shaded."""
        pts = np.asarray(pts, float)
        if normal is None:
            normal = np.cross(pts[1] - pts[0], pts[2] - pts[0])
        normal = np.asarray(normal, float) / (np.linalg.norm(normal) + 1e-12)
        if uv is None:  # box projection in metres
            ax = int(np.argmax(np.abs(normal)))
            uv = pts[:, [2, 1]] if ax == 0 else pts[:, [0, 2]] if ax == 1 else pts[:, [0, 1]] * (1, -1)
        self.add(mat, pts[None], np.tile(normal, (1, 3, 1)), np.asarray(uv)[None], col)

    def quad(self, mat, pts, normal=None, uv=None, col=(1, 1, 1, 1)):
        pts = np.asarray(pts, float)
        if normal is None:
            normal = np.cross(pts[1] - pts[0], pts[2] - pts[0])
        for idx in ((0, 1, 2), (0, 2, 3)):
            self.tri(mat, pts[list(idx)], normal, None if uv is None else np.asarray(uv)[list(idx)], col)

    def box(self, mat, centre, ax, ay, az, col=(1, 1, 1, 1)):
        """Box with half-extent vectors ax, ay, az (Godot space)."""
        c, ax, ay, az = (np.asarray(v, float) for v in (centre, ax, ay, az))
        for n, u, v in ((ax, ay, az), (ay, az, ax), (az, ax, ay)):
            for s in (1, -1):
                o = c + n * s
                self.quad(mat, [o - u - v, o + u - v, o + u + v, o - u + v], n * s, col=col)

    def tube(self, mat, a, b, r0, r1=None, sides=8, col=(1, 1, 1, 1)):
        a, b = np.asarray(a, float), np.asarray(b, float)
        r1 = r0 if r1 is None else r1
        d = b - a; L = np.linalg.norm(d); d /= L
        s = np.cross(d, [0, 1, 0] if abs(d[1]) < 0.9 else [1, 0, 0]); s /= np.linalg.norm(s)
        t = np.cross(d, s)
        ang = np.linspace(0, 2 * np.pi, sides + 1)
        ring = np.cos(ang)[:, None] * s + np.sin(ang)[:, None] * t
        for i in range(sides):
            p = [a + ring[i] * r0, a + ring[i + 1] * r0, b + ring[i + 1] * r1, b + ring[i] * r1]
            nn = [ring[i], ring[i + 1], ring[i + 1], ring[i]]
            uv = [(i / sides * 2, 0), ((i + 1) / sides * 2, 0), ((i + 1) / sides * 2, L), (i / sides * 2, L)]
            for k in ((0, 1, 2), (0, 2, 3)):
                self.add(mat, [[p[j] for j in k]], [[nn[j] for j in k]], [[uv[j] for j in k]], col)

    def triangles(self):
        return sum(len(a) for l in self.parts.values() for a in l) // 3

    def save(self, folder, name):
        out = []
        for i, (mat, l) in enumerate(sorted(self.parts.items())):
            f = "%s_%d.bin" % (name, i)
            np.concatenate(l).tofile("%s/%s" % (folder, f))
            out.append([mat, f])
        return out
