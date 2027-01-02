#!/usr/bin/env python3
"""Draws the road sign faces of the look kit (own drawings of standard German signs).
Atlas: 4 x 4 cells of 256. Row 0 round, row 1 triangle, row 2 rectangle, row 3 town signs.
Usage: signs.py <out dir>"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

S = 1024  # drawn large, then shrunk
FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../src/ui/fonts/BarlowCondensed-Bold.ttf")
RED, WHITE, BLACK, YELLOW, BLUE = (178, 22, 28), (232, 232, 228), (18, 18, 18), (244, 180, 0), (0, 82, 150)


def canvas():
    image = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    return image, ImageDraw.Draw(image)


def text(draw, at, value, size, fill=BLACK, anchor="mm"):
    draw.text(at, value, font=ImageFont.truetype(FONT, size), fill=fill, anchor=anchor)


def ring(draw):
    draw.ellipse([8, 8, S - 8, S - 8], fill=WHITE)
    draw.ellipse([28, 28, S - 28, S - 28], fill=RED)
    draw.ellipse([140, 140, S - 140, S - 140], fill=WHITE)


def speed(value):
    image, draw = canvas()
    ring(draw)
    text(draw, (S / 2, S / 2), value, 520)
    return image


def no_overtaking():
    image, draw = canvas()
    ring(draw)
    for x, colour in ((215, RED), (535, BLACK)):
        draw.rounded_rectangle([x, 500, x + 280, 620], 45, fill=colour)
        draw.rounded_rectangle([x + 55, 420, x + 225, 530], 45, fill=colour)
        for wheel in (x + 60, x + 220):
            draw.ellipse([wheel - 38, 585, wheel + 38, 660], fill=colour)
    return image


def warning(symbol):
    image, draw = canvas()
    top, low = (S / 2, 60), S - 120
    outer = [top, (S - 16, low + 20), (16, low + 20)]
    draw.polygon(outer, fill=WHITE)
    draw.line(outer + [top], fill=WHITE, width=40, joint="curve")
    draw.polygon([(S / 2, 110), (S - 78, low - 10), (78, low - 10)], fill=RED)
    draw.polygon([(S / 2, 270), (S - 215, low - 90), (215, low - 90)], fill=WHITE)
    symbol(draw)
    return image


def works(draw):
    draw.ellipse([500, 420, 570, 490], fill=BLACK)
    draw.line([(540, 500), (470, 620), (390, 760)], fill=BLACK, width=55)
    draw.line([(470, 620), (570, 690), (590, 780)], fill=BLACK, width=55)
    draw.line([(520, 540), (420, 570), (360, 690)], fill=BLACK, width=40)
    draw.polygon([(600, 790), (740, 790), (670, 690)], fill=BLACK)


def lights(draw):
    for y, colour in ((480, RED), (600, (225, 160, 0)), (720, (25, 130, 60))):
        draw.ellipse([S / 2 - 52, y - 52, S / 2 + 52, y + 52], fill=colour)


def bend(draw):
    draw.line([(450, 790), (450, 660), (580, 540), (580, 420)], fill=BLACK, width=70, joint="curve")
    draw.polygon([(520, 450), (640, 450), (580, 360)], fill=BLACK)


def children(draw):
    for x, y, h in ((430, 500, 1.0), (590, 570, 0.8)):
        draw.ellipse([x - 40 * h, y - 90 * h, x + 40 * h, y - 10 * h], fill=BLACK)
        draw.line([(x, y), (x, y + 150 * h), (x - 60 * h, y + 270 * h)], fill=BLACK, width=int(48 * h))
        draw.line([(x, y + 150 * h), (x + 60 * h, y + 270 * h)], fill=BLACK, width=int(48 * h))
        draw.line([(x - 80 * h, y + 110 * h), (x, y + 30), (x + 80 * h, y + 110 * h)], fill=BLACK, width=int(30 * h))


def plate(lines, fill, ink, arrow=0, height=0.62):
    image, draw = canvas()
    top, bottom = S * (1 - height) / 2, S * (1 + height) / 2
    draw.rounded_rectangle([12, top, S - 12, bottom], 40, fill=ink)
    draw.rounded_rectangle([34, top + 22, S - 34, bottom - 22], 24, fill=fill)
    step = (bottom - top - 60) / len(lines)
    for i, value in enumerate(lines):
        y = top + 30 + step * (i + 0.5)
        x = S / 2 + (60 if arrow < 0 else -60 if arrow > 0 else 0)
        size = int(min(step * 0.85, 230))
        room = S - (330 if arrow else 140)
        while draw.textlength(value, font=ImageFont.truetype(FONT, size)) > room:
            size -= 6
        text(draw, (x, y), value, size, ink)
    if arrow:
        x = 130 if arrow < 0 else S - 130
        draw.line([(x - arrow * 60, S / 2), (x + arrow * 30, S / 2)], fill=ink, width=45)
        draw.polygon([(x + arrow * 70, S / 2), (x + arrow * 5, S / 2 - 75), (x + arrow * 5, S / 2 + 75)], fill=ink)
    return image


def main(out):
    faces = [
        speed("30"), speed("50"), speed("70"), no_overtaking(),
        warning(works), warning(lights), warning(bend), warning(children),
        plate(["Backnang 6", "Oppenweiler 2"], YELLOW, BLACK, -1), plate(["Murrhardt 11"], YELLOW, BLACK, 1),
        plate(["B14", "Stuttgart 38"], BLUE, WHITE, -1), plate(["Gewerbegebiet"], WHITE, BLACK, 1),
        plate([" "], YELLOW, BLACK, height=0.64), plate([" "], YELLOW, BLACK, height=0.64),
        plate([" "], YELLOW, BLACK, height=0.64), plate([" "], YELLOW, BLACK, height=0.64),
    ]
    atlas = Image.new("RGBA", (1024, 1024))
    rng = np.random.default_rng(2)
    for i, face in enumerate(faces):
        small = face.resize((256, 256), Image.LANCZOS)
        a = np.array(small).astype(np.float32)
        # a little road dirt, stronger towards the foot of the sign
        grime = np.array(Image.fromarray((rng.random((32, 32)) * 255).astype(np.uint8))
                         .resize((256, 256), Image.BICUBIC), np.float32) / 255
        a[..., :3] *= (1.0 - 0.14 * grime * np.linspace(0.3, 1.0, 256)[:, None])[..., None]
        atlas.paste(Image.fromarray(a.astype(np.uint8), "RGBA"), ((i % 4) * 256, (i // 4) * 256))
    atlas.save(os.path.join(out, "signs.png"), optimize=True)


if __name__ == "__main__":
    main(sys.argv[1])
