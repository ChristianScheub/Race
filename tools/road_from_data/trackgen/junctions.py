"""What makes a junction readable: kerbed splitter islands where the road network encloses a small
triangle, and yield lines across the mouths of side roads. All from the shape of the network."""
import math

import numpy as np
import shapely
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

import geodata
from buildings import ears
from .mesh import linear
from .road import HALF, KERB_COL, chunk_of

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
        if side["unpaved"] or side["class"] in ("service", "pedestrian"):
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
