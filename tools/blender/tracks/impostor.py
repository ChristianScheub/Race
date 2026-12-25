"""Renders a scanned tree from the side into a transparent picture for distant and roadside cards."""
import math
import os

import bpy
import numpy as np
from PIL import Image
import mathutils


def render(sources, model, out, variant=0, size=(512, 1024)):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(sources, "models", model, model + ".gltf"))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    bpy.context.view_layer.update()
    # the set holds several plants side by side: keep the tallest one
    def height(o):
        return max((o.matrix_world @ mathutils.Vector(c)).z for c in o.bound_box)
    keep = sorted(meshes, key=height, reverse=True)[variant % len(meshes)]
    for o in meshes:
        o.hide_render = o is not keep
    pts = [keep.matrix_world @ mathutils.Vector(c) for c in keep.bound_box]
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    tall = hi[2] - lo[2]
    wide = max(hi[0] - lo[0], hi[1] - lo[1])
    scene = bpy.context.scene
    camera = bpy.data.cameras.new("c")
    camera.type = "ORTHO"
    frame = max(tall, wide * size[1] / size[0]) * 1.02
    camera.ortho_scale = frame
    ob = bpy.data.objects.new("c", camera)
    ob.location = ((lo[0] + hi[0]) / 2, lo[1] - 20, lo[2] + frame / 2)
    ob.rotation_euler = (math.pi / 2, 0, 0)
    scene.collection.objects.link(ob)
    scene.camera = ob
    scene.world = bpy.data.worlds.new("w")
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.75, 0.82, 0.95, 1)
    background.inputs["Strength"].default_value = 1.1
    sun = bpy.data.lights.new("s", "SUN")
    sun.energy = 3.0
    so = bpy.data.objects.new("s", sun)
    so.rotation_euler = (math.radians(50), 0, math.radians(30))
    scene.collection.objects.link(so)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.transparent_max_bounces = 64
    scene.render.film_transparent = True
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    # metres covered by the picture: (width, height)
    return frame * size[0] / size[1], frame


def grove(trees, out, size=(768, 768), seed=5):
    """One card with a group of the rendered trees, for forest far from the road. As wide as it is
    tall, every tree standing at its own height and without its bare trunk, so that the group has
    a ragged foot and no straight edge."""
    cards = []
    for path in trees:
        img = Image.open(path).convert("RGBA")
        img = img.crop(img.getchannel("A").getbbox())
        cards.append(img.crop((0, 0, img.width, int(img.height * 0.9))))
    rng = np.random.default_rng(seed)
    canvas = Image.new("RGBA", size, (0, 0, 0, 0))
    w, h = size
    edge = 12  # clear border, so the smaller mip levels have nothing to smear
    for k, share in enumerate((0.5, 0.3, 0.7, 0.18, 0.82, 0.4, 0.62)):
        tree = cards[k % len(cards)]
        foot = h - edge - int(h * rng.uniform(0.0, 0.16))
        tall = int((foot - edge) * (1.0 - 0.55 * abs(share - 0.5)) * rng.uniform(0.82, 1.0))
        wide = max(1, int(tree.width * tall / tree.height * 1.1))
        tree = tree.resize((wide, tall), Image.LANCZOS)
        canvas.alpha_composite(tree, (int(np.clip(share * w - wide / 2, edge, w - edge - wide)), foot - tall))
    canvas.save(out)
    return size
