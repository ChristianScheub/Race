"""Ground under the visible meshes: every 5 m along the road and out to 200 m on both sides there
must be a drawn ground (or road) surface, not too pale, and nothing may stand in the air."""
import json

import numpy as np
import shapely

OFFSETS = (8, 15, 30, 60, 120, 200)


def triangles(builds):
    """All drawn ground, road and horizon triangles of the sections, in Godot coordinates."""
    tris, cols = [], []
    for build in builds:
        index = json.load(open(build + "/index.json"))
        for chunk in index["chunks"] + [index["horizon"]]:
            name = "horizon" if chunk["id"] < 0 else "%03d" % chunk["id"]
            blob = open("%s/chunks/%s.bin" % (build, name), "rb").read()
            for node, surfaces in chunk["nodes"].items():
                if not (node.startswith("ground") or node.startswith("horizon") or node == "road"):
                    continue
                for s in surfaces:
                    if node == "road" and s["slot"] not in ("road", "sideroad", "ground", "pavement"):
                        continue
                    v = np.frombuffer(blob, np.float32, s["vertices"] * 14, s["v_off"]).reshape(-1, 14)
                    i = np.frombuffer(blob, np.int32, s["indices"], s["i_off"]).reshape(-1, 3)
                    p = v[:, :3] + np.array(chunk["origin"], np.float32)
                    tris.append(p[i])
                    c = v[:, 10:13] if s["slot"] in ("ground", "pavement") else np.zeros((len(v), 3), np.float32)
                    cols.append(c[i].max((1, 2)))
    return np.concatenate(tris).astype(float), np.concatenate(cols)


class Ground:
    def __init__(self, builds):
        self.t, self.bright = triangles(builds)
        flat = self.t[:, :, [0, 2]]
        e, f = flat[:, 1] - flat[:, 0], flat[:, 2] - flat[:, 0]
        area = np.abs(e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0])
        keep = area > 1e-3  # walls of kerbs are no ground
        self.t, self.bright = self.t[keep], self.bright[keep]
        self.tree = shapely.STRtree(shapely.polygons(self.t[:, :, [0, 2]]))

    def heights(self, xz):
        """Highest ground under each point (nan where there is none) and its brightness."""
        pt, tri = self.tree.query(shapely.points(xz), predicate="intersects")
        a, b, c = self.t[tri, 0], self.t[tri, 1], self.t[tri, 2]
        d = xz[pt]
        v0, v1, v2 = b[:, [0, 2]] - a[:, [0, 2]], c[:, [0, 2]] - a[:, [0, 2]], d - a[:, [0, 2]]
        den = v0[:, 0] * v1[:, 1] - v0[:, 1] * v1[:, 0]
        u = (v2[:, 0] * v1[:, 1] - v2[:, 1] * v1[:, 0]) / den
        w = (v0[:, 0] * v2[:, 1] - v0[:, 1] * v2[:, 0]) / den
        y = a[:, 1] + u * (b[:, 1] - a[:, 1]) + w * (c[:, 1] - a[:, 1])
        out = np.full(len(xz), -np.inf)
        np.maximum.at(out, pt, y)
        bright = np.zeros(len(xz))
        top = y >= out[pt] - 1e-6
        bright[pt[top]] = self.bright[tri][top]
        return np.where(np.isfinite(out), out, np.nan), bright


def probes(centerline):
    line = np.array(centerline)[:, [0, 2]]
    d = np.gradient(line, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    right = np.stack([-d[:, 1], d[:, 0]], 1)
    at = np.concatenate([line[1:-1] + right[1:-1] * side * off for off in OFFSETS for side in (-1, 1)])
    info = [(i * 5, side * off) for off in OFFSETS for side in (-1, 1) for i in range(1, len(line) - 1)]
    return at, info


def run(builds, centerline, standing):
    """`standing`: (n, 3) Godot positions of plants and buildings' feet. Returns a report dict."""
    g = Ground(builds)
    at, info = probes(centerline)
    y, bright = g.heights(at)
    missing = [info[i] for i in np.nonzero(np.isnan(y))[0]]
    pale = [info[i] for i in np.nonzero(bright > 0.5)[0]]
    air = 0
    if len(standing):
        under, _ = g.heights(standing[:, [0, 2]])
        air = int(((standing[:, 1] - under) > 0.3).sum() + np.isnan(under).sum())
    return {"probes": len(at), "missing": len(missing), "missing_at": missing[:8], "pale": len(pale),
            "pale_at": pale[:6], "standing": len(standing), "in_the_air": air}
