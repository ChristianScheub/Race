"""The land beyond the corridor, out to FAR_M: coarse terrain from thinned DGM1, coloured by land
cover; forests are raised into a closed canopy. Always loaded, cut into square pieces."""
import glob, os, pickle, re, zlib

import numpy as np
import shapely
from scipy.ndimage import distance_transform_edt, map_coordinates
from scipy.spatial import Delaunay, cKDTree

from .mesh import hexlin

FAR_M = 2800.0
INNER_M = 270.0  # the corridor terrain reaches 320 m and lies on top
PIECE_M = 1500.0
FOREST = [hexlin(c) for c in ("#2f4526", "#263a22", "#3a5129", "#2b3f27")]
FIELDS = [hexlin(c) for c in ("#8d8a55", "#6f7c3e", "#9a8a62", "#5f7438", "#7d6a4c")]
MEADOW = hexlin("#5c7537")
SETTLED = [hexlin(c) for c in ("#8a7466", "#93584a", "#a09a92", "#7c6a60")]


class Heights:
    def __init__(self, work, cell=25.0):
        files = glob.glob(work + "/dgm_*.npy")
        tiles = [tuple(int(v) for v in re.findall(r"dgm_(\d+)_(\d+)", f)[0]) for f in files]
        x0 = min(t[0] for t in tiles) * 1000.0
        y0 = min(t[1] for t in tiles) * 1000.0
        x1 = max(t[0] for t in tiles) * 1000.0 + 2000
        y1 = max(t[1] for t in tiles) * 1000.0 + 2000
        grid = np.zeros((int((y1 - y0) / cell), int((x1 - x0) / cell)), np.float32)
        n = int(2000 / cell)
        for f, t in zip(files, tiles):
            col = int((t[0] * 1000 - x0) / cell)
            row = int((y1 - t[1] * 1000 - 2000) / cell)
            grid[row:row + n, col:col + n] = np.load(f)
        empty = grid <= 0
        idx = distance_transform_edt(empty, return_distances=False, return_indices=True)
        self.grid, self.x0, self.y1, self.cell = grid[idx[0], idx[1]], x0, y1, cell

    def __call__(self, pts):
        rows = (self.y1 - pts[:, 1]) / self.cell - 0.5
        cols = (pts[:, 0] - self.x0) / self.cell - 0.5
        return map_coordinates(self.grid, [rows, cols], order=1, mode="nearest")


def cover_polygons(work):
    """(kind, polygon) in UTM for forest, field and settled areas."""
    import geodata
    out = []
    for subtype, cls, wkb in pickle.load(open(work + "/cover.pkl", "rb")):
        name = "%s/%s" % (subtype, cls)
        if subtype == "forest" or cls in ("forest", "wood"):
            kind = "forest"
        elif cls in ("farmland", "orchard", "vineyard", "allotments"):
            kind = "field"
        elif cls in ("residential", "industrial", "commercial", "retail"):
            kind = "settled"
        else:
            continue
        g = shapely.from_wkb(wkb)
        if g.geom_type not in ("Polygon", "MultiPolygon"):
            continue

        def utm(c):
            x, y = geodata.utm32(c[:, 1], c[:, 0])
            return np.stack([x, y], 1)

        out.append((kind, shapely.transform(g, utm)))
    return out


def build(line, work, m, others=()):
    """Adds the nodes horizon_<k> under chunk -1. Returns the number of triangles.

    `others` are the centre lines of neighbouring sections: the land nearer to them is theirs."""
    heights = Heights(work)
    own = line.xy[::10]
    tree = cKDTree(np.concatenate([own, *others]) if len(others) else own)
    mine = len(own)
    lo, hi = line.xy.min(0) - FAR_M, line.xy.max(0) + FAR_M
    rng = np.random.default_rng(17)
    pts = []
    for inner, outer, step in ((INNER_M, 900.0, 35.0), (900.0, 1600.0, 60.0), (1600.0, FAR_M, 110.0)):
        gx, gy = np.meshgrid(np.arange(lo[0], hi[0], step), np.arange(lo[1], hi[1], step))
        p = np.stack([gx.ravel(), gy.ravel()], 1)
        p += rng.uniform(-0.2, 0.2, p.shape) * step
        d, _ = tree.query(p)
        pts.append(p[(d >= inner) & (d < outer)])
    pts = np.concatenate(pts)
    off = pts.mean(0)
    tri = Delaunay(pts - off).simplices
    cen = pts[tri].mean(1)
    longest = np.max([np.linalg.norm(pts[tri[:, a]] - pts[tri[:, b]], axis=1) for a, b in ((0, 1), (1, 2), (2, 0))], 0)
    d, nearest = tree.query(cen)
    keep = (longest < 260) & (d > INNER_M) & (nearest < mine)
    tri, cen = tri[keep], cen[keep]

    kind = np.zeros(len(pts), int)  # 0 meadow, 1 forest, 2 field, 3 settled
    patch = np.zeros(len(pts), int)
    shapes = cover_polygons(work)
    points = shapely.points(pts)
    strtree = shapely.STRtree(points)
    order = {"field": 2, "settled": 3, "forest": 1}
    for name, geom in sorted(shapes, key=lambda s: ("field", "settled", "forest").index(s[0])):
        hit = strtree.query(geom, predicate="intersects")
        kind[hit] = order[name]
        patch[hit] = zlib.crc32(geom.wkb[:64])

    z = heights(pts).astype(float)
    noise = rng.random(len(pts))
    col = np.tile(MEADOW, (len(pts), 1))
    col[kind == 1] = np.array(FOREST)[(noise[kind == 1] * len(FOREST)).astype(int)]
    col[kind == 2] = np.array(FIELDS)[patch[kind == 2] % len(FIELDS)]
    col[kind == 3] = np.array(SETTLED)[(noise[kind == 3] * len(SETTLED)).astype(int)]
    col *= (0.85 + 0.3 * rng.random(len(pts)))[:, None]
    # crowns: a closed canopy above the ground, uneven like tree tops
    z += np.where(kind == 1, 13.0 + 9.0 * noise, 0.0) + np.where(kind == 3, 3.0 + 5.0 * noise ** 2, 0.0)
    # tucked below the detailed terrain where the two overlap
    d, _ = tree.query(pts)
    z -= np.clip((420.0 - d) / 150.0, 0, 1) * np.where(kind == 1, 14.0, 5.0)
    p3 = np.column_stack([pts, z])

    t3 = p3[tri]
    n = np.cross(t3[:, 1] - t3[:, 0], t3[:, 2] - t3[:, 0])
    n[n[:, 2] < 0] *= -1
    vn = np.zeros((len(pts), 3))
    for k in range(3):
        np.add.at(vn, tri[:, k], n)
    vn /= np.linalg.norm(vn, axis=1)[:, None] + 1e-12
    col4 = np.column_stack([np.clip(col, 0.01, 0.6), np.ones(len(col))])
    cell = np.floor(cen / PIECE_M).astype(int)
    for k, key in enumerate(np.unique(cell, axis=0)):
        sel = (cell == key).all(1)
        t = tri[sel]
        base = np.floor(p3[t][:, :, :2].min(1) / 256.0) * 256.0
        uv = (p3[t][:, :, :2] - base[:, None, :]) * np.array([1.0, -1.0])
        m.add(-1, "horizon_%d" % k, "ground", p3[t], vn[t], uv, (0, 0), col4[t])
    return len(tri)
