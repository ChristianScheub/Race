"""Centre line of the race road: smoothed in plan and height, banked, with bridges found.

Samples are STEP metres apart. Everything is in world coordinates (E, N, height)."""
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

import geodata

STEP = 2.0


def resample(p, step):
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    t = np.arange(0, d[-1], step)
    return np.stack([np.interp(t, d, p[:, i]) for i in range(p.shape[1])], 1)


def smooth(values, weight, stiffness):
    """Penalised least squares: close to `values` where weighted, second differences small."""
    n = len(values)
    d2 = sp.diags([1.0, -2.0, 1.0], [0, 1, 2], shape=(n - 2, n))
    a = (sp.diags(weight) + stiffness * (d2.T @ d2)).tocsc()
    if values.ndim == 1:
        return spsolve(a, weight * values)
    return np.stack([spsolve(a, weight * values[:, i]) for i in range(values.shape[1])], 1)


class Line:
    def __init__(self, xy, z, bridge, tunnel=None):
        self.xy, self.z, self.bridge = xy, z, bridge
        self.tunnel = np.zeros(len(xy), bool) if tunnel is None else tunnel  # under a hill, see tunnels.py
        self.high = np.zeros(len(xy), bool)  # so far above the ground that other roads pass below
        d = np.gradient(xy, axis=0)
        self.dir = d / np.linalg.norm(d, axis=1)[:, None]
        self.right = np.stack([self.dir[:, 1], -self.dir[:, 0]], 1)
        self.s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))])
        heading = np.unwrap(np.arctan2(self.dir[:, 1], self.dir[:, 0]))
        curv = np.gradient(heading) / np.gradient(self.s)  # left turns positive
        self.curvature = np.convolve(np.pad(curv, 8, mode="edge"), np.ones(17) / 17, "valid")
        # superelevation: the outer edge is raised, at most 4 %; > 0 means the right side is higher
        bank = np.clip(self.curvature * 14.0, -0.04, 0.04)
        self.bank = np.convolve(np.pad(bank, 12, mode="edge"), np.ones(25) / 25, "valid")
        self.tree = cKDTree(xy)

    def __len__(self):
        return len(self.xy)

    def project(self, pts):
        """For points (n, 2): nearest sample index, distance along, signed side offset (+ right)."""
        pts = np.atleast_2d(pts)
        _, i = self.tree.query(pts)
        rel = pts - self.xy[i]
        along = (rel * self.dir[i]).sum(1)
        return i, self.s[i] + along, (rel * self.right[i]).sum(1)

    def height(self, s, offset=0.0):
        """Road height at distance s and side offset."""
        return np.interp(s, self.s, self.z) + np.asarray(offset) * np.interp(s, self.s, self.bank)

    def at(self, i, offset, lift=0.0):
        """World point(s) beside sample i."""
        p = self.xy[i] + self.right[i] * np.asarray(offset)[..., None]
        z = self.z[i] + np.asarray(offset) * self.bank[i] + lift
        return np.concatenate([p, z[..., None]], -1)


def plan(raw, buildings_union, clearance):
    """Smoothed plan view, pushed away from buildings that would stand in the corridor."""
    import shapely
    base = resample(raw, STEP)
    target = base.copy()
    weight = np.ones(len(base))
    for it in range(12):
        p = smooth(target, weight, 300.0)
        off = np.linalg.norm(p - base, axis=1)
        weight = np.where((off > 2.5) & (weight < 30), weight * 1.6, weight)
        if buildings_union is None:
            continue
        pts = shapely.points(p)
        dist = shapely.distance(pts, buildings_union)
        close = np.where(dist < clearance)[0]
        if not len(close) and it > 3:
            break
        for i in close:
            if dist[i] > 0:
                near = np.array(shapely.shortest_line(pts[i], buildings_union).coords[-1])
                away = p[i] - near
                away /= np.linalg.norm(away) + 1e-9
            else:  # the line runs through a footprint: leave towards the original road
                away = base[i] - p[i]
                away /= np.linalg.norm(away) + 1e-9
            target[i] = p[i] + away * (clearance - dist[i] + 0.15)
            weight[i] = max(weight[i], 6.0)
    return resample(ease(p, 28.0), STEP)


def local_radius(p, span=3):
    """Radius of the circle through each point and its neighbours `span` samples away."""
    a, b, c = p[:-2 * span], p[span:-span], p[2 * span:]
    ab, bc, ca = (np.linalg.norm(x, axis=1) for x in (b - a, c - b, a - c))
    area = np.abs((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]) / 2
    return np.pad(ab * bc * ca / np.maximum(4 * area, 1e-9), span, constant_values=1e9)


def ease(p, radius, rounds=4000):
    """Round off kinks tighter than `radius`: neighbouring points relax towards their midpoint."""
    p = p.copy()
    for _ in range(rounds):
        tight = local_radius(p) < radius
        if not tight.any():
            break
        wide = np.convolve(tight.astype(float), np.ones(9), "same") > 0
        wide[:1] = wide[-1:] = False
        i = np.nonzero(wide)[0]
        p[i] += 0.4 * ((p[i - 1] + p[i + 1]) / 2 - p[i])
    return p


def span_dips(s, z, limit=0.11):
    """A long viaduct leads the smoothing down into its valley. Where the line gets steeper than any
    main road here, it runs straight from rim to rim instead (and becomes a bridge)."""
    k = 5
    for attempt in range(8):
        steep = np.nonzero(np.abs(z[k:] - z[:-k]) / (s[k:] - s[:-k]) > limit)[0]
        if not len(steep):
            return z
        spans = [[steep[0], steep[0] + k]]
        for i in steep[1:]:
            if s[i] - s[min(spans[-1][1], len(s) - 1)] < 300:
                spans[-1][1] = i + k
            else:
                spans.append([i, i + k])
        pad = int((60 + 60 * attempt) / STEP)
        for a, b in spans:
            i0, i1 = max(a - pad, 0), min(b + pad, len(z) - 1)
            z[i0:i1 + 1] = np.interp(s[i0:i1 + 1], [s[i0], s[i1]], [z[i0], z[i1]])
        z = smooth(z, np.ones(len(z)), 400.0)
    return z


def sweep(s, z0, slope0, z1, slope1):
    """Cubic from height z0 at s[0] to z1 at s[-1] with the given slopes at both ends."""
    length = s[-1] - s[0]
    t = (s - s[0]) / length
    return ((2 * t ** 3 - 3 * t ** 2 + 1) * z0 + (t ** 3 - 2 * t ** 2 + t) * length * slope0
            + (3 * t ** 2 - 2 * t ** 3) * z1 + (t ** 3 - t ** 2) * length * slope1)


def viaducts(s, ground, known, least=120.0):
    """A long bridge does not sag into its valley: it runs from rim to rim."""
    spans, ground, n, k = [], ground.copy(), len(s), int(40 / STEP)
    for a, b in sorted(known):
        if spans and a - spans[-1][1] < 60:
            spans[-1][1] = max(spans[-1][1], b)
        else:
            spans.append([a, b])
    for a, b in spans:
        i, j = int(np.searchsorted(s, a - 12)), int(np.searchsorted(s, b + 12))
        if b - a < least or i < k or j > n - 1 - k:
            continue
        rate = [np.clip((ground[u + k] - ground[u]) / (k * STEP), -0.05, 0.05) for u in (i - k, j)]
        ground[i:j + 1] = sweep(s[i:j + 1], ground[i], rate[0], ground[j], rate[1])
    return ground


def profile(xy, dgm, known_bridges, portals=()):
    """Height of the centre line. Terrain far below the smooth line is bridged (DGM1 has no bridges).
    `portals` are the (first, last) samples of tunnels, where the road runs below the terrain."""
    from . import tunnels
    ground = dgm(xy[:, 0], xy[:, 1]).astype(float)
    weight = np.ones(len(ground))
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))])
    ground = tunnels.grade(s, ground, portals)
    forced = np.zeros(len(ground), bool)
    for a, b in known_bridges:
        forced |= (s > a) & (s < b)
    weight[forced] = 1e-4
    target = viaducts(s, ground, known_bridges)
    weight[target != ground] = 1.0
    for _ in range(6):
        z = smooth(target, weight, 2500.0)
        low = target < z - 1.2
        weight = np.where((forced & (target == ground)) | low, 1e-3, 1.0)
    # a last light pass keeps crests and dips drivable
    z = smooth(z, np.ones(len(z)), 400.0)
    z = span_dips(s, z)
    gap = z - ground
    bridge = np.zeros(len(z), bool)
    i = 0
    while i < len(z):
        if gap[i] > 1.5 or forced[i]:
            j = i
            while j < len(z) and (gap[j] > 0.5 or forced[j]):
                j += 1
            if forced[i:j].any() or (gap[i:j].max() > 2.2 and j - i >= 4):
                a = i
                while a > 0 and gap[a - 1] > 0.5:
                    a -= 1
                bridge[a:j] = True
            i = j
        else:
            i += 1
    return z, bridge
