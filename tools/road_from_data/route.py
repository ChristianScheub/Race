"""Ordered centre line of a real road between two points, from Overture Maps (public S3 bucket, no key).
usage: python3 route.py --start lat,lon --end lat,lon --ref B14 --out route.json
Output format fits build.py --road: [{"pts": [[lon, lat], ...]}]. One-way streets are not respected.
Needs: pip install pyarrow numpy. Data: (c) OpenStreetMap contributors, Overture Maps Foundation (ODbL)."""
import argparse, collections, heapq, json, math, os, re, struct, urllib.request

import numpy as np

from geodata import tiles_for, utm32

BUCKET = "overturemaps-us-west-2"


def latest_release():
    """Overture deletes old releases after a while, so look up the newest one."""
    url = "https://%s.s3.us-west-2.amazonaws.com/?list-type=2&prefix=release/&delimiter=/" % BUCKET
    with urllib.request.urlopen(url, timeout=60) as r:
        return sorted(re.findall(r"release/(\d{4}-\d\d-\d\d\.\d+)/", r.read().decode()))[-1]


def segments(box, ref, release):
    import pyarrow.compute as pc, pyarrow.dataset as ds, pyarrow.fs as fs
    s3 = fs.S3FileSystem(anonymous=True, region="us-west-2", proxy_options=os.environ.get("HTTPS_PROXY"),
                         tls_ca_file_path=os.environ.get("SSL_CERT_FILE"))
    data = ds.dataset("%s/release/%s/theme=transportation/type=segment/" % (BUCKET, release), filesystem=s3, format="parquet")
    x0, y0, x1, y1 = box
    hit = ((pc.field("bbox", "xmin") < x1) & (pc.field("bbox", "xmax") > x0)
           & (pc.field("bbox", "ymin") < y1) & (pc.field("bbox", "ymax") > y0))
    want = ref.replace(" ", "").upper()
    for r in data.to_table(columns=["routes", "geometry"], filter=hit).to_pylist():
        if any((x.get("ref") or "").replace(" ", "").upper() in (want, want.lstrip("ABKL")) for x in r["routes"] or []):
            g = r["geometry"]; e = "<" if g[0] == 1 else ">"
            n = struct.unpack(e + "I", g[5:9])[0]
            yield [struct.unpack(e + "dd", g[9 + 16 * i:25 + 16 * i]) for i in range(n)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--start", required=True); p.add_argument("--end", required=True)
    p.add_argument("--ref", required=True); p.add_argument("--out", required=True)
    p.add_argument("--release"); p.add_argument("--margin", type=float, default=0.03, help="degrees around the box")
    p.add_argument("--bridge", type=float, default=60.0, help="close gaps between road ends up to this many metres")
    a = p.parse_args()
    s, e = ([float(v) for v in t.split(",")] for t in (a.start, a.end))
    m = a.margin
    box = (min(s[1], e[1]) - m, min(s[0], e[0]) - m, max(s[1], e[1]) + m, max(s[0], e[0]) + m)
    segs = list(segments(box, a.ref, a.release or latest_release()))
    key = lambda q: (round(q[0], 6), round(q[1], 6))
    graph = collections.defaultdict(dict)
    dist = lambda u, v: math.hypot((u[0] - v[0]) * 111320 * math.cos(math.radians(u[1])), (u[1] - v[1]) * 111132)
    for pts in segs:
        for u, v in zip(map(key, pts), map(key, pts[1:])):
            if u != v:
                graph[u][v] = graph[v][u] = dist(u, v)
    ends = [n for n in graph if len(graph[n]) == 1]  # bridge small gaps where the ref is missing on a piece
    for i, u in enumerate(ends):
        for v in ends[i + 1:]:
            if dist(u, v) <= a.bridge:
                graph[u].setdefault(v, 5 * dist(u, v)); graph[v].setdefault(u, 5 * dist(u, v))
    near = lambda q: min(graph, key=lambda n: dist(n, (q[1], q[0])))
    src, dst = near(s), near(e)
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
        raise SystemExit("no connected %s between the points (%d segments); raise --bridge" % (a.ref, len(segs)))
    path = [dst]
    while path[-1] != src:
        path.append(prev[path[-1]])
    path.reverse()
    json.dump([{"pts": path}], open(a.out, "w"))
    en = np.array([utm32(la, lo) for lo, la in path])
    tiles = {t for x, y in en for t in tiles_for((x - 250, y - 250, x + 250, y + 250))}
    print("%.1f km, %d points, %d LGL tiles of 2 km, start off by %.0f m, end off by %.0f m"
          % (sum(dist(u, v) for u, v in zip(path, path[1:])) / 1000, len(path), len(tiles),
             dist(src, (s[1], s[0])), dist(dst, (e[1], e[0]))))


if __name__ == "__main__":
    main()
