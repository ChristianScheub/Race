"""The alpine sky: the photo "alps_field" (Poly Haven, CC0) instead of modelled far mountains.

python backdrop.py <source dir> <track dir>

Writes sky.hdr (2k, for the whole dome and the ambient light) and two sharp pictures of the band
with the mountains, cut from the 8k original so both show exactly the same sky.
"""
import os
import sys

import bpy
import numpy as np
from PIL import Image

## the photo is turned by this share of a full circle: sun behind on the left, forests ahead
TURN = 0.05
LAT_MIN, LAT_MAX, FADE_FROM = -4.0, 30.0, 23.0


def load(path):
    image = bpy.data.images.load(path)
    w, h = image.size
    pixels = np.empty(w * h * 4, np.float32)
    image.pixels.foreach_get(pixels)
    bpy.data.images.remove(image)
    return pixels.reshape(h, w, 4)[::-1]


def main(source, track):
    small = np.roll(load(os.path.join(source, "alps_2k.hdr")), int(TURN * 2048), axis=1)
    out = bpy.data.images.new("sky", 2048, 1024, alpha=True, float_buffer=True)
    out.pixels.foreach_set(small[::-1].astype(np.float32).ravel())
    out.filepath_raw = os.path.join(track, "sky.hdr")
    out.file_format = "HDR"
    out.save()

    big = load(os.path.join(source, "alps_8k.hdr"))
    h, w = big.shape[:2]
    top, bottom = int((90 - LAT_MAX) / 180 * h), int((90 - LAT_MIN) / 180 * h)
    band = np.roll(big[top:bottom, :, :3], int(TURN * w), axis=1)
    del big
    # half the linear values, sRGB encoded: the shader doubles them again
    c = np.clip(band * 0.5, 0, 1)
    c = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 0.0031308) ** (1 / 2.4) - 0.055)
    lat = np.linspace(LAT_MAX, LAT_MIN, band.shape[0])
    alpha = np.clip((LAT_MAX - lat) / (LAT_MAX - FADE_FROM), 0, 1)
    rgba = np.dstack([c, np.repeat(alpha[:, None], band.shape[1], 1)])
    rgba = (rgba * 255 + 0.5).astype(np.uint8)
    for k, name in enumerate(("mountains_a", "mountains_b")):
        half = Image.fromarray(rgba[:, k * w // 2:(k + 1) * w // 2])
        half.save(os.path.join(track, "tex", name + ".webp"), quality=90, method=6)

    # where the sun stands, for environment.py
    lum = small[:, :, :3] @ [0.2126, 0.7152, 0.0722]
    y, x = np.nonzero(lum > np.percentile(lum, 99.98))
    lon, pol, weight = x / 2048 * 2 * np.pi, y / 1024 * np.pi, lum[y, x]
    d = np.stack([np.sin(pol) * np.sin(lon), np.cos(pol), -np.sin(pol) * np.cos(lon)], 1)
    sun = (d * weight[:, None]).sum(0)
    print("sun", np.round(sun / np.linalg.norm(sun), 3).tolist())


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]))
