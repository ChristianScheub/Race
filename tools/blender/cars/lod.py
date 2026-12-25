"""Phone budgets for a finished car: fewer materials and triangles, plus a far model.

Main model: at most 150k triangles, 15 body materials and 3 wheel materials. Far model
(<id>_far.glb, shown from about 25 m): about 10k triangles and the materials paint, glass,
trim, rim, light_front and light_rear only, without interior or lamp covers.
"""

import math

import bpy
import bmesh  # noqa: I001 - only importable after bpy
from mathutils.bvhtree import BVHTree

from kit import material

# share of triangles kept per material; thin parts and hidden trim lose the most
KEEP = {"trim": 0.45, "trim_gloss": 0.6, "trim_interior": 0.3, "trim_interior2": 0.3,
        "trim_panel": 0.3, "trim_mechanical": 0.9, "trim_floor": 0.3, "trim_hardware": 0.3,
        "trim_black": 0.5, "trim_carbon": 0.6, "trim_leather": 0.6, "rim_caliper": 0.3,
        "paint": 1.0, "light_rear": 0.7, "trim_driver_suit": 0.5, "trim_driver_visor": 1.0,
        "rim_dark": 0.2, "rim_disc": 1.0}
# matte near-black trims look the same in the game: one material, one draw call
MERGE = {name: "trim" for name in (
    "trim_black", "trim_mechanical", "trim_floor", "trim_panel", "trim_dash", "trim_interior",
    "trim_interior2", "trim_diffuser", "trim_carbon", "trim_driver_suit")}
MERGE.update({"trim_mirror": "trim_chrome", "trim_hardware": "trim_chrome",
              "trim_driver_visor": "trim_gloss", "trim_lamp": "trim_gloss",
              "trim_lamp_red": "trim_gloss", "trim_driver_stripe": "trim_leather"})
# dropped from the far model altogether
FAR_DROP = ("trim_driver", "trim_interior", "trim_leather", "trim_panel", "trim_floor",
            "trim_dash", "trim_hardware", "trim_lens", "trim_lamp", "rim_caliper")
FAR_BODY = {"paint": 4200, "glass": 700, "trim": 800, "gloss": 900, "light_front": 250,
            "light_rear": 250}


def triangles(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def _split(ob):
    """One object per material, so each can be thinned on its own."""
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.separate(type="MATERIAL")
    bpy.ops.object.mode_set(mode="OBJECT")
    parts = list(bpy.context.selected_objects)
    out = {}
    for part in parts:
        used = part.data.polygons[0].material_index if part.data.polygons else 0
        out[part.material_slots[used].material.name] = part
    return out


def _decimate(ob, ratio, skin=None):
    """Thin to ``ratio``. Vertices within 12 mm of ``skin`` (the paint) stay where they are:
    hidden parts lie that close under it and would poke through once they move."""
    if ratio >= 0.999 or not ob.data.polygons:
        return
    mod = ob.modifiers.new("thin", "DECIMATE")
    mod.ratio = max(ratio, 0.002)
    if skin:
        group = ob.vertex_groups.new(name="free")
        free = [v.index for v in ob.data.vertices
                if (skin.find_nearest(v.co, 0.012)[0] is None)]
        group.add(free, 1.0, "REPLACE")
        mod.vertex_group = group.name
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=mod.name)


def _join(parts, ob_name):
    bpy.ops.object.select_all(action="DESELECT")
    for part in parts:
        part.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    if len(parts) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = ob.data.name = ob_name
    return ob


def _assign(ob, mapping, plain_uv=()):
    """Move faces to other materials and drop the slots that are left empty."""
    me = ob.data
    names = [s.material.name for s in ob.material_slots]
    targets = [mapping.get(n, n) for n in names]
    faces = [targets[p.material_index] for p in me.polygons]
    for p in me.polygons:
        if names[p.material_index] in plain_uv:     # sample a blank spot of the new texture
            for layer in me.uv_layers:
                for li in p.loop_indices:
                    layer.data[li].uv = (0.5, 0.5)
    order = sorted(set(faces))
    me.materials.clear()
    for name in order:
        me.materials.append(bpy.data.materials[name])
    for p, name in zip(me.polygons, faces):
        p.material_index = order.index(name)


def _flat_trim():
    """A fresh matte black called "trim"; the textured original keeps another name."""
    old = bpy.data.materials.get("trim")
    if old and not old.get("flat"):
        old.name = "trim_textured"
        MERGE["trim_textured"] = "trim"
        KEEP["trim_textured"] = KEEP["trim"]
    mat = material("trim", (0.004, 0.004, 0.005), 0.0, 0.75)
    mat["flat"] = True
    return mat


def optimise(body, wheels):
    """Thin and merge the main model in place; returns the new body."""
    _flat_trim()
    name = body.name
    parts = _split(body)
    paint = parts["paint"].data
    skin = BVHTree.FromPolygons([v.co.copy() for v in paint.vertices],
                                [list(q.vertices) for q in paint.polygons])
    for mat, part in parts.items():
        _decimate(part, KEEP.get(mat, 1.0),
                  skin if mat.startswith("trim") and mat != "trim_gloss" else None)
    body_parts = list(parts.values())
    # the brake discs are round and plain: they can stand still with the body, which keeps the
    # wheels at three materials
    spinning = {}
    for wheel_name, wheel in wheels.items():
        split = _split(wheel)
        if "rim_disc" in split:
            disc = split.pop("rim_disc")
            disc.data.transform(disc.matrix_world)
            disc.matrix_world.identity()
            body_parts.append(disc)
        spinning[wheel_name] = split
    body = _join(body_parts, name)
    _assign(body, MERGE)
    if len(body.material_slots) > 15:   # the helmet can share the chrome before a light does
        _assign(body, {"trim_driver_helmet": "trim_chrome"})
    for wheel_name, parts in spinning.items():
        for mat, part in parts.items():
            ratio = KEEP.get(mat, 1.0)
            if mat == "rim_dark":   # only the big textured barrel of the base rim can be thinned;
                ratio = max(ratio, min(1.0, 3000 / triangles(part)))    # small rings spike
            _decimate(part, ratio)
        wheel = _join(list(parts.values()), wheel_name)
        _assign(wheel, {"rim_dark": "tire"}, plain_uv=("rim_dark",))
        wheels[wheel_name] = wheel
    return body


def _prune(ob, smallest, ceiling=None):
    """Delete loose parts shorter than ``smallest``, and everything above ``ceiling``: at 25 m
    they cannot be seen, and crushing them by decimation leaves spikes."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    seen, doomed = set(), []
    for start in bm.verts:
        if start in seen:
            continue
        seen.add(start)
        island, todo = [start], [start]
        while todo:
            vert = todo.pop()
            for edge in vert.link_edges:
                other = edge.other_vert(vert)
                if other not in seen:
                    seen.add(other)
                    island.append(other)
                    todo.append(other)
        size = max(max(v.co[i] for v in island) - min(v.co[i] for v in island) for i in range(3))
        low = min(v.co.z for v in island)
        if _is_wing([v.co for v in island]):    # rebuilt from hulls, not crushed
            doomed += island
            continue
        inside = ceiling is not None and low > ceiling and max(v.co.y for v in island) > -1.2
        if size < smallest or inside:       # whatever is high up at the tail is a wing
            doomed += island
    bmesh.ops.delete(bm, geom=doomed, context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()


def _far_wheel(wheel, name, trim, rim, sides=18):
    """A clean tyre and rim disc with the size of the real wheel."""
    co = [v.co for v in wheel.data.vertices]
    radius = max(math.hypot(c.y, c.z) for c in co)
    inner, outer = min(c.x for c in co), max(c.x for c in co)
    sign = 1 if wheel.location.x > 0 else -1
    face, back = (outer, inner) if sign > 0 else (inner, outer)
    rings = [(back, radius * 0.92), (back + sign * 0.03, radius), (face - sign * 0.03, radius),
             (face, radius * 0.92), (face - sign * 0.01, radius * 0.70),
             (face - sign * 0.04, radius * 0.68)]
    verts = [(x, r * math.cos(k / sides * math.tau), r * math.sin(k / sides * math.tau))
             for x, r in rings for k in range(sides)]
    faces, mats = [], []
    for i in range(len(rings) - 1):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append((i * sides + k, i * sides + j, (i + 1) * sides + j, (i + 1) * sides + k))
            mats.append(0)
    faces.append(tuple(range((len(rings) - 1) * sides, len(rings) * sides)))
    mats.append(1)
    faces.append(tuple(range(sides)))
    mats.append(0)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(trim)
    me.materials.append(rim)
    for poly, index in zip(me.polygons, mats):
        poly.material_index = index
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = wheel.location
    return ob


def _islands(me, faces):
    """Groups of connected faces, as lists of vertex positions."""
    parent = {}

    def root(i):
        while parent.setdefault(i, i) != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for p in faces:
        for i in p.vertices[1:]:
            parent[root(i)] = root(p.vertices[0])
    groups = {}
    for i in list(parent):
        groups.setdefault(root(i), []).append(me.vertices[i].co)
    return list(groups.values())


def _faces_of(body, prefix):
    slots = [s.material.name for s in body.material_slots]
    wanted = {i for i, n in enumerate(slots) if n.startswith(prefix)}
    return [p for p in body.data.polygons if p.material_index in wanted]


def _box(points):
    return ([min(p[i] for p in points) for i in range(3)],
            [max(p[i] for p in points) for i in range(3)])


def _solid(name, verts, faces, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _is_wing(points):
    """A loose part high above the tail: wing blade, end plate or upright."""
    lo, hi = _box(points)
    return hi[1] < -1.2 and lo[2] > 0.75 and max(b - a for a, b in zip(lo, hi)) > 0.08


def _far_wing(body, materials):
    """Each wing part as its convex hull: a few faces, and the outline stays."""
    parts = []
    for prefix, mat in materials:
        faces = [p for p in _faces_of(body, prefix) if p.center.y < -1.0 and p.center.z > 0.75]
        for points in _islands(body.data, faces):
            if not _is_wing(points):
                continue
            bm = bmesh.new()
            for point in points:
                bm.verts.new(point)
            hull = bmesh.ops.convex_hull(bm, input=bm.verts)
            bmesh.ops.delete(bm, geom=[g for g in hull["geom_interior"]
                                       if isinstance(g, bmesh.types.BMVert)], context="VERTS")
            bmesh.ops.dissolve_limit(bm, angle_limit=0.12, verts=bm.verts, edges=bm.edges)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            me = bpy.data.meshes.new("wing")
            bm.to_mesh(me)
            bm.free()
            me.materials.append(mat)
            ob = bpy.data.objects.new("wing", me)
            bpy.context.scene.collection.objects.link(ob)
            parts.append(ob)
    return parts


def _far_rear(body, plate_mat, pipe_mat, sides=8):
    """What the eye misses first on a distant tail: the bright plate and the pipe ends."""
    parts = []
    plate = [body.data.vertices[i].co for p in _faces_of(body, "trim_plate") if p.center.y < 0
             for i in p.vertices]
    if plate:
        lo, hi = _box(plate)
        y = lo[1] - 0.006
        parts.append(_solid("plate", [(lo[0], y, lo[2]), (hi[0], y, lo[2]), (hi[0], y, hi[2]),
                                      (lo[0], y, hi[2])], [(0, 1, 2, 3)], plate_mat))
    tail = min(v.co.y for v in body.data.vertices)
    low = [p for p in _faces_of(body, "trim_chrome")
           if p.center.y < tail + 0.4 and p.center.z < 0.45]
    pipes = []
    for points in _islands(body.data, low):
        lo, hi = _box(points)
        if hi[0] - lo[0] > 0.25 or hi[2] - lo[2] < 0.03:      # trim strips, not pipes
            continue
        centre = [(a + b) / 2 for a, b in zip(lo, hi)]
        if not any(abs(centre[0] - c[0]) < 0.05 and abs(centre[2] - c[2]) < 0.05 for c, _ in pipes):
            pipes.append((centre, (lo, hi)))
    for centre, (lo, hi) in pipes:
        rx, rz = (hi[0] - lo[0]) / 2, (hi[2] - lo[2]) / 2
        verts = [(centre[0] + rx * math.cos(k / sides * math.tau), y,
                  centre[2] + rz * math.sin(k / sides * math.tau))
                 for y in (lo[1], lo[1] + 0.12) for k in range(sides)]
        faces = [(k, (k + 1) % sides, (k + 1) % sides + sides, k + sides) for k in range(sides)]
        parts.append(_solid("pipe", verts, faces, pipe_mat))
    return parts


def export_far(body, wheels, path):
    """Write the far model, built from copies; the main model is left as it is."""
    scene = bpy.context.scene

    def copy(ob):
        other = ob.copy()
        other.data = ob.data.copy()
        scene.collection.objects.link(other)
        return other

    originals = [body, *wheels.values()]
    names = [ob.name for ob in originals]
    for ob, name in zip(originals, names):
        ob.name = name + "_main"
    plain = {"glass": material("far_glass", (0.01, 0.014, 0.018), 0.0, 0.05)}
    far, groups, kept = [], [], {}
    for mat, part in _split(copy(originals[0])).items():
        if mat.startswith(FAR_DROP):
            bpy.data.objects.remove(part)
            continue
        target = {"paint": "paint", "glass": "glass", "light_front": "light_front",
                  "light_rear": "light_rear", "trim_gloss": "gloss",
                  "trim_chrome": "gloss"}.get(mat, "trim")
        kept.setdefault(target, []).append(part)
    for target, members in kept.items():
        part = _join(members, "part")
        if target == "trim":        # matte trim inside the cabin (cage, wipers) goes
            _prune(part, 0.35, 0.72)
        elif target == "gloss":
            _prune(part, 0.6)
        elif target == "paint":
            _prune(part, 0.0)
        name = "trim" if target == "gloss" else target
        part.data.materials.clear()
        part.data.materials.append(plain.get(name) or bpy.data.materials[name])
        for p in part.data.polygons:
            p.material_index = 0
        _decimate(part, FAR_BODY[target] / max(1, triangles(part)))
        groups.append(part)
    # "light_front" is the bright surface among the allowed far materials
    groups += _far_rear(originals[0], bpy.data.materials["light_front"],
                        bpy.data.materials["light_front"])
    groups += _far_wing(originals[0], (("trim", bpy.data.materials["trim"]),
                                       ("paint", bpy.data.materials["paint"])))
    joined = _join(groups, "Body")
    _assign(joined, {})
    joined.name = "Body"
    far.append(joined)
    for ob, name in zip(originals[1:], names[1:]):
        far.append(_far_wheel(ob, name, bpy.data.materials["trim"], bpy.data.materials["rim"]))
        far[-1].name = name
    # the far model must not drag textures along: simple stand-ins under the same names
    renamed, stand_ins = [], []
    for name, colour, metallic, roughness, alpha in (
            ("paint", (0.3, 0.3, 0.3), 0.8, 0.3, 1.0), ("glass", (0.01, 0.014, 0.018), 0.0, 0.05, 0.85),
            ("trim", (0.004, 0.004, 0.005), 0.0, 0.75, 1.0), ("rim", (0.16, 0.17, 0.18), 1.0, 0.35, 1.0),
            ("light_front", (0.6, 0.65, 0.7), 0.0, 0.2, 1.0),
            ("light_rear", (0.25, 0.0, 0.0), 0.0, 0.2, 1.0)):
        real = bpy.data.materials["far_glass" if name == "glass" else name]
        source = bpy.data.materials.get(name)
        if source:
            if name == "paint":
                colour = tuple(source.node_tree.nodes["Principled BSDF"].inputs["Base Color"]
                               .default_value)[:3]
            source.name = name + "_keep"
            renamed.append((source, name))
        stand = material(name, colour, metallic, roughness)
        if alpha < 1.0:
            stand.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = alpha
            stand.surface_render_method = "BLENDED"
        stand_ins.append(stand)
        for ob in far:
            for slot in ob.material_slots:
                if slot.material == real or slot.material == source:
                    slot.material = stand
    bpy.ops.object.select_all(action="DESELECT")
    for ob in far:
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_yup=True,
                              export_animations=False, export_normals=True,
                              export_texcoords=False, use_selection=True)
    count = sum(triangles(ob) for ob in far)
    for ob in far:
        bpy.data.objects.remove(ob)
    for stand in stand_ins:
        bpy.data.materials.remove(stand)
    for source, name in renamed:
        source.name = name
    bpy.data.materials.remove(plain["glass"])
    for ob, name in zip(originals, names):
        ob.name = name
    return count
