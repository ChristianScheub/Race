#!/usr/bin/env python3
"""Shrinks the impostor renders to the atlas size and fills the gaps between the leaves.
Usage: finish.py <raw dir> <out dir>"""
import os
import sys

import numpy as np
from PIL import Image

from leaves import bleed


def main(raw, out):
    albedo = np.array(Image.open(os.path.join(raw, "impostor_albedo_raw.png")).convert("RGBA"))
    normal = np.array(Image.open(os.path.join(raw, "impostor_normal_raw.png")).convert("RGBA"))
    albedo[albedo[..., 3] < 128] = 0
    rows = albedo.shape[0] // 512
    # the atlas is square with eight rows
    for name, picture, size in (("impostor_albedo.png", albedo, 2048), ("impostor_normal.png", normal, 1024)):
        filled = bleed(picture)
        cell = size // 8
        atlas = Image.new("RGBA", (size, size))
        for row in range(rows):
            for k in range(8):
                part = Image.fromarray(filled[row * 512:(row + 1) * 512, k * 512:(k + 1) * 512], "RGBA")
                alpha = part.getchannel("A").resize((cell, cell), Image.BOX)
                small = part.convert("RGB").resize((cell, cell), Image.BOX)
                small.putalpha(alpha)
                atlas.paste(small, (k * cell, row * cell))
        if name.endswith("normal.png"):
            atlas = atlas.convert("RGB")
        atlas.save(os.path.join(out, name), optimize=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
