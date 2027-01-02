"""Road tunnels: where they begin, how deep they run, the closed hill above, tube and portals.

The open data only flags a stretch as tunnel. The terrain model shows the real portals as a step; the
road between them keeps the slope it has outside and stays deep enough under the hill."""
import numpy as np
import shapely
from shapely.geometry import Polygon

from . import line as L
from .line import STEP
from .mesh import linear

WALK = 0.8            # raised kerb between asphalt and wall
KERB = 0.14
PANEL = 3.0           # light panels up to here, dark vault above
CROWN = 6.1           # height of the vault in the middle
LAMP_U = 1.9          # the two rows of lamps, from the middle
ROOF = CROWN + 1.1    # top of the portal wall
SIDE = 1.6            # the wall reaches this far past the tube before its wings slope down
WING = 1.5            # metres out per metre down
COVER = CROWN + 1.3   # the hill is never thinner than this above the road
FACE = 0.32           # the portal wall stands this far before the first sample under the roof
STRIDE = 2            # samples per ring
MIN_M = 30.0          # shorter ones are bridges over the road, not tunnels
PANEL_COL = linear([214, 212, 200])
VAULT_COL = linear([92, 92, 90])
WALL_COL = linear([150, 148, 140])
KERB_COL = linear([168, 166, 160])


def find(xy, s, flagged, dgm):
    """[(first, last)] samples at the portals, both still under the sky.
    `flagged` are distances from the map; the step in the terrain within 80 m of them is the portal."""
    out = []
    h = np.mean([dgm(xy[:, 0] + a, xy[:, 1] + b) for a, b in ((0, 0), (2, 0), (-2, 0), (0, 2), (0, -2))], 0)
    flagged = sorted(flagged)
    joined = []
    for a, b in flagged:  # one tunnel can be made of several segments
        if joined and a - joined[-1][1] < 25:
            joined[-1][1] = max(joined[-1][1], b)
        else:
            joined.append([a, b])
    for a, b in joined:
        if b - a < MIN_M:
            continue
        ends = []
        for at, way in ((a, 1), (b, -1)):
            if not 5 < at < s[-1] - 5:  # the tunnel goes on in the next section
                ends.append(0 if at < 50 else len(s) - 1)
                continue
            best, k0 = (2.5, int(np.searchsorted(s, at))), int(np.searchsorted(s, at))
            reach = min(80.0, (b - a) / 3)
            for k in range(int(np.searchsorted(s, at - reach)), int(np.searchsorted(s, at + reach))):
                u, v = k - 2 * way, k + 4 * way
                if 0 <= min(u, v) and max(u, v) < len(s) and h[v] - h[u] > best[0] + 0.02 * abs(k - k0):
                    best = (h[v] - h[u], k)
            ends.append(min(max(best[1], 0), len(s) - 1))
        if ends[1] - ends[0] > MIN_M / STEP:
            out.append((ends[0], ends[1]))
    return out


def mask(n, portals):
    out = np.zeros(n, bool)
    for a, b in portals:
        out[a + (a > 0):b + (b >= n - 1)] = True
    return out


def grade(s, ground, portals):
    """The ground line with every hill over a tunnel replaced by the road's own slope underneath."""
    out = ground.copy()
    n = len(s)
    for a, b in portals:
        k = int(50 / STEP)
        a0, b0 = max(a - 2, 0), min(b + 2, n - 1)  # the DGM already climbs the wall at the portal itself
        ra = (ground[a0] - ground[max(a0 - k, 0)]) / max(s[a0] - s[max(a0 - k, 0)], 1) if a0 else None
        rb = (ground[min(b0 + k, n - 1)] - ground[b0]) / max(s[min(b0 + k, n - 1)] - s[b0], 1) if b0 < n - 1 else None
        za, zb = ground[a0], ground[b0]
        length = s[b0] - s[a0]
        if ra is None and rb is None:
            continue
        if ra is None:  # the section begins or ends inside: straight on at the slope of the open end
            ra, za = rb, zb - rb * length
        if rb is None:
            rb, zb = ra, za + ra * length
        ra, rb = np.clip([ra, rb], -0.05, 0.05)
        z = L.sweep(s[a0:b0 + 1], za, ra, zb, rb)
        # deep enough below every valley; near the portals the hill is filled up instead
        away = np.minimum(s[a0:b0 + 1] - s[a0], s[b0] - s[a0:b0 + 1])
        for _ in range(6):
            over = np.where(away > 60, z - (ground[a0:b0 + 1] - COVER), -1.0)
            if over.max() <= 0.05:
                break
            w = np.ones(len(z))
            w[:2] = w[-2:] = 1e6
            z = L.smooth(z - np.maximum(over, 0) * 1.5, w, 2e6)
        out[a0:b0 + 1] = z
    return out


def outline(line, a, b, inner, outer):
    """Polygon between two polylines of samples a..b that ends just behind a portal, inside the hill."""
    poly_in, poly_out = list(inner), list(outer)
    step = line.dir * 0.2
    if b + 1 < len(line) and line.tunnel[b + 1]:
        poly_in.append(inner[-1] + step[b]); poly_out.append(outer[-1] + step[b])
    if a > 0 and line.tunnel[a - 1]:
        poly_in.insert(0, inner[0] - step[a]); poly_out.insert(0, outer[0] - step[a])
    return Polygon(np.array(poly_in + poly_out[::-1])).buffer(0)


def arch(u, wide):
    return PANEL + (CROWN - PANEL) * np.sqrt(np.clip(1 - (np.asarray(u, float) / wide) ** 2, 0, 1))


class Tunnels:
    def __init__(self, line, portals, half, ways):
        """half: half width of the asphalt per sample; ways: the two carriageways, or None."""
        self.line, self.portals, self.half, self.ways = line, portals, half, ways

    def double(self, k):
        return self.ways is not None and bool(self.ways.mask[k])

    def tubes(self, k):
        """(offset of the axis, half width to the wall, height of the road against ours) per tube."""
        out = [(0.0, float(self.half[k]) + WALK, 0.0)]
        if self.double(k):
            from .carriageways import OTHER_HALF
            out.append((-float(self.ways.off[k]), OTHER_HALF + WALK, float(self.ways.z[k] - self.line.z[k])))
        return out

    def span(self, k):
        t = self.tubes(k)
        return min(c - w for c, w, _ in t) - SIDE, max(c + w for c, w, _ in t) + SIDE

    def roof(self, k, lat):
        """Top of the portal wall above the road at k: level over the tubes, then sloping down."""
        a, b = self.span(k)
        lat = np.asarray(lat, float)
        return ROOF - np.maximum(np.maximum(a - lat, lat - b), 0.0) / WING

    def under(self, s):
        """Is a distance along the road under the hill (just behind the portals and further in)?"""
        out = np.zeros(np.shape(s), bool)
        at = self.line.s
        for a, b in self.portals:
            out |= (s > (at[a] + 0.1 if a > 0 else -1e9)) & (s < (at[b] - 0.1 if b < len(at) - 1 else 1e9))
        return out

    def ends(self):
        """(sample, direction into the hill) of every portal."""
        for a, b in self.portals:
            if a > 0:
                yield a, 1.0
            if b < len(self.line) - 1:
                yield b, -1.0

    # ------------------------------------------------------------------ the hill
    def steps(self):
        """Ground points just before and just behind every portal wall, so that the step hides in it.
        -> (points before, points behind, their heights)"""
        line, before, behind, tops = self.line, [], [], []
        for k, into in self.ends():
            a, b = self.span(k)
            lat = np.arange(a - ROOF * WING - 1.0, b + ROOF * WING + 1.01, 0.8)
            at = line.xy[k] + line.right[k] * lat[:, None]
            before.append(at - line.dir[k] * into * 0.05)
            behind.append(at + line.dir[k] * into * 0.2)
            tops.append(line.z[k] + self.roof(k, lat))
        if not before:
            return np.zeros((0, 2)), np.zeros((0, 2)), np.zeros(0)
        return np.concatenate(before), np.concatenate(behind), np.concatenate(tops)

    def clear_of_steps(self, pts):
        out = np.ones(len(pts), bool)
        for k, _ in self.ends():
            rel = pts - self.line.xy[k]
            a, b = self.span(k)
            lat = rel @ self.line.right[k]
            out &= ~((np.abs(rel @ self.line.dir[k]) < 1.0) & (lat > a - ROOF * WING - 2) & (lat < b + ROOF * WING + 2))
        return out

    def cover(self, pts, z):
        """Lifts the ground over the tubes to the least cover and closes the cut behind each portal."""
        i, s, lat = self.line.project(pts)
        under = self.under(s)
        if not under.any():
            return z
        ids = np.flatnonzero(under)
        least = np.full(len(ids), -np.inf)
        for k in np.unique(i[ids]):
            sel = i[ids] == k
            least[sel] = self.line.z[k] + self.roof(k, lat[ids[sel]])
        near = least > self.line.z[i[ids]]
        z = z.copy()
        z[ids] = np.where(near, np.maximum(z[ids], least), z[ids])
        # the hole for the road ends behind the wall, at its height
        for k, into in self.ends():
            rel = pts - self.line.xy[k]
            along, lat = (rel @ self.line.dir[k]) * into, rel @ self.line.right[k]
            a, b = self.span(k)
            row = (along > 0.14) & (along < 0.26) & (lat > a - 11) & (lat < b + 11)
            z[row] = self.line.z[k] + self.roof(k, lat[row])
        return z

    # ------------------------------------------------------------------ what one drives through
    def build(self, m):
        for a, b in self.portals:
            self._tube(m, a, b, 0)
            if self.double(a) or self.double(b):
                self._tube(m, a, b, 1)
        for k, into in self.ends():
            self._portal(m, k, into)
        return len(self.portals)

    def _ring(self, k, tube, points):
        """World positions of (u, v) points of the cross section at sample k."""
        c, _, dz = self.tubes(k)[tube]
        u = np.array([p[0] for p in points])
        bank = self.line.bank[k]
        out = np.empty((len(points), 3))
        out[:, :2] = self.line.xy[k] + self.line.right[k] * (c + u)[:, None]
        out[:, 2] = self.line.z[k] + dz + np.array([p[1] for p in points]) + bank * u
        return out

    def _tube(self, m, a, b, tube):
        from .road import chunk_of
        line = self.line
        rings = list(range(a, b, STRIDE)) + [b]
        u = np.linspace(-1, 1, 15)
        prev = None
        for number, k in enumerate(rings):
            wide = self.tubes(k)[tube][1]
            half = wide - WALK
            low = [(-half, -0.02), (-half, KERB), (-wide, KERB), (-wide, PANEL)]
            vault = [(float(x * wide), float(arch(x * wide, wide))) for x in np.sin(u * np.pi / 2)]
            high = [(wide, PANEL), (wide, KERB), (half, KERB), (half, -0.02)]
            ring = self._ring(k, tube, low + vault + high)
            s = float(line.s[k])
            if k in (a, b):  # the tube begins in the face of the portal wall
                into = 1.0 if k == a else -1.0
                if (k == a and a > 0) or (k == b and b < len(line) - 1):
                    ring = ring - np.array([*(line.dir[k] * into * FACE), 0.0])
            if prev is not None:
                j, s0, r0, vault0, wide0 = prev
                c = chunk_of(line.s[j])
                axis = (self._ring(j, tube, [(0, 2.5)])[0] + self._ring(k, tube, [(0, 2.5)])[0]) / 2
                slots = (["kerb", "kerb", "cladding"] + [None] + ["concrete"] * 14 + [None] + ["cladding", "kerb", "kerb"])
                run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(ring, axis=0), axis=1))])
                for e, slot in enumerate(slots):
                    if slot is None:
                        continue
                    q = [r0[e], r0[e + 1], ring[e + 1], ring[e]]
                    d0, d1 = r0[e + 1] - r0[e], ring[e] - r0[e]
                    nrm = np.cross(d0, d1)
                    nrm /= np.linalg.norm(nrm) + 1e-12
                    if slot == "kerb":  # the top looks up, the face towards the road
                        nrm = nrm * np.sign(nrm[2]) if abs(nrm[2]) > 0.7 else nrm * np.sign(nrm @ (axis - np.mean(q, 0)) or 1)
                    elif slot == "concrete":  # a round vault
                        nrm = np.array([self._inward(v, half0, k0) for v, half0, k0 in
                                        ((vault0[e - 4], wide0, j), (vault0[e - 3], wide0, j), (vault[e - 3], wide, k), (vault[e - 4], wide, k))])
                    else:
                        nrm = nrm * (np.sign(nrm @ (axis - np.mean(q, 0))) or 1)
                    col = {"kerb": KERB_COL, "cladding": PANEL_COL, "concrete": VAULT_COL}[slot]
                    m.quad(c, "tunnel_tube", slot, q, nrm,
                           [(s0, -run[e]), (s0, -run[e + 1]), (s, -run[e + 1]), (s, -run[e])], (0, 0), col)
                self._lamps(m, c, tube, j, k)
            if k in (a, b):  # the kerb is closed at its end
                out = -line.dir[k] if k == a else line.dir[k]
                for p, q in ((0, 1), (2, 1)), ((-1, -2), (-3, -2)):
                    top0, top1 = ring[p[1]], ring[q[0]]
                    m.quad(chunk_of(s), "tunnel_tube", "kerb", [top0, top1, top1 - (0, 0, 0.2), top0 - (0, 0, 0.2)],
                           np.array([*out, 0.0]), [(0, 0), (0.8, 0), (0.8, 0.2), (0, 0.2)], (0, 0), KERB_COL)
            prev = (k, s, ring, vault, wide)
        if tube == 0:
            self._signs(m, a, b)

    def _inward(self, v, wide, k):
        """Normal of the vault at cross section point v, towards the road."""
        n = np.array([-v[0] / wide ** 2, -(v[1] - PANEL) / (CROWN - PANEL) ** 2])
        n /= np.linalg.norm(n) + 1e-12
        return np.array([*(self.line.right[k] * n[0]), n[1]])

    def _lamps(self, m, c, tube, j, k):
        """Two rows of light strips, 3 m lit in every 4 m."""
        wide = self.tubes(j)[tube][1]
        v = float(arch(LAMP_U, wide)) - 0.1
        for u in (-LAMP_U, LAMP_U):
            p0 = self._ring(j, tube, [(u - 0.11, v), (u + 0.11, v)])
            p1 = self._ring(k, tube, [(u - 0.11, v), (u + 0.11, v)])
            a, b = p0 + (p1 - p0) * 0.12, p0 + (p1 - p0) * 0.88
            m.quad(c, "tunnel_lamps", "light", [a[0], a[1], b[1], b[0]], (0, 0, -1), [(0, 0), (1, 0), (1, 1), (0, 1)], (0, 0),
                   (1.0, 0.93, 0.8))

    def _signs(self, m, a, b):
        """Green escape plates every 50 m on both walls: a white arrow each to the nearer portal."""
        from .road import chunk_of
        line = self.line
        for k in range(a + int(25 / STEP), b - 4, int(50 / STEP)):
            wide = self.tubes(k)[0][1]
            way = -1.0 if k - a < b - k else 1.0
            d = np.array([*line.dir[k], 0.0])
            for side in (-1, 1):
                p = self._ring(k, 0, [(side * (wide - 0.05), 1.5)])[0]
                n = np.array([*(-line.right[k] * side), 0.0])
                z = np.array([0, 0, 1.0])
                rect = lambda x0, x1, y0, y1, lift: [p + d * x0 + z * y0 + n * lift, p + d * x1 + z * y0 + n * lift,
                                                     p + d * x1 + z * y1 + n * lift, p + d * x0 + z * y1 + n * lift]
                c = chunk_of(line.s[k])
                box = [(0, 0), (1, 0), (1, 1), (0, 1)]
                m.quad(c, "tunnel_lamps", "light", rect(-0.5, 0.5, -0.25, 0.25, 0.0), n, box, (0, 0), (0.0, 0.16, 0.055))
                m.quad(c, "tunnel_lamps", "light", rect(-0.28, 0.16, -0.035, 0.035, 0.01) if way > 0 else
                       rect(-0.16, 0.28, -0.035, 0.035, 0.01), n, box, (0, 0), (0.6, 0.6, 0.6))
                tip = [p + d * 0.36 * way + n * 0.01, p + d * 0.1 * way + z * 0.15 + n * 0.01, p + d * 0.1 * way - z * 0.15 + n * 0.01]
                m.add(c, "tunnel_lamps", "light", [tip], n, [[(0, 0), (1, 0), (1, 1)]], (0, 0), np.array([0.6, 0.6, 0.6]))

    def _portal(self, m, k, into):
        """A concrete wall across all tubes with their openings, wings sloping down with the cut."""
        from .road import chunk_of
        line = self.line
        c = chunk_of(line.s[k] - into * 1.0)
        a, b = self.span(k)
        wing = (ROOF + 0.8) * WING
        edge = [(a - wing, -0.8), (a - wing, -0.45), (a, ROOF + 0.35), (b, ROOF + 0.35), (b + wing, -0.45), (b + wing, -0.8)]
        wall = Polygon(edge)
        t = np.sin(np.linspace(-1, 1, 11) * np.pi / 2)
        rims = []
        for axis, wide, dz in self.tubes(k):
            rim = [(axis - wide, dz - 1.0), (axis - wide, dz + PANEL)] + \
                  [(axis + x * wide, dz + float(arch(x * wide, wide))) for x in t[1:-1]] + \
                  [(axis + wide, dz + PANEL), (axis + wide, dz - 1.0)]
            rims.append((axis, wide, rim))
            wall = wall.difference(Polygon(rim))
        out = np.array([*(-line.dir[k] * into), 0.0])

        def world(u, v, lift=0.0):
            return np.array([*(line.xy[k] + line.right[k] * u), line.z[k] + v]) + out * (FACE + lift)

        # in panels, so that the triangles stay short; the kit's concrete shows joints by its texture
        for x in np.arange(np.floor((a - wing) / 4) * 4, b + wing, 4.0):
            piece = wall.intersection(shapely.box(x, -2.0, x + 4.0, ROOF + 2))
            for g in (piece.geoms if hasattr(piece, "geoms") else [piece]):
                if g.geom_type != "Polygon" or g.area < 0.01:
                    continue
                for tri in shapely.constrained_delaunay_triangles(g).geoms:
                    uv = np.array(tri.exterior.coords)[:3]
                    shade = 0.82 + 0.18 * np.clip(uv[:, 1] / 2.0, 0, 1)
                    m.add(c, "tunnel_portal", "concrete", [[world(*q) for q in uv]], out, [uv * (1, -1)], (0, 0),
                          [np.stack([WALL_COL * f for f in shade])])
        # coping along the top, its upper side and the back that stands out of the hill
        top = [np.array(p) for p in edge[1:5]]
        for p, q in zip(top, top[1:]):
            n = max(int(np.linalg.norm(q - p) / 4.0), 1)
            for e in range(n):
                u0, u1 = p + (q - p) * e / n, p + (q - p) * (e + 1) / n
                low0, low1 = u0 - (0, 0.4), u1 - (0, 0.4)
                col = WALL_COL * 1.12
                uv = [(u0[0], 0), (u1[0], 0), (u1[0], 0.5), (u0[0], 0.5)]
                m.quad(c, "tunnel_portal", "concrete", [world(*u0, 0.14), world(*u1, 0.14), world(*low1, 0.14), world(*low0, 0.14)],
                       out, uv, (0, 0), col)
                m.quad(c, "tunnel_portal", "concrete", [world(*low0, 0.14), world(*low1, 0.14), world(*low1), world(*low0)],
                       (0, 0, -1), uv, (0, 0), col * 0.7)
                up = np.array([-(u1 - u0)[1] * line.right[k][0], -(u1 - u0)[1] * line.right[k][1], (u1 - u0)[0]])
                m.quad(c, "tunnel_portal", "concrete", [world(*u0, 0.14), world(*u1, 0.14), world(*u1, -0.75), world(*u0, -0.75)],
                       up / np.linalg.norm(up), uv, (0, 0), col)
                m.quad(c, "tunnel_portal", "concrete", [world(*u0, -0.75), world(*u1, -0.75), world(*(u1 - (0, 1.2)), -0.75),
                                                        world(*(u0 - (0, 1.2)), -0.75)], -out, uv, (0, 0), col)
        # a collar of lighter concrete round every opening
        for axis, wide, rim in rims:
            grow = [(axis + (u - axis) * (1 + 0.38 / wide), v if v < 0 else v + 0.38 * max(v - PANEL, 0) / (CROWN - PANEL))
                    for u, v in rim]
            for e in range(len(rim) - 1):
                q = [world(*rim[e], 0.22), world(*rim[e + 1], 0.22), world(*grow[e + 1], 0.22), world(*grow[e], 0.22)]
                uv = [(e, 0), (e + 1, 0), (e + 1, 0.4), (e, 0.4)]
                m.quad(c, "tunnel_portal", "concrete", q, out, uv, (0, 0), WALL_COL * 1.15)
                for r, sign in ((rim, 1), (grow, -1)):
                    q = [world(*r[e], 0.22), world(*r[e + 1], 0.22), world(*r[e + 1], 0.0), world(*r[e], 0.0)]
                    mid = np.array([(r[e][0] + r[e + 1][0]) / 2 - axis, (r[e][1] + r[e + 1][1]) / 2 - 1.5])
                    nrm = np.array([*(line.right[k] * -mid[0] * sign), -mid[1] * sign])
                    m.quad(c, "tunnel_portal", "concrete", q, nrm / np.linalg.norm(nrm), uv, (0, 0), WALL_COL * 0.95)

    # ------------------------------------------------------------------ what stays out
    def clear(self, items):
        """Nothing of the roadside belongs into a tube or hangs in the air before the portal."""
        if not self.portals or not items:
            return items
        pts = np.array([(it[1], it[2]) for it in items])
        i, s, lat = self.line.project(pts)
        natural = np.array([it[0] in ("tree_broad", "tree_conifer", "bush", "hedge", "grass", "car_parked") for it in items])
        level = np.array([it[3] for it in items]) < self.line.z[i] + 3.0
        wide = np.array([max(-self.span(k)[0], self.span(k)[1]) for k in i]) + 4.0
        gone = self.under(s) & (np.abs(lat) < wide) & (level | ~natural)
        for k, _ in self.ends():
            rel = pts - self.line.xy[k]
            a, b = self.span(k)
            x = rel @ self.line.right[k]
            gone |= (np.abs(rel @ self.line.dir[k]) < 5.0) & (x > a - 5) & (x < b + 5)
        return [it for it, g in zip(items, gone) if not g]

    def for_game(self, at):
        """The "tunnels" list of the track file; `at` turns metres along the road into a point number."""
        return [{"from": at(float(self.line.s[a])), "to": at(float(self.line.s[b])), "height_m": round(CROWN - 0.3, 2)}
                for a, b in self.portals]
