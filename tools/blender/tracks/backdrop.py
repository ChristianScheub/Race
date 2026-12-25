"""The alpine sky: an evening cloud sky ("table_mountain_1_puresky") with the mountains of the photo
"alps_field" in front of its horizon (both Poly Haven, CC0).

python backdrop.py <source dir> <track dir>

Writes sky.hdr (2k, the clouds, turned so the sun stands behind on the left of the start) and two
sharp pictures of the mountain band from the 8k photo, with its own blue sky cut away.
"""
import os
import sys

import bpy
import numpy as np
from PIL import Image

## the mountain photo is turned by this share of a full circle: forests ahead
TURN = 0.05
LAT_MIN, LAT_MAX = -4.0, 30.0
## highest mountain to keep, degrees; everything above is the cloud sky
CREST = 24.0
## horizontal direction towards the sun (x, z), Godot coordinates; environment.py lights from there
SUN = (-0.8, 0.53)


def load(path):
    image = bpy.data.images.load(path)
    w, h = image.size
    pixels = np.empty(w * h * 4, np.float32)
    image.pixels.foreach_get(pixels)
    bpy.data.images.remove(image)
    return pixels.reshape(h, w, 4)[::-1]


def lum_of(a):
    return a[:, :, 0] * 0.2126 + a[:, :, 1] * 0.7152 + a[:, :, 2] * 0.0722


def main(source, track):
    clouds = load(os.path.join(source, "sky_alpine_pass.hdr"))[:, :, :3]
    lum = clouds @ [0.2126, 0.7152, 0.0722]
    column = np.unravel_index(np.argmax(lum), lum.shape)[1] / lum.shape[1]
    wanted = (np.arctan2(SUN[0], -SUN[1]) / (2 * np.pi)) % 1.0
    clouds = np.roll(clouds, int((wanted - column) * clouds.shape[1]), axis=1)
    h, w = clouds.shape[:2]
    out = bpy.data.images.new("sky", w, h, alpha=True, float_buffer=True)
    out.pixels.foreach_set(np.dstack([clouds, np.ones((h, w))])[::-1].astype(np.float32).ravel())
    out.filepath_raw = os.path.join(track, "sky.hdr")
    out.file_format = "HDR"
    out.save()

    big = load(os.path.join(source, "alps_8k.hdr"))
    h, w = big.shape[:2]
    top, bottom = int((90 - LAT_MAX) / 180 * h), int((90 - LAT_MIN) / 180 * h)
    band = np.roll(big[top:bottom, :, :3], int(TURN * w), axis=1)
    del big
    lat = np.linspace(LAT_MAX, LAT_MIN, band.shape[0])
    # skyline, column by column: the first solid run from the top (dark forest or warm, dull rock);
    # clouds and haze of the photo are too bright for that and fall away with its sky
    r, bl, light = band[:, :, 0], band[:, :, 2], lum_of(band)
    solid = ((light < 0.15) | ((bl < r * 1.06) & (light < 0.3))) & (lat[:, None] < CREST)
    run = 8
    count = np.cumsum(np.vstack([np.zeros((1, band.shape[1])), solid]), 0)
    full = (count[run:] - count[:-run]) >= run - 1
    skyline = np.where(full.any(0), np.argmax(full, 0), band.shape[0]).astype(float)
    wide = np.stack([np.roll(skyline, k) for k in range(-6, 7)])
    skyline = np.median(wide, 0)
    alpha = np.clip(np.arange(band.shape[0])[:, None] - skyline[None, :] + 1.0, 0, 1)
    # warm evening light on the noon photo; stored at half brightness, the shader doubles it again
    c = np.clip(band * np.array([0.42, 0.38, 0.34]), 0, 1)
    c = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 0.0031308) ** (1 / 2.4) - 0.055)
    rgba = np.dstack([c, alpha])
    rgba = (rgba * 255 + 0.5).astype(np.uint8)
    for k, name in enumerate(("mountains_a", "mountains_b")):
        half = Image.fromarray(rgba[:, k * w // 2:(k + 1) * w // 2])
        half.save(os.path.join(track, "tex", name + ".webp"), quality=90, method=6)


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]))
