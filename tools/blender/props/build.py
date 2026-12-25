"""Roadside models: python3 tools/blender/props/build.py [names] [--render]

Metres, ground at z=0, long side along Blender +Y (glTF -Z). Ambient occlusion and grime are
baked into the vertex colours, so one shared texture set stays cheap on phones.
"""
import math
import os
import sys

import bpy
import bmesh  # noqa: I001 - only importable after bpy
import numpy as np
from mathutils import Matrix, Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "cars"))
import prop_textures as textures  # noqa: E402

OUT = os.path.join(ROOT, "assets", "props")
PREVIEWS = os.path.join(ROOT, "docs", "previews", "props")


def material(name, asset=None, color=(1, 1, 1), metallic=0.0, roughness=0.6, emission=0.0,
             size=512, grey=True):
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness

    attr = nt.nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "Col"
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs[0].default_value = 1.0
    nt.links.new(attr.outputs["Color"], mix.inputs[6])
    if asset:
        paths = textures.maps(asset, size, grey)

        def image(path, data):
            node = nt.nodes.new("ShaderNodeTexImage")
            node.image = bpy.data.images.load(path)
            if data:
                node.image.colorspace_settings.name = "Non-Color"
            return node

        colour = image(paths["diff"], False)
        tint = nt.nodes.new("ShaderNodeMix")
        tint.data_type, tint.blend_type = "RGBA", "MULTIPLY"
        tint.inputs[0].default_value = 1.0
        nt.links.new(colour.outputs["Color"], tint.inputs[6])
        tint.inputs[7].default_value = (*color, 1)
        nt.links.new(tint.outputs[2], mix.inputs[7])
        nt.links.new(image(paths["rough"], True).outputs["Color"], bsdf.inputs["Roughness"])
        normal = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(image(paths["nor"], True).outputs["Color"], normal.inputs["Color"])
        nt.links.new(normal.outputs["Normal"], bsdf.inputs["Normal"])
    else:
        mix.inputs[7].default_value = (*color, 1)
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*color, 1)
        bsdf.inputs["Emission Strength"].default_value = emission
    return mat


class Model:
    def __init__(self):
        self.parts = []

    def add(self, verts, faces, mat, bevel=0.0, smooth=False):
        bm = bmesh.new()
        ids = [bm.verts.new(v) for v in verts]
        for f in faces:
            bm.faces.new([ids[i] for i in f])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if bevel:
            edges = [e for e in bm.edges
                     if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(35)]
            bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, profile=0.6,
                            affect="EDGES", clamp_overlap=True)
        me = bpy.data.meshes.new("part")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat)
        for p in me.polygons:
            p.use_smooth = smooth or bool(bevel)
        me.set_sharp_from_angle(angle=math.radians(40))
        ob = bpy.data.objects.new("part", me)
        bpy.context.scene.collection.objects.link(ob)
        self.parts.append(ob)
        return ob

    def box(self, center, size, mat, rot=Matrix.Identity(3), bevel=0.008):
        c, (x, y, z) = Vector(center), (s / 2 for s in size)
        verts = [c + rot @ Vector((a * x, b * y, d * z))
                 for a in (-1, 1) for b in (-1, 1) for d in (-1, 1)]
        faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        return self.add(verts, faces, mat, bevel)

    def rod(self, a, b, radius, mat, n=10, end_radius=None):
        a, b = Vector(a), Vector(b)
        t = (b - a).normalized()
        u = t.orthogonal().normalized()
        v = t.cross(u)
        verts = [p + (u * math.cos(i / n * math.tau) + v * math.sin(i / n * math.tau)) * r
                 for p, r in ((a, radius), (b, end_radius or radius)) for i in range(n)]
        faces = [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
        faces += [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
        return self.add(verts, faces, mat, smooth=True)

    def revolve(self, center, profile, mat, n=32, wobble=0.0, seed=0):
        """Closed ring from (radius, height) points around the z axis."""
        c = Vector(center)
        verts, m = [], len(profile)
        for i in range(n):
            a = i / n * math.tau
            w = 1.0 + wobble * noise.noise(Vector((math.cos(a) * 2, math.sin(a) * 2, seed)))
            verts += [c + Vector((r * w * math.cos(a), r * w * math.sin(a), z)) for r, z in profile]
        faces = [(i * m + k, ((i + 1) % n) * m + k, ((i + 1) % n) * m + (k + 1) % m,
                  i * m + (k + 1) % m) for i in range(n) for k in range(m)]
        return self.add(verts, faces, mat, smooth=True)


def box_uv(ob, metres):
    """Planar mapping per face; one texture repeat covers ``metres``."""
    me = ob.data
    uv = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        n = p.normal
        axes = (1, 2) if abs(n.x) >= max(abs(n.y), abs(n.z)) else (0, 2) if abs(n.y) >= abs(n.z) else (0, 1)
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (co[axes[0]] / metres, co[axes[1]] / metres)


def subdivide_long(ob, limit=0.35):
    """Vertex colours need vertices to live on."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for _ in range(4):
        edges = [e for e in bm.edges if e.calc_length() > limit]
        if not edges:
            break
        bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1)
    bm.to_mesh(ob.data)
    bm.free()


def finish(model, name, metres):
    for ob in model.parts:
        subdivide_long(ob)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in model.parts:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = model.parts[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = ob.data.name = name
    box_uv(ob, metres)
    me = ob.data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    me.color_attributes.active_color = col
    # ambient occlusion against a ground plane
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -0.005))
    ground = bpy.context.object
    scene.world = scene.world or bpy.data.worlds.new("w")
    scene.world.light_settings.distance = 0.8
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.ops.object.bake(type="AO", target="VERTEX_COLORS")
    bpy.data.objects.remove(ground)
    values = np.empty(len(col.data) * 4, np.float32)
    col.data.foreach_get("color", values)
    values = values.reshape(-1, 4)
    for i, loop in enumerate(me.loops):
        p = me.vertices[loop.vertex_index].co
        shade = 0.35 + 0.65 * float(values[i, 0])
        # road dirt low down, blotchy weathering everywhere
        dirt = max(0.0, 1.0 - p.z / 0.45) * (0.6 + 0.4 * noise.noise(p * 3.1))
        blotch = 0.93 + 0.12 * noise.noise(p * 1.3) + 0.05 * noise.noise(p * 9.0)
        rgb = np.array((shade, shade, shade)) * blotch
        rgb = rgb * (1 - dirt * 0.55) + np.array((0.16, 0.11, 0.07)) * dirt * 0.55
        values[i, :3] = np.clip(rgb, 0, 1)
    col.data.foreach_set("color", values.ravel())
    return ob


# ---- the models -------------------------------------------------------------

def guardrail(m):
    """4 m of W-beam on two posts; the beam faces -X, towards the road."""
    steel = material("galvanized", "box_profile_metal_sheet", (0.55, 0.57, 0.6), 0.85)
    dark = material("steel_dark", "rusty_metal_02", (0.2, 0.19, 0.18), 0.6)
    profile = [(0.000, 0.44), (-0.045, 0.47), (-0.083, 0.505), (-0.045, 0.54), (-0.012, 0.565),
               (-0.012, 0.585), (-0.045, 0.61), (-0.083, 0.645), (-0.045, 0.68), (0.000, 0.75)]
    n = len(profile)
    verts = []
    steps = 16
    for i in range(steps + 1):
        y = -2.0 + 4.0 * i / steps
        sag = 0.006 * noise.noise(Vector((y * 0.9, 3.1, 0)))  # never perfectly straight
        verts += [Vector((x + sag, y, z + sag)) for x, z in profile]
        verts += [Vector((x + 0.004 + sag, y, z + sag)) for x, z in profile]
    faces = []
    for i in range(steps):
        a, b = i * 2 * n, (i + 1) * 2 * n
        for k in range(n - 1):
            faces.append((a + k, a + k + 1, b + k + 1, b + k))
            faces.append((a + n + k + 1, a + n + k, b + n + k, b + n + k + 1))
        faces.append((a, b, b + n, a + n))
        faces.append((a + n - 1, a + 2 * n - 1, b + 2 * n - 1, b + n - 1))
    m.add(verts, faces, steel, smooth=True)
    for y in (-1.0, 1.0):
        # sigma post behind the beam, with spacer and bolts
        for x, sx, sy in ((0.135, 0.006, 0.10), (0.105, 0.06, 0.006), (0.105, 0.06, 0.006)):
            yy = y + (0.047 if sy < 0.05 else 0)
            m.box((x, yy, 0.39), (sx, sy, 0.78), steel, bevel=0.002)
        m.box((0.105, y - 0.047, 0.39), (0.06, 0.006, 0.78), steel, bevel=0.002)
        m.box((0.055, y, 0.595), (0.095, 0.075, 0.30), dark)
        for dz in (-0.03, 0.03):
            m.rod((-0.022, y, 0.595 + dz), (0.0, y, 0.595 + dz), 0.012, dark, 8)
        m.box((-0.014, y, 0.595), (0.004, 0.05, 0.085), dark, bevel=0.001)
    m.box((-0.02, 0.0, 0.595), (0.008, 0.08, 0.05), material("reflector", None, (1.0, 0.35, 0.02), 0.0, 0.2))


def tyre_stack(m):
    """Three piles of four old tyres, the top one of each painted."""
    rubber = material("rubber", "rubber_tiles", (0.035, 0.035, 0.037), 0.0, 0.8)
    paints = [material("tyre_white", "painted_concrete", (0.75, 0.75, 0.72), 0.0, 0.6),
              material("tyre_red", "painted_concrete", (0.6, 0.025, 0.015), 0.0, 0.6)]
    outer = [(0.17, -0.085), (0.205, -0.095), (0.285, -0.095), (0.31, -0.078), (0.32, -0.04),
             (0.32, 0.04), (0.31, 0.078), (0.285, 0.095), (0.205, 0.095), (0.17, 0.085),
             (0.19, 0.06), (0.19, -0.06)]
    for k, y in enumerate((-0.66, 0.0, 0.66)):
        for level in range(4):
            seed = k * 4 + level
            off = (0.035 * noise.noise(Vector((seed, 0.3, 0))), 0.035 * noise.noise(Vector((0.7, seed, 0))))
            m.revolve((off[0], y + off[1], 0.095 + level * 0.19), outer,
                      paints[k % 2] if level == 3 else rubber, 32, 0.015, seed)
    belt = material("belt", "rubber_tiles", (0.08, 0.08, 0.08), 0.0, 0.7)
    for x in (-0.33, 0.33):
        m.box((x, 0.0, 0.47), (0.012, 1.55, 0.09), belt, bevel=0.003)


def light_mast(m):
    """10 m lattice-free tube mast with a four lamp head, arm towards -X."""
    pole = material("mast", "box_profile_metal_sheet", (0.5, 0.53, 0.56), 0.85)
    dark = material("mast_dark", "rusty_metal_02", (0.1, 0.11, 0.12), 0.5)
    concrete = material("concrete", "painted_concrete", (0.42, 0.4, 0.37), 0.0, 0.85)
    lamp = material("lamp_glow", None, (1.0, 0.93, 0.8), 0.0, 0.15, 4.0)
    m.box((0, 0, 0.12), (0.62, 0.62, 0.3), concrete, bevel=0.035)
    m.box((0, 0, 0.29), (0.34, 0.34, 0.035), dark)
    for x in (-0.13, 0.13):
        for y in (-0.13, 0.13):
            m.rod((x, y, 0.30), (x, y, 0.36), 0.017, dark, 8)
    m.rod((0, 0, 0.3), (0, 0, 9.7), 0.11, pole, 14, 0.065)
    m.box((0.0, -0.112, 1.1), (0.09, 0.012, 0.34), dark)          # service hatch
    for z in (3.4, 6.5):
        m.rod((0, 0, z), (0, 0, z + 0.07), 0.112, dark, 14)
    m.rod((0, 0, 9.55), (-0.5, 0, 9.85), 0.035, pole)
    m.box((-0.55, 0, 9.87), (0.09, 1.35, 0.09), dark)
    tilt = Matrix.Rotation(math.radians(28), 3, "Y")
    for y in (-0.51, -0.17, 0.17, 0.51):
        c = Vector((-0.62, y, 9.82))
        m.box(c, (0.17, 0.29, 0.22), dark, tilt, bevel=0.03)
        m.box(c + tilt @ Vector((-0.09, 0, 0)), (0.008, 0.245, 0.17), lamp, tilt, bevel=0.002)
        for k in range(4):
            m.box(c + tilt @ Vector((0.095, 0, -0.07 + k * 0.047)), (0.025, 0.25, 0.01), dark, tilt, 0.002)
    for k in range(20):                                             # cable and rungs
        z = 0.9 + k * 0.43
        m.rod((0.075, -0.02, z), (0.075, -0.02, z + 0.45), 0.008, dark, 6)


def marshal_post(m):
    """Raised timber hut, open towards -X, with railing, roof and steps."""
    wood = material("planks", "weathered_brown_planks", (0.9, 0.85, 0.8), 0.0, 0.8, grey=False)
    paint = material("hut_paint", "distressed_painted_planks", (0.72, 0.7, 0.64), 0.0, 0.7)
    roof = material("hut_roof", "worn_corrugated_iron", (0.3, 0.34, 0.36), 0.5)
    steel = material("steel_dark", "rusty_metal_02", (0.22, 0.2, 0.19), 0.6)
    orange = material("hut_orange", "painted_concrete", (0.85, 0.2, 0.005), 0.0, 0.5)
    for x in (-0.95, 0.95):
        for y in (-1.15, 1.15):
            m.box((x, y, 0.3), (0.13, 0.13, 0.6), wood)
            m.box((x, y, 0.03), (0.3, 0.3, 0.08), steel)
            m.box((x, y, 1.75), (0.1, 0.1, 2.15), wood)
        m.rod((x, -1.15, 0.08), (x, 1.15, 0.55), 0.025, steel)
    for i in range(14):                                             # floor boards
        y = -1.17 + i * 0.18
        m.box((0.0, y, 0.635), (2.1, 0.17, 0.05), wood, bevel=0.006)
    for i in range(17):                                             # back wall, weatherboarding
        m.box((0.97, -0.0, 0.74 + i * 0.12), (0.045, 2.3, 0.112), paint,
              Matrix.Rotation(math.radians(7), 3, "Y"), 0.005)
    for y in (-1.16, 1.16):                                         # half height side walls
        for i in range(8):
            m.box((0.28, y, 0.74 + i * 0.12), (1.36, 0.035, 0.112), paint, bevel=0.005)
        m.box((0.28, y, 1.73), (1.4, 0.09, 0.05), wood)
    m.box((-0.95, 0.35, 1.68), (0.09, 1.55, 0.06), wood)            # front rail, gap for the steps
    m.box((-0.95, 0.35, 1.2), (0.035, 1.55, 0.14), orange)
    for y in (-0.42, 0.35):
        m.box((-0.95, y, 1.15), (0.07, 0.07, 1.0), wood)
    slope = Matrix.Rotation(math.radians(-7), 3, "Y")
    m.box((-0.08, 0, 2.90), (2.55, 2.75, 0.06), wood, slope)
    for i in range(34):                                             # corrugated sheets
        y = -1.36 + i * 0.0825
        a = Vector((-0.08, y, 2.945)) + slope @ Vector((-1.3, 0, 0))
        b = Vector((-0.08, y, 2.945)) + slope @ Vector((1.3, 0, 0))
        m.rod(a, b, 0.026, roof, 8)
    for i in range(3):                                              # steps
        m.box((-1.22 - i * 0.24, -0.80, 0.47 - i * 0.2), (0.24, 0.62, 0.05), wood)
    for y in (-1.11, -0.49):
        m.rod((-1.0, y, 0.6), (-1.85, y, 0.0), 0.028, steel)
    m.box((0.93, -0.5, 1.75), (0.04, 0.5, 0.38), material("sign", None, (0.02, 0.02, 0.025), 0.0, 0.4))
    m.rod((0.86, 0.6, 1.05), (0.86, 0.6, 1.5), 0.07, material("extinguisher", None, (0.5, 0.01, 0.008), 0.1, 0.25))
    for k, c in enumerate(((0.9, 0.55, 0.02), (0.02, 0.35, 0.08))):  # rolled flags in a holder
        m.rod((0.8, -0.95 + k * 0.12, 0.66), (0.62, -0.95 + k * 0.12, 1.55), 0.012, steel, 6)
        m.rod((0.67, -0.95 + k * 0.12, 1.3), (0.625, -0.95 + k * 0.12, 1.52), 0.035,
              material(f"flag_{k}", None, c, 0.0, 0.8), 10, 0.022)


MODELS = {"guardrail": (guardrail, 1.2), "tyre_stack": (tyre_stack, 0.6),
          "light_mast": (light_mast, 1.2), "marshal_post": (marshal_post, 1.5)}
VIEWS = {"guardrail": (-118, 18, 85, 9.0, (0, 0, 0.45)), "tyre_stack": (-118, 20, 85, 5.5, (0, 0, 0.4)),
         "light_mast": (-112, 6, 50, 27.0, (0, 0, 5.0)), "marshal_post": (-116, 12, 70, 11.0, (0, 0, 1.5))}


def preview(name):
    import render
    import sources
    cam = render.setup(sources.fetch("quarry_01_2k.hdr"), samples=48)
    bpy.ops.mesh.primitive_plane_add(size=80)
    bpy.context.object.data.materials.append(material("preview_ground", None, (0.09, 0.085, 0.08), 0.0, 0.95))
    me = bpy.context.object.data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    col.data.foreach_set("color", np.ones(len(col.data) * 4, np.float32))
    render.VIEWS["prop"] = VIEWS[name]
    os.makedirs(PREVIEWS, exist_ok=True)
    render.shoot(cam, "prop", os.path.join(PREVIEWS, name + ".png"), 960, 640)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    for name in args or MODELS:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        model = Model()
        fn, metres = MODELS[name]
        fn(model)
        ob = finish(model, name, metres)
        os.makedirs(OUT, exist_ok=True)
        path = os.path.join(OUT, name + ".glb")
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True,
                                  export_vertex_color="ACTIVE", export_image_format="AUTO")
        tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
        print(f"PROP {name}: {tris} triangles, {os.path.getsize(path) / 1e6:.2f} MB, "
              f"size {[round(d, 2) for d in ob.dimensions]}")
        if "--render" in sys.argv:
            preview(name)


if __name__ == "__main__":
    main()
