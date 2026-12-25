#!/usr/bin/env python3
"""Contract check for every car (no Blender or Godot needed).

    python3 tests/cars/test_car_assets.py
"""

import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NODES = ["Body", "Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"]
MATERIALS = ["paint", "glass", "trim", "tire", "rim", "light_front", "light_rear"]
MAX_TRIANGLES = 150_000
MAX_BODY_MATERIALS, MAX_WHEEL_MATERIALS = 15, 3
FAR_TRIANGLES = 10_600      # 10k plus the wing, plate and pipes asked for by performance
FAR_MATERIALS = {"paint", "glass", "trim", "rim", "light_front", "light_rear"}
MAX_BYTES = 25_000_000
MAX_TEXTURE = 2048


def read_glb(path):
    data = path.read_bytes()
    length = struct.unpack("<I", data[12:16])[0]
    return json.loads(data[20:20 + length]), data[28 + length:]


def check_far(path, main_nodes, expect):
    if not path.exists():
        expect(False, "far model missing")
        return
    gltf, _ = read_glb(path)
    names = [m["name"] for m in gltf["materials"]]
    expect(set(names) <= FAR_MATERIALS, "far model materials %s" % sorted(set(names) - FAR_MATERIALS))
    for mat in gltf["materials"]:
        expect(mat.get("alphaMode", "OPAQUE") == "OPAQUE" or mat["name"] == "glass",
               "far %s must be opaque" % mat["name"])
    nodes = {n.get("name"): n for n in gltf["nodes"]}
    expect(sorted(nodes) == sorted(NODES), "far nodes are %s" % sorted(nodes))
    count = 0
    for name, node in nodes.items():
        for prim in gltf["meshes"][node["mesh"]]["primitives"]:
            count += gltf["accessors"][prim["indices"]]["count"] // 3
        moved = node.get("translation", [0, 0, 0])
        ref = main_nodes.get(name, {}).get("translation", [0, 0, 0])
        expect(all(abs(a - b) < 0.001 for a, b in zip(moved, ref)), "far %s is misplaced" % name)
    expect(count <= FAR_TRIANGLES, "far model has %d triangles" % count)


def check(car_id):
    errors = []

    def expect(ok, text):
        if not ok:
            errors.append("%s: %s" % (car_id, text))

    info = json.loads((ROOT / "data" / "cars" / (car_id + ".json")).read_text())
    for key in ("id", "name", "class", "model", "mass_kg", "top_speed_kmh", "accel_0_100_s",
                "handling", "braking", "nitro", "wheelbase_m", "track_width_m",
                "wheel_radius_m", "price", "default_color"):
        expect(key in info, "json key %s missing" % key)
    for key in ("handling", "braking", "nitro"):
        expect(0 <= info.get(key, -1) <= 1, "%s outside 0..1" % key)
    expect(info.get("id") == car_id, "json id differs from file name")
    expect(re.fullmatch(r"#[0-9a-f]{6}", info.get("default_color", "")), "bad default_color")

    path = ROOT / info["model"].removeprefix("res://")
    expect(path.stat().st_size <= MAX_BYTES, "file too large")
    gltf, binary = read_glb(path)

    for image in gltf.get("images", []):
        view = gltf["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        head = binary[start:start + 24]
        expect(head[:8] == b"\x89PNG\r\n\x1a\n", "texture is not PNG")
        width, height = struct.unpack(">II", head[16:24])
        expect(max(width, height) <= MAX_TEXTURE, "texture %dx%d too large" % (width, height))

    for material in gltf["materials"]:
        glows = material.get("emissiveTexture") or any(material.get("emissiveFactor", [0]))
        expect(not glows or material["name"] in ("light_front", "light_rear", "trim_signal"),
               "%s must not glow" % material["name"])

    nodes = {n.get("name"): n for n in gltf["nodes"]}
    roots = [gltf["nodes"][i].get("name") for i in gltf["scenes"][0]["nodes"]]
    expect(sorted(roots) == sorted(NODES), "root nodes are %s" % roots)
    names = [m["name"] for m in gltf["materials"]]
    for name in MATERIALS:
        expect(name in names, "material %s missing" % name)
    for name in names:
        expect(name in MATERIALS or name.split("_")[0] in ("paint", "trim", "tire", "rim"),
               "material %s has no contract prefix" % name)

    triangles, light_z = 0, {}
    for node_name in NODES:
        node = nodes.get(node_name)
        if node is None:
            expect(False, "node %s missing" % node_name)
            continue
        expect(not ({"rotation", "scale", "matrix"} & set(node)), "%s is transformed" % node_name)
        lows, highs = [], []
        used = len(gltf["meshes"][node["mesh"]]["primitives"])
        limit = MAX_WHEEL_MATERIALS if node_name.startswith("Wheel_") else MAX_BODY_MATERIALS
        expect(used <= limit, "%s draws %d materials" % (node_name, used))
        for prim in gltf["meshes"][node["mesh"]]["primitives"]:
            triangles += gltf["accessors"][prim["indices"]]["count"] // 3
            box = gltf["accessors"][prim["attributes"]["POSITION"]]
            lows.append(box["min"])
            highs.append(box["max"])
            material = names[prim["material"]]
            if material.startswith("light_"):
                light_z[material] = (box["min"][2] + box["max"][2]) / 2
        low = [min(v[i] for v in lows) for i in range(3)]
        high = [max(v[i] for v in highs) for i in range(3)]
        if node_name.startswith("Wheel_"):
            x, y, z = node["translation"]
            front, right = node_name[-2] == "F", node_name[-1] == "R"
            expect((z < 0) == front, "%s: front must be -Z" % node_name)
            expect((x > 0) == right, "%s: right must be +X" % node_name)
            expect(abs(y - info["wheel_radius_m"]) < 0.005, "%s: hub height" % node_name)
            expect(abs(y + low[1]) < 0.005, "%s: not on the ground" % node_name)
            expect(abs(low[1] + high[1]) < 0.01 and abs(low[2] + high[2]) < 0.01,
                   "%s: origin not in the hub" % node_name)
        else:
            expect(low[1] > 0.0, "body reaches below the ground")
    expect(triangles <= MAX_TRIANGLES, "%d triangles" % triangles)
    check_far(path.with_name(car_id + "_far.glb"), nodes, expect)
    expect(light_z.get("light_front", 0) < 0, "headlamps must be at -Z")
    expect(light_z.get("light_rear", 0) > 0, "tail lamps must be at +Z")
    wheelbase = nodes["Wheel_RL"]["translation"][2] - nodes["Wheel_FL"]["translation"][2]
    expect(abs(wheelbase - info["wheelbase_m"]) < 0.01, "wheelbase differs from json")
    track = nodes["Wheel_FR"]["translation"][0] - nodes["Wheel_FL"]["translation"][0]
    expect(abs(track - info["track_width_m"]) < 0.01, "track width differs from json")
    print("%s: %d triangles, %.1f MB" % (car_id, triangles, path.stat().st_size / 1e6))
    return errors


def main():
    ids = sorted(p.stem for p in (ROOT / "data" / "cars").glob("*.json"))
    errors = [e for car_id in ids for e in check(car_id)]
    for car_id in ids:
        for preview in (ROOT / "docs" / "previews" / "cars").glob(car_id + "*"):
            if preview.stat().st_size > 300_000:
                errors.append("%s is larger than 300 KB" % preview.name)
    print("\n".join(errors) or "OK: %d car(s)" % len(ids))
    return 1 if errors or not ids else 0


if __name__ == "__main__":
    sys.exit(main())
