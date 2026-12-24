"""Cycles renders of the car in the current scene, lit by a photo HDRI."""

import math
from pathlib import Path

import bpy
from mathutils import Vector

VIEWS = {
    # name: (azimuth from the nose towards +X, elevation, lens, distance, target)
    "front34": (38, 11, 80, 10.5, (0, 0, 0.55)),
    "rear34": (142, 13, 80, 10.5, (0, 0, 0.55)),
    "side": (90, 3, 135, 19.5, (0, 0.1, 0.6)),
    "rear": (180, 8, 110, 12.0, (0, 0, 0.6)),
    "front": (0, 8, 110, 12.0, (0, 0, 0.6)),
    "top": (90, 89, 90, 13.0, (0, 0, 0)),
    "wheel": (68, 6, 135, 6.0, (0.8, 1.3, 0.36)),
    "cabin": (105, 28, 90, 5.5, (0, -0.1, 0.8)),
}


def setup(hdri, samples=64, rotation=0.0, strength=1.0, background=False):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"

    world = bpy.data.worlds.new("hdri")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(hdri))
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Rotation"].default_value = (0, 0, math.radians(rotation))
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tc.outputs["Generated"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], env.inputs["Vector"])
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    sc.render.film_transparent = not background

    me = bpy.data.meshes.new("floor")
    s = 60
    me.from_pydata([(-s, -s, -0.003), (s, -s, -0.003), (s, s, -0.003), (-s, s, -0.003)], [],
                   [(0, 1, 2, 3)])
    floor = bpy.data.objects.new("floor", me)
    floor.is_shadow_catcher = True
    sc.collection.objects.link(floor)

    cam = bpy.data.cameras.new("cam")
    cam.sensor_width = 36
    ob = bpy.data.objects.new("cam", cam)
    sc.collection.objects.link(ob)
    sc.camera = ob
    return ob


def shoot(cam, name, path, width=1280, height=720, blur=7):
    az, el, lens, dist, target = VIEWS[name]
    a, e = math.radians(az), math.radians(el)
    target = Vector(target)
    cam.data.lens = lens
    cam.location = target + Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e),
                                    math.sin(e))) * dist
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = width, height
    sc.render.filepath = str(Path(path))
    bpy.ops.render.render(write_still=True)
    if sc.render.film_transparent:
        composite(path, width, height, blur)


def composite(path, width, height, blur):
    """Car and shadow over a softly blurred copy of the HDRI (depth of field)."""
    from PIL import Image, ImageFilter

    sc = bpy.context.scene
    fg = Image.open(path).convert("RGBA")
    hidden = [o for o in sc.objects if o.type == "MESH" and not o.hide_render]
    for o in hidden:
        o.hide_render = True
    samples = sc.cycles.samples
    sc.cycles.samples = 8
    sc.render.film_transparent = False
    sc.render.filepath = str(path) + ".bg.png"
    bpy.ops.render.render(write_still=True)
    bg = Image.open(str(path) + ".bg.png").convert("RGB")
    Path(str(path) + ".bg.png").unlink()
    bg = bg.filter(ImageFilter.GaussianBlur(blur * width / 960)).convert("RGBA")
    bg.alpha_composite(fg)
    bg.convert("RGB").save(path)
    for o in hidden:
        o.hide_render = False
    sc.cycles.samples = samples
    sc.render.film_transparent = True
