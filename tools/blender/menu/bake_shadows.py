"""Soft contact shadow of every car, path traced: a top view of a white floor
under an even sky, with the car invisible to the camera.

    python3 tools/blender/menu/bake_shadows.py

The picture covers 4 x 7 m around the car (front at the top), white is open
floor. It does not depend on where the light comes from, so it can turn with
the car on the turntable.
"""
import os

import bpy
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
OUT = os.path.join(ROOT, "src", "ui", "studio", "shadow")
CARS = ["axon", "korvid", "lumo", "strix", "tarva", "zephra"]
SIZE = (256, 448)


def bake(car):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    world = bpy.data.worlds.new("even")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
    scene.world = world
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "assets", "cars", car, car + ".glb"))
    for obj in set(bpy.data.objects) - before:
        obj.visible_camera = False
    bpy.ops.mesh.primitive_plane_add(size=20.0)
    floor = bpy.data.materials.new("floor")
    floor.use_nodes = True
    shader = floor.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (0.5, 0.5, 0.5, 1)
    shader.inputs["Roughness"].default_value = 1.0
    shader.inputs["Specular IOR Level"].default_value = 0.0
    bpy.context.object.data.materials.append(floor)
    camera = bpy.data.cameras.new("top")
    camera.type = "ORTHO"
    camera.ortho_scale = 7.0
    holder = bpy.data.objects.new("top", camera)
    scene.collection.objects.link(holder)
    holder.location = (0, 0, 8)
    scene.camera = holder
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 96
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = SIZE
    scene.view_settings.view_transform = "Standard"
    path = os.path.join(OUT, car + ".png")
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)

    image = bpy.data.images.load(path, check_existing=False)
    pixels = np.array(image.pixels[:], np.float32).reshape(SIZE[1], SIZE[0], 4)[:, :, 0]
    light = ((pixels + 0.055) / 1.055) ** 2.4
    # The corners are open floor.
    ratio = np.clip(light / np.median(light[:12, :12]), 0.0, 1.0)
    out = bpy.data.images.new("shadow", SIZE[0], SIZE[1], alpha=True)
    out.colorspace_settings.name = "Non-Color"
    out.pixels = np.dstack([ratio, ratio, ratio, np.ones_like(ratio)]).astype(np.float32).ravel()
    out.filepath_raw = path
    out.file_format = "PNG"
    out.save()
    print("baked", car, flush=True)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name in CARS:
        bake(name)
