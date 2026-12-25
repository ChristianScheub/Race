"""Own-design saloon (brand "Valden", invented) modelled from a subdivision cage.

    python3 tools/blender/cars/sedan.py [--render] [--out DIR]

Prototype: it is not part of the game yet. Wheels and tyres come from the CarConcept base
(CC BY 4.0); the body, lamps, glasshouse, interior and rims are built here.
"""

import math
import os
import sys

import bpy
import bmesh  # noqa: I001 - only importable after bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)

import concept  # noqa: E402
import depth  # noqa: E402
import variants  # noqa: E402
from curves import Curve  # noqa: E402
from kit import Kit, Surface, material  # noqa: E402

FRONT_AXLE, REAR_AXLE, RADIUS, TRACK = 1.49, -1.45, 0.345, 0.80
NOSE, TAIL = 2.42, -2.42

# side view, as (y, value) from tail to nose
HALF_WIDTH = [(-2.42, 0.70), (-2.34, 0.83), (-2.15, 0.885), (-1.45, 0.925), (-0.3, 0.915),
              (0.7, 0.915), (1.49, 0.925), (2.0, 0.88), (2.28, 0.80), (2.42, 0.62)]
BOTTOM = [(-2.42, 0.40), (-2.3, 0.31), (-1.9, 0.25), (-1.45, 0.20), (1.49, 0.19), (2.1, 0.20),
          (2.42, 0.27)]
BELT = [(-2.42, 0.90), (-2.3, 0.99), (-1.9, 1.035), (-1.3, 1.04), (-0.4, 0.985), (0.5, 0.955),
        (0.95, 0.93), (1.49, 0.855), (2.0, 0.76), (2.28, 0.69), (2.42, 0.60)]
TOP = [(-2.42, 0.94), (-2.3, 1.06), (-2.0, 1.105), (-1.66, 1.12), (-1.52, 1.14), (-1.15, 1.30),
       (-0.80, 1.425), (-0.3, 1.465), (0.12, 1.445), (0.5, 1.27), (0.93, 0.995), (1.1, 0.965),
       (1.6, 0.91), (2.0, 0.83), (2.3, 0.735), (2.42, 0.62)]
ROOF_WIDTH = [(-2.42, 0.55), (-1.6, 0.66), (-0.8, 0.575), (0.12, 0.585), (0.93, 0.70),
              (2.42, 0.55)]

SCREEN, ROOF_FRONT, ROOF_REAR, REAR_SCREEN = 0.93, 0.12, -0.80, -1.52
DLO_FRONT, DLO_REAR, B_PILLAR = 0.66, -1.08, (-0.22, -0.11)


def ring(y):
    """Right half of one cross-section, from the middle of the floor to the middle of the top."""
    w, zb, belt = Curve(HALF_WIDTH)(y), Curve(BOTTOM)(y), Curve(BELT)(y)
    top, wr = Curve(TOP)(y), Curve(ROOF_WIDTH)(y)
    mid = zb + (belt - zb) * 0.56
    cabin = max(0.0, min(1.0, (top - belt - 0.06) / 0.30))
    pts = [(0.0, zb), (0.66 * w, zb), (0.925 * w, zb + 0.035), (0.975 * w, zb + 0.17),
           (1.0 * w, mid), (0.99 * w, belt - 0.085), (0.955 * w, belt)]
    # glasshouse where there is one, otherwise a gently crowned lid
    house = [(0.885 * w, belt + 0.02), ((0.885 * w + wr) / 2 + 0.008, belt + (top - belt) * 0.52),
             (wr, top - 0.055), (wr * 0.90, top - 0.030), (wr * 0.55, top - 0.008), (0.0, top)]
    lid = [(0.86 * w, belt + 0.012), (0.73 * w, belt + (top - belt) * 0.45),
           (0.55 * w, belt + (top - belt) * 0.80), (0.42 * w, top - 0.010),
           (0.24 * w, top - 0.003), (0.0, top)]
    for (hx, hz), (lx, lz) in zip(house, lid):
        pts.append((lx + (hx - lx) * cabin, lz + (hz - lz) * cabin))
    return pts


def stations():
    keys = {TAIL, TAIL + 0.025, TAIL + 0.08, NOSE - 0.08, NOSE - 0.025, NOSE, SCREEN, ROOF_FRONT,
            ROOF_REAR, REAR_SCREEN, DLO_FRONT, DLO_REAR, *B_PILLAR}
    keys |= {float(v) for v in np.arange(TAIL + 0.18, NOSE - 0.1, 0.13)}
    out = []
    for y in sorted(keys):
        if out and y - out[-1] < 0.02:
            continue
        out.append(y)
    return out


def segment_material(row, y):
    if row <= 2:
        return "trim_mechanical"
    if row in (7, 8) and DLO_REAR < y < DLO_FRONT:
        return "trim_gloss" if B_PILLAR[0] < y < B_PILLAR[1] else "glass"
    if row in (10, 11) and (ROOF_FRONT < y < SCREEN or REAR_SCREEN < y < ROOF_REAR):
        return "glass"
    return "paint"


def shell():
    """The body as a quad cage, smoothed by two levels of subdivision."""
    ys = stations()
    names = ["paint", "glass", "trim_mechanical", "trim_gloss"]
    bm = bmesh.new()
    rings = []
    for y in ys:
        half = ring(y)
        full = half + [(-x, z) for x, z in half[-2:0:-1]]
        rings.append([bm.verts.new((x, y, z)) for x, z in full])
    n, last = len(rings[0]), len(ring(0.0)) - 1
    crease = bm.edges.layers.float.new("crease_edge")
    for i in range(len(ys) - 1):
        ym = (ys[i] + ys[i + 1]) / 2
        for k in range(n):
            j = (k + 1) % n
            row = k if k < last else n - 1 - k
            face = bm.faces.new((rings[i][k], rings[i][j], rings[i + 1][j], rings[i + 1][k]))
            face.material_index = names.index(segment_material(row, ym))
    for end in (rings[0], rings[-1]):
        face = bm.faces.new(end if end is rings[-1] else end[::-1])
        face.material_index = 0
        for e in face.edges:
            e[crease] = 0.45
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    sharp = {2: 0.55, 6: 0.55, 7: 0.7, 9: 0.35, 10: 0.35}
    for e in bm.edges:
        a, b = e.verts
        for i in range(len(ys)):
            if a in rings[i] and b in rings[i]:
                break
        else:
            k = next(r.index(a) for r in rings if a in r)
            row = k if k <= last else n - k
            if row in sharp:
                e[crease] = max(e[crease], sharp[row])
    me = bpy.data.meshes.new("Body")
    bm.to_mesh(me)
    bm.free()
    for name in names:
        me.materials.append(bpy.data.materials[name])
    body = bpy.data.objects.new("Body", me)
    bpy.context.scene.collection.objects.link(body)
    mod = body.modifiers.new("smooth", "SUBSURF")
    mod.levels = mod.render_levels = 2
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.modifier_apply(modifier=mod.name)
    for p in body.data.polygons:
        p.use_smooth = True
    return body


# -- helpers on the finished surface ---------------------------------------

def side_points(kit, pts, sign, lift=0.0, step=0.04):
    """Project (y, z) points onto one flank."""
    out = []
    for (ya, za), (yb, zb) in zip(pts, pts[1:]):
        n = max(1, int(math.hypot(yb - ya, zb - za) / step))
        for k in range(n):
            out.append((ya + (yb - ya) * k / n, za + (zb - za) * k / n))
    out.append(pts[-1])
    hits = []
    for y, z in out:
        hit, normal = kit.surface.hit((sign * 3.0, y, z), (-sign, 0, 0))
        if hit is not None:
            hits.append(hit + normal * lift)
    return hits


def top_points(kit, pts, lift=0.0, step=0.05):
    out = []
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        n = max(1, int(math.hypot(xb - xa, yb - ya) / step))
        for k in range(n):
            out.append((xa + (xb - xa) * k / n, ya + (yb - ya) * k / n))
    out.append(pts[-1])
    hits = []
    for x, y in out:
        hit, normal = kit.surface.hit((x, y, 3.0), (0, 0, -1))
        if hit is not None:
            hits.append(hit + normal * lift)
    return hits


def shut_lines(kit, gap):
    for sign in (1, -1):
        for line in ([(0.80, 0.27), (0.84, 0.55), (0.80, 0.93)],
                     [(-0.16, 0.26), (-0.165, 0.60), (-0.165, 0.97)],
                     [(-0.93, 0.27), (-1.03, 0.45), (-1.13, 0.75), (-1.12, 1.0)],
                     [(0.80, 0.27), (-0.93, 0.27)]):
            kit.sweep(side_points(kit, line, sign), gap, 0.0042, 6)
        kit.sweep(top_points(kit, [(sign * 0.60, 1.02), (sign * 0.56, 1.7), (sign * 0.47, 2.25)]),
                  gap, 0.0042, 6)
        kit.sweep(top_points(kit, [(sign * 0.56, -1.62), (sign * 0.58, -2.3)]), gap, 0.0042, 6)
    kit.sweep(top_points(kit, [(-0.56, -1.62), (0.56, -1.62)]), gap, 0.0042, 6)


def glazing(kit, chrome, black):
    for sign in (1, -1):
        sill = [(y, Curve(BELT)(y) + 0.028) for y in np.linspace(DLO_FRONT + 0.02, DLO_REAR, 16)]
        kit.sweep(side_points(kit, sill, sign, 0.003), chrome, 0.008, 8)
        arch = [(y, Curve(TOP)(y) - 0.075) for y in np.linspace(DLO_FRONT, DLO_REAR, 20)]
        kit.sweep(side_points(kit, arch, sign, 0.003), chrome, 0.006, 8)
        for y in (0.02, -0.86):     # door handles just under the shoulder
            hits = side_points(kit, [(y, 0.845), (y - 0.17, 0.845)], sign, 0.016)
            kit.sweep(hits, chrome, 0.014, 8)


def mirrors(kit, paint, black, glass_mat):
    for sign in (1, -1):
        base = side_points(kit, [(0.70, 0.985), (0.69, 0.985)], sign)[0]
        head = base + Vector((sign * 0.17, -0.02, 0.075))
        kit.sweep([base, base.lerp(head, 0.5) + Vector((0, 0, -0.01)), head], black, 0.022, 10)
        verts, faces, n, rings = [], [], 20, 10
        for j in range(rings + 1):
            a = -math.pi / 2 + math.pi * j / rings
            for i in range(n):
                t = i / n * math.tau
                cy = math.sin(t)
                verts.append(head + Vector((0.115 * math.cos(a) * math.cos(t),
                                            (0.075 if cy > 0 else 0.028) * math.cos(a) * cy,
                                            0.070 * math.sin(a))))
        faces = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
                 for j in range(rings) for i in range(n)]
        kit.add(verts, faces, paint)
        kit.box(head + Vector((0, -0.028, 0)), (0.17, 0.006, 0.095), glass_mat, bevel=0.002)


def emblem(kit, center, axis, chrome, black):
    """Valden mark: a hexagon with an upright blade."""
    kit.lathe(center, axis, [(-0.01, 0.052), (0.010, 0.050), (0.012, 0.042), (0.004, 0.040)],
              chrome, 6)
    kit.lathe(center, axis, [(0.004, 0.040), (0.004, 0.0)], black, 6)
    side = 1 if axis[1] > 0 else -1
    kit.box(Vector(center) + Vector((0, side * 0.010, 0)), (0.012, 0.008, 0.062), chrome,
            bevel=0.003)


def fascia(kit, m):
    """Grille, lamps, bumpers, plates and exhausts."""
    chrome, black, void, lens, red_lens = m["chrome"], m["black"], m["void"], m["lens"], m["red"]
    front_light, rear_light = m["front_light"], m["rear_light"]
    covers = []
    for sign in (1, -1):
        head = [(sign * x, z) for x, z in ((0.34, 0.585), (0.66, 0.600), (0.73, 0.655),
                                           (0.66, 0.705), (0.36, 0.675))]
        tail = [(sign * x, z) for x, z in ((0.30, 0.875), (0.66, 0.855), (0.74, 0.90),
                                           (0.72, 0.985), (0.30, 0.975))]
        if sign < 0:
            head, tail = head[::-1], tail[::-1]
        covers.append(("front", sign, head))
        covers.append(("rear", sign, tail))
    grille = [(-0.27, 0.66), (0.27, 0.66), (0.30, 0.60), (0.21, 0.47), (-0.21, 0.47),
              (-0.30, 0.60)]
    intake = [(-0.52, 0.375), (-0.46, 0.285), (0.46, 0.285), (0.52, 0.375)]
    plate = [(-0.29, 0.865), (-0.29, 0.73), (0.29, 0.73), (0.29, 0.865)]
    valance = [(-0.60, 0.46), (-0.55, 0.34), (0.55, 0.34), (0.60, 0.46)]

    plate_y = kit.surface.end(0.0, 0.80, -1)[0].y
    # lenses are taken from the untouched surface before the openings are cut
    for kind, sign, outline in covers:
        xs = [abs(x) for x, _ in outline]
        lo, hi = min(xs), max(xs)
        zlo = [(sign * (lo + (hi - lo) * k / 6), 0) for k in range(7)]
        zs = [z for _, z in outline]
        bottom = [(x, min(zs) + 0.012) for x, _ in zlo]
        upper = [(x, max(zs) - 0.02) for x, _ in zlo]
        if sign < 0:
            bottom, upper = bottom[::-1], upper[::-1]
        kit.panel(bottom, upper, 1 if kind == "front" else -1,
                  lens if kind == "front" else red_lens, offset=0.004)
    for side, outline, deep, lining in (
            (1, grille, 0.07, void), (1, intake, 0.06, void), (-1, plate, 0.022, black),
            (-1, valance, 0.02, black)):
        depth.recess(kit.body, outline, side, deep, lining)
    for kind, sign, outline in covers:
        side = 1 if kind == "front" else -1
        kit.bead(outline, side, chrome if kind == "front" else black, 0.014, 0.008, closed=True)
    kit.bead(grille, 1, chrome, 0.022, 0.016, closed=True)
    for kind, sign, outline in covers:
        side = 1 if kind == "front" else -1
        depth.recess(kit.body, outline, side, 0.075 if kind == "front" else 0.055, black)
    kit.surface = Surface(kit.body)

    def floor_y(x, z, side):
        hit, _ = kit.surface.end(x, z, side)
        return hit.y

    for kind, sign, outline in covers:
        side = 1 if kind == "front" else -1
        if kind == "front":
            for x, r in ((0.45, 0.033), (0.56, 0.029)):
                c = Vector((sign * x, floor_y(sign * x, 0.642, 1) + 0.012, 0.642))
                kit.lathe(c, (0, 1, 0), [(-0.008, r), (0.026, r + 0.004), (0.030, r - 0.004)], chrome, 24)
                kit.lathe(c, (0, 1, 0), [(0.004, r - 0.008), (0.020, r - 0.012), (0.030, 0.0)], lens, 24)
                kit.lathe(c, (0, 1, 0), [(0.012, 0.011), (0.014, 0.0)], front_light, 16)
            drl = [(0.37, 0.604), (0.50, 0.607), (0.63, 0.622), (0.69, 0.652)]
            pts = [Vector((sign * x, floor_y(sign * x, z, 1) + 0.045, z)) for x, z in drl]
            kit.sweep(pts, front_light, 0.006, 8)
        else:
            for k, z in enumerate((0.950, 0.915, 0.882)):
                pts = [Vector((sign * x, floor_y(sign * x, z, -1) - 0.028, z))
                       for x in np.linspace(0.33, 0.69 - k * 0.02, 8)]
                kit.sweep(pts, rear_light if k != 1 else black, 0.0095 if k != 1 else 0.012, 8)

    for z in (0.50, 0.532, 0.564, 0.596, 0.628):
        half = 0.27 - max(0.0, 0.56 - z) * 0.5
        pts = [Vector((x, floor_y(x, z, 1) + 0.04, z)) for x in np.linspace(-half, half, 9)]
        kit.sweep(pts, chrome, 0.0055, 8)
    for z in (0.305, 0.345):
        pts = [Vector((x, floor_y(x, z, 1) + 0.03, z)) for x in np.linspace(-0.45, 0.45, 11)]
        kit.sweep(pts, black, 0.008, 6)
    emblem(kit, Vector((0, floor_y(0, 0.70, 1) + 0.008, 0.70)), (0, 1, 0), chrome, black)
    emblem(kit, Vector((0, floor_y(0, 0.93, -1) - 0.008, 0.93)), (0, -1, 0), chrome, black)
    kit.box((0, plate_y + 0.004, 0.797), (0.50, 0.014, 0.11), m["plate"], bevel=0.002)
    for sign in (1, -1):
        y = floor_y(sign * 0.45, 0.40, -1)
        kit.lathe((sign * 0.43, y, 0.397), (0, -1, 0),
                  [(0.0, 0.075), (0.022, 0.078), (0.026, 0.068), (0.004, 0.064)], chrome, 32, squash=0.55)
        kit.lathe((sign * 0.43, y, 0.397), (0, -1, 0), [(0.004, 0.064), (0.002, 0.0)], void, 32, squash=0.55)
    kit.bead([(-0.55, 0.475), (0.55, 0.475)], -1, chrome, 0.014, 0.008)


def interior(kit, m):
    leather = material("trim_leather_tan", (0.11, 0.055, 0.028), 0.0, 0.55)
    dash = material("trim_dash", (0.012, 0.012, 0.014), 0.0, 0.6)
    kit.box((0, 0.66, 0.80), (1.45, 0.40, 0.22), dash, bevel=0.07)
    kit.box((0, -0.45, 0.33), (1.45, 2.3, 0.04), dash)
    for x in (-0.38, 0.38):
        kit.box((x, -0.12, 0.50), (0.50, 0.52, 0.18), leather, bevel=0.06)
        lean = Matrix.Rotation(math.radians(14), 3, "X")
        kit.box((x, -0.42, 0.80), (0.50, 0.14, 0.62), leather, lean, bevel=0.06)
        kit.box((x, -0.52, 1.17), (0.24, 0.10, 0.17), leather, lean, bevel=0.045)
    kit.box((0, -0.98, 0.52), (1.40, 0.50, 0.20), leather, bevel=0.06)
    kit.box((0, -1.24, 0.82), (1.40, 0.16, 0.56), leather,
            Matrix.Rotation(math.radians(20), 3, "X"), bevel=0.06)
    wheel_c = Vector((-0.38, 0.40, 0.90))
    tilt = Matrix.Rotation(math.radians(-22), 3, "X")
    loop = [wheel_c + tilt @ Vector((0.17 * math.cos(a), 0, 0.17 * math.sin(a)))
            for a in np.linspace(0, math.tau, 33)]
    kit.sweep(loop, dash, 0.018, 10)
    before = len(kit.objects)
    depth.driver(kit)
    for ob in kit.objects[before:]:
        ob.data.transform(Matrix.Translation((-0.38, -0.34, 0.09)))


def wheels_in_place(wheels):
    names = [mat.name for mat in wheels["Wheel_FL"].data.materials]
    assert "rim" in names
    for name, wheel in wheels.items():
        scale = RADIUS / -min(v.co.z for v in wheel.data.vertices)
        wheel.data.transform(Matrix.Scale(scale, 4))
        sign = 1 if name.endswith("R") else -1
        wheel.location = (sign * TRACK, FRONT_AXLE if "_F" in name else REAR_AXLE, RADIUS)
        variants.replace_rim(wheel, "twin", ((0.42, 0.44, 0.47), 1.0, 0.28), 0.028)


def build():
    body_old, wheels, _ = concept.load("VALDEN")
    bpy.data.objects.remove(body_old)
    tint = bpy.data.materials["glass"].node_tree.nodes["Principled BSDF"]
    for name, value in (("Base Color", (0.008, 0.012, 0.016, 1.0)), ("Alpha", 0.62),
                        ("Roughness", 0.02)):
        for link in list(tint.inputs[name].links):
            bpy.data.materials["glass"].node_tree.links.remove(link)
        tint.inputs[name].default_value = value
    body = shell()
    m = {"chrome": material("trim_chrome", (0.55, 0.57, 0.6), 1.0, 0.16),
         "black": material("trim_black", (0.004, 0.004, 0.005), 0.0, 0.55),
         "void": material("trim_void", (0.003, 0.003, 0.003), 1.0, 1.0),
         "lens": depth.glass_material("trim_lens", (0.55, 0.62, 0.70), 0.14),
         "red": depth.glass_material("trim_lens_red", (0.28, 0.0, 0.0), 0.42),
         "plate": material("trim_plate", (0.72, 0.73, 0.74), 0.2, 0.35, 1.0),
         "front_light": bpy.data.materials["light_front"],
         "rear_light": bpy.data.materials["light_rear"]}
    glow = m["rear_light"].node_tree.nodes["Principled BSDF"]
    glow.inputs["Emission Strength"].default_value = 1.6
    glow.inputs["Emission Color"].default_value = (1.0, 0.004, 0.0, 1.0)

    # wheel houses
    for axle in (FRONT_AXLE, REAR_AXLE):
        r = RADIUS + 0.062
        arch = [(axle + r, 0.05)] + [(axle + r * math.cos(a), RADIUS + r * math.sin(a))
                                     for a in np.linspace(0, math.pi, 17)] + [(axle - r, 0.05)]
        for sign in (1, -1):
            depth.recess(body, arch, sign, 0.30, m["void"], axis="x", beyond=0.55)

    kit = Kit(body)
    fascia(kit, m)
    shut_lines(kit, m["black"])
    glazing(kit, m["chrome"], m["black"])
    mirrors(kit, bpy.data.materials["paint"], m["black"], m["chrome"])
    interior(kit, m)
    kit.finish()
    wheels_in_place(wheels)
    bpy.context.view_layer.update()
    paint = bpy.data.materials["paint"].node_tree.nodes["Principled BSDF"]
    for link in list(paint.inputs["Base Color"].links):
        bpy.data.materials["paint"].node_tree.links.remove(link)
    paint.inputs["Base Color"].default_value = (0.012, 0.028, 0.075, 1.0)
    return body, wheels


def main():
    args = sys.argv[1:]
    out = args[args.index("--out") + 1] if "--out" in args else os.path.join(
        ROOT, "docs", "previews", "cars", "valden")
    body, wheels = build()
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons)
               for o in [body, *wheels.values()])
    print(f"SEDAN {tris} triangles, size {[round(d, 2) for d in body.dimensions]}")
    if "--glb" in args:
        bpy.ops.export_scene.gltf(filepath=args[args.index("--glb") + 1], export_format="GLB")
    if "--render" in args:
        import render
        import sources
        os.makedirs(out, exist_ok=True)
        cam = render.setup(sources.fetch("quarry_01_2k.hdr"), samples=40)
        views = args[args.index("--views") + 1].split(",") if "--views" in args \
            else ["front34", "rear34", "side"]
        for view in views:
            render.shoot(cam, view, os.path.join(out, view + ".png"), 1280, 720)


if __name__ == "__main__":
    main()
