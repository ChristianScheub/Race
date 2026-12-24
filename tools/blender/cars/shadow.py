"""Bakes the soft contact shadow under a car into a transparent PNG.

The game lays it as a quad of SIZE metres (x, z) just above the road, centred on
the car origin, image top towards the nose.
"""

import bpy
import numpy as np

SIZE = (3.2, 6.0)
PIXELS = (256, 480)


def bake(path, samples=96):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    if scene.world is None:
        scene.world = bpy.data.worlds.new("bake")
    scene.world.light_settings.distance = 0.9

    w, l = SIZE[0] / 2, SIZE[1] / 2
    mesh = bpy.data.meshes.new("shadow")
    mesh.from_pydata([(-w, -l, 0.0), (w, -l, 0.0), (w, l, 0.0), (-w, l, 0.0)], [], [(0, 1, 2, 3)])
    uv = mesh.uv_layers.new(name="shadow")
    for loop, co in zip(uv.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop.uv = co
    image = bpy.data.images.new("shadow_ao", *PIXELS)
    mat = bpy.data.materials.new("shadow")
    mat.use_nodes = True
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = image
    mat.node_tree.nodes.active = node
    mesh.materials.append(mat)
    plane = bpy.data.objects.new("shadow", mesh)
    scene.collection.objects.link(plane)
    for o in scene.objects:
        o.select_set(o == plane)
    bpy.context.view_layer.objects.active = plane
    bpy.ops.object.bake(type="AO", margin=2)

    data = np.array(image.pixels[:]).reshape(PIXELS[1], PIXELS[0], 4)
    alpha = np.clip((1.0 - data[:, :, 0]) * 1.1, 0.0, 0.92)
    bpy.data.objects.remove(plane)

    from PIL import Image, ImageFilter
    out = Image.fromarray(np.uint8(alpha[::-1] * 255), "L").filter(ImageFilter.GaussianBlur(2))
    rgba = Image.new("RGBA", out.size, (0, 0, 0, 0))
    rgba.putalpha(out)
    rgba.save(path, optimize=True)
