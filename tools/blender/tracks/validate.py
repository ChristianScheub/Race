"""Checks the built tracks against the contract in docs/ARCHITEKTUR.md. Needs numpy only.

    python validate.py [track_id ...]
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from glb import Glb  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
TRACKS = {"harbor_night": "circuit", "alpine_pass": "sprint", "desert_loop": "circuit"}
VERGE = 2.8
MIN_RADIUS = 22.0
MAX_GRADE = 0.12
MAX_TRIANGLES = 1_000_000
MAX_BYTES = 60 * 1024 * 1024


def vertical_hits(tris, x, z):
    """Heights at which a vertical line through (x, z) crosses the triangles."""
    lo, hi = tris[:, :, [0, 2]].min(1), tris[:, :, [0, 2]].max(1)
    t = tris[(lo[:, 0] <= x + 1e-6) & (hi[:, 0] >= x - 1e-6) & (lo[:, 1] <= z + 1e-6) & (hi[:, 1] >= z - 1e-6)]
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    det = (b[:, 2] - c[:, 2]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 2] - c[:, 2])
    keep = np.abs(det) > 1e-9
    a, b, c, det = a[keep], b[keep], c[keep], det[keep]
    u = ((b[:, 2] - c[:, 2]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (z - c[:, 2])) / det
    v = ((c[:, 2] - a[:, 2]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (z - c[:, 2])) / det
    w = 1 - u - v
    inside = (u >= -1e-4) & (v >= -1e-4) & (w >= -1e-4)
    return (u * a[:, 1] + v * b[:, 1] + w * c[:, 1])[inside]


class Line:
    def __init__(self, points, closed):
        self.p = np.array(points, float)
        self.closed = closed
        q = np.vstack([self.p, self.p[:1]]) if closed else self.p
        self.a, self.b = q[:-1], q[1:]

    def project(self, pts):
        """Horizontal distance to the polyline and road height there, for each point."""
        pts = np.atleast_2d(pts)
        a, d = self.a[:, [0, 2]], (self.b - self.a)[:, [0, 2]]
        dist, height = np.empty(len(pts)), np.empty(len(pts))
        for s in range(0, len(pts), 2000):
            q = pts[s:s + 2000][:, None, [0, 2]]
            t = np.clip(((q - a) * d).sum(-1) / (d * d).sum(-1), 0, 1)
            e = np.linalg.norm(q - (a + d * t[..., None]), axis=-1)
            i = e.argmin(1)
            k = np.arange(len(i))
            dist[s:s + 2000] = e[k, i]
            height[s:s + 2000] = self.a[i, 1] + (self.b[i, 1] - self.a[i, 1]) * t[k, i]
        return dist, height


def samples(tris, spacing=0.8):
    """Points covering the triangles densely enough to find anything inside the road corridor."""
    edge = np.max(np.linalg.norm(tris - np.roll(tris, 1, axis=1), axis=2), axis=1)
    div = np.clip(np.ceil(edge / spacing), 1, 48).astype(int)
    out = []
    for n in np.unique(div):
        i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1))
        ok = i + j <= n
        u, v = i[ok] / n, j[ok] / n
        bary = np.stack([1 - u - v, u, v], 1)
        out.append(np.einsum("sk,tkc->tsc", bary, tris[div == n]).reshape(-1, 3))
    return np.concatenate(out)


def check(track_id):
    errors, info = [], {}

    def fail(message):
        errors.append(message)

    with open(os.path.join(ROOT, "data", "tracks", track_id + ".json"), encoding="utf-8") as f:
        data = json.load(f)
    for key in ("id", "name", "type", "model", "environment", "length_m", "road_width_m",
                "centerline", "checkpoints", "start_grid"):
        if key not in data:
            fail(f"missing key {key}")
    if errors:
        return errors, info
    closed = data["type"] == "circuit"
    if data["id"] != track_id or data["type"] != TRACKS[track_id]:
        fail("wrong id or type")
    if data["environment"] not in ("night", "day", "sunset"):
        fail("unknown environment")
    path = os.path.join(ROOT, data["model"].replace("res://", ""))
    if not os.path.exists(path):
        return errors + ["model file missing"], info

    line = Line(data["centerline"], closed)
    p, width = line.p, data["road_width_m"]
    half, barrier = width / 2, width / 2 + VERGE
    n = len(p)
    step = np.linalg.norm(line.b - line.a, axis=1)
    info["length"] = step.sum()
    if step.min() < 4.0 or step.max() > 6.0:
        fail(f"point spacing {step.min():.2f}..{step.max():.2f} m")
    grade = np.abs((line.b - line.a)[:, 1]) / step
    info["max_grade"] = grade.max()
    if grade.max() > MAX_GRADE:
        fail(f"grade {grade.max():.1%}")

    # curve radius from three points 10 m apart
    ids = np.arange(n) if closed else np.arange(2, n - 2)
    a, b, c = p[(ids - 2) % n][:, [0, 2]], p[ids][:, [0, 2]], p[(ids + 2) % n][:, [0, 2]]
    cross = np.abs((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0])
    sides = np.linalg.norm(b - a, axis=1) * np.linalg.norm(c - b, axis=1) * np.linalg.norm(c - a, axis=1)
    radius = sides / np.maximum(2 * cross, 1e-9)
    info["min_radius"] = radius.min()
    if radius.min() < MIN_RADIUS:
        fail(f"corner radius {radius.min():.1f} m")

    # no part of the track comes close to another part (both barrier corridors stay separate)
    arc = np.concatenate([[0], np.cumsum(step)])[:n]
    gap = np.abs(arc[:, None] - arc[None])
    if closed:
        gap = np.minimum(gap, step.sum() - gap)
    flat = np.linalg.norm(p[:, None, [0, 2]] - p[None, :, [0, 2]], axis=2)
    far = gap > np.pi * MIN_RADIUS * 2
    info["closest_pass"] = flat[far].min()
    if flat[far].min() < 2 * barrier + 2:
        fail(f"track overlaps itself: {flat[far].min():.1f} m between two parts")

    glb = Glb(path)
    nodes = glb.nodes()
    names = {name for name, _, _ in nodes}
    for required in ("Road-col", "Ground-col", "Barrier-colonly"):
        if required not in names:
            fail(f"node {required} missing")
    if errors:
        return errors, info
    local = {}

    def triangles(mesh):
        if mesh not in local:
            local[mesh] = glb.triangles(mesh)
        return local[mesh]

    def world(mesh, m):
        return triangles(mesh) @ m[:3, :3].T + m[:3, 3]

    by_name = {name: (mesh, m) for name, mesh, m in nodes}
    road = world(*by_name["Road-col"])
    mids = (line.a + line.b) / 2
    right = line.b - line.a
    right = np.stack([-right[:, 2], right[:, 0]], 1) / np.linalg.norm(right[:, [0, 2]], axis=1)[:, None]
    missing = 0
    for points, normals in ((line.a, right), (mids, right)):
        for q, r in zip(points, normals):
            for lateral in (0.0, -half + 0.4, half - 0.4):
                if lateral and points is line.a:
                    continue
                hits = vertical_hits(road, q[0] + r[0] * lateral, q[2] + r[1] * lateral)
                if not len(hits) or np.min(np.abs(hits - q[1])) > 0.15:
                    missing += 1
    if missing:
        fail(f"{missing} samples where the centreline or the road width is not on the road mesh")

    wall = world(*by_name["Barrier-colonly"])
    w = samples(wall, 2.0)
    if not closed:  # the two walls that shut the ends of a sprint are meant to cross the road
        for end, inner in ((p[0], p[1]), (p[-1], p[-2])):
            w = w[((w - end) @ (inner - end)) / np.linalg.norm(inner - end) > 0.5]
    d, _ = line.project(w)
    info["barrier_distance"] = d.min()
    if d.min() < half + 1.8:
        fail(f"barrier {d.min():.1f} m from the centreline")

    # both sides are closed: a level ray to the left and right of each point meets the barrier
    def ray_hits(origin, direction, reach):
        a_, e1, e2 = wall[:, 0], wall[:, 1] - wall[:, 0], wall[:, 2] - wall[:, 0]
        pv = np.cross(direction, e2)
        det = (e1 * pv).sum(1)
        ok = np.abs(det) > 1e-9
        inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
        tv = origin - a_
        u = (tv * pv).sum(1) * inv
        qv = np.cross(tv, e1)
        v = (qv @ direction) * inv
        t = (e2 * qv).sum(1) * inv
        return bool((ok & (u >= -1e-3) & (v >= -1e-3) & (u + v <= 1.002) & (t > 0) & (t < reach)).any())

    holes = 0
    for q, r in zip(mids, right):
        for side in (-1, 1):
            direction = np.array([r[0] * side, 0, r[1] * side])
            holes += not ray_hits(q + [0, 0.5, 0], direction, barrier + 4)
    if holes:
        fail(f"barrier has {holes} holes")

    # nothing solid or visible may stand inside the corridor between the barriers
    lo, hi = p.min(0) - 60, p.max(0) + 60
    blockers, total = {}, 0
    for name, mesh, m in nodes:
        tris = triangles(mesh)
        total += len(tris)
        if name in ("Road-col", "Barrier-colonly") or name.startswith("Roadvis"):
            continue
        centre = (tris.reshape(-1, 3).min(0) + tris.reshape(-1, 3).max(0)) / 2
        size = np.linalg.norm(tris.reshape(-1, 3) - centre, axis=1).max() * np.abs(m[:3, :3]).sum(0).max()
        at = m[:3, :3] @ centre + m[:3, 3]
        if np.any(at + size < lo) or np.any(at - size > hi):
            continue
        if name.startswith("Terrain") or (size < 60 and line.project(at)[0][0] > size + barrier):
            continue
        t = world(mesh, m)
        tlo, thi = t.min(1), t.max(1)
        # cheap rejection per triangle before sampling
        mid = (tlo + thi) / 2
        reach = np.linalg.norm(thi - tlo, axis=1) / 2
        d, _ = line.project(mid)
        t = t[d < barrier + reach]
        if not len(t):
            continue
        s = samples(t)
        d, h = line.project(s)
        inside = (d < barrier - 0.45) & (s[:, 1] > h + 0.1) & (s[:, 1] < h + 5.0)
        if inside.any():
            key = name.split("_")[0]
            blockers[key] = blockers.get(key, 0) + 1
    if blockers:
        fail(f"objects inside the road corridor: {blockers}")
    info["triangles"] = total
    info["nodes"] = len(nodes)
    info["meshes"] = len(glb.json["meshes"])
    info["materials"] = len(glb.json["materials"])
    info["megabytes"] = os.path.getsize(path) / 1024 / 1024
    if total > MAX_TRIANGLES:
        fail(f"{total} triangles")
    if os.path.getsize(path) > MAX_BYTES:
        fail("model file too large")

    cps = data["checkpoints"]
    if len(cps) < 3 or any(not 0 <= i < n for i in cps) or len(set(cps)) != len(cps):
        return errors + ["bad checkpoints"], info
    order = [(i - cps[0]) % n for i in cps] if closed else cps
    if order != sorted(order):
        fail("checkpoints not in driving order")

    grid = data["start_grid"]
    if len(grid) != 8:
        fail("start grid needs 8 places")
    positions = np.array([g["pos"] for g in grid], float)
    start = p[cps[0]]
    forward = p[(cps[0] + 1) % n] - start
    forward /= np.linalg.norm(forward)
    ahead = (positions - start) @ forward
    for k, g in enumerate(grid):
        pos = positions[k]
        d, h = line.project(pos)
        if d[0] > half - 1.2 or not 0.05 <= pos[1] - h[0] <= 0.5:
            fail(f"grid place {k} not on the road")
        if ahead[k] > -3 or ahead[k] < -70:
            fail(f"grid place {k} is {ahead[k]:.1f} m from the start line")
        i = np.linalg.norm(p - pos, axis=1).argmin()
        t = p[(i + 1) % n] - p[i - 1 if closed or i else 0]
        yaw = np.degrees(np.arctan2(-t[0], -t[2]))
        if abs((g["yaw_deg"] - yaw + 180) % 360 - 180) > 5:
            fail(f"grid place {k} does not face along the road")
        others = np.delete(positions, k, axis=0)
        if np.linalg.norm(others - pos, axis=1).min() < 5.0:
            fail(f"grid place {k} too close to another")
    if ahead.argmax() != 0:
        fail("place 0 is not the pole")
    return errors, info


if __name__ == "__main__":
    bad = 0
    for track_id in sys.argv[1:] or TRACKS:
        errors, info = check(track_id)
        print(track_id, "OK" if not errors else "FAILED",
              ", ".join(f"{k}={v:.3g}" if isinstance(v, float) else f"{k}={v}" for k, v in info.items()))
        for e in errors:
            print("   ", e)
        bad += bool(errors)
    sys.exit(1 if bad else 0)
