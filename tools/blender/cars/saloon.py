"""The Valden saloon: built on "Generic Electric sedan vector" by Antonis_zks (CC BY 4.0).

    python3 tools/blender/cars/saloon.py [--render] [--out DIR] [--glb FILE]

Kept from the source: body shell, glasshouse, lamp and bumper shapes. Added here: proportions
and orientation for the game, materials, wheels, interior and driver, lamp insides, plates and
the invented Valden mark. Not part of the game yet.
"""

import json
import os
import sys
from pathlib import Path

import bpy
import bmesh  # noqa: I001 - only importable after bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import concept  # noqa: E402
import depth  # noqa: E402
import lod  # noqa: E402
import details  # noqa: E402
import sedan  # noqa: E402
import shadow  # noqa: E402
import sources  # noqa: E402
import textures  # noqa: E402
import variants  # noqa: E402
from kit import Kit, Surface, material  # noqa: E402

LENGTH_M = 4.85
GAME_DATA = {"id": "valden", "name": "Valden S 30", "class": "B",
             "model": "res://assets/cars/valden/valden.glb", "mass_kg": 1750,
             "top_speed_kmh": 250, "accel_0_100_s": 5.3, "handling": 0.74, "braking": 0.76,
             "nitro": 0.55, "price": 52000, "default_color": "#8a9096"}
ROLES = {   # source object -> material
    "Object_70": "paint", "Object_74": "trim_gloss", "Object_80": "glass",
    "Object_90": "trim_gloss", "Object_92": "trim_mechanical", "Object_76": "trim_mechanical",
    "Object_72": "trim_mechanical", "Object_68": "trim_mechanical",
    "Object_94": "trim_void", "Object_86": "trim_void",
    "Object_78": "trim_gloss", "Object_84": "light_front", "Object_88": "light_rear",
    "Object_82": "trim_gloss", "Object_98": "trim_plate_blank",
}
# share of triangles kept: flat trim can lose far more than the painted skin
KEEP = {"Object_70": 0.62, "Object_92": 0.2, "Object_72": 0.2, "Object_74": 0.3,
        "Object_76": 0.3, "Object_78": 0.3, "Object_94": 0.4,
        "Object_90": 0.4, "Object_66": 0.3, "Object_68": 0.3, "Object_82": 0.2, "Object_80": 0.6}
WHEEL_OBJECTS = {f"Object_{i}" for i in range(5, 47)}


def import_saloon():
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(sources.fetch("saloon.glb")))
    bpy.context.view_layer.update()
    new = [o for o in bpy.data.objects if o not in before]
    keep = {o.name.split(".")[0]: o for o in new if o.type == "MESH"}
    worlds = {o: o.matrix_world.copy() for o in keep.values()}
    for o, m in worlds.items():
        o.parent = None
        o.data = o.data.copy()
        o.data.transform(m)
        o.matrix_world = Matrix.Identity(4)
    for o in new:
        if o not in worlds:
            bpy.data.objects.remove(o)
    return keep


def headlamps(kit, m):
    """Dark reflector with a light blade and two projectors, all snapped to the lamp surface
    (the lamps wrap round the corner, so a fitted curve would leave the body)."""
    body = kit.body
    slots = [s.material.name for s in body.material_slots]
    lamp = slots.index("light_front")
    polys = [list(p.vertices) for p in body.data.polygons if p.material_index == lamp]
    points = [body.data.vertices[i].co.copy() for p in polys for i in p]
    surface = BVHTree.FromPolygons([v.co.copy() for v in body.data.vertices], polys)
    light = bpy.data.materials["light_front"]
    body.data.materials.append(kit.mats["lens"])
    housing = len(body.data.materials) - 1
    for p in body.data.polygons:
        if p.material_index == lamp:
            p.material_index = housing

    for sign in (1, -1):
        own = [p for p in points if p.x * sign > 0]
        lo, hi = min(p.x * sign for p in own), max(p.x * sign for p in own)
        blade, eyes = [], []
        for k in range(16):
            x = lo + (hi - lo) * (0.08 + 0.84 * k / 15)
            column = [p.z for p in own if abs(p.x * sign - x) < (hi - lo) / 8]
            if not column:
                continue
            for z, store in ((max(column) - (max(column) - min(column)) * 0.25, blade),
                             (min(column) + (max(column) - min(column)) * 0.38, eyes)):
                hit, normal, _, _ = surface.ray_cast(Vector((sign * x, 6.0, z)), Vector((0, -1, 0)))
                if hit is not None:
                    store.append(hit + Vector((0, 0.008, 0)))
        kit.sweep(blade, light, 0.007, 8)
        for i in (len(eyes) // 3, 2 * len(eyes) // 3):
            c = eyes[i] - Vector((0, 0.006, 0))
            kit.lathe(c, (0, 1, 0), [(-0.01, 0.024), (0.008, 0.026), (0.012, 0.020)], m["chrome"], 24)
            kit.lathe(c, (0, 1, 0), [(0.002, 0.020), (0.012, 0.014), (0.015, 0.0)], m["lens"], 24)
            kit.lathe(c, (0, 1, 0), [(0.0155, 0.007), (0.017, 0.0)], light, 12)


def front_grille(kit, m, old):
    """A dark backing and four chrome bars in the outline of the source's grille."""
    lo = [min(v[i] for v in old) for i in range(3)]
    hi = [max(v[i] for v in old) for i in range(3)]
    height = hi[2] - lo[2]
    rows = []
    for k in range(6):
        z = lo[2] + height * k / 5
        near = [v for v in old if abs(v.z - z) < height / 8]
        half = max(abs(v.x) for v in near)
        front = []
        for i in range(11):
            x = half * (i / 5 - 1)
            close = [v.y for v in near if abs(v.x - x) < half / 6]
            front.append(Vector((x, max(close) if close else front[-1].y, z)))
        rows.append(front)
    verts = [v - Vector((0, 0.035, 0)) for row in rows for v in row]
    faces = [(j * 11 + i, j * 11 + i + 1, (j + 1) * 11 + i + 1, (j + 1) * 11 + i)
             for j in range(5) for i in range(10)]
    backing = kit.add(verts, faces, m["void"])
    if sum(p.normal.y for p in backing.data.polygons) < 0:
        backing.data.flip_normals()
    frame = rows[0] + [row[-1] for row in rows[1:-1]] + rows[-1][::-1] \
        + [row[0] for row in rows[-2:0:-1]] + rows[0][:1]
    kit.sweep([v + Vector((0, 0.002, 0)) for v in frame], m["chrome"], 0.011, 8)
    for row in rows[1:5]:
        kit.sweep([v - Vector((0, 0.012, 0)) for v in row], m["chrome"], 0.0065, 8)


def taillamps(kit, m):
    """Dark red housing with two light blades snapped to the lamp surface."""
    body = kit.body
    slots = [s.material.name for s in body.material_slots]
    lamp = slots.index("light_rear")
    polys = [list(p.vertices) for p in body.data.polygons if p.material_index == lamp]
    points = [body.data.vertices[i].co.copy() for p in polys for i in p]
    surface = BVHTree.FromPolygons([v.co.copy() for v in body.data.vertices], polys)
    light = bpy.data.materials["light_rear"]
    body.data.materials.append(kit.mats["lens_red"])
    housing = len(body.data.materials) - 1
    for p in body.data.polygons:
        if p.material_index == lamp:
            p.material_index = housing
    for sign in (1, -1):
        own = [p for p in points if p.x * sign > 0]
        lo, hi = min(p.x * sign for p in own), max(p.x * sign for p in own)
        for share in (0.3, 0.68):
            blade = []
            for k in range(20):
                x = lo + (hi - lo) * (0.1 + 0.76 * k / 19)
                column = [p.z for p in own if abs(p.x * sign - x) < (hi - lo) / 8]
                if not column:
                    continue
                z = min(column) + (max(column) - min(column)) * share
                hit = surface.ray_cast(Vector((sign * x, -6.0, z)), Vector((0, 1, 0)))[0]
                if hit is not None:
                    blade.append(hit + Vector((0, -0.006, 0)))
            kit.sweep(blade, light, 0.009, 8)


def open_rear_window(body):
    """The source closes the rear window with a dark panel right under the glass."""
    dark = [s.material.name for s in body.material_slots].index("trim_gloss")
    bm = bmesh.new()
    bm.from_mesh(body.data)
    covering = []
    for f in bm.faces:
        c = f.calc_center_median()
        if f.material_index == dark and c.y < -0.9 and c.z > 1.0 and abs(c.x) < 0.62:
            covering.append(f)
    bmesh.ops.delete(bm, geom=covering, context="FACES_ONLY")
    bm.to_mesh(body.data)
    bm.free()


def finishing(kit, m):
    """Exhaust surrounds, sills up to the wheel arches, rear window seal and rear headrests."""
    body = kit.body
    open_rear_window(body)
    surface = Surface(body)
    for sign in (1, -1):
        hit = surface.hit((sign * 3.0, 0.0, 0.25), (-sign, 0, 0))[0]
        if hit is not None:     # a rounded sill that turns under, from arch to arch
            profile = ((-0.075, 0.275), (-0.028, 0.272), (-0.006, 0.255), (0.004, 0.225),
                       (-0.004, 0.190), (-0.026, 0.168), (-0.060, 0.160), (-0.090, 0.165))
            ys = [-1.17 + 2.34 * k / 24 for k in range(25)]
            n = len(profile)
            verts = [Vector((hit.x + sign * dx, y, z)) for y in ys for dx, z in profile]
            faces = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i)
                     for j in range(len(ys) - 1) for i in range(n - 1)]
            sill = kit.add(verts, faces, m["black"], smooth=True)
            if sum(p.normal.x * sign for p in sill.data.polygons) < 0:
                sill.data.flip_normals()
        roof = surface.hit((sign * 0.34, -1.58, 3.0), (0, 0, -1))[0]
        everything = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
        glass = everything.ray_cast(Vector((sign * 0.34, -1.58, 3.0)), Vector((0, 0, -1)))[0]
        top = (glass or roof).z - 0.035
        kit.box((sign * 0.34, -1.58, top - 0.09), (0.24, 0.10, 0.18),
                bpy.data.materials["trim_leather_tan"], bevel=0.045)

    beside = surface.end(0.24, 0.583, 1)[0]
    if beside is not None:      # a flush cover over the source's empty slot in the nose band
        kit.box((0.0, beside.y - 0.004, 0.583), (0.40, 0.024, 0.072),
                bpy.data.materials["trim_gloss"], bevel=0.008)

    kit.box((0.0, -1.74, 0.985), (1.16, 0.40, 0.03), bpy.data.materials["trim_leather_tan"],
            bevel=0.01)     # parcel shelf

    index = [s.material.name for s in body.material_slots].index("glass")
    rear = [p for p in body.data.polygons if p.material_index == index
            and p.center.y < -0.9 and abs(p.center.x) < 0.66]
    count = {}
    for p in rear:
        for key in p.edge_keys:
            count[key] = count.get(key, 0) + 1
    links = {}
    for (a, b), n in count.items():
        if n == 1:
            links.setdefault(a, []).append(b)
            links.setdefault(b, []).append(a)
    seen = set()
    for start in links:     # one rubber seal along every border of the rear window
        if start in seen:
            continue
        loop, at = [start], start
        seen.add(start)
        while True:
            step = next((n for n in links[at] if n not in seen), None)
            if step is None:
                break
            seen.add(step)
            loop.append(step)
            at = step
        if len(loop) > 8:
            pts = [body.data.vertices[i].co.copy() for i in loop + loop[:1]]
            kit.sweep(pts, m["black"], 0.014, 8)


def plate_faces(body):
    """Put the lettered plate texture on the blank plates, readable from outside."""
    mat = bpy.data.materials["trim_plate_blank"]
    path = os.path.join(sources.CACHE, "plate.png")
    textures.license_plate("VALDEN").save(path)
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = bpy.data.images.load(path)
    node.image.pack()
    mat.node_tree.links.new(node.outputs["Color"],
                            mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    index = [s.material.name for s in body.material_slots].index(mat.name)
    faces = [p for p in body.data.polygons if p.material_index == index]
    uv = body.data.uv_layers.active or body.data.uv_layers.new(name="UVMap")
    for side in (1, -1):
        own = [p for p in faces if p.center.y * side > 0]
        co = [body.data.vertices[i].co for p in own for i in p.vertices]
        if not co:
            continue
        x0, x1 = min(c.x for c in co), max(c.x for c in co)
        z0, z1 = min(c.z for c in co), max(c.z for c in co)
        for p in own:
            for li in p.loop_indices:
                c = body.data.vertices[body.data.loops[li].vertex_index].co
                u = (c.x - x0) / (x1 - x0)
                uv.data[li].uv = (1 - u if side > 0 else u, (c.z - z0) / (z1 - z0))


def build():
    old_body, wheels, _ = concept.load("VALDEN")
    bpy.data.objects.remove(old_body)
    parts = import_saloon()
    tyres = [o for n, o in parts.items() if n in WHEEL_OBJECTS]
    body_xs = [v.co.x for v in parts["Object_70"].data.vertices]
    scale = LENGTH_M / (max(body_xs) - min(body_xs))
    centres = {}
    for o in tyres:
        xs, ys, zs = ([v.co[i] for v in o.data.vertices] for i in range(3))
        key = ((max(xs) + min(xs)) / 2 < -0.7, (max(ys) + min(ys)) / 2 > 0)
        c = centres.setdefault(key, [1e9, -1e9, 1e9, -1e9])
        c[0], c[1] = min(c[0], min(xs)), max(c[1], max(xs))
        c[2], c[3] = min(c[2], min(zs)), max(c[3], max(zs))
    front = sum(c[0] + c[1] for k, c in centres.items() if k[0]) / 4
    rear = sum(c[0] + c[1] for k, c in centres.items() if not k[0]) / 4
    ground = min(c[2] for c in centres.values())
    radius = scale * sum(c[3] - c[2] for c in centres.values()) / 8
    hub_z = scale * (sum(c[2] + c[3] for c in centres.values()) / 8 - ground)
    print(f"SOURCE wheel radius {radius:.3f} hub {hub_z:.3f} wheelbase {(front - rear) * scale:.3f}")
    # nose from -X to +Y, mid-wheelbase at the origin, tyres on the ground
    fit = Matrix.Rotation(-1.5707963, 4, "Z") @ Matrix.Scale(scale, 4) \
        @ Matrix.Translation((-(front + rear) / 2, 0, -ground))
    for o in parts.values():
        o.data.transform(fit)

    m = {"chrome": material("trim_chrome", (0.55, 0.57, 0.6), 1.0, 0.16),
         "black": material("trim_black", (0.004, 0.004, 0.005), 0.0, 0.55),
         "void": material("trim_void", (0.003, 0.003, 0.003), 1.0, 1.0),
         "lens": depth.glass_material("trim_lens", (0.55, 0.62, 0.70), 0.14),
         "red": depth.glass_material("trim_lens_red", (0.28, 0.0, 0.0), 0.42),
         "plate": material("trim_plate_blank", (0.72, 0.73, 0.74), 0.2, 0.35, 1.0)}
    for name, colour, strength in (("light_front", (0.85, 0.92, 1.0), 3.0),
                                   ("light_rear", (1.0, 0.004, 0.0), 1.6)):
        bsdf = bpy.data.materials[name].node_tree.nodes["Principled BSDF"]
        for socket in ("Base Color", "Emission Color", "Emission Strength"):
            for link in list(bsdf.inputs[socket].links):
                bpy.data.materials[name].node_tree.links.remove(link)
        bsdf.inputs["Base Color"].default_value = (*(c * 0.25 for c in colour), 1.0)
        bsdf.inputs["Emission Color"].default_value = (*colour, 1.0)
        bsdf.inputs["Emission Strength"].default_value = strength
    tint = bpy.data.materials["glass"].node_tree.nodes["Principled BSDF"]
    for name, value in (("Base Color", (0.03, 0.05, 0.065, 1.0)), ("Alpha", 0.13),
                        ("Roughness", 0.02)):
        for link in list(tint.inputs[name].links):
            bpy.data.materials["glass"].node_tree.links.remove(link)
        tint.inputs[name].default_value = value

    marks = {}
    for side, name in ((1, "Object_100"), (-1, "Object_102")):
        pts = [v.co for v in parts[name].data.vertices]
        marks[side] = sum(pts, Vector()) / len(pts)
    print("MARKS", {k: [round(c, 2) for c in v] for k, v in marks.items()})

    # where the source's grille patches and layered front plate were, to build new ones there
    grille = [v.co.copy() for v in parts["Object_66"].data.vertices]
    plate = [v.co.copy() for name in ("Object_96",) for v in parts[name].data.vertices]

    body_parts = []
    for name, role in ROLES.items():
        o = parts[name]
        o.data.materials.clear()
        o.data.materials.append(bpy.data.materials[role])
        for p in o.data.polygons:
            p.material_index = 0
        body_parts.append(o)
        if name in KEEP:
            mod = o.modifiers.new("thin", "DECIMATE")
            mod.ratio = KEEP[name]
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.modifier_apply(modifier=mod.name)
    for o in list(parts.values()):
        if o not in body_parts:
            bpy.data.objects.remove(o)
    body = concept.join(body_parts, "Body")

    wheelbase = abs(front - rear) * scale
    for name, wheel in wheels.items():
        fit_scale = radius / -min(v.co.z for v in wheel.data.vertices)
        wheel.data.transform(Matrix.Scale(fit_scale, 4))
        sign = 1 if name.endswith("R") else -1
        outer = max(abs(c) for o in [body] for c in (v.co.x for v in o.data.vertices))
        wheel.location = (sign * (outer - 0.19), wheelbase / 2 * (1 if "_F" in name else -1), hub_z)
        variants.replace_rim(wheel, "mesh", ((0.42, 0.44, 0.47), 1.0, 0.26), 0.028)

    kit = Kit(body)
    # lamps: dark reflector, light guides and projectors behind clear covers
    headlamps(kit, m)
    taillamps(kit, m)
    depth.lamp_glass(kit, "trim_lamp", m["lens"], 0.016)
    depth.lamp_glass(kit, "trim_lamp_red", m["red"], 0.016)
    before = len(kit.objects)
    sedan.interior(kit, m)
    for ob in kit.objects[before:]:      # this cabin sits further back and lower
        ob.data.transform(Matrix.Translation((0.0, -0.15, -0.08)))
    apron = Surface(body)
    for sign in (1, -1):    # two tail pipes a side, set into the black apron
        face = apron.end(sign * 0.50, 0.32, -1)[0]
        if face is None:
            continue
        kit.box((sign * 0.507, face.y + 0.045, 0.32), (0.27, 0.11, 0.125), m["void"], bevel=0.028)
        for x in (0.448, 0.565):
            c = Vector((sign * x, face.y - 0.004, 0.32))
            kit.lathe(c, (0, -1, 0), [(-0.05, 0.048), (0.012, 0.052), (0.018, 0.046),
                                      (0.014, 0.040)], m["chrome"], 28, squash=0.72)
            kit.lathe(c, (0, -1, 0), [(0.014, 0.040), (-0.006, 0.036), (-0.007, 0.0)], m["void"],
                      28, squash=0.72)
    front_grille(kit, m, grille)
    finishing(kit, m)
    lo = [min(v[i] for v in plate) for i in range(3)]
    hi = [max(v[i] for v in plate) for i in range(3)]
    kit.box(((lo[0] + hi[0]) / 2, hi[1] + 0.008, (lo[2] + hi[2]) / 2),
            (hi[0] - lo[0], 0.014, hi[2] - lo[2]), m["plate"], bevel=0.0)
    # boot lid shut lines
    kit.surface = Surface(body)
    for sign in (1, -1):
        kit.sweep(sedan.top_points(kit, [(sign * 0.60, -1.80), (sign * 0.62, -2.28)]), m["black"],
                  0.0045, 6)
    kit.sweep(sedan.top_points(kit, [(-0.60, -1.80), (0.0, -1.77), (0.60, -1.80)]), m["black"],
              0.0045, 6)
    for side, centre in marks.items():
        sedan.emblem(kit, centre + Vector((0, side * 0.006, 0)), (0, side, 0), m["chrome"],
                     m["black"])
    kit.finish()
    plate_faces(body)
    bpy.context.view_layer.update()
    paint = bpy.data.materials["paint"].node_tree.nodes["Principled BSDF"]
    for link in list(paint.inputs["Base Color"].links):
        bpy.data.materials["paint"].node_tree.links.remove(link)
    paint.inputs["Base Color"].default_value = (0.30, 0.32, 0.34, 1.0)
    paint.inputs["Metallic"].default_value = 0.8
    paint.inputs["Roughness"].default_value = 0.18
    paint.inputs["Coat Weight"].default_value = 1.0
    return body, wheels


def install(body, wheels):
    """Put the car into the game: models, contact shadow and data file."""
    root = Path(sedan.ROOT)
    out = root / "assets" / "cars" / "valden"
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(out / "valden.glb"), export_format="GLB",
                              export_yup=True, export_animations=False, export_normals=True,
                              export_texcoords=True)
    print("SALOON far", lod.export_far(body, wheels, out / "valden_far.glb"))
    fl, rl, fr = (wheels[n].location for n in ("Wheel_FL", "Wheel_RL", "Wheel_FR"))
    data = dict(GAME_DATA, wheelbase_m=round(fl.y - rl.y, 3), track_width_m=round(fr.x - fl.x, 3),
                wheel_radius_m=round(fl.z, 3))
    (root / "data" / "cars" / "valden.json").write_text(json.dumps(data, indent=2) + "\n")
    shadow.bake(out / "valden_shadow.png")


def main():
    args = sys.argv[1:]
    out = args[args.index("--out") + 1] if "--out" in args else os.path.join(
        sedan.ROOT, "docs", "previews", "cars", "valden")
    body, wheels = build()
    body = lod.optimise(body, wheels)
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons)
               for o in [body, *wheels.values()])
    print(f"SALOON {tris} triangles, size {[round(d, 2) for d in body.dimensions]}")
    if "--glb" in args:
        glb = args[args.index("--glb") + 1]
        bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB")
        far = lod.export_far(body, wheels, glb.replace(".glb", "_far.glb"))
        print(f"SALOON far {far} triangles, body materials {len(body.material_slots)}")
    if "--install" in args:
        install(body, wheels)
    if "--render" in args:
        import render
        os.makedirs(out, exist_ok=True)
        cam = render.setup(sources.fetch("quarry_01_2k.hdr"), samples=40)
        views = args[args.index("--views") + 1].split(",") if "--views" in args \
            else ["front34", "rear34", "side", "front"]
        for view in views:
            render.shoot(cam, view, os.path.join(out, view + ".png"), 1280, 720)


if __name__ == "__main__":
    main()
