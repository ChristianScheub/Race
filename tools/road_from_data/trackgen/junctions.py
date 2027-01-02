"""What makes a junction readable: kerbed splitter islands where the road network encloses a small
triangle, and yield lines across the mouths of side roads. All from the shape of the network."""
import math

import numpy as np
import shapely
from shapely.geometry import Point, LineString, Polygon
from shapely.ops import unary_union
from scipy.spatial import cKDTree

import geodata
from buildings import ears
from .mesh import linear
from .road import ASPHALT, HALF, KERB_COL, MARK, chunk_of

REAL_WIDTH = {"primary": 7.5, "secondary": 7.0, "tertiary": 6.5, "unclassified": 5.5, "residential": 5.5}
PAINT = linear([225, 225, 218])
ISLAND_TOP = linear([150, 146, 138])


def islands(m, line, surf, segs):
    """Holes of the real network next to the race road become raised islands. Returns their polygons."""
    parts = []
    near = LineString(line.xy).buffer(60.0)
    shapely.prepare(near)
    for s in segs:
        if s["subtype"] != "road" or s["class"] not in REAL_WIDTH:
            continue
        x, y = geodata.utm32([p[1] for p in s["pts"]], [p[0] for p in s["pts"]])
        ls = LineString(np.stack([x, y], 1))
        if near.intersects(ls):
            parts.append(ls.buffer(REAL_WIDTH[s["class"]] / 2, quad_segs=3))
    network = unary_union(parts)
    race = LineString(line.xy)
    keep_clear = race.buffer(HALF + 0.35, quad_segs=4)
    out = []
    for g in getattr(network, "geoms", [network]):
        for ring in g.interiors:
            hole = Polygon(ring)
            if not 20 < hole.area < 1500 or race.distance(hole) > 15:
                continue
            rest = hole.difference(keep_clear).simplify(0.4)
            for piece in getattr(rest, "geoms", [rest]):
                if piece.geom_type == "Polygon" and piece.area > 8:
                    _island(m, line, surf, piece)
                    out.append(piece)
    return out


def _island(m, line, surf, poly):
    ring = np.array(poly.exterior.coords)[:-1]
    z = surf.height(ring) + 0.16
    _, s, _ = line.project(np.array(poly.centroid.coords))
    chunk = chunk_of(min(max(float(s[0]), 0), line.s[-1]))
    for tri in ears(ring - ring[0]):
        t = list(tri)
        pts = np.column_stack([ring[t], z[t]])
        m.add(chunk, "road", "concrete", pts[None], (0, 0, 1), (ring[t] - ring[0])[None], (0, 0), ISLAND_TOP)
    centre = ring.mean(0)
    for i in range(len(ring)):
        j = (i + 1) % len(ring)
        a, b = ring[i], ring[j]
        d = b - a
        length = math.hypot(*d)
        if length < 0.05:
            continue
        n = np.array([d[1], -d[0]]) / length
        if np.dot(n, (a + b) / 2 - centre) < 0:
            n = -n
        quad = [(*a, z[i] - 0.22), (*b, z[j] - 0.22), (*b, z[j]), (*a, z[i])]
        m.quad(chunk, "road", "kerb", quad, (*n, 0), [(0, 0), (length, 0), (length, 0.22), (0, 0.22)], (0, 0), KERB_COL)


def yield_lines(m, line, surf):
    """A broken white line across each side road where it reaches the race road."""
    count = 0
    for side in surf.net.sides:
        if side["unpaved"] or side["class"] in ("service", "pedestrian", "forecourt"):
            continue
        xy = side["xy"]
        i, s, lat = line.project(xy)
        off = np.abs(lat) - (surf.edge[i] + 0.8)
        for k in range(len(xy) - 1):
            # the step where the side road comes within reach of the race road, from either end
            if (off[k] > 0) == (off[k + 1] > 0) or not 5 < s[k] < line.s[-1] - 5 or abs(lat[k]) > 25:
                continue
            f = off[k] / (off[k] - off[k + 1])
            p = xy[k] + (xy[k + 1] - xy[k]) * f
            towards = (xy[k + 1] - xy[k]) if off[k] > 0 else (xy[k] - xy[k + 1])
            towards = towards / (np.linalg.norm(towards) + 1e-9)
            right = np.array([towards[1], -towards[0]])
            half = side["width"] / 2 - 0.3
            z = float(surf.height(p[None])[0]) + 0.015
            chunk = chunk_of(min(max(float(s[k]), 0), line.s[-1]))
            # on the lane that drives towards the junction (to its right)
            for at in np.arange(0.15, half, 0.75):
                c = p + right * at
                q = [c, c + right * 0.5, c + right * 0.5 + towards * 0.3, c + towards * 0.3]
                j, _, beside = line.project(np.array(q))
                if (np.abs(beside) < surf.edge[j] + 0.3).any():
                    continue  # paint of the side road never reaches into the race road
                m.quad(chunk, "road", "concrete", [(*v, z) for v in q], (0, 0, 1),
                       [(0, 0), (0.5, 0), (0.5, 0.3), (0, 0.3)], (0, 0), PAINT)
            count += 1
    return count


def _paint(m, surf, line, points, direction, length, width):
    """One painted bar, its long side along `direction`."""
    across = np.array([direction[1], -direction[0]]) * width / 2
    for p in points:
        q = [p - across, p + across, p + across + direction * length, p - across + direction * length]
        z = surf.height(np.array(q)) + 0.014
        _, s, _ = line.project(p[None])
        m.quad(chunk_of(min(max(float(s[0]), 0), line.s[-1])), "road", "concrete",
               [(*v, h) for v, h in zip(q, z)], (0, 0, 1), [(0, 0), (width, 0), (width, length), (0, length)], (0, 0), PAINT)


def corner_layout(line, corner):
    """Directions and places of a sharp corner on the finished line."""
    node, u, v = corner["node"], corner["u"], corner["v"]
    k = int(np.argmin(np.linalg.norm(line.xy - node, axis=1)))
    near = -u - v * float(-u @ v)  # across the through road, towards the side we come from
    near = near / np.linalg.norm(near)
    return {"k": k, "s": float(line.s[k]), "node": node, "u": u, "v": v, "near": near,
            "outer": 1 if corner["turn"] > 0 else -1, "turn": corner["turn"]}


def open_slip(line, net, lay):
    """The slip lane beside a corner is one lane wide and bows out, so that an island fits between it and
    our road (which is wider than the real approach and would swallow the real triangle)."""
    for side in net.sides:
        xy = side["xy"]
        if side["class"] not in ("primary", "secondary") or np.linalg.norm(xy - lay["node"], axis=1).min() > 30:
            continue
        i, _, lat = line.project(xy)
        d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))])
        off = np.abs(lat)
        if not (25 < d[-1] < 75 and off[0] < 13 and off[-1] < 13 and off.max() > 7):
            continue
        t = np.linspace(0, d[-1], max(int(d[-1] / 2.0), 8))
        pts = np.stack([np.interp(t, d, xy[:, 0]), np.interp(t, d, xy[:, 1])], 1)
        k = int(np.argmax(off))
        i_k, _, lat_k = line.project(xy[k])
        away = line.right[i_k[0]] * np.sign(lat_k[0])
        side["xy"] = pts + away * (np.clip(15.0 - off.max(), 0, 7) * np.sin(math.pi * t / d[-1]))[:, None]
        side["width"] = 5.0
        side["z"] = np.interp(t, d, side["z"])
        net.tree_pts = np.concatenate([x["xy"] for x in net.sides])
        net.tree_z = np.concatenate([x["z"] for x in net.sides])
        net.tree = cKDTree(net.tree_pts)


def wedges(m, line, surf, lay):
    """The ground enclosed between our road and a slip lane at a corner becomes a kerbed island."""
    node = lay["node"]
    close = [LineString(side["xy"]).buffer(side["width"] / 2, quad_segs=3) for side in surf.net.sides
             if not side["unpaved"] and side["class"] not in ("pedestrian", "forecourt")
             and LineString(side["xy"]).distance(Point(node)) < 30]
    a, b = (int(np.clip(np.searchsorted(line.s, lay["s"] + d), 0, len(line) - 1)) for d in (-80.0, 80.0))
    network = unary_union(close + [LineString(line.xy[a:b + 1]).buffer(6.6, quad_segs=4)])
    out = []
    for g in getattr(network, "geoms", [network]):
        for ring in g.interiors:
            hole = Polygon(ring).buffer(-0.4).simplify(0.4)
            if hole.geom_type == "Polygon" and 30 < hole.area < 900 and hole.distance(Point(node)) < 35:
                _island(m, line, surf, hole)
                out.append(hole)
    return out


def _fillets(m, line, surf, lay):
    """Asphalt in the inner corners between our road and the crossing road, with a rounded edge."""
    node, v = lay["node"], lay["v"]
    a, b = (int(np.clip(np.searchsorted(line.s, lay["s"] + d), 0, len(line) - 1)) for d in (-45.0, 45.0))
    ours = LineString(line.xy[a:b + 1]).buffer(HALF, cap_style="flat")
    arm = LineString([node, node - v * 35.0]).buffer(HALF, cap_style="flat")
    both = ours.union(arm)
    gaps = both.buffer(9.0, quad_segs=8).buffer(-9.0, quad_segs=8).difference(both.buffer(-0.15))
    gaps = gaps.intersection(Point(node).buffer(24.0))
    for g in getattr(gaps, "geoms", [gaps]):
        if g.geom_type != "Polygon" or g.area < 2.0:
            continue
        for x in np.arange(g.bounds[0], g.bounds[2], 3.0):
            for y in np.arange(g.bounds[1], g.bounds[3], 3.0):
                cell = g.intersection(shapely.box(x, y, x + 3.0, y + 3.0))
                for piece in getattr(cell, "geoms", [cell]):
                    if piece.geom_type != "Polygon" or piece.area < 0.05:
                        continue
                    ring = np.array(shapely.geometry.polygon.orient(piece).exterior.coords)[:-1]
                    z = surf.height(ring) + 0.009
                    _, s, _ = line.project(np.array(piece.centroid.coords))
                    for tri in ears(ring - ring[0]):
                        t = list(tri)
                        m.add(chunk_of(min(max(float(s[0]), 0), line.s[-1])), "road", "road",
                              np.column_stack([ring[t], z[t]])[None], (0, 0, 1), np.stack(
                                  [np.full(3, 1.8), (ring[t] - node) @ v], 1)[None], (30.0, 2.0), ASPHALT)


def through_road(m, line, surf, lay):
    """Inside the junction the crossing road has the say: its lines run over the node (broken across
    our mouth), the inner corners are paved round. Also the barrier's way around the arm we do not drive."""
    node, v, near = lay["node"], lay["v"], lay["near"]
    _paint(m, surf, line, [node + v * t for t in np.arange(-9.0, 12.0, 6.0)], v, 3.0, 0.14)
    edge = MARK - 0.27
    _paint(m, surf, line, [node - near * edge + v * t for t in np.arange(-9.0, 14.0, 2.0)], v, 2.02, 0.12)
    for t in np.arange(-9.0, 14.0, 1.0):
        p = node + near * edge + v * t
        i, _, lat = line.project(p[None])
        ours = abs(lat[0]) < surf.half[i[0]] - 0.4
        if not ours or int(round(t)) % 2 == 0:
            _paint(m, surf, line, [p], v, 0.5 if ours else 1.02, 0.12)
    _fillets(m, line, surf, lay)
    outer, u = lay["outer"], lay["u"]
    back = -v  # along the arm we do not take
    left = np.array([-u[1], u[0]]) * (-outer)
    a0 = node + left * 6.4
    det = u[0] * -back[1] + back[0] * u[1]
    rhs = node + near * 6.2 - a0
    x = (rhs[0] * -back[1] + back[0] * rhs[1]) / det if abs(det) > 0.2 else -20.0
    wedge = a0 + u * float(np.clip(x, -40, 0))
    pts = [wedge, node + back * 18 + near * 6.2, node + back * 18 - near * 6.2]
    z = surf.height(np.array(pts))
    first, last = (int(np.clip(np.searchsorted(line.s, lay["s"] + d), 0, len(line) - 1)) for d in (-34.0, 30.0))
    first, last = first // 3 * 3, last // 3 * 3
    path = [line.at(first, outer * surf.barrier[first])[:2], *pts, line.at(last, outer * surf.barrier[last])[:2]]
    walk = np.concatenate([a + (b - a) * np.linspace(0, 1, 40)[:, None] for a, b in zip(path, path[1:])])
    j, _, lat = line.project(walk)
    if (np.abs(lat) < surf.barrier[j] - 0.5).any():
        return  # it would cross our road: leave the wall where it is
    surf.openings.append((outer, first, last, [np.array([*p, h]) for p, h in zip(pts, z)]))
