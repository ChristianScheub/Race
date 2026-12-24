"""Blender helpers. Geometry is authored in Godot coordinates (y up, forward -z)."""
import bpy
import numpy as np


def B(p):
    """Godot (x, y up, z) to Blender (x, y, z up)."""
    return (float(p[0]), float(-p[2]), float(p[1]))


def material(name):
    """Empty material; the real one is built on import from its name."""
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


class Mesh:
    def __init__(self):
        self.v, self.f, self.uv, self.col, self.m, self.names, self.smooth = [], [], [], [], [], [], []

    def face(self, pts, name, uvs=None, colour=(1, 1, 1), smooth=False):
        if name not in self.names:
            self.names.append(name)
        base = len(self.v)
        pts = [np.asarray(p, float) for p in pts]
        self.v.extend(pts)
        self.f.append(list(range(base, base + len(pts))))
        if uvs is None:  # planar projection, 2 m per tile
            axis = int(np.argmax(np.abs(np.cross(pts[1] - pts[0], pts[2] - pts[0]))))
            uvs = [((p[2], p[1]), (p[0], p[2]), (p[0], p[1]))[axis] for p in pts]
            uvs = [(u / 2.0, v / 2.0) for u, v in uvs]
        self.uv.append(uvs)
        self.col.append(colour)
        self.m.append(self.names.index(name))
        self.smooth.append(smooth)

    def box(self, name, c, s, yaw=0.0, colour=(1, 1, 1)):
        cx, cy, cz = c
        sx, sy, sz = (d / 2 for d in s)
        co, si = np.cos(yaw), np.sin(yaw)

        def p(x, y, z):
            return (cx + x * co + z * si, cy + y, cz - x * si + z * co)

        v = [p(-sx, -sy, sz), p(sx, -sy, sz), p(sx, sy, sz), p(-sx, sy, sz),
             p(-sx, -sy, -sz), p(sx, -sy, -sz), p(sx, sy, -sz), p(-sx, sy, -sz)]
        for f in ([0, 1, 2, 3], [5, 4, 7, 6], [1, 5, 6, 2], [4, 0, 3, 7], [3, 2, 6, 7], [4, 5, 1, 0]):
            self.face([v[i] for i in f], name, colour=colour)

    def tube(self, name, a, b, r0, r1=None, sides=6, colour=(1, 1, 1)):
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
                      [(k / sides, 0), ((k + 1) / sides, 0), ((k + 1) / sides, h / 2), (k / sides, h / 2)],
                      colour, True)

    def data(self, name, origin=(0, 0, 0)):
        me = bpy.data.meshes.new(name)
        o = np.asarray(origin, float)
        me.from_pydata([B(p - o) for p in self.v], [], self.f)
        for n in self.names:
            me.materials.append(material(n))
        me.polygons.foreach_set("material_index", np.array(self.m, np.int32))
        me.polygons.foreach_set("use_smooth", np.array(self.smooth, bool))
        uv = me.uv_layers.new(name="UVMap")
        uv.data.foreach_set("uv", np.array([c for f in self.uv for c in f], np.float32).ravel())
        if any(c != (1, 1, 1) for c in self.col):
            per_vertex = any(isinstance(c, list) for c in self.col)  # data, stored without gamma
            attr = me.color_attributes.new("Col", "FLOAT_COLOR" if per_vertex else "BYTE_COLOR", "CORNER")
            flat = [(*(c[k] if isinstance(c, list) else c), 1.0) for f, c in zip(self.f, self.col) for k in range(len(f))]
            attr.data.foreach_set("color" if per_vertex else "color_srgb", np.array(flat, np.float32).ravel())
            me.color_attributes.active_color = attr
        me.update()
        return me


def add(data, name, pos=(0, 0, 0), yaw=0.0):
    ob = bpy.data.objects.new(name, data)
    ob.location = B(pos)
    ob.rotation_euler = (0, 0, yaw)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def export(path):
    bpy.ops.export_scene.gltf(
        filepath=path, export_format="GLB", export_yup=True, export_apply=False,
        export_vertex_color="ACTIVE", export_all_vertex_colors=False,
        export_active_vertex_color_when_no_material=True, export_image_format="NONE",
        export_animations=False, export_cameras=False, export_lights=False)
