"""One LGL tile at a time: LoD2 buildings near the route, aerial-photo pixels of their roofs and of the road,
terrain height under every street photo. The large products are deleted right after reading.
usage: python3 tiles.py -> $ROAD_CACHE/tiles.pkl"""
import glob, os, pickle, shutil

from PIL import Image, ImageDraw

from common import *
from geodata import fetch_product, Raster
from photos import load_photos
import geodata

Image.MAX_IMAGE_PIXELS = None
REACH = 110.0   # occluders
PIX = 0.2


def buildings_of(tile, route):
    """All LoD2 buildings of one 2 km tile whose footprint comes within REACH of the route."""
    import xml.etree.ElementTree as ET
    tag = lambda el: el.tag.split("}")[-1]
    out = []
    for f in sorted(glob.glob(fetch_product(os.path.join(CACHE, "lgl"), tile, "lod2") + "/*.gml")):
        for _, el in ET.iterparse(f):
            if tag(el) != "Building":
                continue
            b = {"id": el.get("{http://www.opengis.net/gml}id"), "function": "", "roofType": "", "surf": []}
            for s in el.iter():
                k = tag(s)
                if k in ("function", "roofType") and not b[k]:
                    b[k] = s.text
                elif k in ("RoofSurface", "WallSurface", "GroundSurface"):
                    for pl in s.iter():
                        if tag(pl) == "exterior":
                            for q in pl.iter():
                                if tag(q) == "posList":
                                    b["surf"].append((k[0], np.array(q.text.split(), float).reshape(-1, 3)[:-1]))
            el.clear()
            if not b["surf"]:
                continue
            v = np.vstack([p for _, p in b["surf"]])
            c = v[:, :2].mean(0)
            if route.nearest(c)[0][0] > REACH + 80:
                continue
            # distance of the footprint outline (sampled every 2 m) to the centre line
            ring = []
            for k, p in b["surf"]:
                if k == "G":
                    for a, z in zip(p[:, :2], np.roll(p[:, :2], -1, 0)):
                        n = int(np.linalg.norm(z - a) / 2) + 1
                        ring += [a + (z - a) * i / n for i in range(n)]
            b["dist"] = float(route.nearest(np.array(ring))[0].min()) if ring else float(route.nearest(c)[0][0])
            if b["dist"] <= REACH:
                b["c"], b["zmin"], b["zmax"] = c, float(v[:, 2].min()), float(v[:, 2].max())
                out.append(b)
    return out


def dop_files(d):
    for f in glob.glob(d + "/*.tif"):
        w = [float(v) for v in open(f[:-4] + ".tfw").read().split()]
        yield f, w[4] - w[0] / 2, w[5] - w[3] / 2


def roof_pixels(im, left, top, b):
    out = []
    for kind, p in b["surf"]:
        if kind != "R" or len(p) < 3:
            continue
        q = (p[:, :2] - [left, top]) * [1, -1] / PIX
        x0, y0 = np.maximum(np.floor(q.min(0)).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(q.max(0)).astype(int) + 1, [im.shape[1], im.shape[0]])
        if x1 - x0 < 3 or y1 - y0 < 3:
            continue
        mk = Image.new("L", (int(x1 - x0), int(y1 - y0)))
        d = ImageDraw.Draw(mk)
        poly = [(float(a - x0), float(c - y0)) for a, c in q]
        d.polygon(poly, fill=1)
        d.line(poly + poly[:1], fill=0, width=5)   # stay 0.4 m away from the edges
        px = im[y0:y1, x0:x1][np.array(mk) > 0]
        out.append(px[::max(len(px) // 400, 1)])
    return out


def photo_heights(known=None):
    """Terrain height under every street photo; only tiles with photos not in `known` are downloaded."""
    out = dict(known or {})
    cams = [(i["id"], *utm32(*i["computed_geometry"]["coordinates"][::-1])) for i in load_photos()
            if i.get("computed_geometry") and i["id"] not in out]
    if not cams:
        return out
    xy = np.array([c[1:] for c in cams], float)
    for t in sorted({t for x, y in xy for t in tiles_for((x, y, x, y))}):
        d = fetch_product(os.path.join(CACHE, "lgl"), t, "dgm")
        for f in glob.glob(d + "/*.xyz"):
            a = np.fromfile(f, sep=" ").reshape(-1, 3)
            x0, y0 = np.floor(a[:, 0].min()), np.floor(a[:, 1].min())
            r = Raster((x0, y0, x0 + 1000, y0 + 1000), 1.0)
            r.d[(y0 + 999 - np.floor(a[:, 1])).astype(int), (np.floor(a[:, 0]) - x0).astype(int)] = a[:, 2]
            m = np.nonzero((xy[:, 0] >= x0) & (xy[:, 0] < x0 + 1000) & (xy[:, 1] >= y0) & (xy[:, 1] < y0 + 1000))[0]
            out.update((cams[k][0], float(z)) for k, z in zip(m, r(xy[m, 0], xy[m, 1])) if z == z)
        shutil.rmtree(d) if not os.path.islink(d) else None
    return out


def main():
    route = Route()
    pts = route.samples(40.0)
    tiles = sorted({t for x, y in pts for t in tiles_for((x - REACH, y - REACH, x + REACH, y + REACH))})
    road = route.samples(3.0)
    road_px, B, roof = [], {}, {}
    for t in tiles:
        lg = os.path.join(CACHE, "lgl")
        for b in buildings_of(t, route):
            B[b["id"]] = b
        d = fetch_product(lg, t, "dop")
        for f, left, top in dop_files(d):
            near = [b for b in B.values() if b["dist"] <= 55 and left < b["c"][0] + 40 and b["c"][0] - 40 < left + 1000
                    and top - 1000 < b["c"][1] + 40 and b["c"][1] - 40 < top]
            rd = road[(road[:, 0] > left) & (road[:, 0] < left + 1000) & (road[:, 1] > top - 1000) & (road[:, 1] < top)]
            if not near and not len(rd):
                continue
            im = np.asarray(Image.open(f).convert("RGB"))
            for b in near:
                roof.setdefault(b["id"], []).extend(roof_pixels(im, left, top, b))
            if len(rd):
                col = np.clip(((rd[:, 0] - left) / PIX).astype(int), 0, im.shape[1] - 1)
                row = np.clip(((top - rd[:, 1]) / PIX).astype(int), 0, im.shape[0] - 1)
                road_px.append(im[row, col])
        shutil.rmtree(d) if not os.path.islink(d) else None
        print("tile", t, "buildings so far", len(B), flush=True)
    pickle.dump({"buildings": B, "roof": {k: np.vstack(v) for k, v in roof.items() if v}, "road": np.vstack(road_px),
                 "ground": photo_heights()}, open(CACHE + "/tiles.pkl", "wb"))
    print("buildings", len(B), "within 50 m", sum(b["dist"] <= 50 for b in B.values()), "with roof pixels", len(roof))


if __name__ == "__main__":
    main()
