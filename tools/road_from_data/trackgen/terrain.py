"""Ground: one Delaunay triangulation for the whole corridor, fine near the road, coarse far away.

Its inner boundary is the outline of the paved area, so road and ground meet without gaps."""
import numpy as np
import shapely
from scipy.spatial import Delaunay, cKDTree

from .mesh import linear
from .road import chunk_of
from .sections import owned

RINGS = ((14.0, 2.5), (32.0, 5.0), (75.0, 10.0), (180.0, 20.0), (320.0, 36.0))


def sample_points(line, surf):
    """Boundary of the paved area plus a grid whose spacing grows with the distance from the road."""
    rings = []
    geoms = list(surf.paved.geoms) if hasattr(surf.paved, "geoms") else [surf.paved]
    for g in geoms:
        g = shapely.segmentize(g, 2.0)
        for r in [g.exterior] + list(g.interiors):
            rings.append(np.array(r.coords)[:-1, :2])
    edge = np.concatenate(rings)
    tree = cKDTree(line.xy)
    lo = line.xy.min(0) - 330
    hi = line.xy.max(0) + 330
    grids = []
    inner = 0.0
    for outer, step in RINGS:
        cell = step * 8
        cx, cy = np.meshgrid(np.arange(lo[0], hi[0], cell), np.arange(lo[1], hi[1], cell))
        cells = np.stack([cx.ravel(), cy.ravel()], 1)
        d, _ = tree.query(cells + cell / 2)
        cells = cells[(d < outer + cell) & (d > inner - cell)]
        off = np.arange(0, cell, step)
        ox, oy = np.meshgrid(off, off)
        pts = (cells[:, None, :] + np.stack([ox.ravel(), oy.ravel()], 1)[None]).reshape(-1, 2)
        # snap to the global grid so that rings do not create near-duplicates
        pts = np.unique(np.round(pts / step) * step, axis=0)
        d, _ = tree.query(pts)
        grids.append(pts[(d >= inner) & (d < outer)])
        inner = outer
    grid = np.concatenate(grids)
    rng = np.random.default_rng(3)
    grid = grid + rng.uniform(-0.12, 0.12, grid.shape)
    # keep clear of the paved outline so that its edges stay edges of the triangulation
    de, _ = cKDTree(edge).query(grid)
    keep = (de > 1.5) & ~shapely.contains_xy(surf.paved, grid[:, 0], grid[:, 1])
    grid = grid[keep]
    dist, _ = tree.query(grid)
    grid = grid[dist < 320]
    return edge, grid


def build(line, surf, data, m, buildings_union, joints=(), tunnels=None):
    edge, grid = sample_points(line, surf)
    # where sections meet: the same border points in both, and nothing else close to them
    seams = [j.border(data.dgm) for j in joints]
    for j, (sp, _) in zip(joints, seams):
        rel = grid - j.p
        grid = grid[~((np.abs(rel @ j.d) < 2.5) & (np.linalg.norm(rel, axis=1) < 465))]
        rel = edge - j.p
        edge = edge[~((np.abs(rel @ j.d) < 1.0) & (np.abs(rel @ j.r) > j.edge + 0.5)
                      & (np.linalg.norm(rel, axis=1) < 325))]
    if seams:
        edge = np.concatenate([edge] + [sp for sp, _ in seams])
    if tunnels is not None:  # the step at a portal stays hidden in its wall
        before, behind, tops = tunnels.steps()
        grid = grid[tunnels.clear_of_steps(grid)]
        before = before[~shapely.contains_xy(surf.paved.buffer(0.05), before[:, 0], before[:, 1])]
        out = ~shapely.contains_xy(surf.paved.buffer(0.05), behind[:, 0], behind[:, 1])
        seams.append((np.round(behind[out], 3), tops[out]))
        edge = np.concatenate([edge, np.round(behind[out], 3)])
        grid = np.concatenate([grid, before])
    pts = np.concatenate([edge, grid])
    pts, first = np.unique(np.round(pts, 3), axis=0, return_index=True)
    is_edge = first < len(edge)
    off = pts.mean(0)
    tri = Delaunay(pts - off).simplices
    cen = pts[tri].mean(1)
    longest = np.max([np.linalg.norm(pts[tri[:, a]] - pts[tri[:, b]], axis=1) for a, b in ((0, 1), (1, 2), (2, 0))], 0)
    # slivers along the outline of the paved area stay: dropping them left narrow gaps beside the road
    core = surf.paved.buffer(-0.25, quad_segs=1)
    keep = (longest < 80) & ~shapely.contains_xy(core, cen[:, 0], cen[:, 1]) & owned(joints, cen)
    tri, cen = tri[keep], cen[keep]
    # heights: terrain, meeting the paved outline, never above the road close to it
    z = data.dgm(pts[:, 0], pts[:, 1]).astype(float)
    i, s, lat = line.project(pts)
    z[is_edge] = surf.height(pts[is_edge])
    j_d, j = surf.net.tree.query(pts)
    reach = np.where(lat < 0, surf.left[i], surf.edge[i] + surf.more[i])
    hill = tunnels.under(s) if tunnels is not None else np.zeros(len(pts), bool)
    near = ~is_edge & (np.abs(lat) < reach + 7) & (s > -2) & (s < line.s[-1] + 2) & ~hill
    road_z = surf.side_height(i, s, lat)
    w = np.clip((np.abs(lat) - reach) / 7.0, 0, 1)
    blended = road_z * (1 - w) + z * w - 0.05
    # under a bridge the terrain stays where it is
    # a shallow ditch beside open stretches
    ditch = np.clip(1.0 - np.abs(np.abs(lat) - surf.edge[i] - 1.8) / 1.5, 0, 1) * surf.open[i] * ~is_edge
    z = np.where(near & ~line.bridge[i], blended - 0.35 * ditch, z)
    z = np.where(near & line.bridge[i], np.minimum(z, road_z - 1.2), z)
    side_near = ~is_edge & ~near & (j_d < 8)
    w = np.clip((j_d - 3.0) / 5.0, 0, 1)
    z = np.where(side_near, (surf.net.tree_z[j] - 0.08) * (1 - w) + z * w, z)
    # the edge under a bridge deck drops to the ground
    z = np.where(is_edge & line.bridge[i] & ~line.high[i] & (np.abs(lat) < reach + 0.3), z - 1.3, z)
    if tunnels is not None:
        z = tunnels.cover(pts, z)
    for sp, sz in seams:
        d, k = cKDTree(pts).query(sp)
        z[k[d < 0.01]] = sz[d < 0.01]
    p3 = np.column_stack([pts, z])

    # colour from the aerial photo, smoothed over a couple of metres
    offs = np.array([(0, 0), (1.5, 0), (-1.5, 0), (0, 1.5), (0, -1.5)])
    rgb = np.mean([data.dop(pts[:, 0] + a, pts[:, 1] + b) for a, b in offs], 0)
    rgb = np.where(rgb.sum(1, keepdims=True) < 5, np.array([90, 100, 60.0]), rgb)
    grey = rgb.mean(1, keepdims=True)
    rgb = grey + (rgb - grey) * 0.9
    col = np.clip(linear(rgb) * 0.68, 0.01, 0.45)
    # under trees the photo shows crowns, not the ground: forest floor there
    canopy = np.mean([data.dom(pts[:, 0] + a, pts[:, 1] + b) - data.dgm(pts[:, 0] + a, pts[:, 1] + b)
                      for a, b in offs], 0)
    far_from_houses = np.ones(len(pts), bool)
    if buildings_union is not None:
        far_from_houses = shapely.distance(shapely.points(pts), buildings_union) > 6.0
    wood = (canopy > 3.0) & far_from_houses
    col = np.where(wood[:, None], np.array([0.042, 0.068, 0.028]), col)  # undergrowth
    # grey patches in open country are shadow or bare fields, not gravel: lean them to meadow
    sat = (col.max(1) - col.min(1)) / (col.max(1) + 1e-6)
    dull = far_from_houses & ~wood & (sat < 0.3)
    col = np.where(dull[:, None], col * 0.35 + np.array([0.09, 0.115, 0.05]) * 0.65, col)
    ao = np.ones(len(pts))
    if buildings_union is not None:
        d = shapely.distance(shapely.points(pts), buildings_union)
        ao = np.clip(0.62 + d / 3.5 * 0.38, 0.62, 1.0)
    col = np.column_stack([col, ao])

    t3 = p3[tri]
    n = np.cross(t3[:, 1] - t3[:, 0], t3[:, 2] - t3[:, 0])
    n[n[:, 2] < 0] *= -1
    # smooth normals
    vn = np.zeros((len(pts), 3))
    for k in range(3):
        np.add.at(vn, tri[:, k], n)
    vn /= np.linalg.norm(vn, axis=1)[:, None] + 1e-12

    ic, sc, latc = line.project(cen)
    chunk = np.array([chunk_of(min(max(v, 0), line.s[-1])) for v in sc])
    rel = np.abs(latc)
    node = np.where(rel < 70, "ground", "ground_far")
    # grey, level ground close to houses is yard or driveway
    mean = rgb[tri].mean(1)
    sat = (mean.max(1) - mean.min(1)) / (mean.max(1) + 1)
    greyish = (sat < 0.13) & (mean.mean(1) > 95) & (ao[tri].mean(1) < 0.8) & (rel < 60)
    slot = np.where(greyish, "pavement", "ground")
    col[np.unique(tri[greyish]), :3] = (0.15, 0.145, 0.135)
    base = np.floor(p3[tri][:, :, :2].min(1) / 256.0) * 256.0
    uv = (p3[tri][:, :, :2] - base[:, None, :]) * np.array([1.0, -1.0])
    uv2 = np.array([0.0, 0.0])
    for c in np.unique(chunk):
        for nd in ("ground", "ground_far"):
            for sl in ("ground", "pavement"):
                sel = (chunk == c) & (node == nd) & (slot == sl)
                if sel.any():
                    m.add(int(c), nd, sl, t3[sel], vn[tri[sel]], uv[sel], uv2, col[tri[sel]])
    # is there ground everywhere within 60 m of the road?
    flat = shapely.polygons(pts[tri])
    ids = np.arange(2, len(line) - 2, 10)  # not exactly on a section border
    probes = np.concatenate([line.xy[ids] + line.right[ids] * off_ for off_ in
                             (-60, -45, -30, -18, -11, -8, 8, 11, 18, 30, 45, 60)])
    covered = np.zeros(len(probes), bool)
    covered[shapely.STRtree(flat).query(shapely.points(probes), predicate="intersects")[0]] = True
    covered |= shapely.contains_xy(surf.paved.buffer(0.3), probes[:, 0], probes[:, 1])
    holes = int((~covered & owned(joints, probes)).sum())
    # what is placed on the ground later asks the same triangles for its height
    from scipy.interpolate import LinearNDInterpolator
    surface = LinearNDInterpolator(pts - off, z)
    return len(tri), holes, lambda x, y: float(np.nan_to_num(surface(x - off[0], y - off[1]), nan=float(data.dgm(x, y))))
