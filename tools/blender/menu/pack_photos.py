"""The photo backgrounds of the game: an HDRI packed into a small JPG.

    python3 tools/blender/menu/pack_photos.py <hdri dir> [names]

Needs `pip install bpy pillow` and the 4k .hdr files (CC0, Poly Haven, see
docs/ASSET_QUELLEN.md). Light above 1 survives as v = (L / (1 + L)) ^ (1/2.2);
photo_sky.gdshader undoes that.
"""
import os
import sys

import bpy
import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
OUT = os.path.join(ROOT, "src", "ui", "studio", "photo")
# name in the game: photo
PHOTOS = {
    "garage": "empty_warehouse_01",
    "alpine_pass": "tief_etz",
    "desert_loop": "goegap_road",
    "harbor_night": "harbor_quay",  # our own, see render_harbor_photo.py
}
BRIGHTEST = 16.0


def pack(name, photo, hdri_dir):
    image = bpy.data.images.load(os.path.join(hdri_dir, photo + "_4k.hdr"))
    width, height = image.size
    pixels = np.empty(width * height * 4, np.float32)
    image.pixels.foreach_get(pixels)
    light = np.minimum(pixels.reshape(height, width, 4)[::-1, :, :3], BRIGHTEST)
    packed = (light / (1.0 + light)) ** (1.0 / 2.2)
    path = os.path.join(OUT, name + ".jpg")
    Image.fromarray((packed * 255.0 + 0.5).astype(np.uint8)).save(path, quality=90)
    print(name, width, height, os.path.getsize(path))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, photo in PHOTOS.items():
        if len(sys.argv) == 2 or name in sys.argv[2:]:
            pack(name, photo, sys.argv[1])
