"""The night harbour behind the menus: an invented quay, modelled here and
rendered as a 360 degree HDR picture.

    python3 tools/blender/menu/render_harbor_photo.py <out.hdr> <asphalt dir> [width]

Needs `pip install bpy` and asphalt_diff.jpg / asphalt_nor_gl.jpg (CC0
"asphalt_02", Poly Haven, see tools/spike/photo/fetch.sh). pack_photos.py then
turns the picture into the game's JPG. Everything stays at least 15 m from the
centre, so that the game's ground projection does not smear it.
"""
import math
import os
import random
import sys

import bpy
import bmesh  # only importable once bpy is
from mathutils import Matrix, Vector

EYE = 1.6
LENGTH, WIDTH, HEIGHT = 12.2, 2.45, 2.6  # a shipping container
COLOURS = [(0.23, 0.035, 0.02), (0.02, 0.06, 0.16), (0.02, 0.11, 0.08), (0.34, 0.13, 0.015),
           (0.11, 0.115, 0.12), (0.3, 0.29, 0.26), (0.13, 0.02, 0.025)]


def shader_of(mat):
    return mat.node_tree.nodes["Principled BSDF"]


def material(name, color, metallic=0.0, rough=0.5, emission=None, strength=0.0, grime=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = shader_of(mat)
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = rough
    if emission is not None:
        shader.inputs["Emission Color"].default_value = (*emission, 1)
        shader.inputs["Emission Strength"].default_value = strength
    if grime > 0.0:
        tree = mat.node_tree
        coords = tree.nodes.new("ShaderNodeNewGeometry")
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 0.9
        noise.inputs["Detail"].default_value = 12.0
        noise.inputs["Roughness"].default_value = 0.72
        tree.links.new(coords.outputs["Position"], noise.inputs["Vector"])
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.42
        ramp.color_ramp.elements[0].color = (*color, 1)
        ramp.color_ramp.elements[1].position = 0.72
        ramp.color_ramp.elements[1].color = (*(c * (1 - grime) + r * grime for c, r in zip(color, (0.09, 0.04, 0.02))), 1)
        tree.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        tree.links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    return mat


def link(mesh, mat, name="part", matrix=None):
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if matrix is not None:
        obj.matrix_world = matrix
    return obj


def cube_mesh(size, offset=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bmesh.ops.translate(bm, vec=offset, verts=bm.verts)
    mesh = bpy.data.meshes.new("cube")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def box(size, loc, mat, turn=0.0):
    return link(cube_mesh(size), mat, matrix=Matrix.Translation(loc) @ Matrix.Rotation(turn, 4, "Z"))


def corrugated(length, height, depth=0.045, pitch=0.28):
    """A wall in the x/z plane with the trapezoid ribs of a container."""
    bm = bmesh.new()
    profile = []
    x = 0.0
    while x < length:
        for dx, y in ((0.0, 0.0), (0.09, 0.0), (0.14, depth), (0.23, depth)):
            profile.append((min(x + dx, length) - length / 2, y))
        x += pitch
    profile.append((length / 2, 0.0))
    low = [bm.verts.new((px, py, 0.0)) for px, py in profile]
    high = [bm.verts.new((px, py, height)) for px, py in profile]
    for i in range(len(profile) - 1):
        bm.faces.new((low[i], low[i + 1], high[i + 1], high[i]))
    mesh = bpy.data.meshes.new("wall")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


class Containers:
    def __init__(self):
        self.paints = [material("paint%d" % i, c, 0.35, 0.38, grime=0.55) for i, c in enumerate(COLOURS)]
        self.steel = material("fitting", (0.06, 0.065, 0.07), 0.8, 0.4, grime=0.4)
        self.side = corrugated(LENGTH - 0.3, HEIGHT - 0.3)
        self.end = corrugated(WIDTH - 0.3, HEIGHT - 0.3)

    def put(self, x, y, turn, level, paint):
        base = Matrix.Translation((x, y, level * HEIGHT)) @ Matrix.Rotation(turn, 4, "Z")

        def add(mesh, mat, matrix):
            obj = bpy.data.objects.new("container", mesh)
            bpy.context.collection.objects.link(obj)
            if not mesh.materials:
                mesh.materials.append(None)
            obj.material_slots[0].link = "OBJECT"
            obj.material_slots[0].material = mat
            obj.matrix_world = base @ matrix

        for s in (-1, 1):
            face = Matrix.Translation((0, s * WIDTH / 2, 0.15)) @ (Matrix.Rotation(math.pi, 4, "Z") if s > 0 else Matrix())
            add(self.side, paint, face)
            end = Matrix.Translation((s * LENGTH / 2, 0, 0.15)) @ Matrix.Rotation(s * math.pi / 2, 4, "Z")
            add(self.end, paint, end)
            # Frame rails and corner posts.
            add(cube_mesh((LENGTH, 0.14, 0.16), (0, s * WIDTH / 2, 0.08)), paint, Matrix())
            add(cube_mesh((LENGTH, 0.14, 0.16), (0, s * WIDTH / 2, HEIGHT - 0.09)), paint, Matrix())
            for e in (-1, 1):
                add(cube_mesh((0.18, 0.18, HEIGHT), (e * LENGTH / 2, s * WIDTH / 2, HEIGHT / 2)), self.steel, Matrix())
        for s in (-0.55, -0.2, 0.2, 0.55):  # locking rods on the door end
            add(cube_mesh((0.04, 0.04, HEIGHT - 0.25), (-LENGTH / 2 - 0.08, s, HEIGHT / 2)), self.steel, Matrix())
        add(cube_mesh((LENGTH - 0.1, WIDTH - 0.1, 0.05), (0, 0, HEIGHT - 0.04)), paint, Matrix())


def beam(a, b, thick, mat):
    a, b = Vector(a), Vector(b)
    way = b - a
    matrix = Matrix.Translation((a + b) / 2) @ way.to_track_quat("X", "Z").to_matrix().to_4x4()
    link(cube_mesh((way.length, thick, thick)), mat, matrix=matrix)


def crane(x, y, turn, mat, lamp):
    """A ship-to-shore gantry: four legs, a lattice boom and warning lamps."""
    base = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(turn, 4, "Z")

    def p(*v):
        return base @ Vector(v)

    for dx in (-9, 9):
        for dy in (-6, 6):
            beam(p(dx, dy, 0), p(dx * 0.82, dy, 34), 1.1, mat)
        beam(p(dx, -6, 8), p(dx, 6, 8), 0.7, mat)
        beam(p(dx * 0.82, -6, 34), p(dx * 0.82, 6, 34), 0.9, mat)
        beam(p(dx, -6, 8), p(dx * 0.82, 6, 34), 0.4, mat)
    for dy in (-6, 6):
        beam(p(-7.4, dy, 34), p(7.4, dy, 34), 0.9, mat)
        for z in (37.0, 40.0):
            beam(p(-22, dy * 0.3, z), p(46, dy * 0.3, z), 0.45, mat)
        for i in range(-22, 46, 4):
            beam(p(i, dy * 0.3, 37), p(i + 2, dy * 0.3, 40), 0.22, mat)
            beam(p(i + 2, dy * 0.3, 40), p(i + 4, dy * 0.3, 37), 0.22, mat)
        beam(p(-2, dy * 0.3, 52), p(44, dy * 0.3, 40), 0.18, mat)
        beam(p(-2, dy * 0.3, 52), p(-20, dy * 0.3, 40), 0.18, mat)
        beam(p(-2, dy * 0.3, 40), p(-2, dy * 0.3, 52), 0.5, mat)
    for at in ((-2, 0, 52.6), (46, 0, 40.6), (-22, 0, 40.6)):
        box((0.5, 0.5, 0.5), p(*at), lamp)
    for dx in (-6, 6):
        flood(p(dx, -6.6, 33.2), (0, -1, -1.2), 1400, (1.0, 0.82, 0.55), 1.0)


def flood(at, toward, power, color, size):
    light = bpy.data.lights.new("flood", "AREA")
    light.size = size
    light.energy = power
    light.color = color
    obj = bpy.data.objects.new("flood", light)
    bpy.context.collection.objects.link(obj)
    obj.location = at
    obj.rotation_euler = (-Vector(toward).normalized()).to_track_quat("Z", "Y").to_euler()
    glow = material("glow", (0, 0, 0), emission=color, strength=38.0)
    disc = box((size * 0.8, size * 0.8, 0.06), at, glow)
    disc.rotation_euler = obj.rotation_euler
    disc.location = Vector(at) - Vector(toward).normalized() * 0.1


def mast(x, y, color, mat):
    beam((x, y, 0), (x, y, 14), 0.22, mat)
    inward = Vector((-x, -y, 0)).normalized()
    head = Vector((x, y, 14)) + inward * 1.2
    beam((x, y, 14), head, 0.14, mat)
    flood(head, inward * 0.6 + Vector((0, 0, -1)), 2300, color, 0.7)


def ground(asphalt):
    mat = bpy.data.materials.new("quay")
    mat.use_nodes = True
    tree = mat.node_tree
    new, join = tree.nodes.new, tree.links.new
    shader = shader_of(mat)
    geo = new("ShaderNodeNewGeometry")
    scale = new("ShaderNodeVectorMath")
    scale.operation = "SCALE"
    scale.inputs["Scale"].default_value = 1 / 3.0
    join(geo.outputs["Position"], scale.inputs[0])
    textures = []
    for file, data in (("asphalt_diff.jpg", False), ("asphalt_nor_gl.jpg", True)):
        node = new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(os.path.join(asphalt, file))
        if data:
            node.image.colorspace_settings.name = "Non-Color"
        join(scale.outputs[0], node.inputs["Vector"])
        textures.append(node)
    dim = new("ShaderNodeVectorMath")
    dim.operation = "SCALE"
    dim.inputs["Scale"].default_value = 0.55
    join(textures[0].outputs["Color"], dim.inputs[0])
    join(dim.outputs[0], shader.inputs["Base Color"])
    # Wet after rain: puddles mirror, the rest has a dull sheen.
    noise = new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.16
    noise.inputs["Detail"].default_value = 6.0
    join(geo.outputs["Position"], noise.inputs["Vector"])
    wet = new("ShaderNodeMapRange")
    wet.inputs["From Min"].default_value = 0.47
    wet.inputs["From Max"].default_value = 0.56
    wet.inputs["To Min"].default_value = 0.34
    wet.inputs["To Max"].default_value = 0.035
    join(noise.outputs["Fac"], wet.inputs["Value"])
    join(wet.outputs["Result"], shader.inputs["Roughness"])
    normal = new("ShaderNodeNormalMap")
    flat = new("ShaderNodeMapRange")
    flat.inputs["From Min"].default_value = 0.47
    flat.inputs["From Max"].default_value = 0.56
    flat.inputs["To Min"].default_value = 0.7
    flat.inputs["To Max"].default_value = 0.02
    join(noise.outputs["Fac"], flat.inputs["Value"])
    join(flat.outputs["Result"], normal.inputs["Strength"])
    join(textures[1].outputs["Color"], normal.inputs["Color"])
    join(normal.outputs["Normal"], shader.inputs["Normal"])
    # The quay ends on the right; beyond it the basin lies a little lower.
    link(cube_mesh((240, 300, 1.0), (-102, 0, -0.5)), mat)
    water = material("water", (0.004, 0.008, 0.012), 0.0, 0.03)
    tree = water.node_tree
    ripple = tree.nodes.new("ShaderNodeTexNoise")
    ripple.inputs["Scale"].default_value = 1.3
    coords = tree.nodes.new("ShaderNodeNewGeometry")
    tree.links.new(coords.outputs["Position"], ripple.inputs["Vector"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.12
    tree.links.new(ripple.outputs["Fac"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], shader_of(water).inputs["Normal"])
    link(cube_mesh((900, 900, 0.2), (468, 0, -1.6)), water)


def sky():
    world = bpy.data.worlds.new("night")
    bpy.context.scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    new, join = tree.nodes.new, tree.links.new
    coords = new("ShaderNodeTexCoord")
    split = new("ShaderNodeSeparateXYZ")
    join(coords.outputs["Generated"], split.inputs[0])
    ramp = new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.13, 0.07, 0.05, 1)  # glow of the city
    middle = ramp.color_ramp.elements.new(0.1)
    middle.color = (0.028, 0.036, 0.075, 1)
    ramp.color_ramp.elements[2].position = 0.75
    ramp.color_ramp.elements[2].color = (0.003, 0.006, 0.018, 1)
    join(split.outputs["Z"], ramp.inputs["Fac"])
    stretch = new("ShaderNodeMapping")
    stretch.inputs["Scale"].default_value = (1.0, 1.0, 3.5)
    join(coords.outputs["Generated"], stretch.inputs["Vector"])
    clouds = new("ShaderNodeTexNoise")
    clouds.inputs["Scale"].default_value = 2.2
    clouds.inputs["Detail"].default_value = 9.0
    clouds.inputs["Roughness"].default_value = 0.65
    join(stretch.outputs["Vector"], clouds.inputs["Vector"])
    lift = new("ShaderNodeMapRange")
    lift.inputs["From Min"].default_value = 0.45
    lift.inputs["From Max"].default_value = 0.75
    lift.inputs["To Min"].default_value = 0.8
    lift.inputs["To Max"].default_value = 2.6
    join(clouds.outputs["Fac"], lift.inputs["Value"])
    lit = new("ShaderNodeVectorMath")
    lit.operation = "SCALE"
    join(ramp.outputs["Color"], lit.inputs[0])
    join(lift.outputs["Result"], lit.inputs["Scale"])
    join(lit.outputs[0], tree.nodes["Background"].inputs["Color"])


def build(asphalt):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    random.seed(11)
    sky()
    ground(asphalt)
    boxes = Containers()
    # Stacks around the open apron: (x, y, turned, height).
    stacks = []
    for i in range(-3, 2):
        stacks.append((i * 12.6 - 1.0, 23.0 + random.uniform(-0.6, 0.6), 0.0, random.choice((2, 2, 3, 4))))
        stacks.append((i * 12.6 - 4.0, 36.0, 0.0, random.choice((3, 4, 5))))
        stacks.append((i * 12.6 + 2.0, -27.0 + random.uniform(-0.8, 0.8), 0.0, random.choice((2, 3, 4))))
    for i in range(-2, 2):
        stacks.append((-24.0 + random.uniform(-0.5, 0.5), i * 12.8 + 4.0, math.pi / 2, random.choice((2, 3, 4))))
    for x, y, turn, high in stacks:
        for level in range(high):
            boxes.put(x + random.uniform(-0.12, 0.12), y + random.uniform(-0.08, 0.08),
                      turn + random.uniform(-0.008, 0.008), level, random.choice(boxes.paints))

    steel = material("steel", (0.05, 0.055, 0.06), 0.8, 0.42, grime=0.3)
    red = material("warning", (0, 0, 0), emission=(1.0, 0.03, 0.02), strength=30.0)
    yellow = material("crane", (0.42, 0.22, 0.015), 0.3, 0.45, grime=0.5)
    crane(34.0, 92.0, math.radians(8), yellow, red)
    crane(48.0, 178.0, math.radians(-12), yellow, red)
    crane(-70.0, 120.0, math.radians(100), steel, red)
    for x, y, color in ((-17.0, 17.0, (1.0, 0.62, 0.3)), (14.0, 20.0, (0.75, 0.86, 1.0)),
                        (15.0, -14.0, (1.0, 0.62, 0.3)), (-18.0, -18.0, (0.75, 0.86, 1.0)),
                        (15.0, 52.0, (1.0, 0.62, 0.3)), (15.0, 90.0, (1.0, 0.62, 0.3))):
        mast(x, y, color, steel)
    # Quay edge: kerb and bollards.
    yellow_edge = material("kerb", (0.3, 0.2, 0.01), 0.0, 0.35, grime=0.6)
    box((0.35, 260, 0.22), (17.8, 0, 0.11), yellow_edge)
    for i in range(-10, 14):
        link(cube_mesh((0.42, 0.42, 0.5), (0, 0, 0.25)), steel, matrix=Matrix.Translation((17.2, i * 7.0, 0)))
    # The far shore: warehouses, towers and their windows.
    dark = material("far", (0.015, 0.017, 0.022), 0.0, 0.8)
    windows = [material("window%d" % i, (0, 0, 0), emission=c, strength=s) for i, (c, s) in enumerate(
        (((1.0, 0.68, 0.36), 9.0), ((0.72, 0.84, 1.0), 7.0), ((1.0, 0.45, 0.16), 14.0), ((0.5, 1.0, 0.8), 5.0)))]
    for _ in range(170):
        angle = random.uniform(-1.25, 1.55)
        distance = random.uniform(230.0, 380.0)
        x, y = math.cos(angle) * distance, math.sin(angle) * distance
        w, h = random.uniform(8, 26), random.choice((random.uniform(5, 16), random.uniform(5, 16), random.uniform(25, 60)))
        box((w, w, h), (x, y, h / 2 - 1.5), dark, angle)
        lamp = random.choice(windows)
        for _ in range(int(w * h / 14)):
            u, v = random.uniform(-0.46, 0.46), random.uniform(0.05, 0.95)
            turn = Matrix.Rotation(angle, 3, "Z")
            box((0.25, random.uniform(0.7, 1.6), 0.55), Vector((x, y, v * h - 1.5)) + turn @ Vector((-w / 2 - 0.1, u * w, 0)),
                lamp, angle)
    for _ in range(90):  # lamps along the water
        angle = random.uniform(-1.3, 1.6)
        distance = random.uniform(200.0, 232.0)
        box((0.6, 0.6, 0.6), (math.cos(angle) * distance, math.sin(angle) * distance, random.uniform(0.5, 3.0)),
            random.choice(windows[:3]))

    camera = bpy.data.cameras.new("pano")
    camera.type = "PANO"
    camera.panorama_type = "EQUIRECTANGULAR"
    holder = bpy.data.objects.new("pano", camera)
    bpy.context.collection.objects.link(holder)
    holder.location = (0, 0, EYE)
    holder.rotation_euler = (math.radians(90), 0, 0)  # looks along +y
    bpy.context.scene.camera = holder


def render(path, width, samples):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.sample_clamp_indirect = 8.0
    scene.render.resolution_x, scene.render.resolution_y = width, width // 2
    scene.render.image_settings.file_format = "HDR"
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    build(os.path.abspath(sys.argv[2]))
    render(os.path.abspath(sys.argv[1]), int(sys.argv[3]) if len(sys.argv) > 3 else 4096,
           int(os.environ.get("SAMPLES", "96")))
