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


JACKETS = ((0.09, 0.012, 0.012), (0.012, 0.024, 0.06), (0.17, 0.16, 0.145), (0.012, 0.012, 0.014),
           (0.16, 0.09, 0.02), (0.025, 0.055, 0.035), (0.06, 0.06, 0.065), (0.07, 0.11, 0.16), (0.3, 0.3, 0.29),
           (0.1, 0.065, 0.035))


def person(rng, mats, x, depth, standing):
    """One continuous body (skin modifier over a stick figure) with head, hair and clothes."""
    size = rng.uniform(0.86, 1.08)
    seat = 0.45 if not standing else 0.86
    lean = rng.uniform(-0.05, 0.05)
    turn = rng.uniform(-0.5, 0.5)
    pose = rng.choice(("lap", "lap", "lap", "crossed", "phone", "wave", "chin"))
    points = [(0, 0, seat), (lean * 0.5, 0, seat + 0.26), (lean, 0, seat + 0.5), (lean, 0, seat + 0.6)]
    radii = [(0.15, 0.11), (0.155, 0.11), (0.19, 0.115), (0.055, 0.055)]
    edges = [(0, 1), (1, 2), (2, 3)]

    def chain(start, parts):
        previous = start
        for pos, r in parts:
            points.append(pos)
            radii.append((r, r))
            edges.append((previous, len(points) - 1))
            previous = len(points) - 1

    for side in (-1, 1):
        if standing:
            chain(0, [((side * 0.1, 0, seat - 0.06), 0.09), ((side * 0.11, 0, 0.45), 0.065), ((side * 0.12, 0, 0.05), 0.05)])
        else:
            chain(0, [((side * 0.11, -0.04, seat - 0.02), 0.09), ((side * 0.13, -0.38, seat), 0.07),
                      ((side * 0.13, -0.4, 0.05), 0.05)])
        shoulder = (lean + side * 0.22, 0, seat + 0.47)
        if pose == "crossed":
            elbow, hand = (side * 0.24, -0.06, seat + 0.22), (-side * 0.08, -0.17, seat + 0.27)
        elif pose == "wave" and side > 0:
            elbow, hand = (0.4, -0.04, seat + 0.58), (0.43, -0.05, seat + 0.86)
        elif pose == "phone":
            elbow, hand = (side * 0.24, -0.12, seat + 0.25), (side * 0.04, -0.3, seat + 0.45)
        elif pose == "chin" and side > 0:
            elbow, hand = (0.14, -0.2, seat + 0.2), (0.04, -0.14, seat + 0.55)
        else:
            elbow, hand = (side * 0.27, -0.05, seat + 0.2), (side * 0.1, -0.24, seat + 0.09)
        chain(2, [(shoulder, 0.075), (elbow, 0.052), (hand, 0.034)])

    me = bpy.data.meshes.new("body")
    me.from_pydata(points, edges, [])
    ob = bpy.data.objects.new("body", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.modifiers.new("skin", "SKIN")
    for vertex, (rx, ry) in zip(me.skin_vertices[0].data, radii):
        vertex.radius = (rx, ry)
    me.skin_vertices[0].data[0].use_root = True
    ob.modifiers.new("smooth", "SUBSURF").render_levels = 2
    ob.modifiers["smooth"].levels = 2
    jacket, trousers, skin = rng.choice(mats["jackets"]), rng.choice(mats["legs"]), rng.choice(mats["skins"])
    bpy.context.view_layer.update()
    shape = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    ob.modifiers.clear()
    ob.data = shape
    for material in (jacket, trousers, skin):
        shape.materials.append(material)
    hands = [mathutils.Vector(points[i]) for i in range(len(points)) if radii[i][0] == 0.034]
    for face in shape.polygons:
        centre = face.center
        if any((centre - h).length < 0.055 for h in hands):
            face.material_index = 2
        elif centre.z < seat + 0.04 or centre.y < -0.3 and centre.z < seat + 0.12 and pose != "phone":
            face.material_index = 1
        elif centre.z > seat + 0.57:
            face.material_index = 2
        else:
            face.material_index = 0
        face.use_smooth = True
    parts = [ob]

    def ball(mat, pos, scale):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=14, location=pos)
        part = bpy.context.object
        part.scale = scale
        part.data.materials.append(mat)
        bpy.ops.object.shade_smooth()
        parts.append(part)

    head = (lean, -0.02, seat + 0.73)
    ball(skin, head, (0.088, 0.098, 0.118))
    ball(skin, (head[0], head[1] - 0.095, head[2] - 0.01), (0.018, 0.022, 0.028))
    hair = rng.choice(mats["hairs"])
    ball(hair, (head[0], head[1] + 0.024, head[2] + 0.032), (0.1, 0.103, 0.104))
    if rng.random() < 0.35:   # long hair
        ball(hair, (head[0], head[1] + 0.05, head[2] - 0.07), (0.11, 0.07, 0.14))
    if rng.random() < 0.3:   # a cap or knitted hat
        cap = rng.choice(mats["jackets"])
        ball(cap, (head[0], head[1] + 0.005, head[2] + 0.075), (0.102, 0.108, 0.062))
        ball(cap, (head[0], head[1] - 0.1, head[2] + 0.06), (0.06, 0.065, 0.014))
    place = (mathutils.Matrix.Translation((x, depth, 0)) @ mathutils.Matrix.Rotation(turn, 4, "Z")
             @ mathutils.Matrix.Scale(size, 4))
    bpy.context.view_layer.update()
    for part in parts:
        part.matrix_world = place @ part.matrix_world


def crowd(out, seed):
    """Spectators of 8 m of one row, with a few empty seats."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rng = random.Random(seed)
    mats = {"jackets": [_material(c) for c in JACKETS],
            "skins": [_material(c, 0.55) for c in ((0.42, 0.24, 0.17), (0.3, 0.16, 0.1), (0.14, 0.07, 0.045), (0.5, 0.31, 0.23))],
            "hairs": [_material(c, 0.45) for c in ((0.012, 0.009, 0.007), (0.06, 0.03, 0.015), (0.22, 0.14, 0.06), (0.15, 0.15, 0.15))],
            "legs": [_material(c) for c in ((0.015, 0.022, 0.045), (0.025, 0.025, 0.028), (0.08, 0.065, 0.04), (0.05, 0.08, 0.13))]}
    x = -3.75
    while x < 3.75:
        if rng.random() > 0.14:
            person(rng, mats, x, rng.uniform(-0.2, 0.25), rng.random() < 0.13)
        x += rng.uniform(0.47, 0.66)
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
