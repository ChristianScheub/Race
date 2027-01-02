"""Roads with two carriageways: the race runs on the one in driving direction, the other one is scenery.

Found in the open data alone: a one-way line of the same road number that runs against us, to the left
of the race line. All arrays have one entry per sample of the race line, so that both carriageways,
the median and the portals of a tunnel share their cross sections."""
import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon

from . import line as L
from .line import STEP
from . import tunnels
from .mesh import linear

LANE = 3.5
MARK = LANE + 0.42        # the road shader paints its edge lines just inside this
HALF = 5.15               # two lanes, 0.3 m edge lines and a paved strip: rivals drive up to 5.1 m from the middle
OTHER_HALF = 4.0          # the same without that little
RIM = 1.2                 # gravel and grass beyond the asphalt
MEDIAN = (1.2, 20.0)      # narrower is pushed apart; wider apart they are two roads
BARRIER = 0.6             # the invisible wall stands this far behind the asphalt
EASE_M = 90.0             # from the normal width to the narrower one
STYLE = 8.0               # UV2.y of the road shader: dark asphalt, broad edge lines, long dashes
TAIL_WIDTH = 8.0
LANE_WIDTH = 3.5          # of the lane in which one gathers speed or slows down
LANE_M = 230.0
CLASSES = ("motorway", "trunk", "primary", "secondary")
GRASS = np.array([0.072, 0.108, 0.043])
GRAVEL = np.array([0.107, 0.097, 0.102])
CONCRETE = linear([160, 158, 150])
METAL = linear([140, 144, 148])
ASPHALT = linear([78, 79, 82])


def same_number(seg, ref):
    want = ref.replace(" ", "").upper()
    return any((r.get("ref") or "").replace(" ", "").upper() == want for r in seg["routes"] or [])


def runs(mask):
    """First and last index of every stretch of True."""
    edge = np.flatnonzero(np.diff(np.concatenate([[0], np.asarray(mask, int), [0]])))
    return [(int(a), int(b) - 1) for a, b in zip(edge[::2], edge[1::2])]


def spread(a, metres):
    """Running mean over +-metres."""
    k = max(int(metres / STEP), 1)
    return np.convolve(np.pad(np.asarray(a, float), k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), "valid")


def ribbon(m, s, left, right, slot, col, uv_left, uv_right, uv2=(0.0, 0.0), node="road", keep=None):
    """A strip between two polylines (n, 3); uv_* is the u of each edge, v counts metres along."""
    from .road import chunk_of, up_quads
    n = len(s)
    if n < 2:
        return
    q = np.stack([left[:-1], right[:-1], right[1:], left[1:]], 1)
    a, b = np.broadcast_to(uv_left, n), np.broadcast_to(uv_right, n)
    uv = np.stack([np.stack([a[:-1], s[:-1]], 1), np.stack([b[:-1], s[:-1]], 1),
                   np.stack([b[1:], s[1:]], 1), np.stack([a[1:], s[1:]], 1)], 1)
    chunks = np.array([chunk_of(v) for v in s[:-1]])
    if keep is not None:
        q, uv, chunks = q[keep], uv[keep], chunks[keep]
    if len(q):
        up_quads(m, chunks, node, slot, q, uv, np.asarray(uv2, float), col)


def against(line, segs, polyline, one_way):
    """Metres along the race line where the road it lies on may only be driven the other way. Must be empty."""
    wrong = np.zeros(len(line), bool)
    race = LineString(line.xy).buffer(4.0)
    shapely.prepare(race)
    for seg in segs:
        way = one_way(seg) if seg["subtype"] == "road" and seg["class"] in CLASSES else 0
        if not way:
            continue
        p = L.resample(polyline(seg)[::way], 4.0)
        if len(p) < 3 or not race.intersects(LineString(p)):
            continue
        i, s, lat = line.project(p)
        d = np.gradient(p, axis=0)
        back = (np.abs(lat) < 3.0) & (s > 0) & (s < line.s[-1]) & ((d * line.dir[i]).sum(1) < -0.9 * np.linalg.norm(d, axis=1))
        wrong[i[back]] = True
    return line.s[wrong]


class Ways:
    def __init__(self, line, segs, ref, polyline, one_way):
        """Looks for the other carriageway beside the (still flat) race line."""
        n = len(line)
        self.xy, self.parts = line.xy, []
        self.used = set()  # numbers of the segments that are the other carriageway
        reach = HALF + OTHER_HALF + MEDIAN[1]
        near = LineString(line.xy).buffer(reach + 2.0)
        shapely.prepare(near)
        rays = shapely.linestrings(np.stack([line.xy - line.right * 0.3, line.xy - line.right * reach], 1))
        tree = shapely.STRtree(rays)
        raw = np.full(n, np.inf)
        bridge = np.zeros(n, bool)
        from .road import flag_ranges
        for number, seg in enumerate(segs):
            if seg["subtype"] != "road" or seg["class"] not in CLASSES or seg.get("subclass") == "link" \
                    or not one_way(seg) or not same_number(seg, ref):
                continue
            p = polyline(seg)
            ls = LineString(p)
            if not near.intersects(ls):
                continue
            decks = flag_ranges(seg, "is_bridge")
            for k in tree.query(ls, predicate="intersects"):
                hit = shapely.get_coordinates(rays[k].intersection(ls))[0]
                t = ls.project(Point(hit))
                a = np.array(ls.interpolate(max(t - 1.0, 0.0)).coords[0])
                b = np.array(ls.interpolate(min(t + 1.0, ls.length)).coords[0])
                if float((b - a) @ line.dir[k]) * one_way(seg) > -1.0 * np.linalg.norm(b - a) * 0.8:
                    continue  # not running against us
                self.used.add(number)
                d = float((line.xy[k] - hit) @ line.right[k])
                if d < raw[k]:
                    raw[k] = d
                    bridge[k] = any(u <= t / ls.length <= v for u, v in decks)
        self.raw = raw
        # beside us for at least 150 m; gaps in the data up to 200 m are closed
        closest = HALF + OTHER_HALF + MEDIAN[0]
        mask = np.isfinite(raw) & (raw > closest - 2.0)
        for a, b in runs(~mask):
            if a > 0 and b < n - 1 and (b - a) * STEP < 200:
                mask[a:b + 1] = True
        for a, b in runs(mask):
            if (b - a) * STEP < 150:
                mask[a:b + 1] = False
        self.mask, self.bridge = mask, bridge
        ids = np.arange(n)
        good = mask & np.isfinite(raw)
        self.off = np.zeros(n)
        if mask.any():
            self.off = np.interp(ids, ids[good], raw[good])
            self.off = np.maximum(spread(np.maximum(self.off, closest), 14.0), closest)
        # 0 normal road, 1 the narrower carriageway; eased outside the stretch
        self.share = np.zeros(n)
        for a, b in runs(mask):
            away = np.maximum(np.maximum(a - ids, ids - b), 0) * STEP
            self.share = np.maximum(self.share, np.clip(1.0 - away / EASE_M, 0, 1))
        self.half = 5.5 + (HALF - 5.5) * self.share
        self.lane = self._lanes(line, segs, polyline, one_way)

    def _lanes(self, line, segs, polyline, one_way):
        """Width of the extra lane on our right: behind a ramp that joins, before one that leaves."""
        extra = np.zeros(len(line))
        for seg in segs:
            way = one_way(seg) if seg.get("subclass") == "link" and seg["subtype"] == "road" else 0
            if not way:
                continue
            p = polyline(seg)[::way]
            for q, other, ahead in ((p[-1], p[-2], 1), (p[0], p[1], -1)):
                i, s, lat = line.project(np.array([q, other]))
                if abs(lat[0]) > 2.0 or lat[1] < lat[0] or not self.mask[i[0]] or not 0 < s[0] < line.s[-1]:
                    continue
                d = (line.s - s[0]) * ahead  # metres beyond the point where the ramp touches our line
                shape = np.minimum(np.clip((d + 40) / 40, 0, 1), np.clip((LANE_M - d) / 60, 0, 1))
                extra = np.maximum(extra, shape * (d > -40) * LANE_WIDTH)
        closed = spread(line.tunnel, 10) > 0
        return np.where(self.mask & ~closed, extra, 0.0)

    def extra_lane(self, m, half):
        """Asphalt and outer edge line of the extra lane."""
        line = self.line
        i = np.arange(len(line))
        keep = (self.lane[:-1] + self.lane[1:]) > 0.02
        if keep.any():
            # the shader paints its edge line 0.27 m inside the half width: that is where this lane ends
            ribbon(m, line.s, line.at(i, half), line.at(i, half + self.lane), "road", ASPHALT,
                   LANE_WIDTH - self.lane + 0.5, LANE_WIDTH + 0.5, (LANE_WIDTH + 0.3, STYLE + 2), keep=keep)

    def away(self, i, lat):
        """Metres beyond the built corridor of both carriageways, 0 inside."""
        return np.maximum(np.maximum(-lat - self.off[i] - OTHER_HALF - RIM, lat - self.half[i] - RIM - self.lane[i]), 0.0)

    def fit(self, cls, q, z, width, i, s, lat, w, z_race):
        """Side roads beside two carriageways: only ramps reach them, at their height. Everything else
        ends before the fence or passes below. -> [(points, heights)]"""
        here = self.mask[i] & ~self.line.tunnel[i] & ~self.line.high[i]
        away = self.away(i, lat)
        edge = self.height(s, np.where(lat < 0, np.maximum(lat, -self.off[i] - OTHER_HALF), lat))
        edge = np.where(lat > 0, self.line.height(s, np.clip(lat, 0, HALF + 4)), edge)
        blend = np.clip(away / 30.0, 0, 1) if cls == "ramp" else np.clip((away - 4.0) / 10.0, 0, 1)
        z = np.where(here, edge * (1 - blend) + z * blend, z_race * (1 - w) + z * w)
        if cls == "ramp":
            return [(q, z)]
        keep = ~here | (away > width / 2 + 2.5)
        return [(q[a:b + 1], z[a:b + 1]) for a, b in runs(keep) if b - a >= 2]

    def settle(self, line, dgm):
        """Heights of the other carriageway, once the race line has its own."""
        n = len(line)
        self.line = line
        self.z = line.z - self.off * line.bank
        self.bank, self.deck = np.zeros(n), np.zeros(n, bool)
        ids = np.arange(n)
        for a, b in runs(self.mask):
            xy = line.xy[a:b + 1] - line.right[a:b + 1] * self.off[a:b + 1, None]
            s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))])
            known = [(s[u] - 2, s[v] + 2) for u, v in runs(self.bridge[a:b + 1])]
            inside = [(u, v) for u, v in runs(line.tunnel[a:b + 1])]
            z, deck = L.profile(xy, dgm, known, inside)
            # both tubes lie side by side, and at a fork both roads are one
            ours = line.z[a:b + 1] - self.off[a:b + 1] * line.bank[a:b + 1]
            under = np.flatnonzero(line.tunnel)
            away = np.min(np.abs(ids[a:b + 1, None] - under[None]), 1) * STEP if len(under) else np.full(b - a + 1, 1e9)
            w = np.clip((away - 10.0) / 120.0, 0, 1)
            if a > 0:
                w = np.minimum(w, np.clip((ids[a:b + 1] - a) * STEP / 100.0, 0, 1))
            if b < n - 1:
                w = np.minimum(w, np.clip((b - ids[a:b + 1]) * STEP / 100.0, 0, 1))
            w = w * w * (3 - 2 * w)
            z = ours * (1 - w) + z * w
            # never a wall between two carriageways that lie close together
            room = 0.12 + 0.3 * np.maximum(self.off[a:b + 1] - HALF - OTHER_HALF - 0.8, 0.0)
            z = np.clip(z, ours - room, ours + room)
            part = L.Line(xy, z, (deck | line.bridge[a:b + 1]) & ~line.tunnel[a:b + 1])
            part.s = line.s[a:b + 1]  # counted along the race line, like everything else
            part.first, part.last, part.tunnel = a, b, line.tunnel[a:b + 1]
            self.parts.append(part)
            self.z[a:b + 1], self.bank[a:b + 1], self.deck[a:b + 1] = z, part.bank, part.bridge
        line.bridge = line.bridge | self.deck  # one structure carries both

    def tails(self):
        """Where the carriageways part, the other one leaves our road like a side road."""
        out = []
        for a, b in runs(self.mask):
            for first, step in ((a, -1), (b, 1)):
                k, ids = first + 3 * -step, []
                while 0 <= k < len(self.raw) and (self.mask[k] or np.isfinite(self.raw[k])) and abs(k - first) < 120:
                    ids.append(k)
                    k += step
                if 0 < first < len(self.raw) - 1 and len(ids) > 5:
                    ids = np.array(ids)
                    off = np.where(self.mask[ids], self.off[ids], np.minimum(self.raw[ids], self.off[first]))
                    line = self.line
                    out.append({"xy": line.xy[ids] - line.right[ids] * off[:, None], "z": line.z[ids] - off * line.bank[ids],
                                "width": TAIL_WIDTH, "unpaved": False, "class": "carriageway"})
        return out

    # ------------------------------------------------------------------ for road.py and terrain.py
    def open_runs(self):
        """Stretches with both carriageways under the sky, first and last sample."""
        return runs(self.mask & ~self.line.tunnel & ~self.line.high)

    def areas(self):
        """Paved outline left of our asphalt: median, other carriageway and its rim."""
        out = []
        for a, b in self.open_runs():
            if b == a:
                continue
            i = np.arange(a, b + 1)
            inner = self.line.at(i, -(self.half[i] - 0.05))[:, :2]
            outer = self.line.at(i, -(self.off[i] + OTHER_HALF + RIM))[:, :2]
            out.append(tunnels.outline(self.line, a, b, inner, outer))
        return out

    def height(self, s, lat):
        """Height of the built ground at lat < -half, in the cross section at s."""
        line = self.line
        at = lambda v: np.interp(s, line.s, v)
        u, off, half = -np.asarray(lat, float), at(self.off), at(self.half)
        ours = at(line.z) - half * at(line.bank)
        z2, bank = at(self.z), at(self.bank)
        inner = z2 + OTHER_HALF * bank
        gap = off - OTHER_HALF - half
        t = np.clip((u - half) / np.maximum(gap, 0.1), 0, 1)
        return np.where(u <= half, at(line.z) - u * at(line.bank),
                        np.where(t < 1, ours * (1 - t) + inner * t, z2 + (off - u) * bank))

    def build(self, m, dgm):
        for part in self.parts:
            n = len(part)
            i = np.arange(n)
            ids = i + part.first
            race, s, off, half = self.line, part.s, self.off[ids], self.half[ids]
            out = ~part.tunnel[:-1] & ~part.tunnel[1:]
            for lo, hi in ((-OTHER_HALF, 0.0), (0.0, OTHER_HALF)):  # (the road shader needs the middle as an edge)
                ribbon(m, s, part.at(i, lo), part.at(i, hi), "road", ASPHALT, lo, hi, (MARK, STYLE))
            # outer rim
            for lo, hi, col, drop in ((RIM * 0.55, 0.0, GRAVEL, 0.0), (RIM, RIM * 0.55, GRASS, -0.006)):
                ribbon(m, s, part.at(i, -OTHER_HALF - lo, -0.006), part.at(i, -OTHER_HALF - hi, drop), "ground", col,
                       -OTHER_HALF - lo, -OTHER_HALF - hi, keep=out)
            ribbon(m, s, part.at(i, -OTHER_HALF - RIM - 0.6, -0.2), part.at(i, -OTHER_HALF - RIM, -0.006), "ground", GRASS,
                   0.0, 0.6, keep=out)
            # median: concrete when narrow or on a bridge, else gravel, grass, gravel
            inner, outer = part.at(i, OTHER_HALF), race.at(ids, -half)
            gap = (off - OTHER_HALF - half)[:, None]
            narrow = ((gap[:-1, 0] < 2.2) | part.bridge[:-1]) & out
            ribbon(m, s, inner, outer, "concrete", CONCRETE * 0.8, 0.0, gap[:, 0], keep=narrow)
            edge = np.minimum(0.7 / np.maximum(gap, 0.1), 0.3)
            a, b = inner * (1 - edge) + outer * edge, inner * edge + outer * (1 - edge)
            for p, q, col in ((inner, a, GRAVEL), (a, b, GRASS), (b, outer, GRAVEL)):
                ribbon(m, s, p, q, "ground", col, 0.0, 1.0, keep=out & ~narrow)

    def bridges(self, surf, dgm):
        """One deck from the outer rim of the other carriageway to ours, with piers under both."""
        from .road import chunk_of
        m, line, count = surf.m, self.line, 0
        for a, b in runs(line.bridge & self.mask):
            count += 1
            lo = lambda k: np.array([*(line.xy[k] - line.right[k] * (self.off[k] + OTHER_HALF + RIM + 0.25)),
                                     self.z[k] - (OTHER_HALF + RIM) * self.bank[k]])
            hi = lambda k: line.at(k, surf.edge[k] + surf.more[k] + 0.25)
            b = min(b, len(line) - 2)
            for k in range(a, b + 1):
                c = chunk_of(line.s[k])
                v0, v1 = line.s[k], line.s[k + 1] if k + 1 < len(line) else line.s[k]
                j = k + 1
                up = np.array([0, 0, 0.14])
                for side, P in ((-1, lo), (1, hi)):
                    p0, p1 = P(k) + up, P(j) + up
                    out = np.array([*(line.right[k] * side), 0.0])
                    uv = [(v0, 0), (v0, 1.5), (v1, 1.5), (v1, 0)]
                    m.quad(c, "road", "concrete", [p0, p0 - (0, 0, 1.5), p1 - (0, 0, 1.5), p1], out, uv, (0, 0), CONCRETE)
                    inner = [p0 - out * 0.4, p0, p1, p1 - out * 0.4]
                    m.quad(c, "road", "concrete", inner, (0, 0, 1), uv, (0, 0), CONCRETE)
                    for h, r in ((1.15, 0.05), (0.65, 0.03)):
                        q0, q1 = p0 - out * 0.12 + (0, 0, h), p1 - out * 0.12 + (0, 0, h)
                        m.box(c, "props", "metal", (q0 + q1) / 2, (q1 - q0) / 2, np.array([*(line.right[k] * r), 0]),
                              (0, 0, r), (0, h), METAL, skip=("+x", "-x"))
                    m.box(c, "props", "metal", p0 - out * 0.12 + (0, 0, 0.55), (0.035, 0, 0), (0, 0.035, 0), (0, 0, 0.55),
                          (0, 0.6), METAL, skip=("-z",))
                down = np.array([0, 0, 1.36])
                under = [lo(k) - down, hi(k) - down, hi(j) - down, lo(j) - down]
                m.quad(c, "road", "concrete", under, (0, 0, -1), [(0, v0), (18, v0), (18, v1), (0, v1)], (0, 0), CONCRETE * 0.6)
                if (k - a) % int(36 / STEP) == int(18 / STEP) and b - k > int(8 / STEP):
                    for centre, top in ((line.xy[k], line.z[k]), (line.xy[k] - line.right[k] * self.off[k], self.z[k])):
                        ground = float(dgm(centre[0], centre[1]))
                        if top - 1.3 - ground > 1.2:
                            h = (top - 1.3 - ground) / 2 + 0.4
                            m.box(c, "road", "concrete", (*centre, top - 1.3 - h + 0.1), np.array([*(line.right[k] * 2.6), 0]),
                                  np.array([*(line.dir[k] * 0.8), 0]), (0, 0, h), (0, 0), CONCRETE * 0.85)
            for k, sign in ((a, -1), (b + 1, 1)):  # abutments
                p, q = lo(k) - (0, 0, 1.3), hi(k) - (0, 0, 1.3)
                ground = min(float(dgm(p[0], p[1])), float(dgm(q[0], q[1])), p[2], q[2]) - 0.5
                m.quad(chunk_of(line.s[k]), "road", "concrete", [(p[0], p[1], ground), (q[0], q[1], ground), q, p],
                       np.array([*(-line.dir[k] * sign), 0]), [(0, 0), (20, 0), (20, 4), (0, 4)], (0, 0), CONCRETE * 0.75)
        return count

    def furnish(self, sc):
        """Guard rails: a double one in the median, one on each outer side. No village things here."""
        from .scenery import heading_yaw
        line, surf = self.line, sc.surf
        pts = np.array([(it[1], it[2]) for it in sc.items])
        i, s, lat = line.project(pts)
        reach = surf.edge[i] + surf.more[i]
        plants = np.array([it[0] in ("tree_broad", "tree_conifer", "bush", "hedge", "grass") for it in sc.items])
        # the surface model shows the deck of a bridge, not trees, and nothing grows through it
        deck = line.bridge[i] & self.mask[i] & plants & (lat > -(self.off[i] + OTHER_HALF + 9.0)) & (lat < reach + 7.0)
        village = {"lamp", "bin", "fence", "hedge", "traffic_light", "power_pole", "guard_rail", "delineator"}
        beside = self.mask[i] & (lat > -(self.off[i] + OTHER_HALF + RIM + 1.5)) & (lat < reach + 3.0)
        on_lane = self.mask[i] & (lat > 0) & (lat < reach) & (surf.more[i] > 0)
        sc.items = [it for it, b, d in zip(sc.items, beside, deck | on_lane)
                    if not d and not (b and (it[0] in village or (it[0] == "sign_town" or it[0] == "sign_town_end")))]
        gone = self.mask & ~line.tunnel
        for at in np.arange(2.0, line.s[-1] - 2, 4.0):
            k = int(np.clip(np.searchsorted(line.s, at), 0, len(line) - 1))
            if not gone[k] or not gone[min(k + 1, len(line) - 1)] or not gone[max(k - 1, 0)]:
                continue
            gap = self.off[k] - OTHER_HALF - self.half[k]
            post = self.half[k] + min(0.72, gap / 2 - 0.16)
            outer = [line.at(j, surf.barrier[j] + surf.more[j] + 0.12) for j in (k - 1, k, k + 1)]
            rails = [(line.at(k, -post), -1)]
            way = outer[2] - outer[0]  # along the edge, also where a lane begins
            sc.add("guard_rail", *outer[1][:2], heading_yaw(way[:2] / np.linalg.norm(way[:2])), z=outer[1][2])
            other = self.other(k)
            if other is not None:
                part, j = other
                rails.append((part.at(j, OTHER_HALF + min(0.72, gap / 2 - 0.16)), 1))
                if part.bridge[j] or part.z[j] - float(sc.ground(*part.at(j, -OTHER_HALF - 9.0)[:2])) > 1.5:
                    rails.append((part.at(j, -OTHER_HALF - 0.72), -1))
            for p, side in rails:
                sc.add("guard_rail", p[0], p[1], heading_yaw(side * line.dir[k]), z=p[2])
        for at in np.arange(25.0, line.s[-1], 50.0):
            k = int(np.clip(np.searchsorted(line.s, at), 0, len(line) - 1))
            if gone[k] and not line.bridge[k]:
                p = line.at(k, surf.edge[k] + surf.more[k] + 0.25)
                sc.add("delineator", p[0], p[1], heading_yaw(line.dir[k]), z=p[2])

    def other(self, k):
        for part in self.parts:
            if part.first <= k <= part.last:
                return part, k - part.first
        return None
