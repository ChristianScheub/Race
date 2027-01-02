"""Where the route changes onto another road: it turns sharply at the network node, as on the real
road, instead of following a slip lane or being smoothed into a long bend.

A corner is a node next to the route where three or more roads meet, the route's straight approaches
before and after cross there at a clear angle, and a road of the node goes on straight opposite to
where the route leaves (the through road of a T)."""
import heapq
import math

import numpy as np

import geodata
from . import line as L

CLASSES = ("primary", "secondary", "tertiary")
RADIUS = 16.0


def _along(line):
    return np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])


def _at(line, s, x):
    return np.array([np.interp(x, s, line[:, 0]), np.interp(x, s, line[:, 1])])


def _unit(v):
    return v / (np.linalg.norm(v) + 1e-9)


def find(raw, segs):
    """(raw route with the slip lanes replaced by the way through the node, [corner])."""
    nodes, key = {}, lambda q: (round(float(q[0])), round(float(q[1])))
    for seg in segs:
        if seg["subtype"] != "road" or seg["class"] not in CLASSES:
            continue
        x, y = geodata.utm32([p[1] for p in seg["pts"]], [p[0] for p in seg["pts"]])
        p = np.stack([x, y], 1)
        for i in range(len(p)):
            node = nodes.setdefault(key(p[i]), {"p": p[i], "next": set(), "arms": []})
            for j in (i - 1, i + 1):
                if 0 <= j < len(p):
                    node["next"].add(key(p[j]))
                    k = j
                    while 0 < k < len(p) - 1 and np.linalg.norm(p[k] - p[i]) < 15:
                        k += 1 if j > i else -1
                    node["arms"].append(_unit(p[k] - p[i]))
    from scipy.spatial import cKDTree
    s = _along(raw)
    dense_s = np.arange(0, s[-1], 1.0)
    dense = np.stack([np.interp(dense_s, s, raw[:, i]) for i in (0, 1)], 1)
    tree = cKDTree(dense)
    found = []
    for start, node in nodes.items():
        if len(node["arms"]) < 3:
            continue
        d, i = tree.query(node["p"])
        if d > 30 or not 150 < dense_s[i] < s[-1] - 150:
            continue
        on = d < 2.0
        # a node on the route: the route is the way through it. Otherwise the shortest ways back onto it
        best, prev, heap, ends = {start: 0.0}, {}, [(0.0, start)], []
        while heap and not on:
            far, here = heapq.heappop(heap)
            off, j = tree.query(nodes[here]["p"])
            if off < 2.0 and here != start:
                ends.append((dense_s[j], here))
                continue
            for nxt in nodes[here]["next"]:
                step = far + float(np.linalg.norm(nodes[nxt]["p"] - nodes[here]["p"]))
                if step < 90 and step < best.get(nxt, 1e9):
                    best[nxt], prev[nxt] = step, here
                    heapq.heappush(heap, (step, nxt))
        if on:
            here = float(dense_s[i])
            sa, sb = here - 40.0, here + 40.0
        else:
            if len(ends) < 2:
                continue
            ends.sort()
            (sa, first), (sb, last) = ends[0], ends[-1]
            if sb - sa < 15 or sb - sa > 200:
                continue

        def way(end):
            out = [end]
            while out[-1] != start:
                out.append(prev[out[-1]])
            return [nodes[k]["p"] for k in out]

        if on:
            own = lambda x, y: np.stack([np.interp(np.arange(x, y, 4.0), s, raw[:, c]) for c in (0, 1)], 1)
            before = np.concatenate([own(sa, here), [node["p"]]])
            after = np.concatenate([[node["p"]], own(here + 4.0, sb)])
            u = _unit(node["p"] - _at(raw, s, here - 12))
        else:
            before, after = np.array(way(first)), np.array(way(last)[::-1])  # route to node, node to route
            u = _unit(before[-1] - _at(before, _along(before), max(_along(before)[-1] - 42, 0)))
        v_from = _at(raw, s, sb + 30)
        v = _unit(v_from - node["p"])
        turn = math.atan2(u[0] * v[1] - u[1] * v[0], float(u @ v))
        if not math.radians(40) < abs(turn) < math.radians(135):
            continue
        # the route itself has to change its heading there, the same way: otherwise it only passes a junction
        h0 = _unit(_at(raw, s, sa - 20) - _at(raw, s, sa - 80))
        h1 = _unit(_at(raw, s, sb + 80) - _at(raw, s, sb + 20))
        bend = math.atan2(h0[0] * h1[1] - h0[1] * h1[0], float(h0 @ h1))
        if bend * turn < 0 or abs(bend) < math.radians(25):
            continue
        if not any(float(arm @ -v) > math.cos(math.radians(30)) for arm in node["arms"]):
            continue  # no road goes on the other way: a bend, not a T
        found.append({"sa": float(sa), "sb": float(sb), "path": before.tolist() + after.tolist()[1:],
                      "node": node["p"], "u": u, "v": v, "turn": turn, "on": on,
                      "length": 0.0 if on else best[first] + best[last]})
    found.sort(key=lambda f: (not f["on"], f["length"]))
    out = []
    for f in found:
        if all(abs(f["sa"] - o["sa"]) > 200 for o in out):
            out.append(f)
    for f in sorted(out, key=lambda f: -f["sa"]):  # from the end, so that distances stay valid
        if f["on"]:
            continue
        s = _along(raw)
        a, b = int(np.searchsorted(s, f["sa"])), int(np.searchsorted(s, f["sb"]))
        raw = np.concatenate([raw[:a], np.array(f["path"]), raw[b:]])
    return raw, out


def splice(line, corner, raw, radius=RADIUS):
    """The line following the data up to the node, as the road does, with one arc of about `radius`
    from one approach onto the other."""
    raw_s = _along(raw)
    dense_s = np.arange(0, raw_s[-1], 1.0)
    dense = np.stack([np.interp(dense_s, raw_s, raw[:, i]) for i in (0, 1)], 1)
    n = int(np.argmin(np.linalg.norm(dense - corner["node"], axis=1)))
    own_s = _along(line)
    own_dense_s = np.arange(0, own_s[-1], 1.0)
    own = np.stack([np.interp(own_dense_s, own_s, line[:, i]) for i in (0, 1)], 1)
    nearest = lambda q: int(np.argmin(np.linalg.norm(own - q, axis=1)))
    t = int(round(radius * math.tan(abs(corner["turn"]) / 2)))

    def blend(j):
        """From the smoothed line (100 m out) onto the data (50 m out and closer)."""
        w = min(max((100.0 - abs(j - n)) / 50.0, 0.0), 1.0)
        w = w * w * (3 - 2 * w)
        base = own[nearest(dense[j])]
        return base + (dense[j] - base) * w

    before = np.array([blend(j) for j in range(n - 100, n - t + 1)])
    after = np.array([blend(j) for j in range(n + t, n + 101)])
    # the data's vertices are rounded off; the ends of the arc keep their place and direction
    keep = lambda m: np.where(np.arange(m) > m - 5, 200.0, 1.0)
    before = L.smooth(before, keep(len(before)), 25.0)
    after = L.smooth(after, keep(len(after))[::-1], 25.0)
    p0, p3 = before[-1], after[0]
    u, v = _unit(dense[n - t] - dense[n - t - 2]), _unit(dense[n + t + 2] - dense[n + t])
    turn = math.acos(float(np.clip(u @ v, -1, 1)))
    handle = 4.0 / 3.0 * math.tan(turn / 4) * np.linalg.norm(p3 - p0) / (2 * math.sin(turn / 2))
    k = np.linspace(0, 1, 40)[:, None]
    arc = ((1 - k) ** 3 * p0 + 3 * (1 - k) ** 2 * k * (p0 + u * handle)
           + 3 * (1 - k) * k ** 2 * (p3 - v * handle) + k ** 3 * p3)
    a, b = nearest(dense[n - 100]), nearest(dense[n + 100])
    return np.concatenate([own[:a], before[:-1], arc, after[1:], own[b + 1:]])
