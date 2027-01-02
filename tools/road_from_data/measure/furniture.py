"""Street furniture from Mapillary map features. usage: python3 furniture.py -> data/b14_sulzbach/furniture.json
heading: compass degrees (0 = north, clockwise) the front faces; signs and traffic lights face the cameras that
saw them, lamps face the road. Positions closer to the centre line than KERB are moved out to the kerb."""
import collections
from concurrent.futures import ThreadPoolExecutor

from common import *
from photos import load_photos

REACH, KERB = 25.0, 4.5


def kind(v):
    if v.startswith("object--street-light"):
        return "lamp"
    if v.startswith("object--traffic-light"):
        return "traffic_light"
    if v.startswith("object--trash-can"):
        return "bin"
    if v.startswith("object--support--utility-pole"):
        return "power_pole"
    head = v.split("--")[0]
    if head not in ("regulatory", "warning", "information", "complementary"):
        return None
    if "built-up-area" in v or "city-limit" in v:
        return "sign_town"
    if head == "warning" or "--yield--" in v:
        return "sign_triangle"
    if head == "regulatory" and "priority-road" not in v:
        return "sign_round"
    return "sign_rect"


def main():
    route = Route()
    fields = "id,object_value,object_type,geometry,images"

    def box(p):
        return get("map_features", bbox=bbox_around(p[0], p[1], 40.0), limit=2000, fields=fields).get("data", [])

    def fetch():
        found = {}
        with ThreadPoolExecutor(6) as ex:
            for data in ex.map(box, route.samples(60.0)):
                for d in data:
                    found[d["id"]] = d
        return list(found.values())

    raw = cached("features.json", fetch)
    cam = {}
    for i in load_photos():
        g = i.get("computed_geometry") or i.get("geometry")
        if g:
            cam[i["id"]] = utm32(g["coordinates"][1], g["coordinates"][0])
    items = []
    for d in raw:
        t = kind(d["object_value"])
        if not t:
            continue
        lon, lat = d["geometry"]["coordinates"]
        p = np.array(utm32(lat, lon), float)
        seen = [i["id"] for i in (d.get("images") or {}).get("data", [])]
        views = [np.array(cam[i], float) - p for i in seen if i in cam]
        views = [v / np.linalg.norm(v) for v in views if 2.0 < np.linalg.norm(v) < 60.0]
        items.append({"t": t, "v": d["object_value"], "p": p, "views": views, "n": max(len(seen), 1)})
    # merge duplicates: strongest (most photos) first
    merged = []
    for it in sorted(items, key=lambda i: -i["n"]):
        radius = {"lamp": 6.0, "power_pole": 5.0, "traffic_light": 3.0, "bin": 2.5}.get(it["t"], 3.0)
        for m in merged:
            same = m["t"] == it["t"] and (not it["t"].startswith("sign") or m["v"] == it["v"])
            if same and np.linalg.norm(m["p"] - it["p"]) < radius:
                m["views"] += it["views"]
                break
        else:
            merged.append(it)
    out, moved = [], 0
    dist, lat_off, foot, u, s = route.nearest(np.array([m["p"] for m in merged]))
    for m, d, o, q, uu, ch in zip(merged, dist, lat_off, foot, u, s):
        if d > REACH:
            continue
        p, left = m["p"], np.array([-uu[1], uu[0]])
        side = 1.0 if o >= 0 else -1.0
        if d < KERB:
            p, moved = q + left * side * KERB, moved + 1
        heading = None
        if m["t"] == "lamp":
            f = -left * side
            heading = math.degrees(math.atan2(f[0], f[1])) % 360
        elif m["t"] != "power_pole" and m["t"] != "bin" and m["views"]:
            f = np.mean(m["views"], 0)
            if np.linalg.norm(f) > 0.5:  # views from both directions cancel out: leave unknown
                heading = math.degrees(math.atan2(f[0], f[1])) % 360
        e = {"type": m["t"], "x": round(float(p[0]), 2), "y": round(float(p[1]), 2)}
        if heading is not None:
            e["heading"] = round(heading)
        e["value"] = m["v"]
        out.append((ch, e))
    out = [e for _, e in sorted(out, key=lambda c: c[0])]
    with open(os.path.join(OUT, "furniture.json"), "w") as f:
        f.write("[\n" + ",\n".join(json.dumps(e) for e in out) + "\n]\n")
    print("raw", len(raw), "used kinds", len(items), "merged", len(merged), "within reach", len(out), "moved to kerb", moved)
    print(collections.Counter(e["type"] for e in out), "with heading", sum("heading" in e for e in out))
    print("unused values:", collections.Counter(d["object_value"] for d in raw if not kind(d["object_value"])).most_common(15))


if __name__ == "__main__":
    main()
