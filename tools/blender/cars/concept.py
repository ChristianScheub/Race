"""Turns the Khronos CarConcept model into a car that follows the game contract.

Result in the Blender scene: objects Body, Wheel_FL, Wheel_FR, Wheel_RL,
Wheel_RR; nose towards +Y, ground at z = 0.
"""

import math
import tempfile
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

import sources
import textures

WHEELS = {"Wheel_FL": "WheelFrontL", "Wheel_FR": "WheelFrontR",
          "Wheel_RL": "WheelRearL", "Wheel_RR": "WheelRearR"}

# source material -> contract name (extras keep a contract name as prefix)
NAMES = {
    "Paint 1 Carmine": "paint", "Paint 2 Carmine": "trim_gloss", "Glass": "glass",
    "Headlight": "light_front", "Brakelight": "light_rear", "Signallight": "trim_signal",
    "Rim2": "rim", "Rim1": "rim_dark", "Tireside": "tire", "Tiretread": "tire_tread",
    "Mechanical": "trim_mechanical", "Panel Sides": "trim_panel",
    "Interior 1": "trim_interior", "Interior 2": "trim_interior2",
    "Interior 3 Carmine": "trim_leather", "Floormat": "trim_floor",
    "Hardware": "trim_hardware", "Dashboard": "trim_dash", "License": "trim_plate",
    "Mirror": "trim_mirror", "Brake": "rim_caliper", "Disc": "rim_disc",
}
DROP = {"InteriorSteeringEmblem"}          # carries the emblem of the source
LENGTH_M = 4.22


def socket(mat, name):
    return mat.node_tree.nodes["Principled BSDF"].inputs[name]


def replace_image(mat, input_name, image, tmp):
    """Swap the picture of the texture that feeds ``input_name``."""
    node = socket(mat, input_name).links[0].from_node
    while node.type != "TEX_IMAGE":
        node = next(i for i in node.inputs if i.is_linked).links[0].from_node
    path = Path(tmp) / (mat.name + input_name.replace(" ", "") + ".png")
    image.save(path, optimize=True)
    new = bpy.data.images.load(str(path))
    new.colorspace_settings.name = node.image.colorspace_settings.name
    new.pack()
    node.image = new


def remove_trademarks(label):
    mats = bpy.data.materials
    with tempfile.TemporaryDirectory() as tmp:
        replace_image(mats["Tireside"], "Base Color", textures.tire_color(), tmp)
        replace_image(mats["Tireside"], "Normal", textures.tire_normal(), tmp)
        replace_image(mats["License"], "Base Color", textures.license_plate(label), tmp)
        replace_image(mats["Disc"], "Base Color", textures.brake_disc(), tmp)


def tune_materials():
    mats = bpy.data.materials
    for old, new in NAMES.items():
        mats[old].name = new
    for mat in mats:
        if mat.name.startswith("Material") or mat.name.startswith("material"):
            mat.name = "trim"
    smooth_paint(mats["paint"])
    smooth_paint(mats["trim_gloss"])
    strip_emission()
    # alpha-blended tinted glass: Godot has no glTF transmission
    glass = mats["glass"]
    socket(glass, "Transmission Weight").default_value = 0.0
    socket(glass, "Base Color").default_value = (0.012, 0.018, 0.022, 1)
    socket(glass, "Alpha").default_value = 0.24
    socket(glass, "Roughness").default_value = 0.02
    socket(glass, "IOR").default_value = 1.5
    glass.surface_render_method = "BLENDED"
    # satin lower panels: a clear coat there sparkles along thin edges in Godot
    satin = mats["trim_gloss"]
    socket(satin, "Coat Weight").default_value = 0.0
    socket(satin, "Metallic").default_value = 0.0
    socket(satin, "Roughness").default_value = 0.55
    socket(satin, "Base Color").default_value = (0.008, 0.008, 0.009, 1)
    socket(satin, "Specular IOR Level").default_value = 0.25
    # matte underbody parts, otherwise they mirror the sky as white patches
    under = mats["trim_mechanical"]
    for link in list(socket(under, "Metallic").links) + list(socket(under, "Roughness").links):
        under.node_tree.links.remove(link)
    socket(under, "Metallic").default_value = 0.0
    socket(under, "Roughness").default_value = 0.75
    socket(under, "Specular IOR Level").default_value = 0.2
    socket(under, "Base Color").default_value = (0.012, 0.012, 0.013, 1)


def smooth_paint(mat):
    """Drop the flake normal map: Godot turns it into blotches on the body.
    Sparkle belongs into the game's paint shader."""
    for link in list(socket(mat, "Normal").links):
        mat.node_tree.links.remove(link)


EMITTERS = {"light_front", "light_rear", "trim_signal"}


def strip_emission():
    """Only lamps may glow. The source also uses its plate logo as the emissive
    texture of trim, rim and brake materials, which would ship the trademark."""
    for mat in bpy.data.materials:
        if mat.name in EMITTERS or not mat.node_tree:
            continue
        if "Principled BSDF" not in mat.node_tree.nodes:
            continue
        for name in ("Emission Color", "Emission Strength"):
            for link in list(socket(mat, name).links):
                mat.node_tree.links.remove(link)
        socket(mat, "Emission Color").default_value = (0, 0, 0, 1)
        socket(mat, "Emission Strength").default_value = 0.0


def straighten_front_wheels():
    """The source poses the front wheels with steering lock; point them ahead."""
    for front, rear in (("WheelFrontL", "WheelRearL"), ("WheelFrontR", "WheelRearR")):
        f, r = bpy.data.objects[front], bpy.data.objects[rear]
        bpy.context.view_layer.update()
        loc, _, scale = f.matrix_world.decompose()
        rot = r.matrix_world.to_quaternion()
        f.matrix_world = Matrix.LocRotScale(loc, rot, scale)
    bpy.context.view_layer.update()


def bake(obj, matrix):
    """Move the world transform into the vertices."""
    world = matrix @ obj.matrix_world
    obj.data = obj.data.copy()
    obj.parent = None
    obj.matrix_world = Matrix.Identity(4)
    obj.data.transform(world)
    if world.determinant() < 0:
        obj.data.flip_normals()


def join(objects, name):
    for o in bpy.context.scene.objects:
        o.select_set(False)
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    if len(objects) > 1:
        bpy.ops.object.join()
    result = bpy.context.view_layer.objects.active
    result.name = result.data.name = name
    return result


def bounds(objects):
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in objects:
        for v in o.data.vertices:
            lo = Vector(map(min, lo, v.co))
            hi = Vector(map(max, hi, v.co))
    return lo, hi


def load(label="AXON ONE"):
    """Import and normalise. Returns (body, {name: wheel}, info)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(sources.fetch("CarConcept.glb")))
    bpy.context.view_layer.update()
    remove_trademarks(label)
    tune_materials()
    straighten_front_wheels()

    hubs = {n: bpy.data.objects[src].matrix_world.translation.copy()
            for n, src in WHEELS.items()}
    groups = {n: [] for n in WHEELS}
    body = []
    for obj in list(bpy.context.scene.objects):
        if obj.type != "MESH" or obj.name in DROP:
            continue
        chain = [obj] + [obj.parent, obj.parent and obj.parent.parent]
        owner = next((n for n, src in WHEELS.items()
                      if any(c and c.name == src for c in chain)), None)
        # calipers stay with the body so they do not spin
        if owner and "BrakePad" not in obj.name:
            groups[owner].append(obj)
        else:
            body.append(obj)

    turn = Matrix.Rotation(math.pi, 4, "Z")     # source nose points to -Y
    meshes = body + [o for g in groups.values() for o in g]
    worlds = {o: o.matrix_world.copy() for o in meshes}
    for o in meshes:
        o.parent = None
        o.matrix_world = worlds[o]
        bake(o, turn)
    for obj in list(bpy.context.scene.objects):
        if obj not in meshes:
            bpy.data.objects.remove(obj)

    hubs = {n: turn @ h for n, h in hubs.items()}
    lo, hi = bounds(meshes)
    scale = LENGTH_M / (hi.y - lo.y)
    ground = min(bounds(g)[0].z for g in groups.values())
    mid_y = (hubs["Wheel_FL"].y + hubs["Wheel_RL"].y) / 2
    fit = Matrix.Scale(scale, 4) @ Matrix.Translation((0, -mid_y, -ground))
    for o in meshes:
        o.data.transform(fit)
    hubs = {n: fit @ h for n, h in hubs.items()}

    body = join(body, "Body")
    wheels = {}
    for name, group in groups.items():
        wheel = join(group, name)
        hub = hubs[name]
        wheel.data.transform(Matrix.Translation(-hub))
        wheel.location = hub
        wheels[name] = wheel
    bpy.context.view_layer.update()

    fl, rl = hubs["Wheel_FL"], hubs["Wheel_RL"]
    radius = -min(v.co.z for v in wheels["Wheel_FL"].data.vertices)
    info = {"wheelbase_m": round(fl.y - rl.y, 3),
            "track_width_m": round(abs(hubs["Wheel_FR"].x - fl.x), 3),
            "wheel_radius_m": round(radius, 3)}
    return body, wheels, info
