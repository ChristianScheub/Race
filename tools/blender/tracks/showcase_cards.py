"""Pictures for the start area: a strip of spectators and a dense clump of meadow grass.

python showcase_cards.py <source dir> <texture dir of the track>
"""
import math
import os
import random
import sys

import bpy
import mathutils


def _studio(width, height, frame_w, frame_h, out):
    """Orthographic camera on -Y looking at the strip 0..frame_h above the ground."""
    scene = bpy.context.scene
    cam = bpy.data.cameras.new("c")
    cam.type = "ORTHO"
    cam.ortho_scale = max(frame_w, frame_h)
    ob = bpy.data.objects.new("c", cam)
    ob.location = (0, -30, frame_h / 2)
    ob.rotation_euler = (math.pi / 2, 0, 0)
    scene.collection.objects.link(ob)
    scene.camera = ob
    scene.world = bpy.data.worlds.new("w")
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.7, 0.8, 1.0, 1)
    background.inputs["Strength"].default_value = 0.8
    sun = bpy.data.lights.new("s", "SUN")
    sun.energy = 3.5
    sun.color = (1.0, 0.94, 0.85)
    so = bpy.data.objects.new("s", sun)
    so.rotation_euler = (math.radians(48), 0, math.radians(35))
    scene.collection.objects.link(so)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.transparent_max_bounces = 48
    scene.render.film_transparent = True
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)


def _material(colour, roughness=0.8):
    mat = bpy.data.materials.new("m")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*colour, 1)
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def crowd(out, seed):
    """Seated and standing people in jackets, seen from the front: 8 m of one row."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rng = random.Random(seed)
    jackets = [_material(c) for c in ((0.45, 0.02, 0.02), (0.02, 0.07, 0.28), (0.55, 0.55, 0.52), (0.02, 0.02, 0.025),
                                      (0.65, 0.35, 0.02), (0.02, 0.18, 0.07), (0.12, 0.12, 0.14), (0.25, 0.4, 0.55))]
    skins = [_material(c, 0.6) for c in ((0.55, 0.3, 0.2), (0.4, 0.2, 0.12), (0.2, 0.09, 0.05), (0.65, 0.4, 0.28))]
    hairs = [_material(c, 0.5) for c in ((0.015, 0.01, 0.008), (0.09, 0.045, 0.02), (0.35, 0.22, 0.08), (0.2, 0.2, 0.2))]
    legs = [_material(c) for c in ((0.02, 0.03, 0.06), (0.04, 0.04, 0.045), (0.12, 0.09, 0.05))]

    def ball(mat, pos, scale):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, location=pos)
        ob = bpy.context.object
        ob.scale = scale
        ob.data.materials.append(mat)
        bpy.ops.object.shade_smooth()

    def limb(mat, a, b, radius):
        a, b = mathutils.Vector(a), mathutils.Vector(b)
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=radius, depth=(b - a).length, location=(a + b) / 2)
        ob = bpy.context.object
        ob.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
        ob.data.materials.append(mat)
        bpy.ops.object.shade_smooth()
        ball(mat, a, (radius,) * 3)
        ball(mat, b, (radius,) * 3)

    x = -3.85
    while x < 3.85:
        jacket, skin, hair = rng.choice(jackets), rng.choice(skins), rng.choice(hairs)
        up = rng.uniform(-0.04, 0.05) + (0.22 if rng.random() < 0.18 else 0.0)   # some stand
        lean = rng.uniform(-0.05, 0.05)
        depth = rng.uniform(-0.25, 0.25)
        limb(rng.choice(legs), (x - 0.1, 0, 0.05), (x - 0.1, -0.05, 0.42 + up), 0.075)
        limb(rng.choice(legs), (x + 0.1, 0, 0.05), (x + 0.1, -0.05, 0.42 + up), 0.075)
        ball(jacket, (x, 0, 0.72 + up), (0.2, 0.13, 0.33))
        ball(jacket, (x + lean, 0, 0.9 + up), (0.23, 0.13, 0.13))
        ball(skin, (x + lean, -0.02, 1.17 + up), (0.105, 0.11, 0.13))
        ball(hair, (x + lean, 0.02, 1.215 + up), (0.118, 0.12, 0.11))
        if rng.random() < 0.4:   # a cap in a team colour
            cap = rng.choice(jackets)
            ball(cap, (x + lean, -0.02, 1.26 + up), (0.12, 0.125, 0.065))
            ball(cap, (x + lean, -0.12, 1.245 + up), (0.07, 0.08, 0.018))
        cheer = rng.random()
        for side in (-1, 1):
            shoulder = (x + lean + side * 0.21, 0, 0.92 + up)
            if cheer < 0.14:
                elbow = (shoulder[0] + side * 0.14, -0.05, 1.1 + up)
                hand = (elbow[0] + side * 0.03, -0.05, 1.38 + up)
            else:
                elbow = (shoulder[0] + side * 0.05, -0.06, 0.66 + up)
                hand = (x + side * 0.09, -0.2, 0.55 + up)
            limb(jacket, shoulder, elbow, 0.055)
            limb(jacket, elbow, hand, 0.047)
            ball(skin, hand, (0.04, 0.04, 0.05))
        x += rng.uniform(0.34, 0.5)
    _studio(2048, 448, 8.0, 1.75, out)


def meadow(sources, out):
    """Many scanned grass plants packed into one clump, 1.4 m wide and 0.6 m tall."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    model = "grass_medium_02"
    bpy.ops.import_scene.gltf(filepath=os.path.join(sources, "models", model, model + ".gltf"))
    plants = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    bpy.context.view_layer.update()
    rng = random.Random(7)
    tallest = max(o.dimensions.z for o in plants)
    for o in plants:
        o.hide_render = True
    for k in range(90):
        source = rng.choice(plants)
        copy = source.copy()
        copy.hide_render = False
        copy.parent = None
        x = rng.uniform(-0.62, 0.62)
        s = 0.5 / tallest * rng.uniform(0.6, 1.1) * (1.0 - 0.35 * abs(x))
        copy.matrix_world = (mathutils.Matrix.Translation((x, rng.uniform(-0.3, 0.3), -0.02))
                             @ mathutils.Matrix.Rotation(rng.uniform(0, 6.3), 4, "Z") @ mathutils.Matrix.Scale(s, 4))
        bpy.context.scene.collection.objects.link(copy)
    _studio(1024, 440, 1.4, 0.6, out)


if __name__ == "__main__":
    sources, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    crowd(os.path.join(out, "crowd.png"), 5)
    meadow(sources, os.path.join(out, "meadow.png"))
