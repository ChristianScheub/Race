"""Renders the picture cards of the menus: the game's own cars in front of
CC0 HDRIs from Poly Haven, with a soft reflection and contact shadow.

    python3 tools/blender/menu/render_cards.py <hdri dir> <out dir> [name ...]

The HDRI directory needs the 4k .hdr files named in SCENES (see
docs/ASSET_QUELLEN.md). Output: <out>/<name>.jpg. Needs `pip install bpy`.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# name: (hdri, turn of the hdri, strength, floor gloss, size, camera, cars)
# Scenes of which the photographed ground is covered with wet asphalt up to
# this many metres: the night promenade has people standing on it.
COVERED = {"shanghai_bund": 24.0}
# Each class has its own place in the car choice.
CLASS_SCENE = {
    "C": ("empty_warehouse_01", 300, 0.62, 0.30),
    "B": ("leibstadt", 180, 1.15, 0.10),
    "A": ("shanghai_bund", 180, 1.25, 0.28),
}
CAR_CLASS = {"lumo": "C", "tarva": "C", "strix": "B", "korvid": "B", "zephra": "A", "axon": "A"}
# camera: (distance, height, focal length, horizontal shift, vertical shift)
# cars: (id, x, y, heading in degrees, paint or None)
HALL = ("empty_warehouse_01", 300, 0.36, 0.30)
BUND = ("shanghai_bund", 180, 1.0, 0.28)
CARD = (960, 540)
# The pictures have the shape of the cards that show them.
CAR = (960, 660)
TALL = (960, 900)
HERO = (1100, 990)
CARD_CAMERA = (10.0, 1.25, 66, 0.0, 0.07)

SCENES = {}
for car, car_class in CAR_CLASS.items():
    SCENES["car_" + car] = (*CLASS_SCENE[car_class], CAR, CARD_CAMERA, [(car, 0.0, 0.0, 128, None)])
    # The quick race card shows the car that is selected.
    SCENES["hero_quick_" + car] = ("goegap", 200, 1.0, 0.04, CARD, (8.4, 1.1, 58, 0.0, 0.06),
        [(car, 0.0, 0.0, 225, None)])
# Tuning parts: close-ups on the car itself. The camera is ("at", position,
# target, lens) in car coordinates (front +y, right +x).
PART = (640, 400)
for part, car_id, where, target, lens in [
        ("engine", "axon", (1.9, -4.2, 2.3), (0.0, -1.35, 0.95), 70),
        ("turbo", "strix", (1.4, -4.4, 0.75), (0.35, -2.2, 0.45), 85),
        ("gearbox", "korvid", (3.3, -3.4, 0.9), (0.8, -1.1, 0.45), 70),
        ("tires", "tarva", (2.6, 2.9, 0.55), (0.9, 1.35, 0.36), 90),
        ("suspension", "zephra", (3.2, 0.2, 0.45), (0.9, 1.35, 0.5), 75),
        ("brakes", "strix", (3.4, 1.9, 0.55), (0.95, 1.35, 0.37), 120),
        ("weight", "zephra", (1.6, 4.3, 2.0), (0.0, 1.3, 0.75), 70),
        ("nitro", "axon", (-1.9, -4.6, 0.8), (-0.2, -2.2, 0.45), 75)]:
    SCENES["part_" + part] = ("empty_warehouse_01", 300, 0.62, 0.30, PART, ("at", where, target, lens), [(car_id, 0.0, 0.0, 0, None)])
# Track cards: a car of the game in a place like the track.
EVENT = (960, 720)
EVENT_CAMERA = (9.0, 1.15, 55, 0.0, 0.07)
SCENES["track_harbor_night"] = (*CLASS_SCENE["A"], EVENT, EVENT_CAMERA,
    [("zephra", 0.0, 0.0, 215, (0.02, 0.12, 0.5))])
SCENES["track_alpine_pass"] = ("leibstadt", 40, 1.1, 0.10, EVENT, EVENT_CAMERA,
    [("strix", 0.0, 0.0, 140, (0.75, 0.77, 0.8))])
SCENES["track_desert_loop"] = ("goegap", 20, 1.0, 0.04, EVENT, EVENT_CAMERA,
    [("korvid", 0.0, 0.0, 135, (0.55, 0.05, 0.01))])
# Chapters of the story: the car that stands for the opponent.
CHAPTER = (720, 720)
CHAPTER_CAMERA = (10.6, 1.2, 55, 0.0, 0.08)
for chapter, scene, car_id, heading, color in [
        ("prolog", CLASS_SCENE["C"], "lumo", 140, None),
        ("kai7", CLASS_SCENE["C"], "tarva", 215, (0.8, 0.16, 0.0)),
        ("night", CLASS_SCENE["A"], "tarva", 140, (0.12, 0.01, 0.45)),
        ("pass", CLASS_SCENE["B"], "strix", 215, (0.75, 0.76, 0.78)),
        ("ghost", ("goegap", 200, 0.55, 0.04), "korvid", 140, (0.03, 0.45, 0.75)),
        ("voltara", CLASS_SCENE["A"], "zephra", 215, (0.008, 0.009, 0.012))]:
    SCENES["chapter_" + chapter] = (*scene, CHAPTER, CHAPTER_CAMERA, [(car_id, 0.0, 0.0, heading, color)])
SCENES["hero_campaign"] = (*BUND, HERO, (10.2, 1.1, 50, 0.0, 0.1),
    [("axon", 0.6, 0.0, 135, (0.45, 0.004, 0.006)), ("zephra", -1.9, 4.2, 152, (0.01, 0.05, 0.3))])
SCENES["hero_series"] = ("leibstadt", 180, 1.0, 0.08, TALL, (9.4, 1.15, 55, 0.0, 0.07),
    [("korvid", 0.7, 0.0, 140, None), ("strix", -1.9, 4.2, 150, None)])
SCENES["hero_garage"] = (*HALL, TALL, (10.0, 1.25, 62, 0.0, 0.08), [("strix", 0.0, 0.0, 40, None)])


def material(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    return mat


def world(hdri_dir, hdri, turn, strength):
    """The HDRI lights the scene; the camera sees it slightly out of focus."""
    path = os.path.join(hdri_dir, hdri + "_4k.hdr")
    sharp = bpy.data.images.load(path)
    soft = sharp.copy()
    soft.scale(1400, 700)
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    tree = w.node_tree
    tree.nodes.clear()
    coords = tree.nodes.new("ShaderNodeTexCoord")
    mapping = tree.nodes.new("ShaderNodeMapping")
    mapping.inputs["Rotation"].default_value[2] = math.radians(turn)
    tree.links.new(coords.outputs["Generated"], mapping.inputs["Vector"])
    textures = []
    for image in (sharp, soft):
        node = tree.nodes.new("ShaderNodeTexEnvironment")
        node.image = image
        tree.links.new(mapping.outputs["Vector"], node.inputs["Vector"])
        textures.append(node)
    path_node = tree.nodes.new("ShaderNodeLightPath")
    mix = tree.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    tree.links.new(path_node.outputs["Is Camera Ray"], mix.inputs["Factor"])
    tree.links.new(textures[0].outputs["Color"], mix.inputs[6])
    tree.links.new(textures[1].outputs["Color"], mix.inputs[7])
    background = tree.nodes.new("ShaderNodeBackground")
    background.inputs["Strength"].default_value = strength
    tree.links.new(mix.outputs[2], background.inputs["Color"])
    out = tree.nodes.new("ShaderNodeOutputWorld")
    tree.links.new(background.outputs["Background"], out.inputs["Surface"])


def paint_car(objects, color):
    for obj in objects:
        for slot in getattr(obj, "material_slots", []):
            mat = slot.material
            if mat is None or mat.name.split(".")[0] != "paint":
                continue
            shader = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            if color is not None:
                for link in list(shader.inputs["Base Color"].links):
                    mat.node_tree.links.remove(link)
                shader.inputs["Base Color"].default_value = (*color, 1.0)
            shader.inputs["Metallic"].default_value = 0.55
            shader.inputs["Roughness"].default_value = 0.28
            shader.inputs["Coat Weight"].default_value = 1.0
            shader.inputs["Coat Roughness"].default_value = 0.03


def car(car_id, x, y, heading, color):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "assets", "cars", car_id, car_id + ".glb"))
    objects = [o for o in bpy.data.objects if o not in before]
    holder = bpy.data.objects.new(car_id, None)
    bpy.context.collection.objects.link(holder)
    for obj in objects:
        if obj.parent is None:
            obj.parent = holder
    holder.location = (x, y, 0.0)
    holder.rotation_euler.z = math.radians(heading)
    paint_car(objects, color)
    return holder


def floor(cars, gloss, covered=0.0):
    """Lets the photographed floor show through, adds a reflection that fades
    with the viewing angle and darkens the ground under each car."""
    bpy.ops.mesh.primitive_plane_add(size=80.0, location=(0, 0, 0.001))
    plane = bpy.context.object
    mat = material("floor")
    plane.data.materials.append(mat)
    tree = mat.node_tree
    new, link = tree.nodes.new, tree.links.new

    def math_node(op, a, b=None):
        node = new("ShaderNodeMath")
        node.operation = op
        for index, value in enumerate((a, b)):
            if value is None:
                continue
            if isinstance(value, (int, float)):
                node.inputs[index].default_value = value
            else:
                link(value, node.inputs[index])
        return node.outputs[0]

    position = new("ShaderNodeNewGeometry").outputs["Position"]
    split = new("ShaderNodeSeparateXYZ")
    link(position, split.inputs[0])
    light = None
    for holder, heading in cars:
        dx = math_node("SUBTRACT", split.outputs["X"], holder[0])
        dy = math_node("SUBTRACT", split.outputs["Y"], holder[1])
        a = math.radians(heading)
        # Into the car's own axes: across and along.
        across = math_node("ADD", math_node("MULTIPLY", dx, math.cos(a)), math_node("MULTIPLY", dy, math.sin(a)))
        along = math_node("SUBTRACT", math_node("MULTIPLY", dy, math.cos(a)), math_node("MULTIPLY", dx, math.sin(a)))
        r = math_node("ADD", math_node("POWER", math_node("DIVIDE", across, 1.25), 4.0),
                      math_node("POWER", math_node("DIVIDE", along, 2.6), 4.0))
        inside = math_node("POWER", 2.718, math_node("MULTIPLY", r, -1.3))
        lit = math_node("SUBTRACT", 1.0, math_node("MULTIPLY", inside, 0.82))
        light = lit if light is None else math_node("MULTIPLY", light, lit)
    tint = new("ShaderNodeCombineColor")
    for channel in ("Red", "Green", "Blue"):
        link(light, tint.inputs[channel])
    see_through = new("ShaderNodeBsdfTransparent")
    link(tint.outputs[0], see_through.inputs["Color"])
    mirror = new("ShaderNodeBsdfGlossy")
    noise = new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.9
    noise.inputs["Detail"].default_value = 8.0
    link(position, noise.inputs["Vector"])
    link(math_node("MULTIPLY", math_node("POWER", noise.outputs["Fac"], 3.0), 0.9), mirror.inputs["Roughness"])
    mirror.inputs["Color"].default_value = (0.7, 0.7, 0.72, 1.0)
    mix = new("ShaderNodeMixShader")
    fresnel = new("ShaderNodeFresnel")
    fresnel.inputs["IOR"].default_value = 1.45
    link(math_node("MINIMUM", math_node("MULTIPLY", fresnel.outputs[0], 3.0 * gloss + 0.4), gloss * 1.6),
         mix.inputs["Fac"])
    link(see_through.outputs[0], mix.inputs[1])
    link(mirror.outputs[0], mix.inputs[2])
    surface = mix.outputs[0]
    if covered > 0.0:
        asphalt = new("ShaderNodeBsdfPrincipled")
        link(math_node("ADD", math_node("MULTIPLY", math_node("POWER", noise.outputs["Fac"], 4.0), 2.2), 0.04),
             asphalt.inputs["Roughness"])
        base = new("ShaderNodeCombineColor")
        for channel, level in (("Red", 0.014), ("Green", 0.015), ("Blue", 0.02)):
            link(math_node("MULTIPLY", light, level), base.inputs[channel])
        link(base.outputs[0], asphalt.inputs["Base Color"])
        away = math_node("SQRT", math_node("ADD", math_node("POWER", split.outputs["X"], 2.0),
                                           math_node("POWER", split.outputs["Y"], 2.0)))
        keep = math_node("DIVIDE", math_node("SUBTRACT", away, covered), 8.0)
        cover = new("ShaderNodeMixShader")
        link(math_node("MAXIMUM", math_node("MINIMUM", keep, 1.0), 0.0), cover.inputs["Fac"])
        link(asphalt.outputs[0], cover.inputs[1])
        link(surface, cover.inputs[2])
        surface = cover.outputs[0]
    out = new("ShaderNodeOutputMaterial")
    link(surface, out.inputs["Surface"])


def flames():
    """Two blue nitro flames: glowing volumes that thin out towards the tip."""
    mat = material("flame")
    tree = mat.node_tree
    new, link = tree.nodes.new, tree.links.new
    coords = new("ShaderNodeTexCoord")
    split = new("ShaderNodeSeparateXYZ")
    link(coords.outputs["Generated"], split.inputs[0])
    fade = new("ShaderNodeMapRange")
    fade.inputs["From Min"].default_value = 0.0
    fade.inputs["From Max"].default_value = 1.0
    fade.inputs["To Min"].default_value = 22.0
    fade.inputs["To Max"].default_value = 0.0
    link(split.outputs["Z"], fade.inputs["Value"])
    color = new("ShaderNodeValToRGB")
    color.color_ramp.elements[0].color = (0.25, 0.55, 1.0, 1.0)
    color.color_ramp.elements[1].position = 0.45
    color.color_ramp.elements[1].color = (0.004, 0.04, 1.0, 1.0)
    link(split.outputs["Z"], color.inputs["Fac"])
    volume = new("ShaderNodeEmission")
    link(color.outputs["Color"], volume.inputs["Color"])
    link(fade.outputs["Result"], volume.inputs["Strength"])
    out = new("ShaderNodeOutputMaterial")
    link(volume.outputs[0], out.inputs["Volume"])
    for x in (-0.51, -0.39, 0.37, 0.48):  # the Axon's four tail pipes
        bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=0.046, radius2=0.006, depth=0.6,
                                        location=(x, -2.33, 0.312), rotation=(math.radians(90), 0, 0))
        bpy.context.object.data.materials.append(mat)


def render(name, hdri_dir, out_dir, samples):
    hdri, turn, strength, gloss, size, camera, cars = SCENES[name]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    world(hdri_dir, hdri, turn, strength)
    placed = []
    for car_id, x, y, heading, color in cars:
        car(car_id, x, y, heading, color)
        placed.append(((x, y), heading))
    floor(placed, gloss, COVERED.get(hdri, 0.0))
    if name == "part_nitro":
        flames()

    data = bpy.data.cameras.new("c")
    cam = bpy.data.objects.new("c", data)
    scene.collection.objects.link(cam)
    if camera[0] == "at":
        _, where, target, data.lens = camera
        cam.location = Vector(where)
        cam.rotation_euler = (Vector(target) - Vector(where)).to_track_quat("-Z", "Y").to_euler()
        data.dof.use_dof = True
        data.dof.focus_distance = (Vector(target) - Vector(where)).length
        data.dof.aperture_fstop = 1.4
    else:
        distance, height, data.lens, data.shift_x, data.shift_y = camera
        cam.location = Vector((0.0, -distance, height))
        cam.rotation_euler = (math.radians(87.0), 0.0, 0.0)
    scene.camera = cam

    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.transparent_max_bounces = 16
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 86
    scene.render.filepath = os.path.join(out_dir, name + ".jpg")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    args = sys.argv[1:]
    samples = int(os.environ.get("SAMPLES", "128"))
    os.makedirs(args[1], exist_ok=True)
    for scene_name in args[2:] or list(SCENES):
        render(scene_name, args[0], args[1], samples)
        print("rendered", scene_name, flush=True)
