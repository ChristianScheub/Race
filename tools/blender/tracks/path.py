"""Track centreline geometry in Godot coordinates (Y up, forward -Z). Pure numpy."""
import numpy as np

FINE = 0.25


def _fillet_polyline(verts, closed):
    """verts: list of (x, z, radius). Returns a dense polyline of straights and arcs."""
    pts = np.array([[v[0], v[1]] for v in verts], float)
    n = len(pts)
    corners = []
    for i in range(n):
        if not closed and i in (0, n - 1):
            corners.append((pts[i], pts[i], None, 0.0))
            continue
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % n]
        a = (p1 - p0) / np.linalg.norm(p1 - p0)
        b = (p2 - p1) / np.linalg.norm(p2 - p1)
        turn = np.arctan2(a[0] * b[1] - a[1] * b[0], a @ b)
        r = verts[i][2]
        t = r * np.tan(abs(turn) / 2)
        start, end = p1 - a * t, p1 + b * t
        normal = np.array([-a[1], a[0]]) * np.sign(turn)
        centre = start + normal * r
        corners.append((start, end, (centre, r, turn), t))
    edges = n if closed else n - 1
    for i in range(edges):
        j = (i + 1) % n
        length = np.linalg.norm(pts[j] - pts[i])
        need = corners[i][3] + corners[j][3]
        if need > length + 1e-6:
            raise ValueError(f"corner radii too large on edge {i}: {need:.1f} > {length:.1f}")
    out = []

    def line(p, q):
        k = max(int(np.linalg.norm(q - p) / FINE), 1)
        out.extend(p + (q - p) * (np.arange(k) / k)[:, None])

    for i in range(n):
        start, end, arc, _ = corners[i]
        if arc is not None:
            centre, r, turn = arc
            a0 = np.arctan2(start[1] - centre[1], start[0] - centre[0])
            k = max(int(abs(turn) * r / FINE), 2)
            for th in a0 + turn * np.arange(k) / k:
                out.append(centre + r * np.array([np.cos(th), np.sin(th)]))
        if i < edges:
            line(end, corners[(i + 1) % n][0])
    if not closed:
        out.append(pts[-1])
    return np.array(out)


class Track:
    """Centreline sampled every ~2.5 m; every second sample is a JSON centreline point."""

    def __init__(self, verts, closed, heights, start_offset=0.0, smooth_m=60.0, runout=0.0):
        poly = _fillet_polyline(verts, closed)
        if closed:
            poly = np.vstack([poly, poly[:1]])
        seg = np.linalg.norm(np.diff(poly, axis=0), axis=1)
        s = np.concatenate([[0], np.cumsum(seg)])
        total = s[-1]
        self.closed = closed
        self.length = float(total)
        n5 = int(round(total / 5.0))
        self.step = total / (n5 * 2)
        count = n5 * 2 if closed else n5 * 2 + 1
        si = np.arange(count) * self.step
        sq = (si + start_offset) % total if closed else si
        x = np.interp(sq, s, poly[:, 0])
        z = np.interp(sq, s, poly[:, 1])
        frac = si / total
        fr, hy = np.array(heights, float).T
        y = np.interp(frac, fr, hy)
        win = max(int(smooth_m / self.step) | 1, 3)
        pad = win // 2
        for _ in range(2):
            padded = np.pad(y, pad, mode="wrap" if closed else "edge")
            y = np.convolve(padded, np.ones(win) / win, mode="valid")
        self.p = np.stack([x, y, z], axis=1)
        self.course = float(total)
        if runout > 0.0:
            # a sprint keeps going straight on past its last vertex, so that cars can roll out
            extra = int(np.ceil(runout / (2 * self.step))) * 2
            ahead = self.p[-1] - self.p[-4]
            ahead[1] = 0.0
            ahead /= np.linalg.norm(ahead)
            more = self.p[-1] + ahead * (np.arange(1, extra + 1) * self.step)[:, None]
            self.p = np.vstack([self.p, more])
            count += extra
            si = np.arange(count) * self.step
            self.length = float(si[-1])
        self.n = count
        self.s = si
        if closed:
            d = np.roll(self.p, -1, 0) - np.roll(self.p, 1, 0)
        else:
            d = np.gradient(self.p, axis=0)
        d[:, 1] = 0
        self.t = d / np.linalg.norm(d, axis=1)[:, None]
        self.right = np.stack([-self.t[:, 2], np.zeros(count), self.t[:, 0]], axis=1)
        heading = np.arctan2(self.t[:, 0], -self.t[:, 2])
        nxt = np.roll(heading, -1) - np.roll(heading, 1)
        nxt = (nxt + np.pi) % (2 * np.pi) - np.pi
        if not closed:
            nxt[0] = nxt[-1] = 0
        # positive = turning right
        self.curv = nxt / (2 * self.step)

    def index(self, i):
        return i % self.n if self.closed else min(max(i, 0), self.n - 1)

    def at(self, s):
        """(position, tangent, right) at distance s along the centreline."""
        i = self.index(int(round(s / self.step)))
        return self.p[i], self.t[i], self.right[i]

    def offset(self, i, lateral, lift=0.0):
        i = self.index(i)
        q = self.p[i] + self.right[i] * lateral
        return np.array([q[0], q[1] + lift, q[2]])

    def nearest(self, xz):
        """Horizontal distance and sample index of the closest centreline sample per point."""
        xz = np.atleast_2d(xz)
        c = self.p[:, [0, 2]]
        dist = np.empty(len(xz))
        idx = np.empty(len(xz), int)
        for a in range(0, len(xz), 4000):
            d = ((xz[a:a + 4000, None, :] - c[None]) ** 2).sum(-1)
            idx[a:a + 4000] = d.argmin(1)
            dist[a:a + 4000] = np.sqrt(d.min(1))
        return dist, idx


def yaw_deg(tangent):
    return float(np.degrees(np.arctan2(-tangent[0], -tangent[2])))
