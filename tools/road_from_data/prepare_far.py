"""Terrain and land cover far around a track, for the horizon: DGM1 thinned to 25 m per 2 km tile
and the forest, field and settlement polygons of Overture (OpenStreetMap)."""
import json, os, pickle, shutil, threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import geodata
import prepare
import route

FAR_M = 2800.0
CELL = 25


def fetch_cover(box, release):
    import pyarrow.compute as pc, pyarrow.dataset as ds, pyarrow.fs as fs
    s3 = fs.S3FileSystem(anonymous=True, region="us-west-2", proxy_options=os.environ.get("HTTPS_PROXY"),
                         tls_ca_file_path=os.environ.get("SSL_CERT_FILE"))
    x0, y0, x1, y1 = box
    hit = ((pc.field("bbox", "xmin") < x1) & (pc.field("bbox", "xmax") > x0)
           & (pc.field("bbox", "ymin") < y1) & (pc.field("bbox", "ymax") > y0))
    out = []
    for kind in ("land", "land_use"):
        data = ds.dataset("%s/release/%s/theme=base/type=%s/" % (route.BUCKET, release, kind),
                          filesystem=s3, format="parquet")
        for r in data.to_table(columns=["subtype", "class", "geometry"], filter=hit).to_pylist():
            out.append((r["subtype"], r["class"], r["geometry"]))
    return out


def prepare_far(cfg, cache, line, log=print):
    """`line` is the route as (lon, lat) pairs."""
    work = os.path.join(cache, cfg["id"], "far")
    raw = os.path.join(cache, "raw_far")
    os.makedirs(work, exist_ok=True)
    xy = prepare.dense_utm(line, 50.0)
    if not os.path.exists(work + "/cover.pkl"):
        lon, lat = zip(*line)
        box = (min(lon) - 0.04, min(lat) - 0.028, max(lon) + 0.04, max(lat) + 0.028)
        pickle.dump(fetch_cover(box, cfg["release"] or route.latest_release()), open(work + "/cover.pkl", "wb"))
        log("land cover fetched")
    wanted = set()
    for x, y in xy:
        for tile in geodata.tiles_for((x - FAR_M, y - FAR_M, x + FAR_M, y + FAR_M)):
            wanted.add(tile)
    centres = {t: np.array([t[0] * 1000 + 1000, t[1] * 1000 + 1000]) for t in wanted}
    wanted = [t for t in sorted(wanted) if np.linalg.norm(xy - centres[t], axis=1).min() < FAR_M + 1000]

    parsing = threading.Lock()  # numpy's text reader crawls when several threads use it

    def one(tile):
        done = work + "/dgm_%d_%d.npy" % tile
        if os.path.exists(done):
            return
        try:
            folder = geodata.fetch_product(raw, tile, "dgm")
        except OSError as e:  # a tile outside the state: the horizon just ends there
            log("no terrain for tile %d %d (%s)" % (tile[0], tile[1], type(e).__name__))
            return
        with parsing:
            a = prepare.read_rasters(folder, tile, 1.0, 1)
        n = 2000 // CELL
        blocks = a.reshape(n, CELL, n, CELL)
        count = (blocks > 0).sum((1, 3))
        small = np.where(count > 0, blocks.sum((1, 3)) / np.maximum(count, 1), 0).astype(np.float32)
        np.save(done + ".tmp.npy", small)
        os.replace(done + ".tmp.npy", done)
        shutil.rmtree(folder)
        log("far tile %d %d" % tile)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, wanted))
    return {"work": work, "tiles": wanted}


if __name__ == "__main__":
    cfg = prepare.load_config(os.path.dirname(os.path.abspath(__file__)) + "/configs/b14_sulzbach.json")
    cache = os.path.expanduser("~/.cache/road_from_data")
    line = json.load(open("%s/%s/route.json" % (cache, cfg["id"])))[0]["pts"]
    prepare_far(cfg, cache, line)
    print("DONE")
