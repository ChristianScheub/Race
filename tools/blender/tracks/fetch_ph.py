"""Downloads the Poly Haven assets (all CC0) used by the tracks. Usage: fetch_ph.py <out> <track id>"""
import hashlib
import json
import os
import sys
import urllib.request

SETS = {
    "harbor_night": {"hdri": ("kloppenheim_07_puresky", "2k"),
                     "textures": ["asphalt_pit_lane", "concrete_floor_worn_001", "rusty_metal_02"],
                     "models": ["concrete_road_barrier", "Barrel_01", "barrel_03", "wooden_crate_02", "old_tyre"]},
    "desert_loop": {"hdri": ("qwantani_sunset_puresky", "2k"),
                    "textures": ["asphalt_pit_lane", "concrete_floor_worn_001", "rusty_metal_02", "red_sand", "cliff_side"],
                    "models": ["quiver_tree_02", "shrub_04", "namaqualand_boulder_02", "namaqualand_boulder_05",
                               "concrete_road_barrier", "old_tyre"]},
    "alpine_pass": {"hdri": ("lilienstein", "2k"), "backdrop": "lilienstein",
                    "textures": ["asphalt_02", "concrete_floor_worn_001", "rusty_metal_02",
                                 "forrest_ground_01", "rock_face_03", "snow_02",
                                 "brown_planks_05", "painted_plaster_wall", "grey_roof_tiles", "old_stone_wall"],
                    "models": ["fir_sapling_medium", "rock_moss_set_01", "boulder_01", "grass_medium_02",
                               "tree_small_02", "pine_sapling_small",
                               "fern_02", "shrub_01", "shrub_02"]},
}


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
    out, chosen = sys.argv[1], SETS[sys.argv[2]]
    name, size = chosen["hdri"]
    save(files(name)["hdri"][size]["hdr"], f"{out}/sky_{sys.argv[2]}.hdr")
    if "backdrop" in chosen:
        for size in ("8k",):
            save(files(chosen["backdrop"])["hdri"][size]["hdr"], f"{out}/backdrop_{size}.hdr")
    for name in chosen["textures"]:
        info = files(name)
        for key, short in (("Diffuse", "diff"), ("nor_gl", "normal"), ("Rough", "rough")):
            save(info[key]["2k"]["jpg"], f"{out}/tex/{name}_{short}.jpg")
    for name in chosen["models"]:
        entry = files(name)["gltf"]["1k"]["gltf"]
        save(entry, f"{out}/models/{name}/{name}.gltf")
        for relative, sub in entry["include"].items():
            if ".." in relative or relative.startswith("/"):
                raise SystemExit("unexpected path " + relative)
            save(sub, f"{out}/models/{name}/{relative}")
    print("fetched")
