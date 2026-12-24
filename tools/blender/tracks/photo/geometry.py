"""Blender: builds the photoreal harbor section. Usage: geometry.py <out dir>.

Godot coordinates (y up, driving towards -z). Surfaces are grouped by material
name; the materials themselves are built in Godot (slice.gd).
"""
import json
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from scene import B, reset  # noqa: E402

OUT = sys.argv[1]
PH = os.path.join(OUT, "ph", "models")
reset()
rng = np.random.default_rng(12)
MATS = {}
LIGHTS = []


def mat(name):
    if name not in MATS:
        MATS[name] = bpy.data.materials.new(name)
    return MATS[name]


class M:
    def __init__(self):
        self.v, self.f, self.uv, self.m, self.names, self.smooth = [], [], [], [], [], []

    def face(self, pts, name, uvs=None, smooth=False):
        if name not in self.names:
            self.names.append(name)
        base = len(self.v)
        pts = [np.asarray(p, float) for p in pts]
        self.v.extend(pts)
        self.f.append(list(range(base, base + len(pts))))
        if uvs is None:  # planar projection in metres
            n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
            axis = int(np.argmax(np.abs(n)))
            uvs = [((p[2], p[1]), (p[0], p[2]), (p[0], p[1]))[axis] for p in pts]
            uvs = [(u / 2.0, v / 2.0) for u, v in uvs]
        self.uv.append(uvs)
        self.m.append(self.names.index(name))
        self.smooth.append(smooth)

    def box(self, name, c, s, yaw=0.0):
        cx, cy, cz = c
        sx, sy, sz = (d / 2 for d in s)
        co, si = np.cos(yaw), np.sin(yaw)

        def p(x, y, z):
            return (cx + x * co + z * si, cy + y, cz - x * si + z * co)

        v = [p(-sx, -sy, sz), p(sx, -sy, sz), p(sx, sy, sz), p(-sx, sy, sz),
             p(-sx, -sy, -sz), p(sx, -sy, -sz), p(sx, sy, -sz), p(-sx, sy, -sz)]
        for f in ([0, 1, 2, 3], [5, 4, 7, 6], [1, 5, 6, 2], [4, 0, 3, 7], [3, 2, 6, 7], [4, 5, 1, 0]):
            self.face([v[i] for i in f], name)

    def tube(self, name, a, b, r0, r1=None, sides=10, cap=False):
        a, b = np.asarray(a, float), np.asarray(b, float)
        r1 = r0 if r1 is None else r1
        d = (b - a) / np.linalg.norm(b - a)
        ref = np.array([0.0, 1, 0]) if abs(d[1]) < 0.9 else np.array([1.0, 0, 0])
        u = np.cross(ref, d)
        u /= np.linalg.norm(u)
        v = np.cross(d, u)
        ang = 2 * np.pi * np.arange(sides + 1) / sides
        lo = [a + (u * np.cos(t) + v * np.sin(t)) * r0 for t in ang]
        hi = [b + (u * np.cos(t) + v * np.sin(t)) * r1 for t in ang]
        h = np.linalg.norm(b - a)
        for k in range(sides):
            self.face([lo[k], lo[k + 1], hi[k + 1], hi[k]], name,
                      [(k / sides, 0), ((k + 1) / sides, 0), ((k + 1) / sides, h / 2), (k / sides, h / 2)], True)
        if cap:
            self.face(hi[:-1], name)

    def data(self, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata([B(p) for p in self.v], [], self.f)
        for n in self.names:
            me.materials.append(mat(n))
        me.polygons.foreach_set("material_index", np.array(self.m, np.int32))
        me.polygons.foreach_set("use_smooth", np.array(self.smooth, bool))
        uv = me.uv_layers.new(name="UVMap")
        uv.data.foreach_set("uv", np.array([c for f in self.uv for c in f], np.float32).ravel())
        me.update()
        return me


def place(data, name, pos, yaw=0.0, scale=1.0):
    ob = bpy.data.objects.new(name, data)
    ob.location = B(pos)
    ob.rotation_euler = (0, 0, yaw)
    ob.scale = (scale,) * 3
    bpy.context.scene.collection.objects.link(ob)
    return ob


def scan(name, triangles=None):
    """A Poly Haven model as one shared mesh, reduced to about `triangles`."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(PH, name, name + ".gltf"))
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH" and not o.name.endswith("_aged") and "_rust" not in o.name]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    count = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    if triangles and count > triangles:
        mod = ob.modifiers.new("decimate", "DECIMATE")
        mod.ratio = triangles / count
        bpy.ops.object.modifier_apply(modifier=mod.name)
    data = ob.data
    for o in list(bpy.data.objects):
        if o not in before:
            bpy.data.objects.remove(o)
    return data


def bevelled(ob, width):
    mod = ob.modifiers.new("bevel", "BEVEL")
    mod.width, mod.segments, mod.limit_method = width, 2, "ANGLE"


# ------------------------------------------------------------ container
def container(paint):
    """12.19 x 2.59 x 2.44 m, long side along X, doors at +X."""
    m = M()
    L, H, W = 12.19, 2.59, 2.44
    p, depth = 0.278, 0.045

    def profile(x0, x1):
        pts, x = [(x0, 0.0)], x0
        while x + p <= x1:
            pts += [(x + 0.07, 0.0), (x + 0.11, -depth), (x + 0.21, -depth), (x + 0.25, 0.0)]
            x += p
        pts.append((x1, 0.0))
        return pts

    def uv(x, y):
        return (x / L + 0.5, y / H)

    y0, y1 = 0.16, H - 0.12
    for side in (1, -1):
        pts = profile(-L / 2 + 0.16, L / 2 - 0.16)
        for (xa, da), (xb, db) in zip(pts, pts[1:]):
            za, zb = side * (W / 2 + da), side * (W / 2 + db)
            q = [(xa, y0, za), (xb, y0, zb), (xb, y1, zb), (xa, y1, za)]
            uvs = [uv(xa * side, y0), uv(xb * side, y0), uv(xb * side, y1), uv(xa * side, y1)]
            if side < 0:
                q, uvs = q[::-1], uvs[::-1]
            m.face(q, paint, uvs)
    # front end wall (corrugated) and roof
    zs = np.linspace(-W / 2 + 0.14, W / 2 - 0.14, 33)
    for k, (za, zb) in enumerate(zip(zs, zs[1:])):
        xa = -L / 2 + (0.04 if (k // 2) % 2 else 0.0)
        xb = -L / 2 + (0.04 if ((k + 1) // 2) % 2 else 0.0)
        m.face([(xa, y0, za), (xb, y0, zb), (xb, y1, zb), (xa, y1, za)], paint,
               [uv(za - 4.7, y0), uv(zb - 4.7, y0), uv(zb - 4.7, y1), uv(za - 4.7, y1)])
    for k in range(40):
        xa, xb = -L / 2 + k * L / 40, -L / 2 + (k + 1) * L / 40
        ya, yb = H - 0.07 - 0.03 * (k % 2), H - 0.07 - 0.03 * ((k + 1) % 2)
        m.face([(xa, ya, W / 2), (xb, yb, W / 2), (xb, yb, -W / 2), (xa, ya, -W / 2)], paint)
    # frame
    for z in (-W / 2 + 0.06, W / 2 - 0.06):
        for y, h in ((0.08, 0.16), (H - 0.06, 0.12)):
            m.box(paint, (0, y, z), (L, h, 0.13))
        for x in (-L / 2 + 0.08, L / 2 - 0.08):
            m.box(paint, (x, H / 2, z), (0.16, H, 0.13))
            for y in (0.06, H - 0.06):
                m.box("darksteel", (x, y, z + np.sign(z) * 0.012), (0.19, 0.13, 0.13))
    for x in (-L / 2 + 0.06, L / 2 - 0.06):
        for y, h in ((0.08, 0.16), (H - 0.06, 0.12)):
            m.box(paint, (x, y, 0), (0.11, h, W - 0.2))
    # doors with lock rods
    xd = L / 2 - 0.03
    for z0, z1 in ((-W / 2 + 0.14, -0.012), (0.012, W / 2 - 0.14)):
        m.face([(xd, y0, z1), (xd, y0, z0), (xd, y1, z0), (xd, y1, z1)], paint,
               [uv(4.85 - z1, y0), uv(4.85 - z0, y0), uv(4.85 - z0, y1), uv(4.85 - z1, y1)])
        for f in (0.28, 0.72):
            z = z0 + (z1 - z0) * f
            m.tube("steel", (xd + 0.045, 0.1, z), (xd + 0.045, H - 0.08, z), 0.022, sides=8)
            for y in (0.25, 0.9, 1.8, H - 0.25):
                m.box("darksteel", (xd + 0.03, y, z), (0.05, 0.07, 0.1))
            m.box("steel", (xd + 0.075, 1.15, z + 0.16), (0.02, 0.045, 0.34))
        for y in (0.45, 1.3, 2.15):
            m.box(paint, (xd + 0.015, y, (z0 + z1) / 2), (0.03, 0.09, abs(z1 - z0)))
    return m.data(f"container_{paint}")


containers = [container(f"container{n}") for n in range(6)]


def stack(x, z, yaw, levels, name):
    for level in range(levels):
        k = int(rng.integers(6))
        place(containers[k], f"{name}_{level}_{int(z * 10)}", (x + rng.uniform(-.06, .06), level * 2.6, z + rng.uniform(-.1, .1)),
              yaw + rng.uniform(-.008, .008) + (np.pi if rng.random() < 0.5 else 0))


# ------------------------------------------------------------ ground, road, water
FAR, NEAR = -420.0, 40.0
ground = M()


def plane(m, name, x0, x1, z0, z1, y, step=4.0):
    xs = np.linspace(x0, x1, max(int((x1 - x0) / step), 1) + 1)
    zs = np.linspace(z1, z0, max(int((z1 - z0) / step), 1) + 1)
    for za, zb in zip(zs, zs[1:]):
        for xa, xb in zip(xs, xs[1:]):
            m.face([(xa, y, za), (xb, y, za), (xb, y, zb), (xa, y, zb)], name)


plane(ground, "road", -7.6, 7.6, FAR, NEAR, 0.0, 3.8)

BASIN = (-112.0, 34.0)  # between these z the water comes right up behind the fence


def edge(z):
    return -12.6 if BASIN[0] < z < BASIN[1] else -30.0


plane(ground, "apron", -30.0, -7.6, FAR, BASIN[0], -0.004, 4.7)
plane(ground, "apron", -12.6, -7.6, BASIN[0], BASIN[1], -0.004, 5.0)
plane(ground, "apron", -30.0, -7.6, BASIN[1], NEAR, -0.004, 4.0)
plane(ground, "apron", 7.6, 60.0, FAR, NEAR, -0.004, 6.0)
plane(ground, "water", -700.0, -13.0, -900, 200, -0.75, 100.0)
place(ground.data("ground"), "ground", (0, 0, 0))

quay = M()
for z in np.arange(FAR, NEAR, 6.0):
    x = edge(z + 3)
    quay.box("concrete", (x - 0.45, -0.9, z + 3), (0.9, 1.9, 5.96))
    quay.box("yellowsteel", (x - 0.12, 0.08, z + 3), (0.16, 0.13, 5.4))
for side_z in BASIN:
    quay.box("concrete", (-21.3, -0.9, side_z), (17.4, 1.9, 0.9))
for z in np.arange(FAR, NEAR, 9.0):
    x = edge(z) + 0.55
    quay.tube("darksteel", (x, 0, z), (x, 0.42, z), 0.17, sides=12)
    quay.tube("darksteel", (x, 0.42, z), (x, 0.56, z), 0.27, 0.2, sides=12, cap=True)
place(quay.data("quay"), "quay", (0, 0, 0))

# ------------------------------------------------------------ barriers and catch fence
barrier = scan("concrete_road_barrier", 520)
for side in (-1, 1):
    for k, z in enumerate(np.arange(NEAR, -240.0, -1.57)):
        place(barrier, f"barrier_{side}_{k}", (side * 8.6 + rng.uniform(-.025, .025), 0, z),
              np.pi / 2 + rng.uniform(-.012, .012) + (np.pi if rng.random() < 0.5 else 0))

far_wall = M()
for side in (-1, 1):
    far_wall.box("concrete", (side * 8.6, 0.42, (-240.0 + FAR) / 2), (0.4, 0.84, -240.0 - FAR))
place(far_wall.data("far_wall"), "far_wall", (0, 0, 0))

fence = M()
for z in np.arange(NEAR, FAR, -3.0):
    for side in (-1, 1):
        x = side * 9.25
        fence.tube("steel", (x, 0, z), (x, 3.2, z), 0.04, sides=8)
        fence.tube("steel", (x, 3.2, z), (x - side * 0.35, 3.75, z), 0.035, sides=8)
        for y in (1.15, 2.2, 3.2):
            fence.tube("steel", (x, y, z), (x, y, z - 3.0), 0.022, sides=4)
        fence.face([(x, 0.2, z), (x, 0.2, z - 3), (x, 3.2, z - 3), (x, 3.2, z)], "chainlink",
                   [(0, 0), (3 / 0.9, 0), (3 / 0.9, 3 / 0.9), (0, 3 / 0.9)])
place(fence.data("fence"), "fence", (0, 0, 0))

# ------------------------------------------------------------ street lamps
lamp = M()
lamp.tube("darksteel", (0, 0, 0), (0, 0.5, 0), 0.24, 0.2, sides=16, cap=True)
lamp.tube("steel", (0, 0.5, 0), (0, 8.6, 0), 0.14, 0.085, sides=16)
pts = [(0, 8.6, 0), (0.25, 9.05, 0), (0.75, 9.35, 0), (1.5, 9.45, 0), (2.4, 9.45, 0)]
for a, b in zip(pts, pts[1:]):
    lamp.tube("steel", a, b, 0.07, sides=12)
lamp.box("darksteel", (2.75, 9.45, 0), (0.85, 0.14, 0.42))
lamp.face([(2.4, 9.372, -0.17), (3.1, 9.372, -0.17), (3.1, 9.372, 0.17), (2.4, 9.372, 0.17)], "lamp_glass")
lamp_data = lamp.data("lamp")
for k, z in enumerate(np.arange(8.0, FAR, -19.0)):
    side = 1 if k % 2 else -1
    ob = place(lamp_data, f"lamp_{k}", (side * 10.2, 0, z), 0.0 if side < 0 else np.pi)
    LIGHTS.append({"type": "spot", "pos": [side * (10.2 - 2.75), 9.3, float(z)], "color": "#ffb46a",
                   "energy": 14.0, "range": 28, "angle": 68, "shadow": bool(z > -90)})

# ------------------------------------------------------------ container yard
for k, z in enumerate(np.arange(-16.0, -300, -13.2)):
    if k % 7 == 5:
        continue
    stack(12.6, z, np.pi / 2, int(rng.integers(1, 4)), "yardA")
    if rng.random() < 0.8:
        stack(15.4, z - 1.5, np.pi / 2, int(rng.integers(2, 5)), "yardB")
for z in np.arange(-10.0, -320, -14.0):
    if rng.random() < 0.6:
        stack(26 + rng.uniform(-2, 2), z, np.pi / 2 if rng.random() < 0.5 else 0.0, int(rng.integers(2, 6)), "yardC")
stack(13.2, -2.0, np.pi / 2 + 0.05, 2, "hero")
for x, z in ((-25.5, -150), (-25.7, -163.5), (-25.5, -200)):
    stack(x, z, np.pi / 2, 1 + int(rng.integers(2)), "quayside")

# ------------------------------------------------------------ gantry cranes
crane = M()


def lattice(a, b, width, name, seg=2.2, chord=0.16, brace=0.07):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    n = max(int(np.linalg.norm(d) / seg), 1)
    d = d / np.linalg.norm(d)
    ref = np.array([0.0, 1, 0]) if abs(d[1]) < 0.9 else np.array([1.0, 0, 0])
    u = np.cross(d, ref)
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    corner = [(u + v), (-u + v), (-u - v), (u - v)]
    h = width / 2
    for c in corner:
        crane.tube(name, a + c * h, b + c * h, chord / 2, sides=5)
    for i in range(n):
        p, q = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
        for k in range(4):
            c0, c1 = corner[k] * h, corner[(k + 1) % 4] * h
            crane.tube(name, p + c0, q + c1, brace / 2, sides=3)
            crane.tube(name, q + c0, q + c1, brace / 2, sides=3)


for x in (-6.0, 6.0):
    for z in (-8.0, 8.0):
        lattice((x, 0.6, z), (x, 30, z), 1.3, "yellowsteel")
        crane.box("darksteel", (x, 0.45, z), (1.8, 0.9, 3.0))
for z in (-3.5, 3.5):
    lattice((-30, 31, z), (16, 31, z), 1.5, "yellowsteel")
    lattice((0, 31, z), (0, 44, z), 0.9, "yellowsteel")
    for x in (-29, -16, 14):
        crane.tube("steel", (0, 44, z), (x, 31.8, z), 0.05, sides=5)
for x in (-6, 6):
    lattice((x, 30.4, -8), (x, 30.4, 8), 1.0, "yellowsteel")
crane.box("darksteel", (10, 33.6, 0), (6, 3.4, 8))
crane.box("yellowsteel", (-18, 29.4, 0), (2.6, 2.2, 3.0))
for p in ((-30, 32.2, -3.5), (-30, 32.2, 3.5), (0, 44.6, -3.5), (0, 44.6, 3.5), (16, 32.2, 3.5)):
    crane.box("red_light", p, (0.3, 0.3, 0.3))
crane_data = crane.data("crane")
for k, z in enumerate((-118.0, -235.0, -360.0)):
    place(crane_data, f"crane_{k}", (-19.0, 0, z))
    for x in (-25.0, -13.0):
        LIGHTS.append({"type": "spot", "pos": [x, 28.5, z], "color": "#cfe0ff", "energy": 14.0,
                       "range": 45, "angle": 55, "shadow": False})

# ------------------------------------------------------------ start gantry
gantry = M()
crane, saved = gantry, crane
for x in (-10.0, 10.0):
    lattice((x, 0, 0), (x, 6.6, 0), 0.6, "steel", seg=0.8, chord=0.1, brace=0.045)
lattice((-10.3, 7.0, 0), (10.3, 7.0, 0), 0.8, "steel", seg=0.8, chord=0.1, brace=0.045)
crane = saved
gantry.face([(-5, 5.35, 0.45), (5, 5.35, 0.45), (5, 6.55, 0.45), (-5, 6.55, 0.45)], "sign_start",
            [(0, 0), (1, 0), (1, 1), (0, 1)])
for k in range(-6, 7):
    gantry.box("darksteel", (k * 1.25, 4.98, 0.3), (0.42, 0.34, 0.24))
    gantry.box("white_light", (k * 1.25, 4.98, 0.43), (0.24, 0.16, 0.02))
gantry_data = gantry.data("gantry")
place(gantry_data, "gantry", (0, 0, -34.0))
place(gantry_data, "gantry_2", (0, 0, -142.0))
for x in (-6, 0, 6):
    LIGHTS.append({"type": "omni", "pos": [x, 4.6, -33.2], "color": "#e8f0ff", "energy": 1.2, "range": 9})

# ------------------------------------------------------------ boards and barrier signs
boards = M()
for name, x, z, w, h in (("sign_kaiju", 11.0, -62, 7.0, 3.6), ("sign_volt", -11.2, -96, 6.4, 4.2),
                         ("sign_neon", 11.0, -150, 7.6, 4.0)):
    for dx in (-w / 2 + 0.3, w / 2 - 0.3):
        boards.tube("darksteel", (x + dx, 0, z - 0.1), (x + dx, h, z - 0.1), 0.1, sides=10)
    boards.box("darksteel", (x, h + w / 10.7, z - 0.1), (w + 0.2, w / 5.33 + 0.2, 0.14))
    boards.face([(x - w / 2, h, z), (x + w / 2, h, z), (x + w / 2, h + w / 5.33, z), (x - w / 2, h + w / 5.33, z)],
                name, [(0, 0), (1, 0), (1, 1), (0, 1)])
    LIGHTS.append({"type": "omni", "pos": [x - np.sign(x) * 1.5, h, z + 1.2],
                   "color": {"sign_kaiju": "#ff2a48", "sign_volt": "#25c8ff", "sign_neon": "#ff2fd0"}[name],
                   "energy": 5.0, "range": 16})
for k, z in enumerate(np.arange(-4.0, -200, -16.0)):
    for side in (-1, 1):
        name = ("sign_volt", "sign_kaiju", "sign_neon")[(k + (side > 0)) % 3]
        x = side * 8.32
        za, zb = (z - 3.6, z) if side > 0 else (z, z - 3.6)
        q = [(x, 0.36, za), (x, 0.36, zb), (x, 0.96, zb), (x, 0.96, za)]
        boards.face(q, name, [(0, 0), (1, 0), (1, 1), (0, 1)])
place(boards.data("boards"), "boards", (0, 0, 0))

# ------------------------------------------------------------ clutter
barrels = [scan("Barrel_01", 900), scan("barrel_03", 700)]
crate = scan("wooden_crate_02", 600)
tyre = scan("old_tyre", 500)
boxes_el = [scan("utility_box_02", 1500), scan("power_box_01", 2000)]
can = scan("metal_trash_can", 1000)
hydrant = scan("fire_hydrant", 1200)
quay_lamp = scan("street_lamp_01", 2000)
for n, (cx, cz) in enumerate(((10.4, -7), (-10.6, -18), (10.5, -31), (-10.7, -40), (10.4, -55), (-10.8, -72),
                              (10.6, -90), (-10.6, -101), (10.5, -128), (-11.6, -150))):
    for k in range(int(rng.integers(3, 8))):
        place(barrels[int(rng.integers(2))], f"barrel_{n}_{k}",
              (cx + rng.uniform(-.7, .7), 0, cz + k * 0.66 + rng.uniform(-.1, .1)), rng.uniform(0, 6.3))
    for k in range(int(rng.integers(2, 5))):
        place(crate, f"crate_{n}_{k}", (cx + rng.uniform(-.4, .4), 0.0, cz - 1.6 - k * 0.62), rng.uniform(-.5, .5))
    for k in range(int(rng.integers(3, 9))):
        ob = place(tyre, f"tyre_{n}_{k}", (cx + 0.2 + rng.uniform(-.03, .03), 0.08 + k * 0.16, cz - 5.2))
        ob.rotation_euler = (np.pi / 2, 0, rng.uniform(0, 6.3))
    place(boxes_el[n % 2], f"box_{n}", (np.sign(cx) * 9.75, 0.0 if n % 2 == 0 else 1.1, cz - 8.0),
          -np.sign(cx) * np.pi / 2)
    place(can, f"can_{n}", (np.sign(cx) * 10.3, 0, cz - 10.5), rng.uniform(-.3, .3) + np.pi / 2)
    place(hydrant, f"hydrant_{n}", (np.sign(cx) * 9.9, 0, cz - 13.0), rng.uniform(0, 6.3))
for k, z in enumerate(np.arange(-6.0, -300.0, -18.0)):
    place(quay_lamp, f"quaylamp_{k}", (edge(z) + 1.0, 0, z))
    LIGHTS.append({"type": "omni", "pos": [edge(z) + 1.0, 3.4, float(z)], "color": "#ffc27a", "energy": 3.0, "range": 11})

# ------------------------------------------------------------ yard floodlights and ship
for k, z in enumerate(np.arange(-8.0, -260, -36.0)):
    mast = M()
    mast.tube("steel", (21.0, 0, z), (21.0, 17, z), 0.2, 0.12, sides=10)
    for dx in (-0.8, -0.27, 0.27, 0.8):
        mast.box("darksteel", (21.0 + dx, 17.2, z), (0.45, 0.35, 0.3))
        mast.box("white_light", (21.0 + dx, 17.2, z + 0.17), (0.34, 0.24, 0.02))
        mast.box("white_light", (21.0 + dx, 17.01, z), (0.34, 0.02, 0.2))
    place(mast.data(f"mast_{k}"), f"mast_{k}", (0, 0, 0))
    for x, colour in ((19.0, "#d8e6ff" if k % 2 else "#ffc78a"),):
        LIGHTS.append({"type": "omni", "pos": [x, 14.5, float(z) + 3], "color": colour, "energy": 5.0, "range": 26})

ship = M()


def hull(zs, xs, y0, y1, name):
    for (za, a), (zb, b) in zip(zip(zs, xs), zip(zs[1:], xs[1:])):
        for side in (-1, 1):
            q = [(-84 + side * a * 0.82, y0, za), (-84 + side * b * 0.82, y0, zb), (-84 + side * b, y1, zb), (-84 + side * a, y1, za)]
            ship.face(q, name)
        ship.face([(-84 - a, y1, za), (-84 + a, y1, za), (-84 + b, y1, zb), (-84 - b, y1, zb)], "darksteel")


zs, xs = [20, 4, -20, -130, -152, -166], [7, 10.5, 11.5, 11.5, 8, 0.2]
hull(zs, xs, -1.0, 1.2, "container5")
hull(zs, xs, 1.2, 5.4, "darksteel")
for z in np.arange(-8, -122, -13.0):
    for x in (-90.0, -84.0, -78.0):
        for level in range(int(rng.integers(1, 4))):
            place(containers[int(rng.integers(6))], f"deck_{int(-z)}_{int(-x)}_{level}", (x, 5.4 + level * 2.6, z), np.pi / 2)
ship.box("container4", (-84, 13.0, 8), (15, 15, 9))
for y in (8.0, 11.0, 14.0, 17.0, 19.5):
    for k in range(9):
        if rng.random() < 0.7:
            ship.box("white_light", (-84 + (k - 4) * 1.55, y, 3.45), (0.8, 0.55, 0.05))
            ship.box("white_light", (-76.45, y, 8 + (k - 4) * 0.85), (0.05, 0.55, 0.45))
for z in np.arange(10, -160, -12.0):
    ship.tube("steel", (-73.0, 5.4, z), (-73.0, 6.7, z), 0.05, sides=4)
    ship.box("lamp_glass", (-72.9, 6.75, z), (0.14, 0.14, 0.14))
place(ship.data("ship"), "ship", (0, 0, 0))
for x, z, c in ((-69, -10, "#ffd9a0"), (-69, -70, "#bcd8ff"), (-69, -130, "#ffd9a0")):
    LIGHTS.append({"type": "omni", "pos": [x, 11, z], "color": c, "energy": 8.0, "range": 28})
# ------------------------------------------------------------ warehouse and skyline
house = M()
for z in np.arange(-60, -330, -46.0):
    x0 = 36.0
    for k, za in enumerate(np.arange(z - 18, z + 18, 0.3)):
        x = x0 + (0.09 if k % 2 else 0)
        xb = x0 + (0 if k % 2 else 0.09)
        house.face([(x, 0, za), (xb, 0, za + 0.3), (xb, 9, za + 0.3), (x, 9, za)], "iron",
                   [(za / 3, 0), ((za + .3) / 3, 0), ((za + .3) / 3, 3), (za / 3, 3)])
    house.box("darksteel", (x0 + 6, 9.2, z), (13, 0.5, 36.6))
    house.box("darksteel", (x0 - 0.05, 2.6, z), (0.1, 5.2, 7))
    house.box("white_light", (x0 - 0.2, 6.3, z), (0.2, 0.18, 1.2))
    LIGHTS.append({"type": "omni", "pos": [x0 - 1.4, 5.8, float(z)], "color": "#bfe0ff", "energy": 4.0, "range": 16})
place(house.data("warehouse"), "warehouse", (0, 0, 0))


def tower(name, x, z, w, h, d):
    m = M()
    c = [(-w / 2, d / 2), (w / 2, d / 2), (w / 2, -d / 2), (-w / 2, -d / 2)]
    off = (rng.integers(16) / 16, rng.integers(16) / 16)
    for k in range(4):
        (ax, az), (bx, bz) = c[k], c[(k + 1) % 4]
        u, v = np.hypot(bx - ax, bz - az) / 48, h / 56
        m.face([(ax, 0, az), (bx, 0, bz), (bx, h, bz), (ax, h, az)], "facade",
               [(off[0], off[1]), (off[0] + u, off[1]), (off[0] + u, off[1] + v), (off[0], off[1] + v)])
    m.box("darksteel", (0, h + 0.4, 0), (w + .5, .8, d + .5))
    m.box("darksteel", (w * .2, h + 2, 0), (w * .3, 3, d * .3))
    if h > 60:
        m.tube("steel", (0, h, 0), (0, h + 12, 0), 0.12, sides=6)
        m.box("red_light", (0, h + 12, 0), (0.7, 0.7, 0.7))
    place(m.data(name), name, (x, 0, z), rng.uniform(-.2, .2))


n = 0
for z in np.arange(-120, -900, -34.0):
    for x in (75, 120, 175):
        if rng.random() < 0.72:
            tower(f"tower{n}", x + rng.uniform(-14, 14), z + rng.uniform(-12, 12),
                  rng.uniform(16, 30), rng.uniform(18, 95 if x > 80 else 45), rng.uniform(14, 24))
            n += 1
for row, (depth, low, high) in enumerate(((-470, 8, 30), (-600, 20, 75), (-760, 40, 130))):
    x = -150.0
    while x < 180:  # skyline beyond the end of the straight
        w = rng.uniform(14, 42)
        if rng.random() < 0.85:
            tower(f"tower{n}", x + w / 2, depth - rng.uniform(0, 60), w, rng.uniform(low, high), 18)
            n += 1
        x += w + rng.uniform(1, 12)
for z in np.arange(100, -900, -24.0):  # far shore across the basin
    tower(f"tower{n}", -430 - rng.uniform(0, 90), z, rng.uniform(14, 30), rng.uniform(8, 55), 14)
    n += 1

with open(os.path.join(OUT, "lights.json"), "w") as f:
    json.dump(LIGHTS, f)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "slice.glb"), export_format="GLB", export_yup=True,
                          export_apply=True, export_animations=False, export_cameras=False, export_lights=False)
print("triangles", sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.context.scene.objects))
