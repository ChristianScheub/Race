"""Renders the smoke and nitro flame flipbooks of the driving effects.

    python3 tools/blender/fx/render_flipbooks.py [smoke|flame]

Needs `pip install bpy` (or run inside Blender) and Pillow. Everything is
procedural, so the textures are our own work.
"""

import math
import sys
import tempfile
from pathlib import Path

import bpy
from PIL import Image

OUT = Path(__file__).resolve().parents[3] / "src" / "fx" / "textures"


def fresh_scene(width, height, samples, ortho_scale):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.seed = 3
    scene.cycles.volume_bounces = 2
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"
    camera = bpy.data.cameras.new("camera")
    camera.type = "ORTHO"
    camera.ortho_scale = ortho_scale
    obj = bpy.data.objects.new("camera", camera)
    obj.location = (0.0, -6.0, 0.0)
    obj.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    scene.collection.objects.link(obj)
    scene.camera = obj
    return scene


def cube(scene, size):
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    obj = bpy.context.active_object
    obj.scale = size
    bpy.ops.object.transform_apply(scale=True)
    return obj


class Nodes:
    def __init__(self, material):
        material.use_nodes = True
        self.tree = material.node_tree
        self.tree.nodes.clear()

    def new(self, kind, **settings):
        node = self.tree.nodes.new(kind)
        for key, value in settings.items():
            setattr(node, key, value)
        return node

    def math(self, operation, a, b=None):
        node = self.new("ShaderNodeMath", operation=operation)
        for index, value in enumerate((a, b)):
            if value is None:
                continue
            if isinstance(value, (int, float)):
                node.inputs[index].default_value = value
            else:
                self.tree.links.new(value, node.inputs[index])
        return node.outputs[0]

    def link(self, out, socket):
        self.tree.links.new(out, socket)

    def noise(self, vector, scale, detail, w):
        node = self.new("ShaderNodeTexNoise", noise_dimensions="4D")
        node.inputs["Scale"].default_value = scale
        node.inputs["Detail"].default_value = detail
        node.inputs["Roughness"].default_value = 0.62
        node.inputs["W"].default_value = w
        self.link(vector, node.inputs["Vector"])
        return node


def smoke_frame(age):
    """One puff at `age` 0..1: grows, breaks up and thins out."""
    scene = fresh_scene(128, 128, 24, 2.0)
    obj = cube(scene, (2.0, 2.0, 2.0))
    material = bpy.data.materials.new("smoke")
    obj.data.materials.append(material)
    n = Nodes(material)
    coords = n.new("ShaderNodeTexCoord").outputs["Object"]

    swirl = n.noise(coords, 1.6, 2.0, age * 1.3)
    offset = n.new("ShaderNodeVectorMath", operation="SCALE")
    centred = n.new("ShaderNodeVectorMath", operation="SUBTRACT")
    n.link(swirl.outputs["Color"], centred.inputs[0])
    centred.inputs[1].default_value = (0.5, 0.5, 0.5)
    n.link(centred.outputs[0], offset.inputs[0])
    offset.inputs["Scale"].default_value = 1.15
    warped = n.new("ShaderNodeVectorMath", operation="ADD")
    n.link(coords, warped.inputs[0])
    n.link(offset.outputs[0], warped.inputs[1])

    length = n.new("ShaderNodeVectorMath", operation="LENGTH")
    n.link(warped.outputs[0], length.inputs[0])
    radius = 0.42 + 0.4 * math.sqrt(age)
    ball = n.math("MAXIMUM", n.math("SUBTRACT", 1.0, n.math("DIVIDE", length.outputs["Value"], radius)), 0.0)
    detail = n.noise(warped.outputs[0], 3.4, 6.0, age * 2.0 + 7.0).outputs["Fac"]
    lumps = n.math("MAXIMUM", n.math("SUBTRACT", detail, 0.42 + 0.1 * age), 0.0)
    # Squared falloff: thick in the middle, wisps at the rim.
    soft = n.math("POWER", ball, 1.4)
    density = n.math("MULTIPLY", n.math("MULTIPLY", soft, lumps), 90.0 * (1.0 - 0.7 * age))

    volume = n.new("ShaderNodeVolumePrincipled")
    volume.inputs["Color"].default_value = (0.82, 0.82, 0.84, 1.0)
    volume.inputs["Anisotropy"].default_value = 0.2
    n.link(density, volume.inputs["Density"])
    output = n.new("ShaderNodeOutputMaterial")
    n.link(volume.outputs[0], output.inputs["Volume"])

    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 5.0
    light = bpy.data.objects.new("sun", sun)
    light.rotation_euler = (math.radians(35.0), math.radians(-35.0), 0.0)
    scene.collection.objects.link(light)
    world = bpy.data.worlds.new("world")
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.55, 0.57, 0.62, 1.0)
    background.inputs["Strength"].default_value = 0.7
    return scene


def flame_frame(index):
    """Exhaust flame pointing up: white hot at the pipe, blue, ragged tip."""
    scene = fresh_scene(96, 256, 32, 2.0)
    # Pure emission has no coverage: render on black and blend additively.
    scene.render.film_transparent = False
    obj = cube(scene, (0.75, 0.75, 2.0))
    material = bpy.data.materials.new("flame")
    obj.data.materials.append(material)
    n = Nodes(material)
    coords = n.new("ShaderNodeTexCoord").outputs["Object"]
    split = n.new("ShaderNodeSeparateXYZ")
    n.link(coords, split.inputs[0])
    # 0 at the pipe (bottom), 1 at the tip.
    along = n.math("MULTIPLY", n.math("ADD", split.outputs["Z"], 1.0), 0.5)
    stretch = n.new("ShaderNodeMapping")
    stretch.inputs["Scale"].default_value = (2.2, 2.2, 0.8)
    stretch.inputs["Location"].default_value = (0.0, 0.0, -index * 0.37)
    n.link(coords, stretch.inputs["Vector"])
    turbulence = n.noise(stretch.outputs[0], 2.0, 4.0, index * 0.9).outputs["Fac"]

    radial = n.math("SQRT", n.math("ADD", n.math("POWER", split.outputs["X"], 2.0),
                                   n.math("POWER", split.outputs["Y"], 2.0)))
    # Wide just behind the nozzle, then tapering to the tip.
    width = n.math("MULTIPLY", n.math("SUBTRACT", 1.0, n.math("POWER", along, 1.6)), 0.27)
    width = n.math("MULTIPLY", width, n.math("ADD", turbulence, 0.45))
    body = n.math("MAXIMUM", n.math("SUBTRACT", 1.0, n.math("DIVIDE", radial, n.math("MAXIMUM", width, 0.001))), 0.0)
    body = n.math("MULTIPLY", body, n.math("MAXIMUM", n.math("SUBTRACT", turbulence, 0.18 * 1.0), 0.0))
    heat = n.math("MULTIPLY", body, n.math("SUBTRACT", 1.25, along))

    ramp = n.new("ShaderNodeValToRGB")
    elements = ramp.color_ramp.elements
    elements[0].position = 0.0
    elements[0].color = (0.02, 0.05, 0.5, 1.0)
    elements[1].position = 0.75
    elements[1].color = (0.95, 0.97, 1.0, 1.0)
    middle = elements.new(0.3)
    middle.color = (0.04, 0.3, 1.0, 1.0)
    n.link(n.math("MULTIPLY", heat, 1.6), ramp.inputs["Fac"])
    emission = n.new("ShaderNodeEmission")
    n.link(ramp.outputs["Color"], emission.inputs["Color"])
    n.link(n.math("MULTIPLY", body, 38.0), emission.inputs["Strength"])
    output = n.new("ShaderNodeOutputMaterial")
    n.link(emission.outputs[0], output.inputs["Volume"])
    return scene


def render(scene, path):
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    return Image.open(path).convert("RGBA")


def sheet(frames, columns, name):
    width, height = frames[0].size
    rows = math.ceil(len(frames) / columns)
    atlas = Image.new("RGBA", (width * columns, height * rows))
    for i, frame in enumerate(frames):
        atlas.paste(frame, ((i % columns) * width, (i // columns) * height))
    OUT.mkdir(parents=True, exist_ok=True)
    atlas.save(OUT / name, optimize=True)
    print("wrote", OUT / name, atlas.size)


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    with tempfile.TemporaryDirectory() as temp:
        if what in ("smoke", "all"):
            frames = [render(smoke_frame(i / 63.0), Path(temp) / f"s{i}.png") for i in range(64)]
            sheet(frames, 8, "smoke.png")
        if what in ("flame", "all"):
            frames = []
            for i in range(16):
                frame = render(flame_frame(i), Path(temp) / f"f{i}.png")
                frames.append(frame)
            sheet(frames, 8, "nitro_flame.png")


main()
