"""Triangle collector for the packed chunks.

Everything is added in world coordinates (E, N, height); `Frame` turns it into Godot coordinates
(x = east, y = up, z = south) around the track origin. A vertex is 14 floats:
position 3, normal 3, uv 2, uv2 2, colour rgba (linear)."""
import numpy as np


class Frame:
    def __init__(self, e0, n0, z0):
        self.o = np.array([e0, n0, z0], float)

    def g(self, p):
        q = np.asarray(p, float) - self.o
        return np.stack([q[..., 0], q[..., 2], -q[..., 1]], -1)

    @staticmethod
    def gdir(v):
        v = np.asarray(v, float)
        return np.stack([v[..., 0], v[..., 2], -v[..., 1]], -1)


def linear(rgb):
    """sRGB 0..255 or 0..1 to linear."""
    c = np.asarray(rgb, float)
    if c.max() > 1.5:
        c = c / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def hexlin(h):
    return linear(np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255.0)


class Builder:
    def __init__(self, frame):
        self.frame = frame
        self.parts = {}  # (chunk, node, slot) -> list of (n*3, 14) arrays

    def add(self, chunk, node, slot, pos, nrm, uv, uv2, col):
        """pos (t,3,3) world; nrm (t,3,3) or (t,3) world or None; uv (t,3,2); uv2, col broadcastable."""
        pos = np.asarray(pos, float).reshape(-1, 3, 3)
        t = len(pos)
        if not t:
            return
        face = np.cross(pos[:, 1] - pos[:, 0], pos[:, 2] - pos[:, 0])
        face /= np.linalg.norm(face, axis=1)[:, None] + 1e-12
        if nrm is None:
            nrm = face
        nrm = np.asarray(nrm, float)
        if nrm.ndim == 1:
            nrm = np.broadcast_to(nrm, (t, 3))
        if nrm.ndim == 2:
            nrm = np.broadcast_to(nrm[:, None, :], (t, 3, 3))
        nrm = np.array(nrm)
        uv = np.array(np.broadcast_to(np.asarray(uv, float), (t, 3, 2)))
        uv2 = np.array(np.broadcast_to(np.asarray(uv2, float), (t, 3, 2)))
        col = np.asarray(col, float)
        if col.shape[-1] == 3:
            col = np.concatenate([col, np.ones(col.shape[:-1] + (1,))], -1)
        col = np.array(np.broadcast_to(col, (t, 3, 4)))
        pos = np.array(pos)
        # Godot's front faces are clockwise seen from the side the normal points to
        flip = (face * nrm.mean(1)).sum(1) > 0
        for a in (pos, nrm, uv, uv2, col):
            a[flip] = a[flip][:, [0, 2, 1]]
        v = np.concatenate([self.frame.g(pos), self.frame.gdir(nrm), uv, uv2, col], 2)
        self.parts.setdefault((chunk, node, slot), []).append(v.reshape(-1, 14).astype(np.float32))

    def quad(self, chunk, node, slot, pts, nrm, uv, uv2, col):
        """pts (4,3) going around; uv (4,2); col (3|4,) or (4, 3|4)."""
        idx = [0, 1, 2, 0, 2, 3]
        pts, uv = np.asarray(pts, float), np.asarray(uv, float)
        col = np.asarray(col, float)
        uv2 = np.asarray(uv2, float)
        if nrm is not None:
            nrm = np.asarray(nrm, float)
            if nrm.ndim == 2:
                nrm = nrm[idx].reshape(2, 3, 3)
        self.add(chunk, node, slot, pts[idx].reshape(2, 3, 3), nrm, uv[idx].reshape(2, 3, 2),
                 uv2[idx].reshape(2, 3, 2) if uv2.ndim == 2 else uv2,
                 col[idx].reshape(2, 3, col.shape[-1]) if col.ndim == 2 else col)

    def box(self, chunk, node, slot, centre, ax, ay, az, uv2, col, skip=()):
        """Box with half-extent vectors in world space; `skip` names faces like "-z"."""
        c, ax, ay, az = (np.asarray(v, float) for v in (centre, ax, ay, az))
        axes = {"x": (ax, ay, az), "y": (ay, az, ax), "z": (az, ax, ay)}
        for name, (n, u, v) in axes.items():
            for s, sign in ((1, "+"), (-1, "-")):
                if sign + name in skip:
                    continue
                o = c + n * s
                q = [o - u - v, o + u - v, o + u + v, o - u + v]
                lu, lv = np.linalg.norm(u) * 2, np.linalg.norm(v) * 2
                self.quad(chunk, node, slot, q, n * s / (np.linalg.norm(n) + 1e-12),
                          [(0, 0), (lu, 0), (lu, -lv), (0, -lv)], uv2, col)

    def triangles(self):
        return sum(len(a) for l in self.parts.values() for a in l) // 3
