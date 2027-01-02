"""Downloads everything one track needs and reduces it to a small corridor cache.

LGL tiles are processed one by one and the raw files are deleted right away, so only about
600 MB are needed at any moment. Every step is skipped when its result already exists.

    python3 prepare.py --config configs/b14_sulzbach.json --cache ~/.cache/road_from_data
"""
import argparse, glob, heapq, json, math, os, pickle, shutil, struct, sys
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image

import geodata
import rangezip
import route

HERE = os.path.dirname(os.path.abspath(__file__))
ROAD_CLASSES = ("motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential",
                "living_street", "service", "track", "pedestrian")


def load_config(path):
    cfg = json.load(open(path))
    cfg.setdefault("release", cfg.get("overture_release"))
    return cfg


def metres(a, b):
    """Rough distance between two (lon, lat) points."""
    return math.hypot((a[0] - b[0]) * 111320 * math.cos(math.radians(a[1])), (a[1] - b[1]) * 111132)


def wkb_line(g):
    e = "<" if g[0] == 1 else ">"
    if struct.unpack(e + "I", g[1:5])[0] % 1000 != 2:
        return []
    n = struct.unpack(e + "I", g[5:9])[0]
    return [struct.unpack(e + "dd", g[9 + 16 * i:25 + 16 * i]) for i in range(n)]


def fetch_segments(box, release):
    import pyarrow.compute as pc, pyarrow.dataset as ds, pyarrow.fs as fs
    s3 = fs.S3FileSystem(anonymous=True, region="us-west-2", proxy_options=os.environ.get("HTTPS_PROXY"),
                         tls_ca_file_path=os.environ.get("SSL_CERT_FILE"))
    data = ds.dataset("%s/release/%s/theme=transportation/type=segment/" % (route.BUCKET, release),
                      filesystem=s3, format="parquet")
    x0, y0, x1, y1 = box
    hit = ((pc.field("bbox", "xmin") < x1) & (pc.field("bbox", "xmax") > x0)
           & (pc.field("bbox", "ymin") < y1) & (pc.field("bbox", "ymax") > y0))
    columns = ["subtype", "class", "road_surface", "road_flags", "rail_flags", "level_rules", "width_rules",
               "routes", "subclass", "access_restrictions", "geometry"]
    out = []
    for r in data.to_table(columns=columns, filter=hit).to_pylist():
        line = wkb_line(r.pop("geometry"))
        if len(line) > 1:
            r["pts"] = line
            out.append(r)
    return out


def one_way(seg):
    """1: cars may only drive along the points, -1: only against them, 0: both ways."""
    for rule in seg.get("access_restrictions") or []:
        when = rule.get("when") or {}
        if rule["access_type"] == "denied" and when.get("heading") and not when.get("mode") and not when.get("using"):
            return 1 if when["heading"] == "backward" else -1
    return 0


def centre_line(cfg, segs):
    """Shortest path along the road number, extended straight on at both ends. Where the road has two
    carriageways, this is the one in driving direction."""
    want = cfg["ref"].replace(" ", "").upper()
    key = lambda q: (round(q[0], 6), round(q[1], 6))
    graph, every = {}, {}
    for s in segs:
        if s["subtype"] != "road" or s["class"] in ("track", "service", "footway", "path", "steps"):
            continue
        ref = any((x.get("ref") or "").replace(" ", "").upper() == want for x in s["routes"] or [])
        for u, v in zip(map(key, s["pts"]), map(key, s["pts"][1:])):
            if u == v:
                continue
            every.setdefault(u, set()).add(v); every.setdefault(v, set()).add(u)
            if ref:
                d, way = metres(u, v), one_way(s)
                # against a one-way street only where nothing else connects
                graph.setdefault(u, {})[v] = d * (20 if way < 0 else 1)
                graph.setdefault(v, {})[u] = d * (20 if way > 0 else 1)
    ends = [n for n in graph if len(graph[n]) == 1]
    for i, u in enumerate(ends):
        for v in ends[i + 1:]:
            if metres(u, v) <= 60:
                graph[u].setdefault(v, 5 * metres(u, v)); graph[v].setdefault(u, 5 * metres(u, v))
    near = lambda q: min(graph, key=lambda n: metres(n, (q[1], q[0])))
    src, dst = near(cfg["start"]), near(cfg["end"])
    best, prev, heap = {src: 0.0}, {}, [(0.0, src)]
    while heap:
        d, u = heapq.heappop(heap)
        if u == dst:
            break
        if d > best[u]:
            continue
        for v, w in graph[u].items():
            if d + w < best.get(v, 1e18):
                best[v] = d + w; prev[v] = u; heapq.heappush(heap, (d + w, v))
    if dst not in best:
        raise SystemExit("no connected %s between start and end" % cfg["ref"])
    path = [dst]
    while path[-1] != src:
        path.append(prev[path[-1]])
    path.reverse()

    def extend(line, length):
        """Walk on from line[-1], always taking the straightest road (the ref preferred)."""
        seen = set(line)
        while length > 0:
            here, last = line[-1], line[-2]
            kx = math.cos(math.radians(here[1]))
            head = math.atan2(here[1] - last[1], (here[0] - last[0]) * kx)
            turn = lambda v: abs((math.atan2(v[1] - here[1], (v[0] - here[0]) * kx) - head + math.pi)
                                 % (2 * math.pi) - math.pi) - (0.4 if v in graph.get(here, {}) else 0.0)
            options = [v for v in every.get(here, ()) if v not in seen]
            if not options:
                break
            nxt = min(options, key=turn)
            if turn(nxt) > 1.2:
                break
            length -= metres(here, nxt)
            line.append(nxt); seen.add(nxt)
        return line

    head = extend(path[::-1], cfg["extend_start_m"])[::-1]
    return extend(head, cfg["extend_end_m"])


def cut(line, a, b):
    """The part of a line of (lon, lat) between a and b metres from its start."""
    d = [0.0]
    for u, v in zip(line, line[1:]):
        d.append(d[-1] + metres(u, v))
    at = lambda m: tuple(float(np.interp(m, d, [p[i] for p in line])) for i in (0, 1))
    return [at(a)] + [p for p, x in zip(line, d) if a < x < b] + [at(b)]


def dense_utm(line, step=5.0):
    x, y = geodata.utm32([p[1] for p in line], [p[0] for p in line])
    p = np.stack([x, y], 1)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    t = np.arange(0, d[-1], step)
    return np.stack([np.interp(t, d, p[:, 0]), np.interp(t, d, p[:, 1])], 1)


def corridor_mask(line_xy, x0, y1, w, h, res, radius):
    """Cells of a north-up grid closer than `radius` to the line."""
    from scipy.ndimage import distance_transform_edt
    seed = np.ones((h, w), bool)
    col = ((line_xy[:, 0] - x0) / res).astype(int)
    row = ((y1 - line_xy[:, 1]) / res).astype(int)
    pad = int(radius / res) + 2
    m = (col >= -pad) & (col < w + pad) & (row >= -pad) & (row < h + pad)
    if not m.any():
        return np.zeros((h, w), bool)
    big = np.ones((h + 2 * pad, w + 2 * pad), bool)
    big[row[m] + pad, col[m] + pad] = False
    return distance_transform_edt(big)[pad:pad + h, pad:pad + w] * res <= radius


def read_rasters(folder, tile, res_out, channels):
    """All GeoTIFF / XYZ files of one product as one 2 km grid (row 0 = north)."""
    x0, y0 = tile[0] * 1000.0, tile[1] * 1000.0
    n = int(2000 / res_out)
    out = np.zeros((n, n, channels) if channels > 1 else (n, n), np.uint8 if channels > 1 else np.float32)
    r = geodata.Raster((x0, y0, x0 + 2000, y0 + 2000), res_out, 0 if channels == 1 else channels, out.dtype)
    r.d = out
    for f in glob.glob(folder + "/*.xyz"):
        a = np.fromfile(f, sep=" ").reshape(-1, 3)
        col = np.floor(a[:, 0] - x0).astype(int); row = np.floor(y0 + 2000 - a[:, 1]).astype(int)
        m = (col >= 0) & (col < n) & (row >= 0) & (row < n)
        out[row[m], col[m]] = a[m, 2]
    for f in glob.glob(folder + "/*.tif"):
        w = [float(v) for v in open(f[:-4] + ".tfw").read().split()]
        left, top = w[4] - w[0] / 2, w[5] - w[3] / 2
        im = Image.open(f)
        if channels > 1:
            im = im.convert("RGB")
            k = int(round(res_out / w[0]))
            r.paste(np.asarray(im.resize((im.width // k, im.height // k), Image.BOX)), left, top, res_out)
        else:
            r.paste(np.asarray(im), left, top, w[0])
    return out


def fetch_photo(folder, tile, mask):
    """The 1 km parts of the aerial photo tile that the corridor touches."""
    pattern = geodata.PRODUCTS["dop"][0]
    url = geodata.LGL + "/" + pattern.format(x=tile[0], y=tile[1])
    os.makedirs(folder, exist_ok=True)
    for info in rangezip.members(url):
        name = os.path.basename(info.filename)
        if not name.endswith((".tif", ".tfw")):
            continue
        parts = name.split("_")
        col, row = int(parts[2]) - tile[0], int(parts[3]) - tile[1]
        if not mask[1000 * (1 - row):1000 * (2 - row), 1000 * col:1000 * (col + 1)].any():
            continue
        if not os.path.exists(os.path.join(folder, name)):
            data = rangezip.read(url, info)
            with open(os.path.join(folder, name + ".part"), "wb") as f:
                f.write(data)
            os.replace(os.path.join(folder, name + ".part"), os.path.join(folder, name))


def fetch_places(box, release):
    """Names and centres of localities from Overture (OpenStreetMap), for town and direction signs."""
    import pyarrow.compute as pc, pyarrow.dataset as ds, pyarrow.fs as fs
    s3 = fs.S3FileSystem(anonymous=True, region="us-west-2", proxy_options=os.environ.get("HTTPS_PROXY"),
                         tls_ca_file_path=os.environ.get("SSL_CERT_FILE"))
    data = ds.dataset("%s/release/%s/theme=divisions/type=division/" % (route.BUCKET, release), filesystem=s3,
                      format="parquet")
    x0, y0, x1, y1 = box
    hit = ((pc.field("bbox", "xmin") < x1) & (pc.field("bbox", "xmax") > x0)
           & (pc.field("bbox", "ymin") < y1) & (pc.field("bbox", "ymax") > y0))
    out = []
    for r in data.to_table(columns=["subtype", "names", "geometry"], filter=hit).to_pylist():
        g = r["geometry"]
        if r["subtype"] in ("locality", "neighborhood", "macrohood", "microhood") and r["names"] and len(g) >= 21:
            e = "<" if g[0] == 1 else ">"
            lon, lat = struct.unpack(e + "dd", g[5:21])
            out.append((r["names"]["primary"], lon, lat, r["subtype"]))
    return out


def places(cfg, cache, release):
    """[(name, easting, northing)] of the localities around the whole route."""
    path = os.path.join(cache, "places.pkl")
    if not os.path.exists(path):
        pickle.dump(fetch_places((9.15, 48.75, 9.78, 49.14), release), open(path, "wb"))
    found = pickle.load(open(path, "rb"))
    main = [f for f in found if f[3] == "locality"] or found
    x, y = geodata.utm32([f[2] for f in main], [f[1] for f in main])
    return [(f[0], float(a), float(b)) for f, a, b in zip(main, x, y)]


def petrol_stations(cfg, cache, release):
    """[(easting, northing)] of the petrol stations around the whole route (Overture places)."""
    path = os.path.join(cache, "stations.pkl")
    if not os.path.exists(path):
        import pyarrow.compute as pc, pyarrow.dataset as ds, pyarrow.fs as fs
        s3 = fs.S3FileSystem(anonymous=True, region="us-west-2", proxy_options=os.environ.get("HTTPS_PROXY"),
                             tls_ca_file_path=os.environ.get("SSL_CERT_FILE"))
        data = ds.dataset("%s/release/%s/theme=places/type=place/" % (route.BUCKET, release), filesystem=s3,
                          format="parquet")
        hit = ((pc.field("bbox", "xmin") < 9.78) & (pc.field("bbox", "xmax") > 9.15)
               & (pc.field("bbox", "ymin") < 49.14) & (pc.field("bbox", "ymax") > 48.75))
        found = []
        for r in data.to_table(columns=["basic_category", "geometry"], filter=hit).to_pylist():
            g = r["geometry"]
            if r["basic_category"] in ("gas_station", "fueling_station") and len(g) >= 21:
                found.append(struct.unpack(("<" if g[0] == 1 else ">") + "dd", g[5:21]))
        pickle.dump(found, open(path, "wb"))
    found = pickle.load(open(path, "rb"))
    if not found:
        return []
    x, y = geodata.utm32([p[1] for p in found], [p[0] for p in found])
    return [(float(a), float(b)) for a, b in zip(x, y)]


def parse_buildings(folder, keep):
    out = []
    tag = lambda el: el.tag.rsplit("}", 1)[-1]
    for f in sorted(glob.glob(folder + "/*.gml")):
        for _, el in ET.iterparse(f):
            if tag(el) != "Building":
                continue
            b = {"id": el.get("{http://www.opengis.net/gml}id"), "roofType": "", "function": "", "surf": []}
            for s in el.iter():
                k = tag(s)
                if k in ("roofType", "function") and not b[k]:
                    b[k] = (s.text or "").strip()
                elif k in ("RoofSurface", "WallSurface"):
                    for pl in s.iter():
                        if tag(pl) == "exterior":
                            for q in pl.iter():
                                if tag(q) == "posList":
                                    b["surf"].append((k[0], np.array(q.text.split(), float).reshape(-1, 3)[:-1]))
            el.clear()
            if b["surf"]:
                o = np.vstack([p for _, p in b["surf"]])
                if keep(o[:, :2].mean(0)):
                    b["c"] = o[:, :2].mean(0)
                    b["zmin"], b["zmax"] = float(o[:, 2].min()), float(o[:, 2].max())
                    out.append(b)
    return out


def prepare(cfg, cache, log=print):
    work = os.path.join(cache, cfg["id"])
    raw = os.path.join(cache, "raw")
    os.makedirs(work, exist_ok=True)
    seg_file = work + "/segments.pkl"
    if not os.path.exists(seg_file):
        lat, lon = zip(cfg["start"], cfg["end"])
        box = tuple(cfg.get("segments_box")
                    or (min(lon) - 0.02, min(lat) - 0.015, max(lon) + 0.02, max(lat) + 0.015))
        pickle.dump(fetch_segments(box, cfg["release"] or route.latest_release()), open(seg_file, "wb"))
        log("road data fetched")
    segs = pickle.load(open(seg_file, "rb"))
    if "access_restrictions" not in segs[0]:  # a cache from before the one-way data
        os.remove(seg_file)
        return prepare(cfg, cache, log)
    line = centre_line(cfg, segs)
    if cfg.get("km"):
        line = cut(line, cfg["km"][0] * 1000.0, cfg["km"][1] * 1000.0)
    json.dump([{"pts": line}], open(work + "/route.json", "w"))
    xy = dense_utm(line)
    log("route %.2f km" % (len(xy) * 5 / 1000))
    radius = cfg["corridor_m"]
    tiles = sorted({t for x, y in xy for t in geodata.tiles_for((x - radius, y - radius, x + radius, y + radius))})
    def one(tile):
        done = work + "/tile_%d_%d.pkl" % tile
        if os.path.exists(done):
            return
        x0, y0 = tile[0] * 1000.0, tile[1] * 1000.0
        mask = corridor_mask(xy, x0, y0 + 2000, 2000, 2000, 1.0, radius)
        data = {"tile": tile, "mask": np.packbits(mask)}
        for name, res, channels in (("dgm", 1.0, 1), ("dom", 1.0, 1), ("dop", 1.0, 3)):
            if name == "dop":
                folder = os.path.join(raw, "32_%d_%d" % tile, name)
                fetch_photo(folder, tile, mask)
            else:
                folder = geodata.fetch_product(raw, tile, name)
            a = read_rasters(folder, tile, res, channels)
            a[~mask] = 0
            data[name] = a
            shutil.rmtree(folder)
        folder = geodata.fetch_product(raw, tile, "lod2")
        inside = lambda c: (x0 <= c[0] < x0 + 2000 and y0 <= c[1] < y0 + 2000
                            and mask[int(y0 + 2000 - c[1] - 1e-3), int(c[0] - x0)])
        data["buildings"] = parse_buildings(folder, inside)
        shutil.rmtree(folder)
        pickle.dump(data, open(done + ".part", "wb"), protocol=4)
        os.replace(done + ".part", done)
        log("tile %d %d ready, %d buildings" % (tile[0], tile[1], len(data["buildings"])))
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as pool:  # downloads are slow, processing is light
        list(pool.map(one, tiles))
    return {"work": work, "line": line, "segments": segs, "tiles": tiles}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", default=HERE + "/configs/b14_sulzbach.json")
    p.add_argument("--cache", default=os.path.expanduser("~/.cache/road_from_data"))
    a = p.parse_args()
    prepare(load_config(a.config), a.cache)


if __name__ == "__main__":
    main()
