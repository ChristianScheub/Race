"""List all Mapillary photos along the route (cached). usage: python3 photos.py"""
import collections, datetime
from concurrent.futures import ThreadPoolExecutor

from common import *

FIELDS = ("id,captured_at,computed_compass_angle,compass_angle,computed_geometry,computed_rotation,"
          "camera_parameters,camera_type,is_pano,width,height,sequence,quality_score")


def box(p, r=95.0, depth=0):
    """Photos in a square (wide enough for side streets); split it when the answer hits the limit or is refused."""
    try:
        data = get("images", bbox=bbox_around(p[0], p[1], r), limit=2000, fields=FIELDS).get("data", [])
    except RuntimeError:
        if depth >= 3:
            raise
        data = None
    if data is None or len(data) >= 2000 and depth < 3:
        data = [i for dx in (-.5, .5) for dy in (-.5, .5)
                for i in box((p[0] + dx * r, p[1] + dy * r), r / 2, depth + 1)]
    return data


def load_photos():
    def fetch():
        found = {}
        with ThreadPoolExecutor(6) as ex:
            for data in ex.map(box, Route().samples(120.0)):
                for im in data:
                    found[im["id"]] = im
        return list(found.values())
    return cached("photos.json", fetch)


def month(i):
    return datetime.datetime.fromtimestamp(i["captured_at"] / 1000, datetime.timezone.utc).strftime("%Y-%m")


if __name__ == "__main__":
    ph = load_photos()
    print("photos", len(ph), "drives", len({i.get("sequence") for i in ph}), "length_m", round(Route().length))
    print(sorted(collections.Counter(map(month, ph)).items()))
