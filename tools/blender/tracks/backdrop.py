"""The alpine sky and everything far away: one photo of a real place ("lilienstein", Poly Haven,
CC0) with a meadow, a forest edge and a rock on the horizon under an afternoon sky.

python backdrop.py <source dir> <track dir>

Writes sky.hdr (2k, dome and ambient light) and two sharp pictures of the band around the horizon
from the 8k photo, both turned the same way. Prints the direction of the sun for environment.py.
"""
import os
import sys

import bpy
import numpy as np
from PIL import Image

## horizontal direction towards the sun (x, z), Godot coordinates: low behind on the left
SUN = (-0.8, 0.53)
LAT_MIN, LAT_MAX = -28.0, 32.0


def load(path):
    image = bpy.data.images.load(path)
    w, h = image.size
    pixels = np.empty(w * h * 4, np.float32)
    image.pixels.foreach_get(pixels)
    bpy.data.images.remove(image)
    return pixels.reshape(h, w, 4)[::-1, :, :3]


def main(source, track):
    small = load(os.path.join(source, "sky_alpine_pass.hdr"))
    h, w = small.shape[:2]
    lum = small @ [0.2126, 0.7152, 0.0722]
    y, x = np.unravel_index(np.argmax(lum), lum.shape)
    turn = ((np.arctan2(SUN[0], -SUN[1]) / (2 * np.pi)) - x / w) % 1.0
    small = np.roll(small, int(turn * w), axis=1)
    out = bpy.data.images.new("sky", w, h, alpha=True, float_buffer=True)
    out.pixels.foreach_set(np.dstack([small, np.ones((h, w))])[::-1].astype(np.float32).ravel())
    out.filepath_raw = os.path.join(track, "sky.hdr")
    out.file_format = "HDR"
    out.save()

    big = load(os.path.join(source, "backdrop_8k.hdr"))
    h, w = big.shape[:2]
    band = np.roll(big[int((90 - LAT_MAX) / 180 * h):int((90 - LAT_MIN) / 180 * h)], int(turn * w), axis=1)
    del big
    # half the linear values, sRGB encoded: the shader doubles them again
    c = np.clip(band * 0.5, 0, 1)
    c = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 0.0031308) ** (1 / 2.4) - 0.055)
    lat = np.linspace(LAT_MAX, LAT_MIN, band.shape[0])
    alpha = np.clip(np.minimum((LAT_MAX - lat) / 8.0, (lat - LAT_MIN) / 6.0), 0, 1)
    rgba = np.dstack([c, np.repeat(alpha[:, None], w, 1)])
    rgba = (rgba * 255 + 0.5).astype(np.uint8)
    for k, name in enumerate(("mountains_a", "mountains_b")):
        half = Image.fromarray(rgba[:, k * w // 2:(k + 1) * w // 2])
        half.save(os.path.join(track, "tex", name + ".webp"), quality=90, method=4)

    elevation = np.radians(90 - y / small.shape[0] * 180)
    flat = np.array(SUN) / np.hypot(*SUN) * np.cos(elevation)
    print("sun", [round(float(flat[0]), 3), round(float(np.sin(elevation)), 3), round(float(flat[1]), 3)])


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]))
