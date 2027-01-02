"""Road signs by rule from detections: only what stands beside this road and faces it, one post
per object, only faces that exist, town and direction signs only with real names."""
import math

import numpy as np

REACH = 12.0     # detections farther from the centre line belong to something else
MOVE = 3.6       # a post is never shifted further than this to clear the corridor
SAME_M = 30.0    # repeated detections of one sign
POST_M = 4.0     # signs this close share a post
WINDOW_M, PER_WINDOW = 50.0, 4
# faces the kit can draw, most important first (also the order on a shared post)
FACES = ["regulatory--stop", "regulatory--yield", "regulatory--priority-road", "regulatory--maximum-speed-limit-30",
         "regulatory--maximum-speed-limit-50", "regulatory--maximum-speed-limit-70", "regulatory--no-overtaking--",
         "regulatory--end-of-no-overtaking", "warning--traffic-signals", "warning--pedestrians-crossing",
         "warning--crossroads", "warning--curve-", "warning--double-curve", "regulatory--keep-right",
         "regulatory--no-entry", "regulatory--no-parking", "regulatory--shared-path-pedestrians-and-bicycles",
         "information--bus-stop", "information--parking"]


def face_rank(value):
    v = value + ("" if value.endswith("--") else "--")
    for k, prefix in enumerate(FACES):
        if v.startswith(prefix) and "end-of-maximum" not in v and "heavy" not in v:
            return k
    return None


def fits(taken, s):
    """May another post stand at distance s without more than PER_WINDOW in any WINDOW_M?"""
    near = sorted([o for o in taken if abs(o - s) < WINDOW_M] + [s])
    return all(sum(1 for x in near if a <= x < a + WINDOW_M) <= PER_WINDOW for a in near)


def posts(line, surf, items, start_s):
    """[(s, side, e, n, direction, values)] from the measured sign detections."""
    found = []
    mouths = line.s[:-1][~(surf.keep[-1] & surf.keep[1])]
    usable = [f for f in items if face_rank(str(f.get("value", ""))) is not None]
    if not usable:
        return []
    pts = np.array([(f["e"], f["n"]) for f in usable])
    i, s, lat = line.project(pts)
    for f, k, ss, off in zip(usable, i, s, lat):
        if abs(off) > REACH or not 0 < ss < line.s[-1] or line.bridge[k] or start_s - 60 < ss < start_s + 20:
            continue
        side = 1.0 if off >= 0 else -1.0
        need = surf.barrier[k] + 0.6
        if need - abs(off) > MOVE:
            continue
        if f.get("heading") is not None:
            h = math.radians(f["heading"])
            drive = -np.array([math.sin(h), math.cos(h)])  # the face looks at the driver
            if abs(float(drive @ line.dir[k])) < 0.6:
                continue  # it addresses a side road or a car park
        else:
            if len(mouths) and np.abs(mouths - ss).min() < 25:
                continue
            drive = line.dir[k] * side
        forward = 1 if drive @ line.dir[k] > 0 else -1
        p = line.at(k, side * max(abs(off), need))[:2]
        found.append({"s": float(ss), "side": side, "forward": forward, "p": p, "value": str(f["value"])})
    found.sort(key=lambda q: q["s"])
    merged = []
    for q in found:  # one sign, detected again and again
        if not any(o["value"] == q["value"] and o["side"] == q["side"] and o["forward"] == q["forward"]
                   and q["s"] - o["s"] < SAME_M for o in merged):
            merged.append(q)
    out = []
    for q in merged:
        post = next((o for o in out if o["side"] == q["side"] and o["forward"] == q["forward"]
                     and abs(q["s"] - o["s"]) < POST_M), None)
        if post is None:
            out.append(dict(q, values=[q["value"]]))
        elif len(post["values"]) < 3:
            post["values"].append(q["value"])
    # never a forest of posts: keep the most important ones in any 50 m
    kept = []
    for q in sorted(out, key=lambda q: min(face_rank(v) for v in q["values"])):
        if fits([o["s"] for o in kept], q["s"]):
            kept.append(q)
    for q in kept:
        q["values"].sort(key=face_rank)
    return sorted(kept, key=lambda q: q["s"])


class Towns:
    """Localities of open data, and how far along the route their centres lie."""

    def __init__(self, places, lines, goals=None):
        """places: [(name, e, n)]; lines: centre lines of the sections in driving order."""
        from scipy.spatial import cKDTree
        pts = np.concatenate(lines)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
        tree = cKDTree(pts)
        self.places = places
        self.route = tree, s
        self.along = []
        # direction signs name only the goals (towns and villages), if they are known
        for name, e, n in (places if goals is None else goals):
            d, i = tree.query((e, n))
            if d < 1500:
                self.along.append((float(s[i]), name))
        self.along.sort()

    def name_at(self, p):
        return min(self.places, key=lambda q: math.hypot(q[1] - p[0], q[2] - p[1]))[0] if self.places else ""

    def ahead(self, p, forward, count=2):
        """['Name km', ...] for the places further along the route in this direction."""
        tree, s = self.route
        _, i = tree.query(p)
        here = s[i]
        rest = [(abs(at - here), n) for at, n in self.along if (at - here) * forward > 700]
        return ["%s %d" % (n, max(1, round(d / 1000))) for d, n in sorted(rest)[:count]]

def toward(places, p, direction, spread=45.0):
    """'Name km' of the nearest of the places that lies that way, 2 to 30 km off: for the arm of a
    junction the route does not take."""
    best = None
    for name, e, n in places:
        dx, dy = e - p[0], n - p[1]
        d = math.hypot(dx, dy)
        if 2000 < d < 30000 and (dx * direction[0] + dy * direction[1]) / d > math.cos(math.radians(spread)):
            if best is None or d < best[0]:
                best = (d, name)
    return "%s %d" % (best[1], round(best[0] / 1000)) if best else ""
