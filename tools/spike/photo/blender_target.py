"""The target picture of the photo test, path traced, and the ground light bake.

    ./fetch.sh && python3 blender_target.py [bake|target]     (needs `pip install bpy`)
"""
import json
import math
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CACHE = os.path.join(HERE, "cache")
SCENE = json.load(open(os.path.join(HERE, "scene.json")))
FADE_M = (6.0, 16.0)  # the scanned grain fades out over this distance
BAKE_M = 10.0  # side of the square ground that gets a light bake


class Nodes:
    """Small helper to write shader maths as expressions."""

    def __init__(self, tree):
        self.tree = tree

    def new(self, kind, **inputs):
        node = self.tree.nodes.new(kind)
        for key, value in inputs.items():
            self.link(value, node.inputs[int(key[1:])])
        return node

    def link(self, value, socket):
        if isinstance(value, (int, float, tuple, list)):
            socket.default_value = value
        else:
            self.tree.links.new(value, socket)

    def math(self, op, a, b=0.0):
        node = self.new("ShaderNodeMath", i0=a, i1=b)
        node.operation = op
        return node.outputs[0]

    def vector(self, op, a, b=(0, 0, 0)):
        node = self.new("ShaderNodeVectorMath")
        node.operation = op
        self.link(a, node.inputs[0])
        self.link(b, node.inputs[1])
        return node.outputs["Value" if op in ("DOT_PRODUCT", "LENGTH") else "Vector"]

    def image(self, path, vector, color=True, extension="REPEAT"):
        node = self.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(path, check_existing=True)
        if not color:
            node.image.colorspace_settings.name = "Non-Color"
        node.extension = extension
        node.interpolation = "Cubic"
        self.link(vector, node.inputs["Vector"])
        return node.outputs["Color"]

    def panorama(self, direction):
        """The photo in a Blender direction (x right, y ahead, z up)."""
        split = self.new("ShaderNodeSeparateXYZ", i0=direction).outputs
        length = self.vector("LENGTH", direction)
        u = self.math("ADD", self.math("DIVIDE", self.math("ARCTAN2", split[0], split[1]), math.tau),
                      SCENE["hdri_yaw"])
        v = self.math("DIVIDE", self.math("ARCCOSINE", self.math("DIVIDE", split[2], length)), math.pi)
        uv = self.new("ShaderNodeCombineXYZ", i0=u, i1=self.math("SUBTRACT", 1.0, v)).outputs[0]
        return self.image(os.path.join(CACHE, SCENE["hdri"] + "_8k.hdr"), uv)


def camera_position():
    x, y, z = SCENE["camera"]["position"]
    return (x, -z, y)


def world():
    """The photo as sky, light and far distance; its lower half lies flat on
    the ground as seen from the camera (ground projection)."""
    sky = bpy.data.worlds.new("photo")
    bpy.context.scene.world = sky
    sky.use_nodes = True
    n = Nodes(sky.node_tree)
    direction = n.vector("NORMALIZE", n.new("ShaderNodeTexCoord").outputs["Generated"])
    camera = camera_position()
    centre = (0.0, 0.0, SCENE["hdri_height_m"])
    radius = SCENE["dome_radius_m"]
    offset = tuple(c - o for c, o in zip(camera, centre))
    b = n.vector("DOT_PRODUCT", direction, offset)
    c = sum(v * v for v in offset) - radius * radius
    far = n.math("SUBTRACT", n.math("SQRT", n.math("SUBTRACT", n.math("MULTIPLY", b, b), c)), b)
    z = n.new("ShaderNodeSeparateXYZ", i0=direction).outputs[2]
    ground = n.math("DIVIDE", -camera[2], n.math("MINIMUM", z, -1e-4))
    t = n.math("MINIMUM", far, ground)
    scaled = n.new("ShaderNodeVectorMath")
    scaled.operation = "SCALE"
    n.link(direction, scaled.inputs[0])
    n.link(t, scaled.inputs["Scale"])
    point = n.vector("ADD", scaled.outputs[0], offset)
    n.link(n.panorama(point), sky.node_tree.nodes["Background"].inputs["Color"])


def road():
    """The photographed road as a real surface: its colour from the photo, its
    grain, relief and gloss from a scanned asphalt."""
    bpy.ops.mesh.primitive_plane_add(size=60.0)
    plane = bpy.context.object
    mat = bpy.data.materials.new("road")
    plane.data.materials.append(mat)
    mat.use_nodes = True
    n = Nodes(mat.node_tree)
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    position = n.new("ShaderNodeNewGeometry").outputs["Position"]
    photo = n.panorama(n.vector("SUBTRACT", position, (0.0, 0.0, SCENE["hdri_height_m"])))
    albedo = n.vector("DIVIDE", photo, tuple(SCENE["irradiance_over_pi"]))
    rgb = n.new("ShaderNodeSeparateXYZ", i0=albedo).outputs
    # Grain only where it is asphalt, not on the verge.
    grey = n.math("MINIMUM", n.math("MAXIMUM", n.math("MULTIPLY", n.math(
        "SUBTRACT", 1.0, n.math("DIVIDE", rgb[1], n.math("MAXIMUM", rgb[0], 1e-4))), 8.0), 0.0), 1.0)
    uv = n.vector("MULTIPLY", position, (1.0 / SCENE["asphalt_tile_m"],) * 3)
    scan = n.image(os.path.join(CACHE, "asphalt_diff.jpg"), uv)
    mean = np.array(bpy.data.images["asphalt_diff.jpg"].pixels[:], np.float32).reshape(-1, 4)[::97, :3]
    mean = float((((mean + 0.055) / 1.055) ** 2.4).mean())
    grain = n.vector("MULTIPLY", scan, (1.0 / mean,) * 3)
    mix = n.new("ShaderNodeMix")
    mix.data_type = "VECTOR"
    n.link(n.math("MULTIPLY", grey, SCENE["asphalt_detail"]), mix.inputs["Factor"])
    n.link((1.0, 1.0, 1.0), mix.inputs["A"])
    n.link(grain, mix.inputs["B"])
    n.link(n.vector("MULTIPLY", albedo, mix.outputs["Result"]), bsdf.inputs["Base Color"])
    normal = n.new("ShaderNodeNormalMap")
    n.link(n.image(os.path.join(CACHE, "asphalt_nor_gl.jpg"), uv, color=False), normal.inputs["Color"])
    n.link(n.math("MULTIPLY", grey, 0.8), normal.inputs["Strength"])
    n.link(normal.outputs["Normal"], bsdf.inputs["Normal"])
    n.link(n.image(os.path.join(CACHE, "asphalt_rough.jpg"), uv, color=False), bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.1
    # Far away the photo itself takes over, without an edge.
    flat = n.new("ShaderNodeSeparateXYZ", i0=position).outputs
    distance = n.math("SQRT", n.math("ADD", n.math("MULTIPLY", flat[0], flat[0]),
                                    n.math("MULTIPLY", flat[1], flat[1])))
    fade = n.math("MINIMUM", n.math("MAXIMUM", n.math(
        "DIVIDE", n.math("SUBTRACT", distance, FADE_M[0]), FADE_M[1] - FADE_M[0]), 0.0), 1.0)
    clear = n.new("ShaderNodeBsdfTransparent")
    blend = n.new("ShaderNodeMixShader", i0=fade)
    n.link(bsdf.outputs[0], blend.inputs[1])
    n.link(clear.outputs[0], blend.inputs[2])
    n.link(blend.outputs[0], mat.node_tree.nodes["Material Output"].inputs["Surface"])
    return plane


def linear(srgb):
    return tuple(((v + 0.055) / 1.055) ** 2.4 for v in srgb)


def car():
    spec = SCENE["car"]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "assets", "cars", spec["id"], spec["id"] + ".glb"))
    objects = [o for o in bpy.data.objects if o not in before]
    holder = bpy.data.objects.new("car", None)
    bpy.context.collection.objects.link(holder)
    for obj in objects:
        if obj.parent is None:
            obj.parent = holder
        for slot in getattr(obj, "material_slots", []):
            if slot.material is None or slot.material.name.split(".")[0] != "paint":
                continue
            tree = slot.material.node_tree
            shader = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
            for link in list(shader.inputs["Base Color"].links):
                tree.links.remove(link)
            shader.inputs["Base Color"].default_value = (*linear(spec["paint_srgb"]), 1.0)
            for key, value in (("Metallic", 0.55), ("Roughness", 0.28), ("Coat Weight", 1.0),
                               ("Coat Roughness", 0.03)):
                shader.inputs[key].default_value = value
    holder.rotation_euler.z = math.radians(spec["heading_deg"])
    return objects


def cycles(size, samples, path, transform="AgX"):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.view_settings.view_transform = transform
    scene.view_settings.exposure = SCENE["exposure_ev"] if transform == "AgX" else 0.0
    scene.view_settings.look = "AgX - Medium High Contrast" if transform == "AgX" else "None"
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def new_camera(location, rotation):
    data = bpy.data.cameras.new("camera")
    obj = bpy.data.objects.new("camera", data)
    bpy.context.collection.objects.link(obj)
    obj.location, obj.rotation_euler = location, rotation
    bpy.context.scene.camera = obj
    return data


def target(samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    world()
    road()
    car()
    spec = SCENE["camera"]
    camera = new_camera(camera_position(), (math.radians(90 + spec["pitch_deg"]), 0, math.radians(spec["yaw_deg"])))
    camera.sensor_fit = "VERTICAL"
    camera.angle = math.radians(spec["vfov_deg"])
    out = os.environ.get("OUT", os.path.join(HERE, "cache", "cycles.png"))
    size = SCENE["size"]
    scale = float(os.environ.get("SCALE", "1"))
    cycles((int(size[0] * scale), int(size[1] * scale)), samples, out)


def bake(samples):
    """How much light the car takes away from each spot of the road: a top view
    of a white ground under the same sky, with and without the car."""
    shots = {}
    for name in ("with", "without"):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        world()
        bpy.ops.mesh.primitive_plane_add(size=BAKE_M)
        mat = bpy.data.materials.new("white")
        mat.use_nodes = True
        shader = mat.node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = (0.5, 0.5, 0.5, 1)
        shader.inputs["Roughness"].default_value = 1.0
        shader.inputs["Specular IOR Level"].default_value = 0.0
        bpy.context.object.data.materials.append(mat)
        if name == "with":
            for obj in car():
                obj.visible_camera = False
        camera = new_camera((0, 0, 8), (0, 0, 0))
        camera.type = "ORTHO"
        camera.ortho_scale = BAKE_M
        path = os.path.join(CACHE, "bake_%s.png" % name)
        cycles((512, 512), samples, path, "Standard")
        image = bpy.data.images.load(path)
        pixels = np.array(image.pixels[:], np.float32).reshape(512, 512, 4)[:, :, :3]
        shots[name] = (((pixels + 0.055) / 1.055) ** 2.4) @ np.array([0.21, 0.72, 0.07], np.float32)
    ratio = np.clip(shots["with"] / np.maximum(shots["without"], 1e-4), 0.0, 1.0)
    ratio[:8], ratio[-8:], ratio[:, :8], ratio[:, -8:] = 1, 1, 1, 1
    out = bpy.data.images.new("ground_light", 512, 512, alpha=True)
    out.colorspace_settings.name = "Non-Color"
    out.pixels = np.dstack([ratio, ratio, ratio, np.ones_like(ratio)]).astype(np.float32).ravel()
    out.filepath_raw = os.path.join(HERE, "ground_light.png")
    out.file_format = "PNG"
    out.save()


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "target"
    samples = int(os.environ.get("SAMPLES", "192"))
    (bake if what == "bake" else target)(samples)
