"""Downloads the Poly Haven assets (all CC0) used by the harbor section. Usage: fetch_ph.py <out>"""
import hashlib
import json
import os
import sys
import urllib.request

HDRI = ("qwantani_moonrise_puresky", "4k")
TEXTURES = ["asphalt_02", "concrete_floor_worn_001", "rusty_metal_02", "corrugated_iron_02"]
MODELS = ["concrete_road_barrier", "street_lamp_01", "Barrel_01", "barrel_03",
          "wooden_crate_02", "old_tyre", "utility_box_02", "power_box_01", "metal_trash_can", "fire_hydrant"]


def get(url):
    request = urllib.request.Request(url, headers={"User-Agent": "race-asset-fetch"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


def save(entry, path):
    if os.path.exists(path) and hashlib.md5(open(path, "rb").read()).hexdigest() == entry["md5"]:
        return
    data = get(entry["url"])
    if hashlib.md5(data).hexdigest() != entry["md5"]:
        raise SystemExit(f"checksum mismatch for {path}")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def files(asset):
    return json.loads(get(f"https://api.polyhaven.com/files/{asset}"))


if __name__ == "__main__":
    out = sys.argv[1]
    credits = {}
    save(files(HDRI[0])["hdri"][HDRI[1]]["hdr"], f"{out}/sky.hdr")
    for name in TEXTURES:
        info = files(name)
        for key, short in (("Diffuse", "diff"), ("nor_gl", "normal"), ("Rough", "rough")):
            save(info[key]["2k"]["jpg"], f"{out}/tex/{name}_{short}.jpg")
    for name in MODELS:
        entry = files(name)["gltf"]["1k"]["gltf"]
        save(entry, f"{out}/models/{name}/{name}.gltf")
        for relative, sub in entry["include"].items():
            if ".." in relative or relative.startswith("/"):
                raise SystemExit("unexpected path " + relative)
            save(sub, f"{out}/models/{name}/{relative}")
    for name in [HDRI[0]] + TEXTURES + MODELS:
        info = json.loads(get(f"https://api.polyhaven.com/info/{name}"))
        credits[name] = ", ".join(info.get("authors", {}))
    with open(f"{out}/authors.json", "w") as f:
        json.dump(credits, f, indent=1)
    print("fetched")
