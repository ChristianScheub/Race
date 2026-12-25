"""Derives distinct cars from the detailed base car.

1. a smooth warp changes size, overhangs, wheelbase, roof line and width,
2. the rims are replaced by an own design,
3. car-specific parts (wing, scoop, stripes, round lamps) are added.
"""

import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from curves import Curve
from kit import Kit

HUB_Y = 1.356          # base car: hubs at +/- this
ARCH = 0.47            # half length of an arch zone that must not be stretched
BELT = 0.80            # beltline height of the base car


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


class Warp:
    def __init__(self, shape):
        s = self.shape = shape
        front, rear = HUB_Y + ARCH, -HUB_Y - ARCH
        half = s.get("wheelbase", 0.0) / 2
        cabin = s.get("cabin", 0.0)
        nose, tail = 2.26, -1.97
        # source y -> target y; arch zones keep their length
        self.y_keys = [
            (tail, rear - half - (rear - tail) * s.get("rear_overhang", 1.0)),
            (rear, rear - half),
            (-HUB_Y + ARCH, -HUB_Y + ARCH - half),
            (0.0, cabin),
            (HUB_Y - ARCH, HUB_Y - ARCH + half),
            (front, front + half),
            (nose, front + half + (nose - front) * s.get("front_overhang", 1.0)),
        ]
        # a smooth mapping: straight segments would crease the panels at every knot.
        # The extra end keys keep the slope for parts that stick out (diffuser).
        first, second, last, before = self.y_keys[0], self.y_keys[1], self.y_keys[-1], self.y_keys[-2]
        for edge, inner, step in ((first, second, -0.6), (last, before, 0.6)):
            slope = (inner[1] - edge[1]) / (inner[0] - edge[0])
            self.y_keys.append((edge[0] + step, edge[1] + step * slope))
        self.y_map = Curve(self.y_keys)
        self.roof = Curve(s["roof"]) if "roof" in s else None
        self.hood = Curve(s["hood"]) if "hood" in s else None

    def __call__(self, p):
        s = self.shape
        size = s.get("size", 1.0)
        y = self.y_map(p.y)
        z = p.z
        # greenhouse: stretched linearly above the belt, so it stays smooth
        if self.roof:
            d, soft = p.z - BELT, 0.16
            ramp = d if d > soft else max(0.0, d + soft) ** 2 / (4 * soft)
            # only the cabin moves; wings and haunches keep their shape
            inner = smooth((0.92 - abs(p.x)) / 0.42)
            z += (self.roof(p.y) - 1.0) * ramp * inner
        if self.hood:
            z += self.hood(p.y) * smooth((p.z - 0.2) / 0.55)
        width = s.get("width", 1.0)
        flare = s.get("flare", 0.0)
        x = p.x * width
        if flare and abs(p.x) > 0.55:
            near = min(abs(p.y - HUB_Y), abs(p.y + HUB_Y))
            amount = smooth((abs(p.x) - 0.55) / 0.4) * smooth((1.05 - p.z) / 0.4)
            x += math.copysign(flare * amount * smooth(1 - near / 0.9), p.x)
        return Vector((x, y, z)) * size

    def hub(self, p):
        s = self.shape
        size = s.get("size", 1.0)
        y = self.y_map(p.y)
        return Vector((p.x * s.get("width", 1.0) + math.copysign(s.get("flare", 0.0) * 0.6, p.x),
                       y, p.z)) * size


def apply_warp(body, wheels, shape):
    warp = Warp(shape)
    for v in body.data.vertices:
        v.co = warp(v.co)
    body.data.update()
    size = shape.get("size", 1.0)
    for wheel in wheels.values():
        wheel.data.transform(Matrix.Scale(size, 4))
        wheel.location = warp.hub(wheel.location.copy())
    bpy.context.view_layer.update()


def paint_roof(body):
    """Paint the dark roof panel in the body colour (call before warping)."""
    names = [m.name for m in body.data.materials]
    dark = {names.index(n) for n in ("glass", "trim_gloss") if n in names}
    paint = names.index("paint")
    bm = bmesh.new()
    bm.from_mesh(body.data)
    # cut along the borders first, so the painted area ends in straight lines
    for axis, value in ((0, -0.5), (0, 0.5), (1, -0.5), (1, 0.1), (2, 0.9)):
        faces = [f for f in bm.faces if f.material_index in dark
                 and f.calc_center_median().z > 0.8 and f.calc_center_median().y < 0.4]
        geom = faces + list({e for f in faces for e in f.edges}) \
            + list({v for f in faces for v in f.verts})
        normal = Vector([float(i == axis) for i in range(3)])
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=normal * value, plane_no=normal)
    bm.normal_update()
    for f in bm.faces:
        c = f.calc_center_median()
        if f.material_index in dark and abs(f.normal.z) > 0.5 and abs(c.x) < 0.5 \
                and c.z > 0.9 and -0.5 < c.y < 0.1:    # the roof, not the rear window
            f.material_index = paint
    bm.to_mesh(body.data)
    bm.free()


# -- rims ------------------------------------------------------------------

def _polar(x, r, a):
    return Vector((x, -r * math.sin(a), r * math.cos(a)))


def _solid(bm, rows, mat_index, close=True):
    ids = [[bm.verts.new(p) for p in row] for row in rows]
    n = len(ids[0])
    faces = []
    for a, b in zip(ids, ids[1:]):
        for k in range(n if close else n - 1):
            faces.append(bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])))
    if close:
        faces += [bm.faces.new(ids[0]), bm.faces.new(list(reversed(ids[-1])))]
    for f in faces:
        f.material_index = mat_index
        f.smooth = True
    return faces


def _ring(bm, profile, mat_index, n=64):
    rows = [[_polar(x, r, i / n * math.tau) for x, r in profile] for i in range(n)]
    ids = [[bm.verts.new(p) for p in row] for row in rows]
    for i in range(n):
        a, b = ids[i], ids[(i + 1) % n]
        for k in range(len(profile) - 1):
            f = bm.faces.new((a[k], b[k], b[k + 1], a[k + 1]))
            f.material_index = mat_index
            f.smooth = True


DESIGNS = {
    # name: spokes, [(angle offset at hub, at rim, half width hub, rim)], twist
    "twin": (5, [(-0.14, -0.21, 0.018, 0.016), (0.14, 0.21, 0.018, 0.016)], 0.0),
    "slim": (10, [(0.0, 0.0, 0.013, 0.012)], 0.0),
    "mesh": (10, [(0.0, 0.30, 0.009, 0.009), (0.0, -0.30, 0.009, 0.009)], 0.0),
    "chunk": (5, [(0.0, 0.0, 0.050, 0.034)], 0.0),
    "blade": (7, [(0.0, 0.40, 0.020, 0.030)], 0.10),
}


def replace_rim(wheel, design, finish, dish=0.05):
    """Swap the base rim for an own one. ``finish`` = (colour, metallic, roughness)."""
    me = wheel.data
    names = [m.name for m in me.materials]
    old = {names.index(n) for n in ("rim", "rim_dark") if n in names}
    pts = [me.vertices[i].co for p in me.polygons if p.material_index in old for i in p.vertices]
    radius = max(math.hypot(p.y, p.z) for p in pts)
    outer = 1 if wheel.location.x > 0 else -1
    face = max(p.x * outer for p in pts) - 0.004
    back = min(p.x * outer for p in pts)

    color, metallic, roughness = finish
    bsdf = bpy.data.materials["rim"].node_tree.nodes["Principled BSDF"]
    for socket in ("Base Color", "Metallic", "Roughness", "Emission Color"):
        for link in list(bsdf.inputs[socket].links):
            bpy.data.materials["rim"].node_tree.links.remove(link)
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Emission Strength"].default_value = 0.0

    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in old], context="FACES")
    rim, dark = names.index("rim"), names.index("rim_dark")

    def side(x):
        return x * outer

    lip = radius
    _ring(bm, [(side(face - 0.035), lip - 0.040), (side(face - 0.004), lip - 0.030),
               (side(face + 0.002), lip - 0.018), (side(face), lip - 0.006),
               (side(face - 0.012), lip + 0.002)], rim)
    _ring(bm, [(side(face - 0.035), lip - 0.040), (side(back + 0.02), lip - 0.052),
               (side(back), lip - 0.02)], dark)

    count, spokes, twist = DESIGNS[design]
    r0, r1 = radius * 0.20, lip - 0.034
    for i in range(count):
        base = i / count * math.tau
        for a0, a1, w0, w1 in spokes:
            rows = []
            for k in range(9):
                t = k / 8
                r = r0 + (r1 - r0) * t
                a = base + a0 + (a1 - a0) * t + twist * math.sin(math.pi * t)
                w = (w0 + (w1 - w0) * t + 0.008 * (abs(t - 0.5) * 2) ** 4) / r
                x = face - 0.022 - dish * (1 - t) ** 1.7
                section = [(x - 0.030, -w), (x - 0.008, -w * 1.02), (x, -w * 0.62),
                           (x, w * 0.62), (x - 0.008, w * 1.02), (x - 0.030, w)]
                rows.append([_polar(side(px), r, a + da) for px, da in section])
            _solid(bm, rows, rim)
    hub = face - 0.022 - dish
    _ring(bm, [(side(hub - 0.05), r0 * 1.5), (side(hub + 0.004), r0 * 1.42),
               (side(hub + 0.016), r0 * 1.05), (side(hub + 0.018), r0 * 0.55)], rim, 40)
    _ring(bm, [(side(hub + 0.018), r0 * 0.55), (side(hub + 0.030), r0 * 0.46),
               (side(hub + 0.034), 0.0)], dark, 40)
    for i in range(5):
        c = _polar(side(hub + 0.018), r0 * 0.80, (i + 0.5) / 5 * math.tau)
        nut = bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.011, radius2=0.009,
                                    depth=0.016,
                                    matrix=Matrix.Translation(c) @ Matrix.Rotation(
                                        math.pi / 2 * outer, 4, "Y"))
        for f in {f for v in nut["verts"] for f in v.link_faces}:
            f.material_index = dark
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.set_sharp_from_angle(angle=math.radians(38))


# -- extras ----------------------------------------------------------------

def _top(kit, x, y):
    hit, normal = kit.surface.hit((x, y, 4.0), (0, 0, -1))
    return hit, normal


def wing(kit, height, span, chord, y_offset=0.14, mat="carbon", legs=0.55):
    """Airfoil on two uprights above the tail."""
    ys = [v.co.y for v in kit.body.data.vertices]
    y = min(ys) + y_offset + chord / 2
    deck, _ = _top(kit, legs * span, y)
    z = deck.z + height
    profile = [(0.50, 0.0), (0.38, 0.020), (0.10, 0.032), (-0.25, 0.024), (-0.50, 0.004),
               (-0.25, -0.008), (0.10, -0.012), (0.38, -0.012)]
    verts, n = [], len(profile)
    for i in range(17):
        s = -1 + i / 8
        verts += [Vector((s * span, y + u * chord - 0.05 * s * s, z + w - 0.015 * s * s + u * -0.03))
                  for u, w in profile]
    faces = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k)
             for i in range(16) for k in range(n)]
    faces += [tuple(range(n)), tuple(range(16 * n, 17 * n))]
    kit.add(verts, faces, kit.mats[mat] if mat in kit.mats else bpy.data.materials[mat])
    for x in (-span, span):
        kit.prism([(y - chord * 0.62, z - 0.075), (y + chord * 0.55, z - 0.03),
                   (y + chord * 0.45, z + 0.04), (y - chord * 0.60, z + 0.05)],
                  0.016, "x", x, kit.mats["carbon"])
    for x in (-legs * span, legs * span):
        foot, _ = _top(kit, x, y + 0.05)
        kit.prism([(y - 0.02, foot.z - 0.03), (y + 0.16, foot.z - 0.03), (y + 0.02, z - 0.005),
                   (y - 0.05, z - 0.005)], 0.024, "x", x, kit.mats["carbon"])


def roof_spoiler(kit, half_w):
    """Short painted lip where the roof of a hatchback ends."""
    paint = [m.name for m in kit.body.data.materials].index("paint")
    z_top = max(v.co.z for v in kit.body.data.vertices)
    # the rearmost painted roof face, just before the rear window starts
    y = min(f.center.y for f in kit.body.data.polygons
            if f.material_index == paint and abs(f.center.x) < 0.1 and f.center.z > z_top - 0.16)
    verts, n = [], 4
    for i in range(17):
        x = half_w * (-1 + i / 8)
        base, _ = _top(kit, x, y + 0.06)
        k = 1 - (x / half_w) ** 4 * 0.5
        verts += [base + Vector((0, 0.05, -0.012)),
                  Vector((x, y - 0.12 * k, base.z + 0.012)),
                  Vector((x, y - 0.12 * k, base.z - 0.008)),
                  base + Vector((0, 0.0, -0.035))]
    faces = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k)
             for i in range(16) for k in range(n)]
    faces += [tuple(range(n)), tuple(range(16 * n, 17 * n))]
    kit.add(verts, faces, bpy.data.materials["paint"])


def scoop(kit, y, half_w, length, height):
    """Raised intake on the bonnet with a dark mouth facing forward."""
    rows = []
    for j in range(9):
        t = j / 8
        yy = y - length / 2 + length * t
        h = height * smooth(t * 1.25)
        row = []
        for i in range(13):
            x = half_w * (-1 + i / 6)
            base, _ = _top(kit, x, yy)
            k = max(0.0, 1 - abs(x / half_w) ** 4)
            row.append(base + Vector((0, 0, h * k - 0.006 + 0.012 * (k > 0))))
        rows.append(row)
    n = 13
    verts = [p for row in rows for p in row]
    faces = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i)
             for j in range(8) for i in range(n - 1)]
    kit.add(verts, faces, bpy.data.materials["paint"])
    front = rows[-1]
    mouth = front + [_top(kit, p.x, p.y)[0] for p in reversed(front)]
    kit.add(mouth, [tuple(range(len(mouth)))], kit.mats["black"], smooth=False)
    kit.sweep([p + Vector((0, 0.004, 0)) for p in front[1:-1]], kit.mats["carbon"], 0.008)


def stripes(kit, xs, width, spans, mat="carbon"):
    for x in xs:
        for y0, y1 in spans:
            rows = []
            steps = max(2, int((y1 - y0) / 0.04))
            for j in range(steps + 1):
                y = y0 + (y1 - y0) * j / steps
                row = []
                for i in range(4):
                    hit, normal = _top(kit, x - width / 2 + width * i / 3, y)
                    row.append(hit + normal * 0.006 if hit is not None else None)
                if all(p is not None for p in row):
                    rows.append(row)
            verts = [p for row in rows for p in row]
            faces = [(j * 4 + i, j * 4 + i + 1, (j + 1) * 4 + i + 1, (j + 1) * 4 + i)
                     for j in range(len(rows) - 1) for i in range(3)]
            if faces:
                kit.add(verts, faces, kit.mats[mat])


def round_lamps(kit, spots, radius):
    """Projector lamps with chrome ring and light halo on the nose."""
    light = bpy.data.materials["light_front"]
    for x, z in spots:
        for sign in (1, -1):
            hit, normal = kit.surface.end(sign * x, z, 1)
            r = radius
            kit.lathe(hit, normal, [(-0.03, r + 0.016), (0.022, r + 0.012), (0.028, r + 0.002),
                                    (0.010, r)], kit.mats["chrome"])
            kit.lathe(hit, normal, [(0.012, r), (0.015, r * 0.86)], light)
            kit.lathe(hit, normal, [(0.015, r * 0.86), (0.024, r * 0.6), (0.030, 0.0)],
                      kit.mats["lens"])
            kit.lathe(hit, normal, [(0.031, r * 0.20), (0.034, 0.0)], light, n=16)
