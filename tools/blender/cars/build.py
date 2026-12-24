#!/usr/bin/env python3
"""Build the cars: assets/cars/<id>/<id>.glb, data/cars/<id>.json and previews.

    python3 tools/blender/cars/build.py              # models and data
    python3 tools/blender/cars/build.py --render     # plus preview images

Needs Blender as a Python module (``pip install bpy numpy pillow``).
"""

import argparse
import json
import sys
import tempfile
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))

import concept          # noqa: E402
import details          # noqa: E402
import previews         # noqa: E402
import shadow           # noqa: E402

CARS = {
    "axon": {"name": "Axon One", "class": "A", "price": 120000, "color": "#d40000",
             "stats": {"mass_kg": 1500, "top_speed_kmh": 345, "accel_0_100_s": 2.7,
                       "handling": 0.9, "braking": 0.9, "nitro": 0.85}},
}


def export(car_id, spec, info):
    out = ROOT / "assets" / "cars" / car_id / (car_id + ".glb")
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB", export_yup=True,
                              export_animations=False, export_normals=True,
                              export_texcoords=True)
    data = {"id": car_id, "name": spec["name"], "class": spec["class"],
            "model": "res://assets/cars/%s/%s.glb" % (car_id, car_id)}
    data.update(spec["stats"])
    data.update(info)
    data.update({"price": spec["price"], "default_color": spec["color"]})
    path = ROOT / "data" / "cars" / (car_id + ".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*", default=[])
    ap.add_argument("--render", action="store_true", help="write preview images")
    args = ap.parse_args()
    for car_id in args.ids or CARS:
        spec = CARS[car_id]
        body, _, info = concept.load(spec["name"].upper())
        details.apply(body)
        path = export(car_id, spec, info)
        shadow.bake(path.with_name(car_id + "_shadow.png"))
        tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons)
                   for o in bpy.context.scene.objects if o.type == "MESH")
        print("%s: %d triangles, %.2f MB, %s" % (car_id, tris, path.stat().st_size / 1e6, info),
              flush=True)
        if args.render:
            with tempfile.TemporaryDirectory() as tmp:
                previews.make(car_id, ROOT / "docs" / "previews" / "cars", Path(tmp))


if __name__ == "__main__":
    main()
