"""Blender side: materials, mesh building, instancing and glTF export."""
import os
import tempfile

import bpy
import numpy as np

import textures as tx


def B(p):
    """Godot (x, y up, z) to Blender (x, y, z up)."""
    return (float(p[0]), float(-p[2]), float(p[1]))


PALETTE = [
    "#c0392b", "#1f5fa8", "#1e8a5b", "#d98c1f", "#d8d8d2", "#2b2f36", "#6b7078", "#9aa0a6",
    "#f2c21a", "#5a3a26", "#245c34", "#2f7a3e", "#7a6a58", "#b5532f", "#e8b98a", "#101216",
    "#ffffff", "#35e0ff", "#ff3fd0", "#ffd58a", "#ff4020", "#7cff6b", "#4a5a3a", "#8a3d2b",
    "#eef3fa", "#3a4a66", "#c9a36b", "#5d8c3a", "#404448", "#b9bec6", "#7d2b4f", "#0f7c80",
]
C = {n: i for i, n in enumerate(
    "red blue green orange white dark grey lightgrey yellow brown pine leaf taupe rust sand black "
    "purewhite cyan magenta warm flame lime olive brick snow slate straw grass asphalt silver plum teal".split())}


class Materials:
    def __init__(self):
        self.tmp = tempfile.mkdtemp()
        self.cache = {}

    def image(self, name, arr, data=False):
        h, w = arr.shape[:2]
        img = bpy.data.images.new(name, w, h, alpha=True)
        if data:
            img.colorspace_settings.name = "Non-Color"
        px = np.ones((h, w, 4), np.float32)
        px[..., :3] = arr[::-1]
        img.pixels.foreach_set(px.ravel())
        img.filepath_raw = os.path.join(self.tmp, name + ".png")
        img.file_format = "PNG"
        img.save()
        img.pack()
        return img

    def make(self, name, albedo=None, color="#ffffff", rough=0.8, metal=0.0, mr=None,
             emission=None, emission_strength=1.0, vertex=False, double=False, normal=None):
        if name in self.cache:
            return self.cache[name]
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.use_backface_culling = not double
        nt = m.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        lin = tuple(c ** 2.2 for c in tx.rgb(color))
        bsdf.inputs["Base Color"].default_value = (*lin, 1)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal

        def tex(img):
            node = nt.nodes.new("ShaderNodeTexImage")
            node.image = img
            return node

        out = None
        if albedo is not None:
            out = tex(self.image(name + "_albedo", albedo)).outputs["Color"]
        if vertex:
            col = nt.nodes.new("ShaderNodeVertexColor")
            col.layer_name = "Col"
            if out is None:
                out = col.outputs["Color"]
            else:
                mix = nt.nodes.new("ShaderNodeMix")
                mix.data_type = "RGBA"
                mix.blend_type = "MULTIPLY"
                mix.inputs["Factor"].default_value = 1.0
                nt.links.new(out, mix.inputs[6])
                nt.links.new(col.outputs["Color"], mix.inputs[7])
                out = mix.outputs[2]
        if out is not None:
            nt.links.new(out, bsdf.inputs["Base Color"])
        if mr is not None:
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(tex(self.image(name + "_mr", mr, True)).outputs["Color"], sep.inputs["Color"])
            nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
            nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
        if normal is not None:
            bump = nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(tex(self.image(name + "_normal", normal, True)).outputs["Color"], bump.inputs["Color"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        if emission is not None:
            node = tex(self.image(name + "_emit", emission))
            nt.links.new(node.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = emission_strength
        self.cache[name] = m
        return m

    # shared prop materials
    def palette(self):
        sw = np.zeros((32, 64, 3))
        for i, c in enumerate(PALETTE):
            sw[(i // 8) * 8:(i // 8) * 8 + 8, (i % 8) * 8:(i % 8) * 8 + 8] = tx.rgb(c)
        return sw

    def props(self):
        if "Props" in self.cache:
            return self.cache["Props"]
        return self.make("Props", albedo=self.palette(), rough=0.55, vertex=True)

    def lamps(self):
        """Self-lit palette colours (neon tubes, lamp heads)."""
        if "Neon" in self.cache:
            return self.cache["Neon"]
        sw = self.palette()
        return self.make("Neon", color="#000000", emission=sw, emission_strength=2.6, rough=0.4)


def palette_uv(color):
    i = C[color]
    return ((i % 8 + 0.5) / 8, 1 - (i // 8 + 0.5) / 4)


class Mesh:
    """Accumulates polygons in Godot coordinates, one surface per material."""

    def __init__(self):
        self.v, self.f, self.uv, self.col, self.mat, self.mats = [], [], [], [], [], []
        self.smooth = set()

    def poly(self, pts, mat, uvs=None, cols=None):
        if mat not in self.mats:
            self.mats.append(mat)
        base = len(self.v)
        self.v.extend(np.asarray(p, float) for p in pts)
        self.f.append(list(range(base, base + len(pts))))
        self.uv.append(uvs if uvs is not None else [(0, 0)] * len(pts))
        self.col.append(cols)
        self.mat.append(self.mats.index(mat))

    def solid(self, mat, color, faces):
        uv = palette_uv(color)
        for f in faces:
            self.poly(f, mat, [uv] * len(f))

    def box(self, mat, color, centre, size, yaw=0.0, top=None, bottom=True):
        cx, cy, cz = centre
        sx, sy, sz = (d / 2 for d in size)
        c, s = np.cos(yaw), np.sin(yaw)

        def p(x, y, z):
            return (cx + x * c + z * s, cy + y, cz - x * s + z * c)

        v = [p(-sx, -sy, sz), p(sx, -sy, sz), p(sx, sy, sz), p(-sx, sy, sz),
             p(-sx, -sy, -sz), p(sx, -sy, -sz), p(sx, sy, -sz), p(-sx, sy, -sz)]
        faces = [[0, 1, 2, 3], [5, 4, 7, 6], [1, 5, 6, 2], [4, 0, 3, 7]]
        if bottom:
            faces.append([4, 5, 1, 0])
        self.solid(mat, color, [[v[i] for i in f] for f in faces])
        self.solid(mat, top or color, [[v[i] for i in (3, 2, 6, 7)]])

    def frustum(self, mat, color, base, r0, r1, height, sides=8, cap=True, jitter=0.0, rng=None):
        bx, by, bz = base
        lo, hi = [], []
        for k in range(sides):
            a = 2 * np.pi * k / sides
            j0 = 1 + (rng.uniform(-jitter, jitter) if jitter else 0)
            j1 = 1 + (rng.uniform(-jitter, jitter) if jitter else 0)
            lo.append((bx + np.cos(a) * r0 * j0, by, bz - np.sin(a) * r0 * j0))
            hi.append((bx + np.cos(a) * r1 * j1, by + height, bz - np.sin(a) * r1 * j1))
        if r1 <= 0:
            apex = (bx, by + height, bz)
            self.solid(mat, color, [[lo[k], lo[(k + 1) % sides], apex] for k in range(sides)])
            return
        self.solid(mat, color, [[lo[k], lo[(k + 1) % sides], hi[(k + 1) % sides], hi[k]]
                                for k in range(sides)])
        if cap:
            self.solid(mat, color, [hi])

    def bake_occlusion(self):
        """Vertex ambient occlusion: darker towards the ground and on faces looking down."""
        pts = np.array(self.v)
        base = max(pts[:, 1].min(), 0.0)
        reach = float(np.clip((pts[:, 1].max() - base) * 0.45, 0.6, 6.0))
        for n, face in enumerate(self.f):
            if self.col[n] is not None:
                continue
            a, b, c = pts[face[0]], pts[face[1]], pts[face[2]]
            normal = np.cross(b - a, c - a)
            normal /= max(np.linalg.norm(normal), 1e-9)
            under = 0.72 if normal[1] < -0.5 else 1.0
            values = 0.5 + 0.5 * np.clip((pts[face, 1] - base) / reach, 0, 1) ** 0.7
            self.col[n] = [(v * under,) * 3 for v in values]

    def data(self, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata([B(p) for p in self.v], [], self.f)
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", np.array(self.mat, np.int32))
        uv = me.uv_layers.new(name="UVMap")
        uv.data.foreach_set("uv", np.array([c for f in self.uv for c in f], np.float32).ravel())
        if any(c is not None for c in self.col):
            attr = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
            flat = []
            for f, c in zip(self.f, self.col):
                for k in range(len(f)):
                    rgb_ = c[k] if c is not None else (1, 1, 1)
                    flat.append((*rgb_, 1.0))
            attr.data.foreach_set("color_srgb", np.array(flat, np.float32).ravel())
            me.color_attributes.active_color = attr
        if self.smooth:
            flags = np.array([i in self.smooth for i in range(len(self.f))], bool)
            me.polygons.foreach_set("use_smooth", flags)
        me.update()
        return me

    def object(self, name):
        ob = bpy.data.objects.new(name, self.data(name))
        bpy.context.scene.collection.objects.link(ob)
        return ob


class Prefab:
    """A mesh that is placed many times; all copies share the same mesh data."""

    def __init__(self, name, mesh):
        mesh.bake_occlusion()
        self.name, self.data, self.count = name, mesh.data(name), 0

    def place(self, pos, yaw=0.0, scale=1.0):
        """yaw in radians around Godot +Y; local -Z is the prefab's front."""
        ob = bpy.data.objects.new(f"{self.name}_{self.count:04d}", self.data)
        ob.location = B(pos)
        ob.rotation_euler = (0, 0, yaw)
        sc = (scale,) * 3 if np.isscalar(scale) else (scale[0], scale[2], scale[1])
        ob.scale = sc
        bpy.context.scene.collection.objects.link(ob)
        self.count += 1
        return ob


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def export(path):
    bpy.ops.export_scene.gltf(
        filepath=path, export_format="GLB", export_yup=True, export_apply=False,
        export_vertex_color="ACTIVE", export_all_vertex_colors=False,
        export_active_vertex_color_when_no_material=True,
        export_animations=False, export_cameras=False, export_lights=False,
        export_image_format="JPEG", export_image_quality=90)


def grid_surface(mesh, mat, points, uvs, cols=None, closed_rows=False, keep=None):
    """Smooth surface from a (rows, columns, 3) array of points with shared vertices."""
    if mat not in mesh.mats:
        mesh.mats.append(mat)
    rows, columns = points.shape[:2]
    base = len(mesh.v)
    mesh.v.extend(points.reshape(-1, 3))
    for i in range(rows if closed_rows else rows - 1):
        j = (i + 1) % rows
        for k in range(columns - 1):
            if keep is not None and not keep[i][k]:
                continue
            corners = [(i, k), (i, k + 1), (j, k + 1), (j, k)]
            mesh.f.append([base + r * columns + c for r, c in corners])
            # uvs has one extra row on closed loops so that textures do not jump at the seam
            rr = [i, i, i + 1, i + 1]
            mesh.uv.append([tuple(uvs[rr[n]][c]) for n, (_, c) in enumerate(corners)])
            mesh.col.append([tuple(cols[r][c]) for r, c in corners] if cols is not None else None)
            mesh.mat.append(mesh.mats.index(mat))
            mesh.smooth.add(len(mesh.f) - 1)
