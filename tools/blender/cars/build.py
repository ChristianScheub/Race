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
import lod              # noqa: E402
import previews         # noqa: E402
import shadow           # noqa: E402
import variants         # noqa: E402
from fleet import CARS  # noqa: E402
from kit import Kit     # noqa: E402

def paint_color(hex_color):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    value = tuple(lin(int(hex_color[i:i + 2], 16)) for i in (1, 3, 5)) + (1.0,)
    bsdf = bpy.data.materials["paint"].node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = value


def build_scene(car_id):
    """Create the car in the Blender scene; returns its spec and measurements."""
    spec = CARS[car_id]
    body, wheels, info = concept.load(spec["name"].upper())
    details.apply(body, {**spec.get("style", {}), "lid": "shape" not in spec})
    if spec.get("paint_roof"):
        variants.paint_roof(body)
    paint_color(spec["color"])
    if "shape" in spec:
        variants.apply_warp(body, wheels, spec["shape"])
        design, finish, dish = spec["rim"]
        for wheel in wheels.values():
            variants.replace_rim(wheel, design, finish, dish)
        kit = Kit(body)
        spec["extras"](kit)
        kit.finish()
    bpy.context.view_layer.update()
    fl, rl, fr = (wheels[n].location for n in ("Wheel_FL", "Wheel_RL", "Wheel_FR"))
    info = {"wheelbase_m": round(fl.y - rl.y, 3), "track_width_m": round(fr.x - fl.x, 3),
            "wheel_radius_m": round(fl.z, 3)}
    return spec, info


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
    outlines = Path(tempfile.mkdtemp())
    for car_id in args.ids or CARS:
        spec, info = build_scene(car_id)
        body = bpy.data.objects["Body"]
        wheels = {n: bpy.data.objects[n] for n in ("Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR")}
        body = lod.optimise(body, wheels)
        path = export(car_id, spec, info)
        shadow.bake(path.with_name(car_id + "_shadow.png"))
        tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons)
                   for o in bpy.context.scene.objects if o.type == "MESH")
        far = lod.export_far(body, wheels, path.with_name(car_id + "_far.glb"))
        print("%s far: %d triangles" % (car_id, far), flush=True)
        print("%s: %d triangles, %.2f MB, %s" % (car_id, tris, path.stat().st_size / 1e6, info),
              flush=True)
        if args.render:
            with tempfile.TemporaryDirectory() as tmp:
                previews.make(car_id, ROOT / "docs" / "previews" / "cars", Path(tmp),
                              colour_sheet=car_id == "axon")
            previews.silhouette(outlines / (car_id + ".png"))
    if args.render and not args.ids:
        previews.silhouette_sheet([(CARS[c]["name"], outlines / (c + ".png")) for c in CARS],
                                  ROOT / "docs" / "previews" / "cars" / "silhouettes.png")


if __name__ == "__main__":
    main()
