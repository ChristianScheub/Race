"""Road, pavements, side roads, junctions, bridges and the invisible corridor.

The main road is a strip of samples. Everything paved beside it (pavement, shoulder, side roads)
and the terrain are triangulated from shapely polygons, so that junctions close without gaps."""
import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
from scipy.spatial import Delaunay, cKDTree

from .line import STEP, resample, smooth
from . import carriageways as W
from . import tunnels as TN
from .sections import owned
from .mesh import hexlin, linear

from . import carriageways as W  # noqa: E402

HALF = 5.5            # half width of the asphalt: 11 m drivable everywhere, as wide as the Alpine pass
MARK = 4.6            # half width between the edge lines
TOWN_BARRIER = 5.85   # invisible wall just behind the kerb face
RURAL_BARRIER = 6.4
TOWN_EDGE = 7.5       # outer edge of the pavement
RURAL_EDGE = 6.7      # outer edge beside a guard rail
OPEN_BARRIER = 7.6    # open country without a rail: the invisible wall stands further out
OPEN_EDGE = 7.9
GRAVEL_EDGE = 6.4     # outer edge of the gravel shoulder; grass beyond
KERB = 0.12
CHUNK_M = 250.0
SIDE_REACH_M = 200.0  # side roads end this far from the race road
SIDE_WIDTH = {"primary": 7.5, "secondary": 7.0, "tertiary": 6.5, "unclassified": 5.5, "residential": 5.5,
              "living_street": 4.5, "service": 3.5, "pedestrian": 3.5, "track": 2.8, "trunk": 5.5, "motorway": 5.5,
              "ramp": 5.0}
ASPHALT = linear([78, 79, 82])
KERB_COL = linear([168, 166, 160])
PAVE_COL = linear([140, 136, 130])
GRAVEL_COL = np.array([0.107, 0.097, 0.102])  # grey: the ground shader turns browner values orange
VERGE_COL = np.array([0.072, 0.108, 0.043])
CONCRETE_COL = linear([160, 158, 150])
METAL_COL = linear([140, 144, 148])

def chunk_of(s):
    return int(max(s, 0.0) // CHUNK_M)

def towns(line, buildings):
    """Per sample: is this a built-up stretch (pavements, kerbs, lamps)?"""
    pts = np.array([b["c"] for b in buildings])
    tree = cKDTree(pts)
    near = np.array([len(x) for x in tree.query_ball_point(line.xy, 38.0)], float)
    k = int(40 / STEP)
    dens = np.convolve(np.pad(near, k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), "valid")
    town = dens >= 2.2
    # no stretches shorter than 80 m
    n, i = len(town), 0
    while i < n:
        j = i
        while j < n and town[j] == town[i]:
            j += 1
        if (j - i) * STEP < 80 and i > 0:
            town[i:j] = town[i - 1]
        i = j
    return town

def rails(line, town, dgm):
    """Where a guard rail is needed, per side: above a drop and on the outside of curves."""
    out = {}
    for side in (-1, 1):
        probe = line.xy + line.right * side * 13.0
        drop = line.z - dgm(probe[:, 0], probe[:, 1]) > 2.0
        outer = side * line.curvature > 1.0 / 220.0
        need = (drop | outer) & ~town & ~line.bridge
        k = int(20 / STEP)
        need = np.convolve(need.astype(float), np.ones(2 * k + 1), "same") > k * 0.6
        need &= ~town & ~line.bridge
        i = 0
        while i < len(need):
            j = i
            while j < len(need) and need[j] == need[i]:
                j += 1
            if need[i] and (j - i) * STEP < 30:
                need[i:j] = False
            i = j
        out[side] = need
    return out

def polyline_utm(seg):
    import geodata
    x, y = geodata.utm32([p[1] for p in seg["pts"]], [p[0] for p in seg["pts"]])
    return np.stack([x, y], 1)

def flag_ranges(seg, flag):
    """Fractions of a segment that carry a road flag."""
    out = []
    for f in (seg.get("road_flags") or []) + (seg.get("rail_flags") or []):
        if flag in f["values"]:
            out.append(tuple(f["between"] or (0.0, 1.0)))
    return out

def level_at(seg, t):
    for r in seg.get("level_rules") or []:
        a, b = r["between"] or (0.0, 1.0)
        if a <= t <= b:
            return r["value"]
    return 0

class Network:
    """Side roads near the race road, as 3D polylines with widths."""

    def __init__(self, segs, line, dgm, leave_out=(), ways=None):
        self.sides, self.over, self.known_bridges, self.known_tunnels = [], [], [], []
        corridor = LineString(line.xy).buffer(110.0)
        shapely.prepare(corridor)
        race = LineString(line.xy)
        for number, seg in enumerate(segs):
            if seg["subtype"] not in ("road", "rail") or number in leave_out:
                continue
            cls = "ramp" if seg.get("subclass") == "link" and seg["class"] in W.CLASSES else seg["class"]
            if seg["subtype"] == "road" and cls not in SIDE_WIDTH:
                continue
            p = polyline_utm(seg)
            ls = LineString(p)
            if not corridor.intersects(ls):
                continue
            total = ls.length
            # part of the race road itself?
            # (only what lies beside this section counts: a segment can be longer than the section)
            dense = resample(p, 5.0) if total > 10 else p
            _, s, _ = line.project(dense)
            d = race.distance(shapely.points(dense))[(s > -4) & (s < line.s[-1] + 4)]
            on_race = len(d) > 1 and (d < 4.0).mean() > 0.8
            if on_race:
                for a, b in flag_ranges(seg, "is_bridge"):
                    _, s, _ = line.project(np.array([ls.interpolate(a, True).coords[0], ls.interpolate(b, True).coords[0]]))
                    if abs(s[1] - s[0]) > 4:
                        self.known_bridges.append((min(s) - 2, max(s) + 2))
                for a, b in flag_ranges(seg, "is_tunnel"):
                    _, s, _ = line.project(np.array([ls.interpolate(a, True).coords[0], ls.interpolate(b, True).coords[0]]))
                    self.known_tunnels.append((float(min(s)), float(max(s))))
                continue
            if any(t > 0.5 for a, b in flag_ranges(seg, "is_tunnel") for t in [b - a]):
                continue
            whole = resample(p, 3.0) if total > 6 else p
            if len(whole) < 2:
                continue
            near = race.distance(shapely.points(whole)) < SIDE_REACH_M
            fractions = np.linspace(0, 1, len(whole))
            starts = np.nonzero(np.diff(np.concatenate([[False], near, [False]]).astype(int)))[0]
            for i0, i1 in zip(starts[::2], starts[1::2]):
                if i1 - i0 < 2:
                    continue
                q = whole[i0:i1]
                frac = fractions[i0:i1]
                levels = np.array([level_at(seg, t) for t in frac])
                width = None
                for r in seg.get("width_rules") or []:
                    width = r["value"]
                width = width or SIDE_WIDTH.get(cls, 4.0)
                width = float(np.clip(width, 2.5, 11.0))
                if seg["subtype"] == "rail":
                    width = 4.0
                cross = race.intersection(ls)
                if not cross.is_empty and levels.max() > 0:
                    # something passing above the race road
                    for pt in (cross.geoms if hasattr(cross, "geoms") else [cross]):
                        t = ls.project(pt) / total
                        if level_at(seg, t) > 0:
                            k, s, _ = line.project(np.array(pt.coords[0][:2]))
                            if line.tunnel[k[0]]:
                                continue
                            self.over.append({"s": float(s[0]), "at": np.array(pt.coords[0][:2]),
                                              "dir": _dir_at(q, pt), "width": width, "rail": seg["subtype"] == "rail"})
                    continue
                if seg["subtype"] == "rail" or (seg.get("road_flags") and levels.max() != 0):
                    continue
                surface = (seg.get("road_surface") or [{}])[0].get("value") or ""
                unpaved = cls == "track" or surface in ("gravel", "unpaved", "dirt", "ground", "compacted")
                z = dgm(q[:, 0], q[:, 1]).astype(float)
                if len(z) > 4:
                    z = smooth(z, np.ones(len(z)), 6.0)
                i, s, lat = line.project(q)
                z_race = line.height(s, np.clip(lat, -HALF, HALF))
                w = np.clip((np.abs(lat) - 7.0) / 22.0, 0.0, 1.0)
                end_gap = np.abs(s - np.clip(s, 0, line.s[-1]))
                w = np.where((end_gap > 2) | line.tunnel[i] | line.high[i], 1.0, w)
                if ways is not None and ways.mask.any():
                    for piece in ways.fit(cls, q, z, width, i, s, lat, np.where(line.high[i], 1.0, w), z_race):
                        self.sides.append({"xy": piece[0], "z": piece[1], "width": width, "unpaved": unpaved, "class": cls})
                    continue
                z = z_race * (1 - w) + z * w
                if np.abs(lat).min() > 95:
                    continue
                self.sides.append({"xy": q, "z": z, "width": width, "unpaved": unpaved, "class": cls})
        self.add([])

    def add(self, sides):
        """More side roads; the search tree follows."""
        self.sides += sides
        self.tree_pts = np.concatenate([s["xy"] for s in self.sides]) if self.sides else np.zeros((1, 2))
        self.tree_z = np.concatenate([s["z"] for s in self.sides]) if self.sides else np.zeros(1)
        self.tree = cKDTree(self.tree_pts)

def _dir_at(q, pt):
    i = int(np.argmin(np.linalg.norm(q - np.array(pt.coords[0][:2]), axis=1)))
    a, b = q[max(i - 1, 0)], q[min(i + 1, len(q) - 1)]
    return (b - a) / (np.linalg.norm(b - a) + 1e-9)

def strip(line, i0, i1, off0, off1, lift0=0.0, lift1=0.0):
    """Corner points (n, 4, 3) of the quads of a strip between two side offsets."""
    i = np.arange(i0, i1)
    a = line.at(i, np.broadcast_to(off0, len(line))[i], lift0)
    b = line.at(i, np.broadcast_to(off1, len(line))[i], lift1)
    c = line.at(i + 1, np.broadcast_to(off1, len(line))[i + 1], lift1)
    d = line.at(i + 1, np.broadcast_to(off0, len(line))[i + 1], lift0)
    return np.stack([a, b, c, d], 1)

def up_quads(m, chunks, node, slot, quads, uv, uv2, col):
    """Add quads (n,4,3) facing upwards; uv (n,4,2), uv2 (n,2) or (n,4,2), col (3,) or (n,4,3)."""
    idx = [0, 1, 2, 0, 2, 3]
    uv2 = np.asarray(uv2, float)
    col = np.asarray(col, float)
    for c in np.unique(chunks):
        sel = chunks == c
        q = quads[sel][:, idx].reshape(-1, 3, 3)
        u = uv[sel][:, idx].reshape(-1, 3, 2)
        u2 = uv2 if uv2.ndim == 1 else (uv2[sel][:, idx].reshape(-1, 3, 2) if uv2.ndim == 3
                                        else np.repeat(uv2[sel], 2, axis=0)[:, None, :])
        cl = col if col.ndim == 1 else col[sel][:, idx].reshape(-1, 3, col.shape[-1])
        n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        n[n[:, 2] < 0] *= -1
        n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12
        m.add(int(c), node, slot, q, n, u, u2, cl)

class Surfaces:
    """Builds the road meshes and remembers the height of everything paved."""

    def __init__(self, line, net, town, m, cfg, rail, houses_near, widen_corner=None, ways=None):
        self.line, self.net, self.town, self.m = line, net, town, m
        self.joints = []
        n = len(line)
        self.rail = rail
        self.open = ~town & ~rail[-1] & ~rail[1] & ~line.bridge & ~houses_near
        k = int(16 / STEP)
        widen = np.convolve(np.pad(self.open.astype(float), k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), "valid")
        widen = np.where(town | houses_near | line.bridge, 0.0, widen)
        self.edge = np.where(town, TOWN_EDGE, RURAL_EDGE + widen * (OPEN_EDGE - RURAL_EDGE))
        self.barrier = np.where(town, TOWN_BARRIER, RURAL_BARRIER + widen * (OPEN_BARRIER - RURAL_BARRIER))
        extra = np.zeros(n) if widen_corner is None else widen_corner
        self.half = HALF + extra  # a metre wider a side in the sharp corners
        self.edge, self.barrier = self.edge + extra, self.barrier + extra
        self.ways, self.scale = ways, np.ones(n)  # scale: of the road shader's metres across
        if ways is not None and ways.mask.any():
            self.half = np.where(ways.share > 0, ways.half, self.half)
            self.scale = np.where(ways.share > 0, ways.half / HALF, 1.0)
            self.edge = self.edge * (1 - ways.share) + (self.half + W.RIM) * ways.share
            self.barrier = self.barrier * (1 - ways.share) + (self.half + W.BARRIER) * ways.share
            self.open &= ways.share == 0
        self.edge = np.where(line.tunnel, self.half + 0.8, self.edge)
        self.barrier = np.where(line.tunnel, self.half + 0.5, self.barrier)
        self.open &= ~line.tunnel
        # a lane more on the right where a ramp joins or leaves
        self.more = ways.lane.copy() if ways is not None else np.zeros(n)
        self.left = self.edge.copy()  # everything paved to the left, the other carriageway included
        # no shoulder in a tunnel, nor where the median begins at the asphalt
        self.bare = {1: line.tunnel.copy(), -1: line.tunnel.copy()}
        if ways is not None:
            self.left = np.where(ways.mask, ways.off + W.OTHER_HALF + W.RIM, self.left)
            self.bare[-1] |= ways.mask
        self.openings = []  # (side, first sample, last sample, points): the barrier's way around a junction arm
        self.side_union = None
        polys = []
        for s in net.sides:
            polys.append(LineString(s["xy"]).buffer(s["width"] / 2, cap_style="flat", join_style="round", quad_segs=3))
        if polys:
            u = unary_union(polys).buffer(2.5, quad_segs=3).buffer(-2.5, quad_segs=3)  # rounded corners at mouths
            self.side_union = shapely.segmentize(u.simplify(0.15), 2.0)
        else:
            self.side_union = Polygon()
        shapely.prepare(self.side_union)
        # which pavement / shoulder quads survive (not where a side road comes in)
        self.keep = {}
        for side in (-1, 1):
            mid = line.at(np.arange(n), side * (self.half + 0.7) + (self.more if side > 0 else 0.0))[:, :2]
            hit = shapely.contains_xy(self.side_union, mid[:, 0], mid[:, 1])
            k = int(round(2.0 / STEP))
            hit = np.convolve(hit.astype(float), np.ones(2 * k + 1), "same") > 0
            self.keep[side] = ~(hit[:-1] | hit[1:]) | line.tunnel[:-1] | line.tunnel[1:]
        # the hill is closed above a tunnel, and the ground goes on below a high bridge: no hole there
        parts = [TN.outline(line, a, b, line.at(np.arange(a, b + 1), -self.half[a:b + 1])[:, :2],
                            line.at(np.arange(a, b + 1), (self.half + self.more)[a:b + 1])[:, :2]) for a, b in W.runs(~line.tunnel & ~line.high) if b > a]
        parts += ways.areas() if ways is not None else []
        for side in (-1, 1):
            keep = self.keep[side] & ~(self.bare[side] | line.high)[:-1] & ~(self.bare[side] | line.high)[1:]
            i = 0
            while i < n - 1:
                if not keep[i]:
                    i += 1
                    continue
                j = i
                while j < n - 1 and keep[j]:
                    j += 1
                idx = np.arange(i, j + 1)
                more = self.more[idx] if side > 0 else 0.0
                inner = line.at(idx, side * (self.half[idx] - 0.02) + more)[:, :2]
                outer = line.at(idx, side * self.edge[idx] + more)[:, :2]
                parts.append(TN.outline(line, i, j, inner, outer))
                i = j
        self.main_area = shapely.union_all(parts, grid_size=0.01)
        shapely.prepare(self.main_area)
        self.paved = shapely.union_all([self.main_area, self.side_union], grid_size=0.01)
        shapely.prepare(self.paved)

    def height(self, pts):
        """Height of the paved surface (or, at its boundary, of what the terrain must meet)."""
        line = self.line
        i, s, lat = line.project(pts)
        main = line.height(s, lat)
        half, edge = (v[i] + np.where(lat > 0, self.more[i], 0.0) for v in (self.half, self.edge))
        lift = np.where(np.abs(lat) > half + 0.08, np.where(self.town[i], KERB, 0.0), 0.0)
        inside = (np.abs(lat) <= edge + 0.06) & (s >= -1) & (s <= line.s[-1] + 1)
        inside &= np.where(np.abs(lat) > half + 0.08,
                           np.where(lat > 0, np.append(self.keep[1], False)[i], np.append(self.keep[-1], False)[i]), True)
        _, j = self.net.tree.query(pts)
        side = self.net.tree_z[j]
        w = np.clip((np.abs(lat) - np.maximum(half, HALF)) / 6.0, 0, 1)
        if self.ways is not None and self.ways.mask.any():
            w = np.where(self.ways.mask[i], self.ways.away(i, lat) / 12.0, w)
            main = np.where(self.ways.mask[i], self.side_height(i, s, lat), main)
        w = np.clip(np.where(line.tunnel[i] | line.high[i], 1.0, w), 0, 1)
        side = np.where((s >= -1) & (s <= line.s[-1] + 1), main * (1 - w) + side * w, side)
        out = np.where(inside & ~line.tunnel[i] & ~line.high[i], main + lift, side - 0.015)
        if self.ways is not None:
            there = self.ways.mask[i] & ~line.tunnel[i] & ~line.high[i] & (lat < -self.half[i] - 0.03) & (-lat < self.left[i] + 0.1)
            out = np.where(there, self.ways.height(s, lat) - 0.006, out)
        return out

    def side_height(self, i, s, lat):
        """Height of the built corridor at a side offset, held beyond its edges."""
        lat = np.clip(lat, -self.left[i], self.edge[i] + self.more[i])
        z = self.line.height(s, lat)
        if self.ways is not None:
            z = np.where(self.ways.mask[i] & (lat < -self.half[i]), self.ways.height(s, lat), z)
        return z

    # ------------------------------------------------------------------ main road
    def build(self):
        line, m, n = self.line, self.m, len(self.line)
        i = np.arange(n - 1)
        chunks = np.array([chunk_of(s) for s in line.s[:-1]])
        cols = [-HALF, -MARK, -2.5, 0.0, 2.5, MARK, HALF]
        junction = ~(self.keep[-1] & self.keep[1])
        tight = np.abs(line.curvature[:-1]) > 1 / 130.0
        code = np.where(junction & self.town[:-1], 2, np.where(tight, 1, 0)).astype(float)
        half = self.half
        s0, s1 = line.s[:-1], line.s[1:]
        for at in self.marks:
            code[(s0 >= at - 1.0) & (s0 < at + 1.0)] = 3
        code = code + 4 * self.town[:-1]  # the kit draws clean asphalt up to a kerb
        mark = np.full(n - 1, MARK)
        scale = np.stack([self.scale[:-1], self.scale[1:]], 1)
        if self.ways is not None:
            share = self.ways.share[:-1]
            mark = MARK + (W.MARK - MARK) * share
            plain = W.STYLE + (self.more[:-1] > 0.5)  # a broken line towards the extra lane
            code = np.where(share > 0.5, np.where(code == 3, 3, plain), code)
        uv2 = np.stack([mark, code], 1)
        for a, b in zip(cols, cols[1:]):
            q = strip(line, 0, n - 1, a * half / HALF, b * half / HALF)
            uv = np.stack([np.stack([a * scale[:, 0], s0], 1), np.stack([b * scale[:, 0], s0], 1),
                           np.stack([b * scale[:, 1], s1], 1), np.stack([a * scale[:, 1], s1], 1)], 1)
            up_quads(m, chunks, "road", "road", q, uv, uv2, ASPHALT)
        if self.ways is not None:
            self.ways.extra_lane(m, self.half)
        # pavement with kerb in towns, gravel shoulder outside
        for side in (-1, 1):
            keep = self.keep[side] & ~(self.bare[side][:-1] | self.bare[side][1:])
            for is_town in (True, False):
                sel = keep & (self.town[:-1] == is_town) & (self.town[1:] == is_town)
                if is_town:
                    self._edge(side, sel, chunks, "kerb", self.half, self.half + 0.15, KERB, KERB, KERB_COL)
                    self._edge(side, sel, chunks, "pavement", self.half + 0.15, self.edge, KERB, KERB, PAVE_COL)
                    face = strip(line, 0, n - 1, side * self.half, side * self.half, -0.01, KERB)[sel]
                    self._walls(face, chunks[sel], "road", "kerb", -side, KERB_COL, s0[sel], s1[sel])
                else:
                    half, edge = (v + (self.more if side > 0 else 0.0) for v in (self.half, self.edge))
                    if self.ways is not None:  # the deck of a wide bridge is all concrete
                        deck = sel & (line.bridge & self.ways.mask)[:-1]
                        self._edge(side, deck, chunks, "concrete", half, edge, 0.0, 0.0, CONCRETE_COL * 0.8)
                        sel = sel & ~deck
                    self._edge(side, sel, chunks, "ground", half, GRAVEL_EDGE + half - HALF, 0.0, -0.005, GRAVEL_COL)
                    self._edge(side, sel, chunks, "ground", GRAVEL_EDGE - 0.08 + half - HALF, edge, -0.007, -0.012, VERGE_COL)
                    # a skirt under the ground's inner edge closes hairline cracks between the two
                    self._edge(side, sel, chunks, "ground", edge, edge + 0.6, -0.012, -0.2, VERGE_COL)
            # where town and country meet, the step is bridged by a gravel quad
            sel = keep & (self.town[:-1] != self.town[1:])
            self._edge(side, sel, chunks, "ground", self.half, self.edge, 0.0, 0.0, GRAVEL_COL)

    def _edge(self, side, sel, chunks, slot, a, b, lift_a, lift_b, col):
        line, n = self.line, len(self.line)
        if not sel.any():
            return
        off_a, off_b = np.broadcast_to(a, n), np.broadcast_to(b, n)
        q = strip(line, 0, n - 1, side * off_a, side * off_b, lift_a, lift_b)[sel]
        s0, s1 = line.s[:-1][sel], line.s[1:][sel]
        a0, a1, b0, b1 = off_a[:-1][sel], off_a[1:][sel], off_b[:-1][sel], off_b[1:][sel]
        uv = np.stack([np.stack([a0, s0], 1), np.stack([b0, s0], 1), np.stack([b1, s1], 1), np.stack([a1, s1], 1)], 1)
        up_quads(self.m, chunks[sel], "road", slot, q, uv, np.array([0.0, 0.0]), col)

    def _walls(self, q, chunks, node, slot, facing, col, s0, s1):
        """Vertical quads along the road; facing +1 looks to the right of the driving direction."""
        line = self.line
        for k in range(len(q)):
            mid = q[k].mean(0)
            i, _, _ = line.project(mid[:2])
            nrm = np.array([*(line.right[i[0]] * facing), 0.0])
            h0, h1 = q[k][0][2], q[k][1][2]
            uv = [(s0[k], -h0), (s0[k], -h1), (s1[k], -h1), (s1[k], -h0)]
            uv = [(u, v % 4.0) for u, v in uv]
            self.m.quad(int(chunks[k]), node, slot, q[k], nrm, uv, (0, 0), col)

    # ------------------------------------------------------------------ everything else paved
    def build_sides(self):
        """Side roads and junction mouths: the side road area without the race road strip."""
        area = self.side_union.difference(self.main_area, grid_size=0.01)
        if area.is_empty:
            return
        polys = list(area.geoms) if hasattr(area, "geoms") else [area]
        shapely.prepare(area)
        for poly in polys:
            if poly.geom_type != "Polygon" or poly.area < 1.0:
                continue
            pieces = [poly]
            # long roads are cut into tiles so that the triangulation stays local
            x0, y0, x1, y1 = poly.bounds
            if max(x1 - x0, y1 - y0) > 60:
                pieces = []
                for x in np.arange(x0, x1, 60):
                    for y in np.arange(y0, y1, 60):
                        c = poly.intersection(box(x, y, x + 60, y + 60), grid_size=0.01)
                        pieces += [g for g in (c.geoms if hasattr(c, "geoms") else [c])
                                   if g.geom_type == "Polygon" and g.area > 0.5]
            for piece in pieces:
                self._fill(piece)

    def _fill(self, poly):
        pts = [np.array(r.coords)[:-1, :2] for r in [shapely.segmentize(poly, 2.5).exterior]
               + list(shapely.segmentize(poly, 2.5).interiors)]
        pts = np.concatenate(pts)
        x0, y0, x1, y1 = poly.bounds
        gx, gy = np.meshgrid(np.arange(x0 + 1.5, x1, 3.0), np.arange(y0 + 1.5, y1, 3.0))
        inner = np.stack([gx.ravel(), gy.ravel()], 1)
        if len(inner):
            inner = inner[shapely.contains_xy(poly.buffer(-1.0), inner[:, 0], inner[:, 1])]
        pts = np.concatenate([pts, inner])
        if len(pts) < 3:
            return
        tri = Delaunay(pts - pts.mean(0)).simplices
        cen = pts[tri].mean(1)
        tri = tri[shapely.contains_xy(poly, cen[:, 0], cen[:, 1]) & owned(self.joints, cen)]
        if not len(tri):
            return
        z = self.height(pts)
        p3 = np.column_stack([pts, z])
        # which road each vertex belongs to, for UVs, colour and markings
        _, j = self.net.tree.query(pts)
        starts = np.cumsum([0] + [len(s["xy"]) for s in self.net.sides])
        which = np.searchsorted(starts, j, side="right") - 1
        cen = pts[tri].mean(1)
        _, s_main, _ = self.line.project(cen)
        chunk = np.array([chunk_of(min(s, self.line.s[-1])) for s in s_main])
        for t, c in zip(tri, chunk):
            side = self.net.sides[which[t[0]]]
            d = np.gradient(side["xy"], axis=0)
            k = j[t] - starts[which[t[0]]]
            k = np.clip(k, 0, len(side["xy"]) - 1)
            tang = d[k] / (np.linalg.norm(d[k], axis=1)[:, None] + 1e-9)
            rel = pts[t] - side["xy"][k]
            lat = rel[:, 0] * tang[:, 1] - rel[:, 1] * tang[:, 0]
            along = k * 3.0 + (rel * tang).sum(1)
            uv = np.stack([lat, along], 1)
            if side["unpaved"]:
                self.m.add(int(c), "road", "ground", p3[t][None], None, uv[None], (0, 0), GRAVEL_COL * 0.9)
            else:
                mark = 0.0 if side["class"] in ("primary", "secondary") else 2.0
                nrm = np.cross(p3[t][1] - p3[t][0], p3[t][2] - p3[t][0])
                nrm = nrm / np.linalg.norm(nrm) * np.sign(nrm[2])
                self.m.add(int(c), "road", "sideroad", p3[t][None], nrm, uv[None],
                           (side["width"] / 2 - 0.25, mark), ASPHALT * 1.08)

    # ------------------------------------------------------------------ bridges
    def build_bridges(self, dgm):
        line, m = self.line, self.m
        n = len(line)
        i = 0
        count = 0
        if self.ways is not None:
            count = self.ways.bridges(self, dgm)
        while i < n - 1:
            if not line.bridge[i] or (self.ways is not None and self.ways.mask[i]):
                i += 1
                continue
            j = i
            while j < n - 1 and line.bridge[j] and not (self.ways is not None and self.ways.mask[j]):
                j += 1
            count += 1
            for k in range(i, j):
                c = chunk_of(line.s[k])
                wide = [self.edge[k] + 0.25, self.edge[k + 1] + 0.25]
                for side in (-1, 1):
                    a0 = line.at(k, side * wide[0], 0.14)
                    a1 = line.at(k + 1, side * wide[1], 0.14)
                    nrm = np.array([*(line.right[k] * side), 0.0])
                    face = [a0, a0 - (0, 0, 1.05), a1 - (0, 0, 1.05), a1]
                    uv = [(line.s[k], 0), (line.s[k], 1.05), (line.s[k + 1], 1.05), (line.s[k + 1], 0)]
                    m.quad(c, "road", "concrete", face, nrm, uv, (0, 0), CONCRETE_COL)
                    inner = [line.at(k, side * (wide[0] - 0.4), 0.14), a0, a1, line.at(k + 1, side * (wide[1] - 0.4), 0.14)]
                    m.quad(c, "road", "concrete", inner, (0, 0, 1), uv, (0, 0), CONCRETE_COL)
                    # railing: hand rail, knee rail, posts
                    for h, r in ((1.15, 0.05), (0.65, 0.03)):
                        p0 = line.at(k, side * (wide[0] - 0.12), h)
                        p1 = line.at(k + 1, side * (wide[1] - 0.12), h)
                        mid, half = (p0 + p1) / 2, (p1 - p0) / 2
                        m.box(c, "props", "metal", mid, half, np.array([*(line.right[k] * r), 0]), (0, 0, r),
                              (0, h), METAL_COL, skip=("+x", "-x"))
                    post = line.at(k, side * (wide[0] - 0.12), 0.64)
                    m.box(c, "props", "metal", post, (0.035, 0, 0), (0, 0.035, 0), (0, 0, 0.52), (0, 0.6), METAL_COL,
                          skip=("-z",))
                under = [line.at(k, -wide[0], -1.05 + 0.14), line.at(k, wide[0], -1.05 + 0.14),
                         line.at(k + 1, wide[1], -1.05 + 0.14), line.at(k + 1, -wide[1], -1.05 + 0.14)]
                m.quad(c, "road", "concrete", under, (0, 0, -1), [(0, 0), (1, 0), (1, 1), (0, 1)], (0, 0),
                       CONCRETE_COL * 0.6)
                if (k - i) % int(22 / STEP) == int(11 / STEP):
                    ground = float(dgm(line.xy[k, 0], line.xy[k, 1]))
                    top = line.z[k] - 0.9
                    if top - ground > 1.2:
                        h = (top - ground) / 2 + 0.3
                        m.box(c, "road", "concrete", (*line.xy[k], top - h), np.array([*(line.right[k] * 3.6), 0]),
                              np.array([*(line.dir[k] * 0.55), 0]), (0, 0, h), (0, 0), CONCRETE_COL * 0.85)
            # the deck seen end-on at both abutments
            for k, sign in ((i, -1), (j, 1)):
                a, b = line.at(k, -(self.edge[k] + 0.25), -0.9), line.at(k, self.edge[k] + 0.25, -0.9)
                ground = min(float(dgm(a[0], a[1])), float(dgm(b[0], b[1])), a[2]) - 0.5
                wall = [(a[0], a[1], ground), (b[0], b[1], ground), b, a]
                m.quad(chunk_of(line.s[k]), "road", "concrete", wall, np.array([*(-line.dir[k] * sign), 0]),
                       [(0, 0), (12, 0), (12, 2), (0, 2)], (0, 0), CONCRETE_COL * 0.75)
            i = j
        return count

    def build_overpasses(self, dgm):
        """Bridges of other roads and the railway across the race road, with clear height."""
        line, m = self.line, self.m
        done = []
        for o in sorted(self.net.over, key=lambda o: o["s"]):
            if any(abs(o["s"] - s) < 14 for s in done) or not 5 < o["s"] < line.s[-1] - 5:
                continue
            done.append(o["s"])
            k = int(np.searchsorted(line.s, o["s"]))
            c = chunk_of(o["s"])
            d = np.array([*o["dir"], 0.0])
            across = np.array([d[1], -d[0], 0.0])
            sin = abs(float(o["dir"][0] * line.dir[k][1] - o["dir"][1] * line.dir[k][0]))
            half = min(((self.edge[k] + self.left[k]) / 2 + 4.0) / max(sin, 0.35), 45.0)
            base = line.z[k] + 5.2
            centre = np.array([*o["at"], base + 0.5])
            # with two carriageways the middle of the span is the middle of both
            centre -= d * np.sign(d[:2] @ line.right[k]) * (self.left[k] - self.edge[k]) / 2 / max(sin, 0.35)
            m.box(c, "road", "concrete", centre, d * half, across * (o["width"] / 2 + 0.6), (0, 0, 0.5), (0, 5.5),
                  CONCRETE_COL)
            for side in (-1, 1):
                for h in (1.15, 0.65):
                    m.box(c, "props", "metal", centre + across * side * (o["width"] / 2 + 0.45) + (0, 0, 0.5 + h),
                          d * half, across * 0.04, (0, 0, 0.04), (0, 6), METAL_COL)
            for end in (-1, 1):
                foot = centre + d * (half - 0.8) * end
                ground = float(dgm(foot[0], foot[1])) - 0.5
                h = (base - ground) / 2
                if h > 0.4:
                    m.box(c, "road", "concrete", (foot[0], foot[1], base - h), d * 0.8, across * (o["width"] / 2 + 0.6),
                          (0, 0, h), (0, 3), CONCRETE_COL * 0.8)
        return len(done)

    # ------------------------------------------------------------------ invisible corridor
    def barriers(self):
        """Oriented boxes (centre, half length, half thickness, half height) along both sides and at the ends."""
        line = self.line
        out = []
        step = 3
        n = len(line)
        idx = list(range(0, n - 1, step)) + [n - 1]
        for side in (-1, 1):
            p = line.at(np.array(idx), side * (self.barrier[idx] + 0.5) + (self.more[idx] if side > 0 else 0.0))
            path, skip = [], None
            for k, point in zip(idx, p):
                opening = next((o for o in self.openings if o[0] == side and o[1] <= k <= o[2]), None)
                if opening is None:
                    path.append(point)
                elif opening is not skip:  # leave the road's edge here and go round the arm
                    path.extend([line.at(opening[1], side * (self.barrier[opening[1]] + 0.5)), *opening[3],
                                 line.at(opening[2], side * (self.barrier[opening[2]] + 0.5))])
                    skip = opening
            for a, b in zip(path, path[1:]):
                if np.linalg.norm(b - a) > 0.2:
                    out.append((a, b, 0.5))
        for k, sign in ((0, -1), (n - 1, 1)):
            if any(j.sign == sign for j in self.joints):
                continue  # the neighbouring section goes on here
            a = line.at(k, -self.barrier[k] - 1.0)
            b = line.at(k, self.barrier[k] + 1.0)
            shift = np.array([*(line.dir[k] * sign * 0.5), 0])
            out.append((a + shift, b + shift, 0.5))
        return out
