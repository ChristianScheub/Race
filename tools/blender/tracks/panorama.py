"""The distant mountain ranges of the alpine pass, rendered once in Cycles as a 360 degree picture
with transparent sky. The sky shader lays it over the sky photo (shaders/panorama_sky.gdshader).

python panorama.py <source dir> <texture dir of the track>
"""
import math
import os
import sys

import numpy as np

WIDTH, HEIGHT = 8192, 768
LAT_MIN, LAT_MAX = -4.0, 24.0
## towards the sun of the sky photo, Godot coordinates (see environment.py)
SUN = (-0.376, 0.743, 0.554)


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def noise(seed, x, y):
    table = np.random.default_rng(seed).random((256, 256))
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    a, b = smooth(x - i), smooth(y - j)
    p = lambda di, dj: table[(j + dj) % 256, (i + di) % 256]  # noqa: E731
    return (p(0, 0) * (1 - a) + p(1, 0) * a) * (1 - b) + (p(0, 1) * (1 - a) + p(1, 1) * a) * b


def fbm(seed, x, y, octaves, gain=0.5):
    total, amp, norm = 0.0, 1.0, 0.0
    for o in range(octaves):
        total = total + amp * noise(seed + o, x * 2.03 ** o, y * 2.03 ** o)
        norm, amp = norm + amp, amp * gain
    return total / norm


def ridged(seed, x, y, octaves):
    """Sharp crests: each octave is folded at its middle and weighted by the one before."""
    total, amp, weight, norm = 0.0, 1.0, 1.0, 0.0
    for o in range(octaves):
        r = (1 - np.abs(noise(seed + o, x * 2.07 ** o, y * 2.07 ** o) * 2 - 1)) ** 2
        total = total + amp * r * weight
        weight = np.clip(r * 1.8, 0.15, 1)
        norm, amp = norm + amp, amp * 0.55
    return total / norm


def terrain():
    """Polar grid around the viewer, finer near than far. Returns positions (x, y, height)."""
    angle = np.linspace(0, 2 * math.pi, 2400, endpoint=False)
    radius = np.geomspace(650, 9000, 520)
    a, r = np.meshgrid(angle, radius)
    x, y = r * np.cos(a), r * np.sin(a)
    wx = x + (fbm(3, x / 1300, y / 1300, 4) - 0.5) * 900
    wy = y + (fbm(11, x / 1300, y / 1300, 4) - 0.5) * 900
    massif = smooth((fbm(21, wx / 2600, wy / 2600, 3) - 0.3) / 0.45)
    h = ridged(31, wx / 1350, wy / 1350, 8) * (600 + 1650 * massif)
    h += (fbm(41, x / 90, y / 90, 4) - 0.5) * 38
    h *= smooth((r - 1500) / 1400) * (0.55 + 0.45 * smooth((r - 2500) / 3000))
    return x, y, h - 60


def colours(x, y, h):
    """Rock, scree, snow and forest by height and slope."""
    r = np.hypot(x, y)
    dr = np.gradient(h, axis=0) / np.gradient(r, axis=0)
    da = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * r * 2 * math.pi / h.shape[1])
    slope = np.hypot(dr, da)
    n1, n2 = fbm(51, x / 160, y / 160, 4), fbm(61, x / 35, y / 35, 3)
    strata = fbm(71, (h + n1 * 140) / 45, n1 * 2, 3)
    rock = np.array([0.23, 0.205, 0.19]) * (0.6 + 0.8 * strata)[..., None] * (0.8 + 0.4 * n2)[..., None]
    meadow = np.array([0.11, 0.13, 0.045]) * (0.7 + 0.6 * n1)[..., None]
    forest = np.array([0.018, 0.038, 0.022]) * (0.5 + 1.0 * n2)[..., None]
    colour = rock
    k = smooth((0.85 - slope) / 0.3) * smooth((560 - h + (n1 - 0.5) * 260) / 160)
    colour = colour + (meadow - colour) * k[..., None]
    k = smooth((0.95 - slope) / 0.3) * smooth((360 - h + (n2 - 0.5) * 200 + (n1 - 0.5) * 200) / 90)
    colour = colour + (forest - colour) * k[..., None]
    # snow settles on the flatter parts high up and stays long in the gullies
    snow = smooth((h - 470 + (n1 - 0.5) * 380) / 170) * smooth((1.7 - slope + (n2 - 0.5) * 1.1) / 0.45)
    colour = colour + (np.array([0.82, 0.84, 0.88]) - colour) * snow[..., None]
    return colour


def build_scene(textures):
    import bpy
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    x, y, h = terrain()
    colour = colours(x, y, h)
    rows, cols = h.shape
    verts = np.stack([x, y, h], 2).reshape(-1, 3)
    i = np.arange((rows - 1) * cols).reshape(rows - 1, cols)
    j = np.roll(i, -1, 1)
    faces = np.stack([i, i + cols, j + cols, j], 2).reshape(-1, 4)
    mesh = bpy.data.meshes.new("range")
    mesh.from_pydata(verts.tolist(), [], faces.tolist())
    mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    attr = mesh.color_attributes.new("colour", "FLOAT_COLOR", "POINT")
    attr.data.foreach_set("color", np.dstack([colour, np.ones_like(h)]).astype(np.float32).ravel())
    mesh.update()
    ground = bpy.data.objects.new("range", mesh)
    scene.collection.objects.link(ground)

    mat = bpy.data.materials.new("range")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    new = nt.nodes.new
    link = nt.links.new
    out = new("ShaderNodeOutputMaterial")
    bsdf = new("ShaderNodeBsdfDiffuse")
    vertex = new("ShaderNodeAttribute")
    vertex.attribute_name = "colour"
    position = new("ShaderNodeNewGeometry")
    scale = new("ShaderNodeVectorMath")
    scale.operation = "SCALE"
    scale.inputs["Scale"].default_value = 1 / 260.0
    link(position.outputs["Position"], scale.inputs[0])
    photo = new("ShaderNodeTexImage")
    photo.image = bpy.data.images.load(os.path.join(textures, "rock_albedo.jpg"))
    photo.projection = "BOX"
    photo.projection_blend = 0.3
    link(scale.outputs[0], photo.inputs["Vector"])
    grey = new("ShaderNodeRGBToBW")
    link(photo.outputs["Color"], grey.inputs[0])
    gain = new("ShaderNodeMapRange")
    gain.inputs["From Min"].default_value = 0.0
    gain.inputs["From Max"].default_value = 0.35
    gain.inputs["To Min"].default_value = 0.55
    gain.inputs["To Max"].default_value = 1.45
    link(grey.outputs[0], gain.inputs["Value"])
    detail = new("ShaderNodeVectorMath")
    detail.operation = "SCALE"
    link(vertex.outputs["Color"], detail.inputs[0])
    link(gain.outputs[0], detail.inputs["Scale"])
    link(detail.outputs[0], bsdf.inputs["Color"])
    bump = new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.7
    bump.inputs["Distance"].default_value = 30.0
    link(grey.outputs[0], bump.inputs["Height"])
    link(bump.outputs[0], bsdf.inputs["Normal"])
    # aerial perspective: blue haze grows with distance and thins with height
    camera = new("ShaderNodeCameraData")
    far = new("ShaderNodeMapRange")
    far.inputs["From Min"].default_value = 1500.0
    far.inputs["From Max"].default_value = 11000.0
    far.inputs["To Min"].default_value = 0.03
    far.inputs["To Max"].default_value = 0.62
    link(camera.outputs["View Distance"], far.inputs["Value"])
    haze = new("ShaderNodeEmission")
    haze.inputs["Color"].default_value = (0.33, 0.47, 0.70, 1)
    mix = new("ShaderNodeMixShader")
    link(far.outputs[0], mix.inputs["Fac"])
    link(bsdf.outputs[0], mix.inputs[1])
    link(haze.outputs[0], mix.inputs[2])
    link(mix.outputs[0], out.inputs["Surface"])
    mesh.materials.append(mat)

    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 5.6
    sun.color = (1.0, 0.93, 0.82)
    sun.angle = math.radians(0.5)
    lamp = bpy.data.objects.new("sun", sun)
    lamp.rotation_euler = Vector((SUN[0], -SUN[2], SUN[1])).to_track_quat("Z", "Y").to_euler()
    scene.collection.objects.link(lamp)
    world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    back = world.node_tree.nodes["Background"]
    back.inputs["Color"].default_value = (0.3, 0.45, 0.75, 1)
    back.inputs["Strength"].default_value = 0.55
    scene.world = world

    cam = bpy.data.cameras.new("panorama")
    cam.type = "PANO"
    cam.panorama_type = "EQUIRECTANGULAR"
    cam.latitude_min, cam.latitude_max = math.radians(LAT_MIN), math.radians(LAT_MAX)
    cam.longitude_min, cam.longitude_max = -math.pi, math.pi
    cam.clip_end = 30000
    eye = bpy.data.objects.new("panorama", cam)
    # looks along Blender +Y, which is Godot's -Z
    eye.rotation_euler = (math.radians(90), 0, 0)
    eye.location = (0, 0, 20)
    scene.collection.objects.link(eye)
    scene.camera = eye
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 2
    scene.render.film_transparent = True
    scene.render.resolution_x, scene.render.resolution_y = WIDTH, HEIGHT
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    return scene


def render(source, out):
    import bpy
    from PIL import Image
    scene = build_scene(out)
    png = os.path.join(source, "mountains.png")
    scene.render.filepath = png
    bpy.ops.render.render(write_still=True)
    # column 0 = straight ahead (-Z), growing towards +X, like Godot's SKY_COORDS; two halves
    # because phones need not support textures wider than 4096
    picture = np.asarray(Image.open(png).convert("RGBA"))
    picture = np.roll(picture, -WIDTH // 2, axis=1)
    os.makedirs(out, exist_ok=True)
    for k, name in enumerate(("mountains_a", "mountains_b")):
        half = picture[:, k * WIDTH // 2:(k + 1) * WIDTH // 2]
        Image.fromarray(half).save(os.path.join(out, name + ".webp"), quality=88, method=6)


if __name__ == "__main__":
    render(os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]))
