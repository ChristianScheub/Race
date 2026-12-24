"""Hero image (PNG) and contact sheet (JPG) per car, both at most 300 KB."""

import bpy
from PIL import Image, ImageDraw

import render
import sources
import textures

LIMIT = 300_000


def save_jpg(img, path):
    for quality in (90, 85, 80, 74, 68, 60):
        img.save(path, "JPEG", quality=quality, optimize=True, progressive=True)
        if path.stat().st_size <= LIMIT:
            return
    raise RuntimeError("%s is larger than %d bytes" % (path, LIMIT))


def save_png(img, path):
    for colors in (256, 192, 128, 96):
        img.quantize(colors, method=Image.Quantize.MEDIANCUT,
                     dither=Image.Dither.FLOYDSTEINBERG).save(path, optimize=True)
        if path.stat().st_size <= LIMIT:
            return
    raise RuntimeError("%s is larger than %d bytes" % (path, LIMIT))


def make(car_id, out, tmp, colour_sheet=False):
    """Contact sheet: front 3/4, rear 3/4, side, rear, wheel, front."""
    out.mkdir(parents=True, exist_ok=True)
    cam = render.setup(sources.fetch("quarry_01_2k.hdr"), samples=48)
    cells = {}
    for name in ("front34", "rear34", "side", "rear", "wheel", "front"):
        render.shoot(cam, name, tmp / (name + ".png"), 960, 540)
        cells[name] = Image.open(tmp / (name + ".png")).convert("RGB")
    sheet = Image.new("RGB", (1920, 1620))
    for i, (name, img) in enumerate(cells.items()):
        sheet.paste(img, ((i % 2) * 960, (i // 2) * 540))
    ImageDraw.Draw(sheet).text((20, 1590), "Cycles render, photo HDRI (Poly Haven, CC0)",
                               font=textures.font(18), fill=(235, 235, 235))
    save_jpg(sheet, out / (car_id + "_sheet.jpg"))
    save_png(cells["front34"].resize((800, 450), Image.LANCZOS), out / (car_id + ".png"))
    if colour_sheet:
        colours(car_id, cam, out, tmp)


def colours(car_id, cam, out, tmp):
    """The same car in black, white and blue paint."""
    paint = bpy.data.materials["paint"].node_tree.nodes["Principled BSDF"].inputs["Base Color"]
    original = tuple(paint.default_value)
    sheet = Image.new("RGB", (1920, 1620))
    for row, colour in enumerate(((0.005, 0.005, 0.006, 1), (0.8, 0.81, 0.83, 1),
                                  (0.007, 0.09, 0.57, 1))):
        paint.default_value = colour
        for column, view in enumerate(("front34", "rear34")):
            path = tmp / ("%d_%s.png" % (row, view))
            render.shoot(cam, view, path, 960, 540)
            sheet.paste(Image.open(path).convert("RGB"), (column * 960, row * 540))
    paint.default_value = original
    save_jpg(sheet, out / (car_id + "_colors.jpg"))


def godot_sheet(prefix, out_path, label):
    """Combine the three Godot screenshots of one renderer (1920 px wide)."""
    front, chase, close = (Image.open("%s_%s.png" % (prefix, v)).convert("RGB")
                           for v in ("front", "chase", "close"))
    sheet = Image.new("RGB", (1920, 1620))
    sheet.paste(chase, (0, 0))
    sheet.paste(front.resize((960, 540), Image.LANCZOS), (0, 1080))
    sheet.paste(close.resize((960, 540), Image.LANCZOS), (960, 1080))
    ImageDraw.Draw(sheet).text((16, 1052), label, font=textures.font(18), fill=(255, 255, 255))
    save_jpg(sheet, out_path)


def silhouette(path, scale=170):
    """Black side outline of the car in the scene, same scale for every car."""
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "FLAT"
    scene.display.shading.color_type = "SINGLE"
    scene.display.shading.single_color = (0.0, 0.0, 0.0)
    scene.render.film_transparent = True
    for o in scene.objects:
        o.hide_render = o.type == "MESH" and not (o.name == "Body" or o.name.startswith("Wheel_"))
    camera = bpy.data.cameras.new("outline")
    camera.type = "ORTHO"
    camera.ortho_scale = 960 / scale
    ob = bpy.data.objects.new("outline", camera)
    scene.collection.objects.link(ob)
    ob.location = (20.0, 0.0, 0.8)
    ob.rotation_euler = (1.5707963, 0.0, 1.5707963)
    scene.camera = ob
    scene.render.resolution_x, scene.render.resolution_y = 960, 300
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def silhouette_sheet(paths, out_path):
    """All outlines, two columns, on white with their names."""
    sheet = Image.new("RGB", (1920, 300 * ((len(paths) + 1) // 2)), "white")
    for i, (name, path) in enumerate(paths):
        outline = Image.open(path).convert("RGBA")
        x, y = (i % 2) * 960, (i // 2) * 300
        sheet.paste(outline, (x, y), outline)
        ImageDraw.Draw(sheet).text((x + 20, y + 12), name, font=textures.font(26), fill=(0, 0, 0))
    sheet.save(out_path, optimize=True)
