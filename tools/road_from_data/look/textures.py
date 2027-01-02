#!/usr/bin/env python3
"""Builds the surface textures and the sky of the look kit from Poly Haven scans (all CC0).
Usage: textures.py <download cache> <out dir>"""
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

from ph import hdri, texture

# file name: Poly Haven sky. "sky" is the overcast variant, "sky_sunny" broken cloud with sun
SKIES = {"sky": "overcast_soil_puresky", "sky_sunny": "kloppenheim_03_puresky"}


def scan(cache, asset, key, size):
    image = Image.open(texture(cache, asset, key)).convert("RGB")
    return image.resize((size, size) if isinstance(size, int) else size, Image.LANCZOS)


def save(image, out, name):
    image.save(os.path.join(out, name), quality=90)


def linear(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def srgb(a):
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * np.maximum(a, 0) ** (1 / 2.4) - 0.055)


def detail(image, colour=0.5, flatten=0.0):
    """Makes a scan tintable: its linear mean becomes 0.5 grey, `colour` of its hue is kept.
    `flatten` removes large patches of light and dark that would show the repetition."""
    a = linear(np.asarray(image, np.float32) / 255)
    lum = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    if flatten:
        low = ndimage.gaussian_filter(lum, lum.shape[0] / 12, mode="wrap")
        a *= ((lum.mean() / np.maximum(low, 1e-4)) ** flatten)[..., None]
        lum = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    grey = np.repeat(lum[..., None], 3, 2)
    a = grey + (a - grey) * colour
    a *= 0.5 / a.reshape(-1, 3).mean(0) if colour < 0.2 else 0.5 / lum.mean()
    return Image.fromarray((srgb(np.clip(a, 0, 1)) * 255 + 0.5).astype(np.uint8))


def noise(size, cells, rng, octaves=4):
    """Tileable value noise 0..1."""
    total = np.zeros((size, size), np.float32)
    amplitude, sum_ = 1.0, 0.0
    for o in range(octaves):
        n = cells * 2 ** o
        grid = rng.random((n, n)).astype(np.float32)
        total += amplitude * ndimage.zoom(grid, size / n, order=3, mode="grid-wrap", grid_mode=True)
        sum_ += amplitude
        amplitude *= 0.55
    total /= sum_
    return np.clip((total - total.min()) / np.ptp(total), 0, 1)


def cracks(size, cells, rng, width):
    """Tileable network of thin lines: the borders of a warped Voronoi pattern."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    x = x + (noise(size, 8, rng, 5) - 0.5) * size * 0.09
    y = y + (noise(size, 8, rng, 5) - 0.5) * size * 0.09
    points = rng.random((cells, 2)) * size
    first = np.full((size, size), 1e9, np.float32)
    second = first.copy()
    for p in points:
        dx = np.abs((x - p[0] + size / 2) % size - size / 2)
        dy = np.abs((y - p[1] + size / 2) % size - size / 2)
        d = np.hypot(dx, dy)
        second = np.minimum(second, np.maximum(first, d))
        first = np.minimum(first, d)
    return np.clip(1.0 - (second - first) / width, 0, 1)


def road_masks(out):
    """One picture of wear for the road shader. R cracks, G patches and stains, B soft noise,
    A fine speckle."""
    rng = np.random.default_rng(3)
    size = 1024
    line = cracks(size, 38, rng, 3.0) * np.clip((noise(size, 5, rng) - 0.38) * 3.5, 0, 1)
    fine = cracks(size, 220, rng, 1.6) * np.clip((noise(size, 7, rng) - 0.6) * 5, 0, 1) * 0.6
    patches = noise(size, 7, rng, 6)
    soft = noise(size, 4, rng, 6)
    speckle = noise(size, 256, rng, 2)
    rgba = np.stack([np.maximum(line, fine), patches, soft, speckle], 2)
    Image.fromarray((rgba * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(out, "wear.png"), optimize=True)


def sky(cache, out, name, asset):
    """Upper half of the HDRI as an ordinary picture: sqrt(linear / 4), median sky = 0.5 linear."""
    a = read_hdr(hdri(cache, asset, "2k"))
    upper = a[: a.shape[0] // 2]
    upper = upper * (0.5 / np.median(upper @ np.array([0.2126, 0.7152, 0.0722], np.float32)))
    encoded = np.sqrt(np.clip(upper / 4.0, 0, 1))
    Image.fromarray((encoded * 255 + 0.5).astype(np.uint8)).save(os.path.join(out, name + ".jpg"), quality=92)


def read_hdr(path):
    """Radiance RGBE with run length coded scanlines."""
    with open(path, "rb") as f:
        while f.readline().strip():
            pass
        dims = f.readline().split()
        h, w = int(dims[1]), int(dims[3])
        data = np.frombuffer(f.read(), np.uint8)
    out = np.zeros((h, w, 4), np.uint8)
    pos = 0
    for y in range(h):
        pos += 4
        for c in range(4):
            x = 0
            while x < w:
                n = int(data[pos])
                pos += 1
                if n > 128:
                    out[y, x:x + n - 128, c] = data[pos]
                    pos += 1
                    x += n - 128
                else:
                    out[y, x:x + n, c] = data[pos:pos + n]
                    pos += n
                    x += n
    e = out[..., 3:].astype(np.int32)
    return np.where(e > 0, out[..., :3] * np.ldexp(1.0, e - 136), 0).astype(np.float32)


# name: (asset, albedo size, normal size, hue kept, flattening)
SURFACES = {
    "plaster": ("white_plaster_02", 1024, 1024, 0.0, 0.5),
    "stone": ("rustic_stone_wall_02", 512, 512, 0.7, 0.3),
    "brick": ("red_brick_03", 512, 512, 0.6, 0.3),
    "wood": ("weathered_brown_planks", 512, 512, 0.4, 0.3),
    "roof": ("clay_roof_tiles_02", 1024, 512, 0.06, 0.6),
    "concrete": ("concrete_wall_003", 512, 512, 0.5, 0.5),
    "paving": ("concrete_pavement", 512, 512, 0.6, 0.5),
    "gravel": ("gravel_floor_02", 512, 512, 0.6, 0.6),
    "grass": ("leafy_grass", 1024, 512, 1.0, 0.7),
    "soil": ("forrest_ground_01", 512, 512, 1.0, 0.6),
    "asphalt": ("asphalt_pit_lane", 2048, 2048, 0.15, 0.85),
}


def main(cache, out):
    os.makedirs(out, exist_ok=True)
    save(scan(cache, "bark_brown_02", "Diffuse", (512, 1024)), out, "bark_albedo.jpg")
    for name, (asset, size, normal, colour, flatten) in SURFACES.items():
        save(detail(scan(cache, asset, "Diffuse", size), colour, flatten), out, name + "_albedo.jpg")
        if name != "soil":  # the ground shader uses the grass normal for both
            save(scan(cache, asset, "nor_gl", normal), out, name + "_normal.jpg")
    road_masks(out)
    for name, asset in SKIES.items():
        sky(cache, out, name, asset)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
