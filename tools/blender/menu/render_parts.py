"""Pictures of the tuning parts: every part is modelled here and rendered alone.

    python3 tools/blender/menu/render_parts.py <hdri dir> <out dir> [names]

Needs `pip install bpy` and empty_warehouse_01_4k.hdr (CC0, Poly Haven).
"""
import math
import os
import random
import sys

import bpy
import bmesh  # only importable once bpy is
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
SIZE = (640, 400)
TAU = math.tau


# -- materials -----------------------------------------------------------------

def material(name, color, metallic=1.0, rough=0.3, bump=0.0, grain=60.0, coat=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    bsdf = tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = 0.04
    coords = tree.nodes.new("ShaderNodeTexCoord")
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 7.0
    noise.inputs["Detail"].default_value = 8.0
    tree.links.new(coords.outputs["Object"], noise.inputs["Vector"])
    # Uneven gloss, as on anything that has been handled.
    spread = tree.nodes.new("ShaderNodeMapRange")
    spread.inputs["From Min"].default_value = 0.3
    spread.inputs["From Max"].default_value = 0.7
    spread.inputs["To Min"].default_value = rough * 0.7
    spread.inputs["To Max"].default_value = min(1.0, rough * 1.4)
    tree.links.new(noise.outputs["Fac"], spread.inputs["Value"])
    tree.links.new(spread.outputs["Result"], bsdf.inputs["Roughness"])
    if bump > 0.0:
        fine = tree.nodes.new("ShaderNodeTexNoise")
        fine.inputs["Scale"].default_value = grain
        fine.inputs["Detail"].default_value = 4.0
        tree.links.new(coords.outputs["Object"], fine.inputs["Vector"])
        node = tree.nodes.new("ShaderNodeBump")
        node.inputs["Strength"].default_value = bump
        node.inputs["Distance"].default_value = 0.02
        tree.links.new(fine.outputs["Fac"], node.inputs["Height"])
        tree.links.new(node.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def carbon():
    """Woven carbon fibre under clear lacquer."""
    mat = material("carbon", (0.02, 0.02, 0.022), 0.6, 0.35, coat=1.0)
    tree = mat.node_tree
    new, link = tree.nodes.new, tree.links.new
    coords = new("ShaderNodeTexCoord")
    turn = new("ShaderNodeMapping")
    turn.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(45))
    link(coords.outputs["Object"], turn.inputs["Vector"])
    check = new("ShaderNodeTexChecker")
    check.inputs["Scale"].default_value = 44.0
    check.inputs["Color1"].default_value = (0.006, 0.006, 0.007, 1)
    check.inputs["Color2"].default_value = (0.055, 0.058, 0.065, 1)
    link(turn.outputs["Vector"], check.inputs["Vector"])
    link(check.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
    return mat


def palette():
    return {
        "cast": material("cast", (0.55, 0.56, 0.58), 1.0, 0.48, bump=0.35, grain=90.0),
        "alu": material("alu", (0.82, 0.83, 0.85), 1.0, 0.22, bump=0.05),
        "steel": material("steel", (0.56, 0.55, 0.54), 1.0, 0.18, bump=0.04, grain=200.0),
        "chrome": material("chrome", (0.9, 0.9, 0.92), 1.0, 0.04),
        "dark": material("dark", (0.09, 0.09, 0.1), 1.0, 0.34, bump=0.08),
        "iron": material("iron", (0.16, 0.12, 0.1), 0.9, 0.55, bump=0.5, grain=70.0),
        "red": material("red", (0.55, 0.008, 0.006), 0.6, 0.22, coat=1.0),
        "blue": material("blue", (0.008, 0.07, 0.45), 0.75, 0.2, coat=1.0),
        "gold": material("gold", (0.85, 0.55, 0.16), 1.0, 0.26),
        "heat": material("heat", (0.36, 0.2, 0.14), 1.0, 0.24, bump=0.06),
        "rubber": material("rubber", (0.012, 0.012, 0.013), 0.0, 0.62, bump=0.2),
        "carbon": carbon(),
    }


# -- shapes --------------------------------------------------------------------

def place(mesh, name, mat, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0, smooth=True):
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    if smooth:
        mesh.shade_smooth()
        mesh.set_sharp_from_angle(angle=math.radians(35))
    if bevel > 0.0:
        mod = obj.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        mod.limit_method = "ANGLE"
    return obj


def solid(name, bm, mat, **kwargs):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return place(mesh, name, mat, **kwargs)


def box(size, mat, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.02):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    return solid("box", bm, mat, loc=loc, rot=rot, bevel=bevel)


def cylinder(radius, depth, mat, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.01, sides=64):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=radius, radius2=radius, depth=depth)
    return solid("cylinder", bm, mat, loc=loc, rot=rot, bevel=bevel)


def revolve(profile, mat, loc=(0, 0, 0), rot=(0, 0, 0), sides=96, bevel=0.0):
    """Turns (radius, z) points around z."""
    bm = bmesh.new()
    rings = [[bm.verts.new((r * math.cos(TAU * i / sides), r * math.sin(TAU * i / sides), z))
              for i in range(sides)] for r, z in profile]
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            bm.faces.new((a[i], a[j], b[j], b[i]))
    return solid("revolved", bm, mat, loc=loc, rot=rot, bevel=bevel)


def extrude(outline, depth, mat, loc=(0, 0, 0), rot=(0, 0, 0), twist=0.0, bevel=0.008, steps=6):
    """Raises a closed (x, y) outline along z; twist makes helical teeth."""
    bm = bmesh.new()
    rings = []
    for s in range(steps + 1):
        t = s / steps
        turn = Matrix.Rotation(twist * (t - 0.5), 2)
        rings.append([bm.verts.new((*(turn @ Vector(p)), depth * (t - 0.5))) for p in outline])
    n = len(outline)
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    return solid("extruded", bm, mat, loc=loc, rot=rot, bevel=bevel)


def tube(points, radius, mat, radii=None, loc=(0, 0, 0), rot=(0, 0, 0), smooth=True):
    """A round pipe along the points; radii scales the thickness per point."""
    curve = bpy.data.curves.new("tube", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 12
    curve.use_fill_caps = True
    spline = curve.splines.new("BEZIER" if smooth else "POLY")
    if smooth:
        spline.bezier_points.add(len(points) - 1)
        knots = spline.bezier_points
    else:
        spline.points.add(len(points) - 1)
        knots = spline.points
    for i, (knot, point) in enumerate(zip(knots, points)):
        if smooth:
            knot.co = point
            knot.handle_left_type = knot.handle_right_type = "AUTO"
        else:
            knot.co = (*point, 1.0)
        knot.radius = radii[i] if radii else 1.0
    obj = bpy.data.objects.new("tube", curve)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = rot
    curve.materials.append(mat)
    return obj


def bolts(mat, centre, radius, count, size, axis="z", start=0.0):
    for i in range(count):
        a = start + TAU * i / count
        c, s = math.cos(a) * radius, math.sin(a) * radius
        offset, rot = {"z": ((c, s, 0), (0, 0, 0)), "y": ((c, 0, s), (math.pi / 2, 0, 0)),
                       "x": ((0, c, s), (0, math.pi / 2, 0))}[axis]
        cylinder(size, size * 1.2, mat, Vector(centre) + Vector(offset), rot, bevel=size * 0.2, sides=6)


def cut(obj, cutters):
    """Removes the cutter shapes from the object."""
    for cutter in cutters:
        mod = obj.modifiers.new("cut", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.object = cutter
        cutter.hide_render = True
        cutter["helper"] = True


def gear(teeth, radius, depth, mat, loc, rot=(0, 0, 0), helix=0.22, phase=0.0):
    module = radius * 2.0 / teeth
    outline = []
    for i in range(teeth):
        for frac, r in ((0.0, -1.1), (0.18, 0.9), (0.42, 0.9), (0.6, -1.1), (0.8, -1.15)):
            a = phase + TAU * (i + frac) / teeth
            outline.append(((radius + r * module) * math.cos(a), (radius + r * module) * math.sin(a)))
    body = extrude(outline, depth, mat, loc, rot, twist=helix, bevel=0.006)
    frame = Matrix.Translation(Vector(loc)) @ body.rotation_euler.to_matrix().to_4x4()
    # Lightening holes, the raised hub and the shaft seat.
    if radius > 0.3:
        holes = []
        for i in range(6):
            a = TAU * i / 6
            at = frame @ Vector((math.cos(a) * radius * 0.55, math.sin(a) * radius * 0.55, 0.0))
            holes.append(cylinder(radius * 0.14, depth * 3, mat, at, rot, bevel=0))
        cut(body, holes)
    for side in (-1, 1):
        face = frame @ Vector((0, 0, side * depth * 0.5))
        revolve([(radius * 0.18, -0.03), (radius * 0.3, -0.03), (radius * 0.3, 0.03), (radius * 0.18, 0.03),
                 (radius * 0.18, -0.03)], mat, face, rot, bevel=0.006)
    return body


# -- the parts -----------------------------------------------------------------

def engine(m):
    """A V8 with its intake on top, seen from the front left."""
    box((0.95, 1.35, 0.5), m["cast"], (0, 0, 0.42), bevel=0.06)
    box((0.7, 1.25, 0.2), m["dark"], (0, 0, 0.1), bevel=0.07)
    for side in (-1, 1):
        lean = side * math.radians(38)
        frame = Matrix.Translation((side * 0.4, 0, 0.82)) @ Matrix.Rotation(lean, 4, "Y")
        turn = (0, lean, 0)
        box((0.46, 1.3, 0.34), m["cast"], frame @ Vector((0, 0, 0)), turn, bevel=0.04)
        box((0.42, 1.22, 0.17), m["red"], frame @ Vector((0, 0, 0.25)), turn, bevel=0.07)
        for x in (-0.09, 0.09):
            box((0.045, 1.02, 0.04), m["alu"], frame @ Vector((x, 0, 0.345)), turn, bevel=0.012)
        for y in (-0.52, -0.17, 0.17, 0.52):
            for x in (-0.17, 0.17):
                cylinder(0.026, 0.04, m["chrome"], frame @ Vector((x, y, 0.35)), turn, sides=6)
        for i, y in enumerate((-0.48, -0.16, 0.16, 0.48)):
            tube([(side * 0.55, y, 0.72), (side * 0.82, y, 0.62), (side * 0.84, y * 0.8 + 0.1, 0.34),
                  (side * 0.72, 0.12 + i * 0.05, 0.14), (side * 0.66, 0.7, 0.1)], 0.062, m["heat"])
            cylinder(0.085, 0.04, m["steel"], (side * 0.57, y, 0.72), (0, math.pi / 2 + lean, 0))
    box((0.34, 1.08, 0.17), m["alu"], (0, 0.02, 1.17), bevel=0.08)
    for y in (-0.38, -0.13, 0.13, 0.38):
        for side in (-1, 1):
            tube([(side * 0.08, y, 1.2), (side * 0.25, y, 1.22), (side * 0.36, y, 1.03)], 0.075, m["alu"])
    cylinder(0.13, 0.22, m["alu"], (0, -0.62, 1.19), (math.pi / 2, 0, 0))
    cylinder(0.105, 0.06, m["dark"], (0, -0.74, 1.19), (math.pi / 2, 0, 0))
    wheels = [(0.0, 0.3, 0.19), (-0.33, 0.72, 0.11), (0.33, 0.68, 0.12), (0.0, 0.84, 0.09)]
    for x, z, r in wheels:
        revolve([(0.03, -0.05), (r, -0.05), (r, -0.03), (r - 0.025, -0.02), (r - 0.025, 0.02), (r, 0.03),
                 (r, 0.05), (0.03, 0.05)], m["steel"], (x, -0.74, z), (math.pi / 2, 0, 0), bevel=0.004)
        bolts(m["dark"], (x, -0.8, z), r * 0.45, 3, 0.022, "y")
    tube([(-0.02, -0.74, 0.12), (-0.24, -0.74, 0.3), (-0.43, -0.74, 0.74), (-0.1, -0.74, 0.93), (0.36, -0.74, 0.8),
          (0.43, -0.74, 0.62), (0.17, -0.74, 0.2), (-0.02, -0.74, 0.12)], 0.022, m["rubber"])


def snail(mat, y, big, mirror=1.0):
    """The spiral housing of one side of a turbocharger."""
    points, radii = [], []
    for i in range(25):
        t = i / 24
        a = math.radians(95) - t * math.radians(330) * mirror
        r = big * (0.72 + 0.3 * t)
        points.append((math.cos(a) * r, y, 0.7 + math.sin(a) * r))
        radii.append(0.35 + 0.85 * t)
    end = Vector(points[-1])
    ahead = (end - Vector(points[-2])).normalized()
    for step in (0.18, 0.36):
        points.append(tuple(end + ahead * step))
        radii.append(1.2)
    tube(points, 0.155, mat, radii)
    mouth = Vector(points[-1])
    spin = ahead.to_track_quat("Z", "Y").to_euler()
    revolve([(0.15, -0.05), (0.265, -0.05), (0.265, 0.05), (0.15, 0.05), (0.15, -0.05)], mat, mouth, spin, bevel=0.012)


def turbo(m):
    snail(m["alu"], -0.3, 0.45)
    revolve([(0.46, -0.1), (0.46, 0.04), (0.3, 0.1), (0.28, 0.22), (0.32, 0.24), (0.32, 0.29), (0.25, 0.29),
             (0.215, 0.2), (0.2, 0.0)], m["alu"], (0, -0.34, 0.7), (math.pi / 2, 0, 0), bevel=0.01)
    revolve([(0.2, 0.0), (0.02, 0.02)], m["dark"], (0, -0.34, 0.7), (math.pi / 2, 0, 0))
    # Compressor wheel: swept blades around a nose.
    for i in range(11):
        a = TAU * i / 11
        long = 0.19 if i % 2 == 0 else 0.15
        points = []
        for k in range(6):
            t = k / 5
            r = 0.06 + (long - 0.06) * t
            points.append((math.cos(a + 0.9 * t * t) * r, -0.52 + 0.14 * t, 0.7 + math.sin(a + 0.9 * t * t) * r))
        tube(points, 0.016, m["chrome"], [1.0, 1.25, 1.2, 1.0, 0.8, 0.4])
    revolve([(0.075, 0.0), (0.06, 0.09), (0.035, 0.15), (0.0, 0.17)], m["chrome"], (0, -0.4, 0.7),
            (math.pi / 2, 0, 0))
    cylinder(0.035, 0.05, m["steel"], (0, -0.585, 0.7), (math.pi / 2, 0, 0), sides=6)
    bolts(m["steel"], (0, -0.36, 0.7), 0.4, 6, 0.032, "y", 0.3)
    # Bearing housing and the hot side behind it.
    revolve([(0.3, -0.04), (0.3, 0.0), (0.2, 0.02), (0.17, 0.1), (0.23, 0.12), (0.23, 0.17), (0.17, 0.19),
             (0.2, 0.3), (0.3, 0.32)], m["cast"], (0, -0.2, 0.7), (-math.pi / 2, 0, 0), bevel=0.008)
    snail(m["iron"], 0.3, 0.42, -1.0)
    cylinder(0.4, 0.2, m["iron"], (0, 0.3, 0.7), (math.pi / 2, 0, 0), bevel=0.05)
    tube([(0.04, -0.03, 0.88), (0.1, -0.05, 1.15), (-0.2, 0.0, 1.25), (-0.5, 0.1, 1.05)], 0.028, m["steel"])
    # Wastegate can with its rod.
    cylinder(0.11, 0.2, m["gold"], (0.55, -0.02, 0.45), (math.pi / 2, 0, 0), bevel=0.04)
    tube([(0.55, 0.08, 0.45), (0.5, 0.35, 0.5)], 0.016, m["chrome"])


def gearbox(m):
    """Two shafts with their helical gear pairs."""
    spacing = 0.86
    y = -0.42
    for i, (small, depth) in enumerate(((0.54, 0.2), (0.42, 0.2), (0.32, 0.2))):
        other = spacing - small
        pair_y = y + i * 0.34
        gear(int(small * 62), small, depth, m["steel"], (-0.4, pair_y, 0.68), (math.pi / 2, 0, 0), 0.2)
        gear(int(other * 62), other, depth, m["gold"] if i == 0 else m["steel"],
             (-0.4 + spacing, pair_y, 0.68), (math.pi / 2, 0, 0), -0.2, 0.09)
        if i < 2:
            for x in (-0.4, -0.4 + spacing):
                revolve([(0.14, -0.07), (0.2, -0.05), (0.2, 0.05), (0.14, 0.07)], m["gold"],
                        (x, pair_y + 0.17, 0.68), (math.pi / 2, 0, 0), bevel=0.01)
    for x in (-0.4, -0.4 + spacing):
        cylinder(0.085, 1.5, m["chrome"], (x, -0.05, 0.68), (math.pi / 2, 0, 0))
        cylinder(0.115, 0.2, m["dark"], (x, 0.62, 0.68), (math.pi / 2, 0, 0))
        for k in range(14):
            a = TAU * k / 14
            box((0.02, 0.2, 0.025), m["steel"], (x + math.cos(a) * 0.085, -0.7, 0.68 + math.sin(a) * 0.085),
                (0, -a, 0), bevel=0.004)


def coilover(m, x, y, lean):
    frame = Matrix.Translation((x, y, 0.0)) @ Matrix.Rotation(lean, 4, "Y")
    turn = (0, lean, 0)

    def at(z):
        return frame @ Vector((0, 0, z))

    cylinder(0.11, 0.66, m["gold"], at(0.5), turn, bevel=0.02)
    cylinder(0.05, 0.72, m["chrome"], at(1.1), turn)
    for i in range(14):
        cylinder(0.122, 0.014, m["gold"], at(0.3 + i * 0.022), turn, bevel=0.003)
    for z in (0.62, 0.68):
        cylinder(0.215, 0.05, m["alu"], at(z), turn, bevel=0.012, sides=12)
    coil = []
    turns, steps = 6.5, 20
    for i in range(int(turns * steps) + 1):
        a = TAU * i / steps
        z = 0.74 + (1.36 - 0.74) * i / (turns * steps)
        coil.append(tuple(frame @ Vector((math.cos(a) * 0.19, math.sin(a) * 0.19, z))))
    tube(coil, 0.04, m["red"], smooth=False)
    cylinder(0.235, 0.06, m["alu"], at(1.41), turn, bevel=0.015)
    cylinder(0.16, 0.09, m["dark"], at(1.48), turn, bevel=0.025)
    cylinder(0.05, 0.09, m["chrome"], at(1.56), turn, sides=6)
    for k in range(3):
        a = TAU * k / 3 + 0.5
        cylinder(0.022, 0.1, m["chrome"], frame @ Vector((math.cos(a) * 0.12, math.sin(a) * 0.12, 1.55)), turn)
    revolve([(0.045, -0.09), (0.11, -0.09), (0.11, 0.09), (0.045, 0.09), (0.045, -0.09)], m["dark"], at(0.11),
            (math.pi / 2, 0, lean * 0), bevel=0.012)


def suspension(m):
    coilover(m, -0.34, -0.1, math.radians(-13))
    coilover(m, 0.36, 0.16, math.radians(13))


def brakes(m):
    """A drilled, vented disc with its caliper."""
    front = (math.pi / 2, 0, 0)
    centre = Vector((0, 0, 0.8))
    for y in (-0.075, 0.075):
        ring = revolve([(0.42, -0.028), (0.79, -0.028), (0.79, 0.028), (0.42, 0.028), (0.42, -0.028)], m["steel"],
                       centre + Vector((0, y, 0)), front, bevel=0.008)
        holes = []
        for k in range(16):
            for j, r in enumerate((0.5, 0.605, 0.71)):
                a = TAU * k / 16 + j * 0.13
                holes.append(cylinder(0.028, 0.1, m["dark"], centre + Vector((math.cos(a) * r, y, math.sin(a) * r)),
                                      front, bevel=0, sides=20))
        cut(ring, holes)
    for k in range(30):
        a = TAU * k / 30
        box((0.27, 0.1, 0.03), m["iron"], centre + Vector((math.cos(a) * 0.6, 0, math.sin(a) * 0.6)), (0, -a - 0.3, 0),
            bevel=0.005)
    revolve([(0.44, 0.04), (0.42, 0.1), (0.29, 0.11), (0.27, 0.24), (0.23, 0.26), (0.1, 0.26), (0.085, 0.22)],
            m["dark"], centre, front, bevel=0.012)
    bolts(m["chrome"], centre + Vector((0, -0.11, 0)), 0.365, 10, 0.032, "y")
    bolts(m["chrome"], centre + Vector((0, -0.27, 0)), 0.165, 5, 0.035, "y", 0.4)
    cylinder(0.07, 0.1, m["steel"], centre + Vector((0, -0.25, 0)), front)
    # The caliper grips the disc on the upper right.
    a0, a1 = math.radians(-22), math.radians(68)
    outline = [(math.cos(a0 + (a1 - a0) * i / 20) * 0.9, math.sin(a0 + (a1 - a0) * i / 20) * 0.9) for i in range(21)]
    outline += [(math.cos(a1 - (a1 - a0) * i / 20) * 0.56, math.sin(a1 - (a1 - a0) * i / 20) * 0.56)
                for i in range(21)]
    extrude(outline, 0.34, m["red"], centre + Vector((0, -0.04, 0)), front, bevel=0.05, steps=1)
    for a in (-6, 23, 52):
        angle = math.radians(a)
        at = centre + Vector((math.cos(angle) * 0.73, -0.215, math.sin(angle) * 0.73))
        cylinder(0.075, 0.05, m["red"], at, front, bevel=0.015)
        cylinder(0.038, 0.09, m["chrome"], at, front, sides=6)


def panel(m, width, length, loc, rot):
    """A bonnet shaped carbon shell with two vents."""
    bm = bmesh.new()
    nx, ny = 36, 36
    grid = []
    for j in range(ny + 1):
        v = j / ny
        row = []
        for i in range(nx + 1):
            u = i / nx * 2 - 1
            w = width * (0.78 + 0.22 * v)
            z = 0.2 * (1 - u * u) + 0.1 * math.sin(v * math.pi) + 0.045 * math.exp(-((abs(u) - 0.55) / 0.09) ** 2)
            row.append(bm.verts.new((u * w / 2, (v - 0.5) * length, z)))
        grid.append(row)
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    shell = solid("shell", bm, m["carbon"], loc=loc, rot=rot)
    thick = shell.modifiers.new("thick", "SOLIDIFY")
    thick.thickness = 0.035
    thick.offset = 0.0
    frame = Matrix.Translation(Vector(loc)) @ shell.rotation_euler.to_matrix().to_4x4()
    for side in (-1, 1):
        for k in range(4):
            box((0.3, 0.035, 0.03), m["rubber"], frame @ Vector((side * width * 0.13, 0.05 + k * 0.1, 0.33 - k * 0.012)),
                rot, bevel=0.012)
    for u in (-0.36, 0.36):
        for v in (-0.4, 0.4):
            cylinder(0.04, 0.03, m["alu"], frame @ Vector((u * width, v * length, 0.21)), rot, sides=32)


def weight(m):
    panel(m, 1.6, 1.25, (0, 0, 0.55), (math.radians(34), math.radians(-8), math.radians(-18)))


def nitro(m):
    """A bottle in its two brackets, with valve and braided line."""
    lie = (0, math.radians(72), math.radians(-24))
    frame = Matrix.Translation((0, 0, 0.62)) @ Matrix.Rotation(lie[2], 4, "Z") @ Matrix.Rotation(lie[1], 4, "Y")
    revolve([(0.0, -0.72), (0.2, -0.71), (0.29, -0.64), (0.31, -0.5), (0.31, 0.42), (0.28, 0.56), (0.18, 0.66),
             (0.1, 0.71), (0.09, 0.8)], m["blue"], frame @ Vector(), lie)
    for z in (-0.36, 0.22):
        revolve([(0.312, -0.06), (0.335, -0.05), (0.335, 0.05), (0.312, 0.06)], m["dark"], frame @ Vector((0, 0, z)),
                lie, bevel=0.006)
        cylinder(0.035, 0.09, m["chrome"], frame @ Vector((0, -0.35, z)), (lie[0] + math.pi / 2, lie[1], lie[2]))
    for z in (-0.19, 0.06):
        revolve([(0.312, -0.012), (0.316, 0.0), (0.312, 0.012)], m["chrome"], frame @ Vector((0, 0, z)), lie)
    cylinder(0.11, 0.1, m["chrome"], frame @ Vector((0, 0, 0.84)), lie, sides=8)
    cylinder(0.075, 0.14, m["alu"], frame @ Vector((0, 0, 0.93)), lie)
    cylinder(0.055, 0.2, m["chrome"], frame @ Vector((0, -0.1, 0.9)), (lie[0] + math.pi / 2, lie[1], lie[2]), sides=8)
    cylinder(0.12, 0.035, m["red"], frame @ Vector((0, 0, 1.03)), lie, bevel=0.012, sides=10)
    path = [frame @ Vector(p) for p in ((0, -0.18, 0.9), (0.0, -0.5, 0.95), (0.35, -0.55, 0.55),
                                        (0.55, -0.4, -0.1), (0.45, -0.3, -0.65))]
    tube([tuple(p) for p in path], 0.034, m["steel"])
    cylinder(0.055, 0.12, m["blue"], path[0], (lie[0] + math.pi / 2, lie[1], lie[2]), sides=6)
    cylinder(0.055, 0.12, m["red"], path[-1], lie, sides=6)


def tires(m):
    """One wheel of the Tarva GT, taken off the car."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "assets", "cars", "tarva", "tarva.glb"))
    added = [o for o in bpy.data.objects if o not in before]
    wheel = next(o for o in added if o.name.startswith("Wheel_FL"))
    keep = {wheel} | set(wheel.children_recursive)
    matrix = wheel.matrix_world.copy()
    wheel.parent = None
    wheel.matrix_world = matrix
    for obj in added:
        if obj not in keep:
            bpy.data.objects.remove(obj)
    bpy.context.view_layer.update()
    wheel.location -= sum((wheel.matrix_world @ Vector(c) for c in wheel.bound_box), Vector()) / 8
    wheel.location.z += 0.37


# name: (builder, view direction from the part to the camera)
PARTS = {
    "engine": (engine, (-0.75, -1.0, 0.55)),
    "turbo": (turbo, (-0.6, -1.0, 0.3)),
    "gearbox": (gearbox, (-0.65, -1.0, 0.42)),
    "tires": (tires, (-1.0, -0.62, 0.2)),
    "suspension": (suspension, (0.12, -1.0, 0.18)),
    "brakes": (brakes, (-0.42, -1.0, 0.16)),
    "weight": (weight, (-0.1, -1.0, 0.5)),
    "nitro": (nitro, (-0.12, -1.0, 0.34)),
}


# -- studio --------------------------------------------------------------------

def studio(hdri_dir):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("hall")
    scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    new, link = tree.nodes.new, tree.links.new
    coords = new("ShaderNodeTexCoord")
    turn = new("ShaderNodeMapping")
    turn.inputs["Rotation"].default_value = (0, 0, math.radians(300))
    link(coords.outputs["Generated"], turn.inputs["Vector"])
    env = new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(os.path.join(hdri_dir, "empty_warehouse_01_4k.hdr"))
    link(turn.outputs["Vector"], env.inputs["Vector"])
    # The hall lights the metal fully but stays dim behind it.
    path = new("ShaderNodeLightPath")
    strength = new("ShaderNodeMapRange")
    strength.inputs["To Min"].default_value = 0.85
    strength.inputs["To Max"].default_value = 0.07
    link(path.outputs["Is Camera Ray"], strength.inputs["Value"])
    background = tree.nodes["Background"]
    link(env.outputs["Color"], background.inputs["Color"])
    link(strength.outputs["Result"], background.inputs["Strength"])


def lamp(target, direction, distance, size, power, color):
    light = bpy.data.lights.new("lamp", "AREA")
    light.size = size
    light.energy = power
    light.color = color
    obj = bpy.data.objects.new("lamp", light)
    bpy.context.collection.objects.link(obj)
    offset = Vector(direction).normalized() * distance
    obj.location = target + offset
    obj.rotation_euler = offset.to_track_quat("Z", "Y").to_euler()


def bounds():
    """The corners of everything that was built (a few thousand points of it)."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    points = []
    for obj in bpy.context.scene.objects:
        if obj.type in ("MESH", "CURVE") and not obj.get("helper"):
            shown = obj.evaluated_get(depsgraph)
            mesh = shown.to_mesh()
            step = max(1, len(mesh.vertices) // 600)
            points += [shown.matrix_world @ v.co for v in list(mesh.vertices)[::step]]
            shown.to_mesh_clear()
    return points


def frame_camera(points, view):
    """Fits the part into the middle half: the card crops the sides and writes its
    name over the top quarter and its level over the bottom one."""
    scene = bpy.context.scene
    camera = bpy.data.cameras.new("camera")
    camera.lens = 85
    obj = bpy.data.objects.new("camera", camera)
    scene.collection.objects.link(obj)
    scene.camera = obj
    low = Vector([min(p[i] for p in points) for i in range(3)])
    high = Vector([max(p[i] for p in points) for i in range(3)])
    centre = (low + high) / 2
    back = Vector(view).normalized()
    obj.rotation_euler = back.to_track_quat("Z", "Y").to_euler()
    distance = 6.0
    for _ in range(6):
        obj.location = centre + back * distance
        bpy.context.view_layer.update()
        seen = [world_to_camera_view(scene, obj, p) for p in points]
        width = max(p.x for p in seen) - min(p.x for p in seen)
        height = max(p.y for p in seen) - min(p.y for p in seen)
        distance *= max(width / 0.57, height / 0.53)
        middle_x = (max(p.x for p in seen) + min(p.x for p in seen)) / 2
        bottom = min(p.y for p in seen)
        camera.shift_x += middle_x - 0.5
        camera.shift_y += (bottom - 0.215) * SIZE[1] / SIZE[0]
    camera.dof.use_dof = True
    camera.dof.focus_distance = distance * 0.93
    camera.dof.aperture_fstop = 0.9
    return centre, low.z


def render(name, hdri_dir, out_dir, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    random.seed(7)
    scene = bpy.context.scene
    build, view = PARTS[name]
    build(palette())
    bpy.context.view_layer.update()
    centre, ground = frame_camera(bounds(), view)
    studio(hdri_dir)
    bench = material("bench", (0.006, 0.007, 0.009), 0.0, 0.24)
    gloss = bench.node_tree.nodes["Principled BSDF"].inputs["Roughness"]
    bench.node_tree.links.remove(gloss.links[0])  # an even floor, without blotches
    bench.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.12
    plane = box((60, 60, 0.02), bench, (0, 0, ground - 0.02), bevel=0)
    plane.name = "floor"
    lamp(centre, (-1.0, -0.6, 0.9), 3.0, 1.6, 70, (1.0, 0.93, 0.84))
    lamp(centre, (1.0, 0.5, 0.5), 2.6, 0.7, 90, (1.0, 0.45, 0.14))
    lamp(centre, (-0.3, 0.9, 0.8), 2.8, 1.0, 60, (0.45, 0.65, 1.0))
    lamp(centre, (0.2, -0.3, 1.0), 2.6, 2.2, 30, (1.0, 1.0, 1.0))

    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = SIZE
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 90
    scene.render.filepath = os.path.join(out_dir, "part_%s.jpg" % name)
    bpy.ops.render.render(write_still=True)
    print("rendered part_" + name, flush=True)


if __name__ == "__main__":
    hdris, out = sys.argv[1], os.path.abspath(sys.argv[2])
    for part in sys.argv[3:] or PARTS:
        render(part, hdris, out, int(os.environ.get("SAMPLES", "128")))
