"""Hero image (PNG) and contact sheet (JPG) per car, both at most 300 KB."""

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


def make(car_id, out, tmp):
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
