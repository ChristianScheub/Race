#!/usr/bin/env python3
"""Puts pictures side by side, two per row, at 800 x 450 each (1600 px wide, the preview limit).
Usage: sheet.py <out.jpg> <picture>...
For before/after, pass them in pairs: before0 after0 before1 after1 ..."""
import sys

from PIL import Image


def main(out, paths):
    sheet = Image.new("RGB", (1600, 450 * ((len(paths) + 1) // 2)))
    for i, path in enumerate(paths):
        sheet.paste(Image.open(path).convert("RGB").resize((800, 450), Image.LANCZOS), ((i % 2) * 800, (i // 2) * 450))
    sheet.save(out, quality=86)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
