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
## the near forest edge of the photo (share of the turned panorama). Seen from the road it was a
## black wall with giant trees, so it is pushed back: FAR times smaller, repeated mirrored.
FOREST = (0.02, 0.80)
FAR = 2.6


def load(path):
    image = bpy.data.images.load(path)
    w, h = image.size
    pixels = np.empty(w * h * 4, np.float32)
    image.pixels.foreach_get(pixels)
    bpy.data.images.remove(image)
    return pixels.reshape(h, w, 4)[::-1, :, :3]


def push_back(pano):
    """Shrinks the forest edge above the horizon of an equirectangular panorama and hazes it."""
    h, w = pano.shape[:2]
    top = h // 2
    lat = (top - 0.5 - np.arange(top)) / h * 180.0
    f = (np.arange(w) + 0.5) / w
    lo, hi = FOREST
    weight = np.clip(np.minimum(f - (lo - 0.02), (hi + 0.02) - f) / 0.02, 0, 1)
    k = 1.0 + (FAR - 1.0) * weight
    u = np.clip((f - lo) / (hi - lo), 0, 1)
    out = np.zeros((top, w, 3), np.float32)
    for dx, dy in ((0.25, 0.25), (0.75, 0.25), (0.25, 0.75), (0.75, 0.75)):
        t = np.clip(u + (dx - 0.5) / w / (hi - lo), 0, 1) * 3.0
        folded = np.where(t < 1.0, t, np.where(t < 2.0, 2.0 - t, t - 2.0))
        src = np.where((f > lo) & (f < hi), lo + (hi - lo) * folded, f)
        x = np.minimum((src * w).astype(int), w - 1)
        high = np.minimum(lat[:, None] + (0.5 - dy) * 180.0 / h, 89.0) * k[None, :]
        y = np.clip((top - np.minimum(high, 89.0) / 180.0 * h).astype(int), 0, h - 1)
        out += pano[y, x[None, :]]
    out *= 0.25
    # only the trees move; the sky stays, and where the near trees stood it is filled with the
    # clear sky of the same height beside the forest
    orig = pano[:top]
    clear = orig[:, int(0.86 * w):int(0.97 * w)]
    sky = np.median(clear, axis=1)
    low = int(np.argmin(np.abs(lat - 13.0)))  # below this the reference holds the mountain
    sky[low:] = sky[low]
    base = np.maximum(orig, sky[:, None, :])  # everything darker than the clear sky is gone
    # the new sky behind the forest: beside the sun its mirror image (one glow, no silhouettes
    # left), further round the clear sky folded back and forth
    axis = 0.735
    ping = np.abs((f - 0.86) % 0.26 - 0.13) + 0.86
    near = base[:, (np.clip(2.0 * axis - f, 0, 1) * (w - 1)).astype(int)]
    away = base[:, (ping * (w - 1)).astype(int)]
    blend = np.clip((f - 0.5) / 0.1, 0, 1)[None, :, None]
    new = np.where((f < axis)[None, :, None], away + (near - away) * blend, base)
    m = weight[None, :] * np.clip((45.0 - lat) / 12.0, 0, 1)[:, None]
    clean = orig + (new - orig) * m[..., None]
    lum = out @ [0.2126, 0.7152, 0.0722]
    tree = np.clip((0.2 - lum) / 0.1, 0, 1) * weight[None, :] * (lat < 14.0)[:, None]
    # shadows lifted and a little distance haze
    haze = np.array([0.20, 0.25, 0.30], np.float32)
    far = out * 1.25 + (haze - out * 1.25) * 0.28
    out = (clean * (1.0 - tree[..., None]) + far * tree[..., None]).astype(np.float32)
    pano = pano.copy()
    pano[:top] = out
    return pano


def main(source, track):
    small = load(os.path.join(source, "sky_alpine_pass.hdr"))
    h, w = small.shape[:2]
    lum = small @ [0.2126, 0.7152, 0.0722]
    y, x = np.unravel_index(np.argmax(lum), lum.shape)
    turn = ((np.arctan2(SUN[0], -SUN[1]) / (2 * np.pi)) - x / w) % 1.0
    small = push_back(np.roll(small, int(turn * w), axis=1))
    out = bpy.data.images.new("sky", w, h, alpha=True, float_buffer=True)
    out.pixels.foreach_set(np.dstack([small, np.ones((h, w))])[::-1].astype(np.float32).ravel())
    out.filepath_raw = os.path.join(track, "sky.hdr")
    out.file_format = "HDR"
    out.save()

    big = load(os.path.join(source, "backdrop_8k.hdr"))
    h, w = big.shape[:2]
    big = push_back(np.roll(big, int(turn * w), axis=1))
    band = big[int((90 - LAT_MAX) / 180 * h):int((90 - LAT_MIN) / 180 * h)].copy()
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
