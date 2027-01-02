"""Download, cache and load free geodata (LGL Baden-Wuerttemberg open data, Mapillary, OSM).
Everything is cached per LGL 2 km tile under <cache>/32_<x>_<y>/ and may be deleted at any time."""
import glob, json, math, os, shutil, time, urllib.parse, urllib.request, zipfile
import xml.etree.ElementTree as ET
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
LGL = "https://opengeodata.lgl-bw.de/data"
PRODUCTS = {  # name: (url pattern, wanted file suffixes)
    "dgm": ("dgm/dgm1_32_{x}_{y}_2_bw.zip", (".xyz",)),
    "dom": ("dom1/dom1_32_{x}_{y}_2_bw.zip", (".tif", ".tfw")),
    "lod2": ("lod2/LoD2_32_{x}_{y}_2_bw.zip", (".gml",)),
    "dop": ("dop20/dop20rgb_32_{x}_{y}_2_bw.zip", (".tif", ".tfw")),
}
UA = {"User-Agent": "geo-scene-pipeline"}


def utm32(lat, lon):
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    a, f, k0 = 6378137.0, 1 / 298.257222101, 0.9996
    e2 = f * (2 - f); ep = e2 / (1 - e2)
    p, l = np.radians(lat), np.radians(lon - 9.0)
    n = a / np.sqrt(1 - e2 * np.sin(p) ** 2)
    t = np.tan(p) ** 2; c = ep * np.cos(p) ** 2; A = np.cos(p) * l
    m = a * ((1 - e2/4 - 3*e2**2/64 - 5*e2**3/256) * p - (3*e2/8 + 3*e2**2/32 + 45*e2**3/1024) * np.sin(2*p)
             + (15*e2**2/256 + 45*e2**3/1024) * np.sin(4*p) - (35*e2**3/3072) * np.sin(6*p))
    x = k0 * n * (A + (1-t+c)*A**3/6 + (5-18*t+t*t+72*c-58*ep)*A**5/120) + 500000
    y = k0 * (m + n*np.tan(p)*(A*A/2 + (5-t+9*c+4*c*c)*A**4/24 + (61-58*t+t*t+600*c-330*ep)*A**6/720))
    return x, y


def latlon(x, y):
    """Inverse of utm32 (two Newton steps, good to centimetres)."""
    lat, lon = y / 111132.0, 9.0 + (x - 500000) / (111320.0 * math.cos(math.radians(y / 111132.0)))
    for _ in range(4):
        px, py = utm32(lat, lon)
        lat += (y - float(py)) / 111132.0
        lon += (x - float(px)) / (111320.0 * math.cos(math.radians(lat)))
    return lat, lon


def download(url, path, log=print):
    if os.path.exists(path):
        return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    req = urllib.request.Request(url, headers=UA)
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=600) as r, open(path + ".part", "wb") as f:
                shutil.copyfileobj(r, f)
            break
        except OSError:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)
    os.replace(path + ".part", path)
    log("downloaded %s (%.1f MB)" % (url.split("?")[0].split("/")[-1], os.path.getsize(path) / 1e6))
    return path


def tiles_for(bbox):
    """LGL 2 km tiles (odd easting km, even northing km) touching bbox = (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = bbox
    fx = lambda v: int((v / 1000 - 1) // 2 * 2 + 1)
    fy = lambda v: int(v / 1000 // 2 * 2)
    return [(x, y) for x in range(fx(x0), fx(x1) + 1, 2) for y in range(fy(y0), fy(y1) + 1, 2)]


def fetch_product(cache, tile, name):
    x, y = tile
    d = os.path.join(cache, "32_%d_%d" % tile, name)
    pattern, suffixes = PRODUCTS[name]
    if os.path.exists(d + "/.done"):
        return d
    os.makedirs(d, exist_ok=True)
    z = download(LGL + "/" + pattern.format(x=x, y=y), d + "/tile.zip")
    with zipfile.ZipFile(z) as zf:
        for info in zf.infolist():
            base = os.path.basename(info.filename)  # flatten; never trust paths inside archives
            if base and base.lower().endswith(suffixes):
                with zf.open(info) as src, open(os.path.join(d, base), "wb") as dst:
                    shutil.copyfileobj(src, dst)
    os.remove(z)
    open(d + "/.done", "w").close()
    return d


class Raster:
    """North-up grid: data[row, col], row 0 = north edge."""
    def __init__(self, bbox, res, bands=0, dtype=np.float32):
        self.x0, self.y0, self.x1, self.y1 = bbox
        self.res = res
        w, h = int(round((self.x1 - self.x0) / res)), int(round((self.y1 - self.y0) / res))
        self.d = np.zeros((h, w, bands) if bands else (h, w), dtype)

    def paste(self, im, left, top, res):
        """Paste array whose top-left pixel corner is at (left, top), same or different resolution."""
        if res != self.res:
            step = self.res / res
            im = im[int(step // 2)::int(round(step)), int(step // 2)::int(round(step))]
        col, row = int(round((left - self.x0) / self.res)), int(round((self.y1 - top) / self.res))
        r0, c0 = max(row, 0), max(col, 0)
        r1, c1 = min(row + im.shape[0], self.d.shape[0]), min(col + im.shape[1], self.d.shape[1])
        if r1 > r0 and c1 > c0:
            self.d[r0:r1, c0:c1] = im[r0 - row:r1 - row, c0 - col:c1 - col]

    def __call__(self, x, y):
        """Nearest / bilinear sample at UTM coordinates (arrays allowed)."""
        fx = np.clip((np.asarray(x, float) - self.x0) / self.res - 0.5, 0, self.d.shape[1] - 1.001)
        fy = np.clip((self.y1 - np.asarray(y, float)) / self.res - 0.5, 0, self.d.shape[0] - 1.001)
        i, j = fx.astype(int), fy.astype(int)
        u, v = fx - i, fy - j
        d = self.d
        if d.ndim == 3:
            u, v = u[..., None], v[..., None]
        return d[j, i] * (1-u) * (1-v) + d[j, i+1] * u * (1-v) + d[j+1, i] * (1-u) * v + d[j+1, i+1] * u * v


def load_rasters(cache, bbox):
    dgm, dom = Raster(bbox, 1.0), Raster(bbox, 1.0)
    dop = Raster(bbox, 0.2, 3, np.uint8)
    for t in tiles_for(bbox):
        for f in glob.glob(fetch_product(cache, t, "dgm") + "/*.xyz"):
            a = np.fromfile(f, sep=" ").reshape(-1, 3)
            col = np.floor(a[:, 0] - bbox[0]).astype(int); row = np.floor(bbox[3] - a[:, 1]).astype(int)
            m = (col >= 0) & (col < dgm.d.shape[1]) & (row >= 0) & (row < dgm.d.shape[0])
            dgm.d[row[m], col[m]] = a[m, 2]
        for name, r in (("dom", dom), ("dop", dop)):
            for f in glob.glob(fetch_product(cache, t, name) + "/*.tif"):
                w = [float(v) for v in open(f[:-4] + ".tfw").read().split()]
                left, top = w[4] - w[0] / 2, w[5] - w[3] / 2
                if left + 1000 < bbox[0] or left > bbox[2] or top < bbox[1] or top - 1000 > bbox[3]:
                    continue
                im = Image.open(f)
                r.paste(np.asarray(im.convert("RGB")) if name == "dop" else np.asarray(im), left, top, w[0])
    assert (dgm.d > 0).mean() > 0.98, "terrain tiles do not cover the area"
    return dgm, dom, dop


def load_buildings(cache, bbox):
    out = []
    tag = lambda el: el.tag.split("}")[-1]
    for t in tiles_for(bbox):
        for f in sorted(glob.glob(fetch_product(cache, t, "lod2") + "/*.gml")):
            for _, el in ET.iterparse(f):
                if tag(el) != "Building":
                    continue
                b = {"id": el.get("{http://www.opengis.net/gml}id"), "roofType": "", "surf": []}
                for s in el.iter():
                    k = tag(s)
                    if k == "roofType" and not b["roofType"]:
                        b["roofType"] = s.text
                    elif k in ("RoofSurface", "WallSurface", "GroundSurface"):
                        for pl in s.iter():
                            if tag(pl) == "exterior":
                                for q in pl.iter():
                                    if tag(q) == "posList":
                                        b["surf"].append((k[0], np.array(q.text.split(), float).reshape(-1, 3)[:-1]))
                if b["surf"]:
                    o = np.vstack([p for _, p in b["surf"]])
                    c = o[:, :2].mean(0)
                    if bbox[0] < c[0] < bbox[2] and bbox[1] < c[1] < bbox[3]:
                        b["c"], b["zmin"], b["zmax"] = c, float(o[:, 2].min()), float(o[:, 2].max())
                        out.append(b)
                el.clear()
    return out


def load_road(path, start, end, cache):
    """Road centre line(s) as UTM arrays: from --road file, else OSM Overpass, else straight start-end line."""
    if path:
        j = json.load(open(path))
        lines = ([f["geometry"]["coordinates"] for f in j["features"]] if isinstance(j, dict)
                 else [r["pts"] for r in j])
        src = "road file"
    else:
        lat, lon = (start[0] + end[0]) / 2, (start[1] + end[1]) / 2
        q = "[out:json];way(around:400,%f,%f)[highway~'^(trunk|primary|secondary|tertiary|residential)$'];out geom;" % (lat, lon)
        try:
            f = download("https://overpass-api.de/api/interpreter?" + urllib.parse.urlencode({"data": q}),
                         os.path.join(cache, "osm", "%.4f_%.4f.json" % (lat, lon)))
            lines = [[[p["lon"], p["lat"]] for p in e["geometry"]] for e in json.load(open(f))["elements"]]
            src = "OSM"
        except OSError:
            lines = [[[start[1], start[0]], [end[1], end[0]]]]
            src = "straight line start-end (no road source reachable)"
    out = [np.stack(utm32([p[1] for p in l], [p[0] for p in l]), 1) for l in lines if len(l) > 1]
    return out, src


class Mapillary:
    def __init__(self, token_file, cache):
        self.token = open(token_file).read().strip() if token_file else os.environ.get("MAPILLARY_TOKEN", "")
        self.cache = os.path.join(cache, "mapillary")

    def _get(self, path, **params):
        params["access_token"] = self.token
        url = "https://graph.mapillary.com/%s?%s" % (path, urllib.parse.urlencode(params))
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                return json.load(r)
        except OSError as e:  # never print the URL: it carries the token
            raise RuntimeError("Mapillary request failed: %s %s" % (type(e).__name__, getattr(e, "code", ""))) from None

    def cached(self, name, path, **params):
        f = os.path.join(self.cache, name)
        if not os.path.exists(f):
            if not self.token:
                return None
            os.makedirs(self.cache, exist_ok=True)
            json.dump(self._get(path, **params), open(f, "w"))
        return json.load(open(f))

    def features(self, bbox):
        (la0, lo0), (la1, lo1) = latlon(bbox[0], bbox[1]), latlon(bbox[2], bbox[3])
        j = self.cached("features_%.5f_%.5f.json" % (la0, lo0), "map_features",
                        bbox="%f,%f,%f,%f" % (lo0, la0, lo1, la1), fields="object_value,geometry", limit=2000)
        out = []
        for d in (j or {}).get("data", []):
            lon, lat = d["geometry"]["coordinates"]
            x, y = utm32(lat, lon)
            out.append((d["object_value"], float(x), float(y)))
        return out

    def photo(self, pid):
        fields = "thumb_2048_url,creator,captured_at,width,height,computed_geometry,computed_rotation,camera_parameters"
        j = self.cached("photo_%s.json" % pid, str(int(pid)), fields=fields)
        img = os.path.join(self.cache, "%s.jpg" % int(pid))
        if not os.path.exists(img):
            try:
                download(j["thumb_2048_url"], img, log=lambda *_: None)
            except OSError:  # signed URL expired: refetch the metadata once
                os.remove(os.path.join(self.cache, "photo_%s.json" % pid))
                download(self.cached("photo_%s.json" % pid, str(int(pid)), fields=fields)["thumb_2048_url"], img)
        return j, img


def rodrigues(r):
    r = np.asarray(r, float); t = np.linalg.norm(r)
    if t < 1e-12:
        return np.eye(3)
    k = r / t
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * K @ K
