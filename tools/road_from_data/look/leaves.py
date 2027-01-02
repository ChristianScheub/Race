#!/usr/bin/env python3
"""Composes the foliage atlas of the look kit from scanned leaves (Poly Haven, CC0).

Each cell is one cluster of leaves on twigs (or a grass clump) with albedo, alpha and normal.
Usage: leaves.py <download cache> <out dir>
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import ConvexHull

from ph import texture

CELL = 512
WORK = 1024


def sprites(cache, asset, alpha_key, diff_key, picks, tip_up=True):
    """Leaf pictures cut out of a scanned atlas: connected parts of its alpha, largest first."""
    colour = np.array(Image.open(texture(cache, asset, diff_key)).convert("RGB"))
    alpha = np.array(Image.open(texture(cache, asset, alpha_key)).convert("L")
                     .resize(colour.shape[1::-1]))
    labels, _ = ndimage.label(alpha > 100)
    parts = []
    for index, where in enumerate(ndimage.find_objects(labels)):
        area = (labels[where] == index + 1).sum()
        if area > 2500:
            parts.append((area, index + 1, where))
    parts.sort(key=lambda p: -p[0])
    result = []
    for pick in picks:
        _, index, where = parts[pick]
        own = labels[where] == index
        rgba = np.dstack([colour[where], np.where(own, alpha[where], 0)]).astype(np.uint8)
        result.append(Image.fromarray(rgba, "RGBA"))
    return result


def tone(image, target, keep=0.65):
    """Moves the mean colour of the opaque pixels to `target` (sRGB), keeping most variation."""
    a = np.array(image).astype(np.float32)
    mask = a[..., 3] > 128
    mean = a[..., :3][mask].mean(0)
    lum = a[..., :3] @ [0.3, 0.6, 0.1]
    mean_lum = lum[mask].mean()
    flat = np.array(target, np.float32) * (lum / mean_lum)[..., None]
    scaled = a[..., :3] * (np.array(target) / mean)
    a[..., :3] = np.clip(scaled * keep + flat * (1 - keep), 0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA")


class Card:
    """A WORK x WORK picture painted back to front, with a matching normal picture."""

    def __init__(self):
        self.colour = Image.new("RGBA", (WORK, WORK), (0, 0, 0, 0))
        self.normal = Image.new("RGB", (WORK, WORK), (128, 128, 255))

    def stamp(self, sprite, x, y, length, angle, normal, shade, squash=1.0, anchor_base=True):
        """Draws `sprite` (pointing up) with its stalk at (x, y), turned by `angle` radians
        (0 = up, clockwise), `length` pixels long."""
        w, h = sprite.size
        f = length / h
        s = sprite.resize((max(1, int(w * f * squash)), max(1, int(h * f))), Image.LANCZOS)
        if shade != 1.0:
            a = np.array(s).astype(np.float32)
            a[..., :3] = np.clip(a[..., :3] * shade, 0, 255)
            s = Image.fromarray(a.astype(np.uint8), "RGBA")
        if anchor_base:
            tall = Image.new("RGBA", (s.width, s.height * 2), (0, 0, 0, 0))
            tall.paste(s, (0, 0))
            s = tall
        s = s.rotate(-np.degrees(angle), Image.BICUBIC, expand=True)
        at = (int(x - s.width / 2), int(y - s.height / 2))
        self.colour.alpha_composite(s, dest=(max(at[0], 0), max(at[1], 0)),
                                    source=(max(-at[0], 0), max(-at[1], 0)))
        n = np.array(normal, np.float32)
        n /= np.linalg.norm(n)
        value = tuple(int(v) for v in np.clip(n * 127.5 + 127.5, 0, 255))
        self.normal.paste(Image.new("RGB", s.size, value), at, s.getchannel("A"))

    def twig(self, points, width, colour=(74, 58, 44)):
        draw = ImageDraw.Draw(self.colour)
        for a, b, k in zip(points[:-1], points[1:], range(len(points))):
            draw.line([a, b], fill=colour + (255,), width=max(2, int(width * (1 - k / len(points)))))


def twigs(card, rng, count, reach, droop=0.0):
    """Branching twigs from the lower middle of the card; returns points with directions."""
    spots = []
    root = np.array([WORK * 0.5, WORK * 0.78])
    for k in range(count):
        angle = (k / max(count - 1, 1) - 0.5) * 3.6 + rng.uniform(-0.25, 0.25)
        p = root + [0, rng.uniform(-WORK * 0.28, 0)]
        points = [tuple(p)]
        length = reach * rng.uniform(0.7, 1.1) / 6
        for step in range(6):
            angle += rng.uniform(-0.22, 0.22)
            p = p + length * np.array([np.sin(angle), -np.cos(angle) + droop * step / 6])
            points.append(tuple(p))
            spots.append((p.copy(), angle))
        card.twig(points, 9)
    return spots


def cluster(rng, leaves, count, size, reach=430, droop=0.0, spread=1.25, blossom=0.0):
    card = Card()
    spots = twigs(card, rng, 9, reach, droop)
    centre = np.array([WORK * 0.5, WORK * 0.5])
    depths = np.sort(rng.uniform(0, 1, count))
    for depth in depths:  # far leaves first
        p, angle = spots[rng.integers(len(spots))]
        p = p + rng.normal(0, size * 0.55, 2)
        off = (p - centre) / (WORK * 0.5)
        if np.linalg.norm(off) > 0.86:
            p = centre + off / np.linalg.norm(off) * 0.86 * WORK * 0.5
            off = (p - centre) / (WORK * 0.5)
        turn = angle + rng.uniform(-spread, spread)
        if droop:
            turn = turn * 0.4 + np.pi * rng.uniform(0.7, 1.3) * 0.6
        normal = [off[0] * 0.7 + rng.normal(0, 0.35), -off[1] * 0.7 + rng.normal(0.2, 0.35), 0.75]
        card.stamp(leaves[rng.integers(len(leaves))], p[0], p[1], size * rng.uniform(0.75, 1.2),
                   turn, normal, 0.55 + 0.5 * depth + rng.uniform(-0.07, 0.07),
                   rng.uniform(0.55, 1.0))
    if blossom:
        draw = ImageDraw.Draw(card.colour)
        for _ in range(int(blossom)):
            c = centre + rng.normal(0, WORK * 0.17, 2)
            for _ in range(60):
                q = c + rng.normal(0, 17, 2)
                v = int(rng.uniform(190, 235))
                draw.ellipse([*(q - 5), *(q + 5)], fill=(v, v, int(v * 0.9), 255))
    return card


def bough(rng, sprigs):
    """A conifer branch seen from above: a spine with sprigs to both sides."""
    card = Card()
    spine = [(WORK * 0.5 + rng.uniform(-14, 14), WORK * 0.97 - k * WORK * 0.15) for k in range(7)]
    card.twig(spine, 20, (62, 47, 38))
    stamps = []
    for k in range(90):
        t = rng.uniform(0.02, 1.0)
        i = min(int(t * 6), 5)
        p = np.array(spine[i]) + (np.array(spine[i + 1]) - spine[i]) * (t * 6 - i)
        side = rng.choice([-1, 1])
        length = (1.08 - t) * 400 + 110
        stamps.append((rng.uniform(0, 1), p, side * rng.uniform(0.7, 1.35), length))
    stamps.append((1.0, np.array(spine[-2]), 0.0, 260))
    for depth, p, angle, length in sorted(stamps, key=lambda s: s[0]):
        normal = [np.sin(angle) * 0.45 + rng.normal(0, 0.2), rng.normal(0.35, 0.2), 0.8]
        card.stamp(sprigs[rng.integers(len(sprigs))], p[0], p[1], length, angle + rng.normal(0, 0.15),
                   normal, 0.6 + 0.5 * depth)
    return card


def clump(rng, tufts, height, count, herbs=None, herb_count=0):
    """Grass seen from the side, standing on the bottom edge of the card."""
    card = Card()
    items = []
    for _ in range(count):
        items.append((rng.uniform(0, 1), tufts[rng.integers(len(tufts))],
                      rng.uniform(0.6, 1.0) * height))
    for _ in range(herb_count):
        items.append((rng.uniform(0.3, 1), herbs[rng.integers(len(herbs))], rng.uniform(0.18, 0.34) * WORK))
    for depth, sprite, tall in sorted(items, key=lambda s: s[0]):
        w = sprite.width * tall / sprite.height
        x = rng.uniform(min(w, WORK * 0.8) * 0.45, WORK - min(w, WORK * 0.8) * 0.45)
        s = sprite.resize((max(1, int(min(w, WORK * 0.8))), int(tall)), Image.LANCZOS)
        normal = [(x / WORK - 0.5) * 0.8 + rng.normal(0, 0.25), 0.55, 0.65]
        a = np.array(s).astype(np.float32)
        ramp = np.linspace(1.12, 0.45, a.shape[0])[:, None, None]  # dark towards the soil
        a[..., :3] = np.clip(a[..., :3] * ramp * (0.7 + 0.4 * depth), 0, 255)
        s = Image.fromarray(a.astype(np.uint8), "RGBA")
        at = (int(x - s.width / 2), int(WORK - s.height))
        card.colour.alpha_composite(s, dest=(max(at[0], 0), max(at[1], 0)),
                                    source=(max(-at[0], 0), max(-at[1], 0)))
        n = np.array(normal) / np.linalg.norm(normal)
        card.normal.paste(Image.new("RGB", s.size, tuple(int(v) for v in n * 127.5 + 127.5)), at, s.getchannel("A"))
    return card


def bleed(rgba):
    """Fills transparent pixels with the nearest leaf colour, so that mip maps get no halo."""
    solid = rgba[..., 3] > 96
    _, nearest = ndimage.distance_transform_edt(~solid, return_indices=True)
    out = rgba.copy()
    out[..., :3] = rgba[nearest[0], nearest[1], :3]
    return out


def outline(alpha, corners=6):
    """A small convex polygon around the opaque part of a cell (0..1), to save overdraw."""
    ys, xs = np.nonzero(alpha > 90)
    points = np.stack([xs, ys], 1)
    angles = np.arange(corners) * 2 * np.pi / corners + np.pi / corners
    normals = np.stack([np.cos(angles), np.sin(angles)], 1)
    reach = (points @ normals.T).max(0)
    polygon = []
    for k in range(corners):
        a = np.array([normals[k], normals[(k + 1) % corners]])
        p = np.linalg.solve(a, [reach[k], reach[(k + 1) % corners]])
        polygon.append([round(float(np.clip(v / alpha.shape[0], 0.002, 0.998)), 4) for v in p])
    return polygon


def main(cache, out):
    rng = np.random.default_rng(11)
    oval = sprites(cache, "island_tree_02", "leaves_alpha", "leaves_diff", range(8))
    broad = sprites(cache, "shrub_03", "Alpha", "Diffuse", [0, 1, 4, 5])
    serrate = sprites(cache, "shrub_01", "Alpha", "Diffuse", [2])
    frond = [s.rotate(90, Image.BICUBIC, expand=True)
             for s in sprites(cache, "jacaranda_tree", "leaves_alpha", "leaves_diff", [0, 1])]
    frond = [s.transpose(Image.ROTATE_180) for s in frond]
    sprig = sprites(cache, "fir_tree_01", "twig_alpha", "twig_diff", [1, 2, 3, 5])
    grass = sprites(cache, "grass_medium_01", "Alpha", "Diffuse", [1, 3, 4, 5])
    # the scans end in a strip of padded stalk bases: cut it off
    grass = [g.crop((0, 0, g.width, int(g.height * 0.86))) for g in grass]
    herb = sprites(cache, "nettle_plant", "Alpha", "Diffuse", [3, 4, 5])

    def toned(group, colour, spread=14):
        return [tone(s, np.array(colour) + rng.uniform(-spread, spread) * np.array([1.0, 0.7, 0.2]))
                for s in group]

    lime = toned(broad, (80, 98, 46))
    beech = toned(oval, (68, 88, 42))
    hazel = toned(serrate + broad[:2], (86, 104, 48))
    ash = toned(frond, (86, 104, 54), 8)
    willow = toned(oval, (94, 112, 66), 10)
    fir = toned(sprig, (52, 68, 45), 6)
    box = toned(oval, (62, 80, 38))
    blades = toned(grass, (92, 108, 48), 10)
    nettle = toned(herb, (76, 100, 44))

    cards = [
        cluster(rng, lime, 230, 112), cluster(rng, beech + lime[:1], 300, 105),
        cluster(rng, hazel, 210, 125), cluster(rng, hazel + lime, 250, 110),
        cluster(rng, ash, 75, 250, reach=250, spread=1.0), cluster(rng, ash, 60, 270, reach=230),
        cluster(rng, willow, 260, 120, droop=0.9), cluster(rng, willow, 320, 105, droop=0.5),
        bough(rng, fir), bough(rng, fir),
        cluster(rng, box, 620, 72, reach=470, spread=3.1), cluster(rng, hazel, 300, 90, blossom=13),
        clump(rng, blades, WORK * 0.62, 26), clump(rng, blades, WORK * 0.45, 34),
        clump(rng, blades, WORK * 0.52, 20, nettle, 22), clump(rng, blades, WORK * 0.95, 22),
    ]
    colour = Image.new("RGBA", (CELL * 4, CELL * 4))
    normal = Image.new("RGB", (CELL * 2, CELL * 2))
    polygons = []
    for i, card in enumerate(cards):
        a = np.array(card.colour.resize((CELL, CELL), Image.LANCZOS))
        a[:6, :, 3] = a[-2:, :, 3] = a[:, :6, 3] = a[:, -6:, 3] = 0
        polygons.append(outline(a[..., 3]))
        colour.paste(Image.fromarray(bleed(a), "RGBA"), ((i % 4) * CELL, (i // 4) * CELL))
        normal.paste(card.normal.resize((CELL // 2, CELL // 2), Image.LANCZOS),
                     ((i % 4) * CELL // 2, (i // 4) * CELL // 2))
    os.makedirs(out, exist_ok=True)
    colour.save(os.path.join(out, "foliage_albedo.png"), optimize=True)
    normal.save(os.path.join(out, "foliage_normal.png"), optimize=True)
    with open(os.path.join(out, "foliage.json"), "w") as f:
        json.dump({"polygons": polygons}, f)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
