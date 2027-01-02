#!/usr/bin/env python3
"""Distance stages of every car for opponents, made from the committed models.

    python3 tools/blender/cars/stages.py [id ...]

<id>_mid.glb (about 10 to 35 m): the main model without whatever cannot be seen from outside
(interior, engine, underbody, brakes), thinned to about 13k triangles.
<id>_shell.glb (beyond that, and the shadow at every distance): the far model thinned to about 4k.
Both keep the material names, so that the game's paint and lamp materials fit. Needs ``bpy``.
"""

import math
import sys
from pathlib import Path

import bpy
import bmesh  # noqa: I001 - only importable after bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[3]
IDS = ("axon", "korvid", "lumo", "strix", "tarva", "valden", "zephra")
MID_BODY, MID_WHEEL, SHELL = 10000, 900, 3500
# never seen from outside, or too small to matter at 10 m
DROP = ("trim_leather", "rim_caliper", "trim_driver")
# kept whole in the visibility test: the outer skin and what shines through
KEEP_ALL = ("paint", "glass", "light_front", "light_rear")


def triangles(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for ob in meshes:
        world = ob.matrix_world.copy()
        ob.parent = None
        ob.matrix_world = world
    return meshes


def directions():
    """Rays towards where a camera can be: all around, from slightly below to straight above."""
    out = []
    for z in (-0.08, 0.2, 0.5, 0.85):
        r = math.sqrt(1.0 - z * z)
        out += [Vector((r * math.cos(k * math.tau / 14), r * math.sin(k * math.tau / 14), z)) for k in range(14)]
    out.append(Vector((0.0, 0.0, 1.0)))
    return out


def name_of(ob, poly):
    material = ob.material_slots[poly.material_index].material
    return material.name.split(".")[0] if material else ""


def strip_hidden(body, others):
    """Delete the faces of `body` from which no ray gets away from the car."""
    verts, faces = [], []
    for ob in [body, *others]:
        start = len(verts)
        verts += [ob.matrix_world @ v.co for v in ob.data.vertices]
        faces += [[start + i for i in p.vertices] for p in ob.data.polygons]
    tree = BVHTree.FromPolygons(verts, faces)
    rays = directions()
    doomed = []
    turn = body.matrix_world.to_3x3()
    for p in body.data.polygons:
        name = name_of(body, p)
        if name.startswith(DROP):
            doomed.append(p.index)
            continue
        if name in KEEP_ALL:
            continue
        points = [body.matrix_world @ p.center]
        points += [points[0].lerp(body.matrix_world @ body.data.vertices[i].co, 0.8) for i in p.vertices[:3]]
        normal = (turn @ p.normal).normalized()
        seen = any(tree.ray_cast(at + d * 0.004 + normal * (0.002 if normal.dot(d) >= 0 else -0.002), d)[0] is None
                   for d in rays for at in points)
        if not seen:
            doomed.append(p.index)
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in doomed], context="FACES")
    bm.to_mesh(body.data)
    bm.free()


def thin(ob, target):
    """Decimate a whole object towards `target` triangles. Lamps stay as they are (a few hundred
    triangles that a car is recognised by), and nothing may stick out of the old outline."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0015)
    bm.to_mesh(ob.data)
    bm.free()
    low = [min(v.co[i] for v in ob.data.vertices) - 0.01 for i in range(3)]
    high = [max(v.co[i] for v in ob.data.vertices) + 0.01 for i in range(3)]
    for _ in range(3):
        have = triangles(ob)
        if have <= target * 1.1:
            break
        lamps = {i for p in ob.data.polygons if name_of(ob, p).startswith("light") for i in p.vertices}
        kept = sum(len(p.vertices) - 2 for p in ob.data.polygons if name_of(ob, p).startswith("light"))
        mod = ob.modifiers.new("thin", "DECIMATE")
        mod.ratio = max((target - kept) / max(have - kept, 1), 0.02)
        mod.use_collapse_triangulate = True
        if lamps:
            group = ob.vertex_groups.new(name="free")
            group.add([v.index for v in ob.data.vertices if v.index not in lamps], 1.0, "REPLACE")
            mod.vertex_group = group.name
            mod.ratio = max(target / have, 0.02)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    spikes = [v for v in bm.verts if any(not low[i] <= v.co[i] <= high[i] for i in range(3))]
    bmesh.ops.delete(bm, geom=spikes, context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()


def plain_materials(meshes):
    """The same names without textures; glass turns nearly opaque, there is no interior behind it."""
    made = {}
    for ob in meshes:
        for slot in ob.material_slots:
            source = slot.material
            if source is None:
                continue
            name = source.name.split(".")[0]
            if name not in made:
                bsdf = source.node_tree.nodes["Principled BSDF"]
                colour = tuple(bsdf.inputs["Base Color"].default_value)
                metallic = bsdf.inputs["Metallic"].default_value
                rough = bsdf.inputs["Roughness"].default_value
                if bsdf.inputs["Base Color"].is_linked:
                    colour = (0.03, 0.03, 0.033, 1.0)
                source.name = name + "_source"
                mat = bpy.data.materials.new(name)
                mat.use_nodes = True
                new = mat.node_tree.nodes["Principled BSDF"]
                new.inputs["Base Color"].default_value = colour
                new.inputs["Metallic"].default_value = metallic
                new.inputs["Roughness"].default_value = rough
                if name == "glass":
                    new.inputs["Base Color"].default_value = (0.008, 0.011, 0.015, 1.0)
                    new.inputs["Alpha"].default_value = 0.93
                    mat.surface_render_method = "BLENDED"
                made[name] = mat
            slot.material = made[name]


def export(path, meshes):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in meshes:
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_yup=True, export_animations=False,
                              export_normals=True, export_texcoords=False, use_selection=True)


def main(ids):
    for car in ids:
        folder = ROOT / "assets" / "cars" / car
        meshes = load(folder / (car + ".glb"))
        body = next(o for o in meshes if o.name.startswith("Body"))
        wheels = [o for o in meshes if o is not body]
        strip_hidden(body, wheels)
        thin(body, MID_BODY)
        for wheel in wheels:
            thin(wheel, MID_WHEEL)
        plain_materials(meshes)
        export(folder / (car + "_mid.glb"), meshes)
        mid = sum(triangles(o) for o in meshes)

        meshes = load(folder / (car + "_far.glb"))
        total = sum(triangles(o) for o in meshes)
        for ob in meshes:
            thin(ob, max(int(triangles(ob) * SHELL / total), 120))
        plain_materials(meshes)
        export(folder / (car + "_shell.glb"), meshes)
        print("STAGES %s: mid %d, shell %d triangles" % (car, mid, sum(triangles(o) for o in meshes)), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or IDS)
