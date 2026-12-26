"""List all Mapillary photos along a road. usage: python3 fetch_photos.py <road.json> <out.json> [lon0,lat0,lon1,lat1]
road.json: output of ../route.py. Asks for a small box every 60 m, because one request returns at most `limit` photos."""
import collections, datetime, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mlyapi import get

FIELDS = "id,captured_at,compass_angle,computed_compass_angle,geometry,computed_geometry,is_pano,camera_type,width,height,sequence,thumb_2048_url"
box = [float(v) for v in sys.argv[3].split(",")] if len(sys.argv) > 3 else [-180, -90, 180, 90]
pts = []
for r in json.load(open(sys.argv[1])):
    for (x1, y1), (x2, y2) in zip(r["pts"], r["pts"][1:]):
        kx = 111320 * math.cos(math.radians(y1))
        m = math.hypot((x2 - x1) * kx, (y2 - y1) * 111132)
        for i in range(int(m // 60) + 1):
            t = i * 60 / m if m else 0
            p = (x1 + (x2 - x1) * t, y1 + (y2 - y1) * t)
            if box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3] and all(
                    math.hypot((p[0] - q[0]) * kx, (p[1] - q[1]) * 111132) > 50 for q in pts[-40:]):
                pts.append(p)
found, failed = {}, 0
for lon, lat in pts:
    try:
        for im in get("images", bbox="%.6f,%.6f,%.6f,%.6f" % (lon - .0007, lat - .0005, lon + .0007, lat + .0005),
                      limit=500, fields=FIELDS).get("data", []):
            found[im["id"]] = im
    except RuntimeError as e:
        failed += 1; print(e)
json.dump(list(found.values()), open(sys.argv[2], "w"))
month = lambda i: datetime.datetime.fromtimestamp(i["captured_at"] / 1000, datetime.timezone.utc).strftime("%Y-%m")
print("boxes", len(pts), "failed", failed, "photos", len(found), "drives", len({i.get("sequence") for i in found.values()}))
print(sorted(collections.Counter(map(month, found.values())).items()))
