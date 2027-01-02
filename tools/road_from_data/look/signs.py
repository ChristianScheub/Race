#!/usr/bin/env python3
"""Draws the road sign faces of the look kit (own drawings of standard German signs).
Atlas: 8 x 8 cells of 256. Writes signs.png and signs.json: {"faces": {value: cell}}, where value is
the sign name of the map data (Mapillary) without its "--g1" ending, plus the lettered plates town,
town-end and the direction plates way-left, way-right, way-ahead.
Usage: signs.py <out dir>"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

S = 1024  # drawn large, then shrunk
CELL = 256
FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../src/ui/fonts/BarlowCondensed-Bold.ttf")
RED, WHITE, BLACK = (178, 22, 28), (232, 232, 228), (18, 18, 18)
YELLOW, BLUE, GREEN, GREY = (244, 180, 0), (0, 82, 150), (24, 130, 62), (120, 120, 118)


def canvas():
    image = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    return image, ImageDraw.Draw(image)


def text(draw, at, value, size, fill=BLACK):
    draw.text(at, value, font=ImageFont.truetype(FONT, size), fill=fill, anchor="mm")


def line(draw, points, width, fill=BLACK):
    draw.line(points, fill=fill, width=width, joint="curve")


def dot(draw, x, y, r, fill=BLACK):
    draw.ellipse([x - r, y - r, x + r, y + r], fill=fill)


def arrow(draw, points, width, fill):
    """A thick line with a head at its last point."""
    (x0, y0), (x1, y1) = points[-2], points[-1]
    d = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / d, (y1 - y0) / d
    line(draw, points, width, fill)
    h = width * 1.25
    draw.polygon([(x1 + ux * h * 1.3, y1 + uy * h * 1.3), (x1 - uy * h, y1 + ux * h), (x1 + uy * h, y1 - ux * h)],
                 fill=fill)


# pictograms, drawn around the middle of the canvas

def person(draw, x, y, k, fill):
    dot(draw, x, y - 150 * k, 42 * k, fill)
    line(draw, [(x, y - 100 * k), (x - 10 * k, y + 30 * k)], int(56 * k), fill)
    line(draw, [(x - 10 * k, y + 30 * k), (x - 85 * k, y + 160 * k)], int(46 * k), fill)
    line(draw, [(x - 10 * k, y + 30 * k), (x + 40 * k, y + 85 * k), (x + 55 * k, y + 165 * k)], int(46 * k), fill)
    line(draw, [(x - 85 * k, y - 20 * k), (x, y - 85 * k), (x + 80 * k, y - 25 * k)], int(30 * k), fill)


def car(draw, x, y, k, fill):
    draw.rounded_rectangle([x - 140 * k, y - 20 * k, x + 140 * k, y + 70 * k], int(30 * k), fill=fill)
    draw.polygon([(x - 90 * k, y - 10 * k), (x - 55 * k, y - 80 * k), (x + 55 * k, y - 80 * k), (x + 90 * k, y - 10 * k)],
                 fill=fill)
    for wheel in (-85, 85):
        dot(draw, x + wheel * k, y + 75 * k, 36 * k, fill)


def truck(draw, x, y, k, fill):
    draw.rectangle([x - 170 * k, y - 110 * k, x + 60 * k, y + 50 * k], fill=fill)
    draw.rounded_rectangle([x + 75 * k, y - 60 * k, x + 170 * k, y + 50 * k], int(24 * k), fill=fill)
    for wheel in (-110, -20, 120):
        dot(draw, x + wheel * k, y + 65 * k, 36 * k, fill)


def bicycle(draw, x, y, k, fill):
    for wheel in (-100, 100):
        draw.ellipse([x + (wheel - 72) * k, y - 42 * k, x + (wheel + 72) * k, y + 102 * k], outline=fill, width=int(24 * k))
    line(draw, [(x - 100 * k, y + 30 * k), (x - 35 * k, y - 55 * k), (x + 65 * k, y - 55 * k), (x, y + 30 * k),
                (x - 100 * k, y + 30 * k)], int(22 * k), fill)
    line(draw, [(x - 35 * k, y - 55 * k), (x, y + 30 * k)], int(22 * k), fill)
    line(draw, [(x + 100 * k, y + 30 * k), (x + 55 * k, y - 100 * k), (x + 95 * k, y - 105 * k)], int(22 * k), fill)
    line(draw, [(x - 60 * k, y - 75 * k), (x - 10 * k, y - 75 * k)], int(24 * k), fill)


# sign bodies

def red_ring(draw):
    dot(draw, S / 2, S / 2, 504, WHITE)
    dot(draw, S / 2, S / 2, 484, RED)
    dot(draw, S / 2, S / 2, 372, WHITE)


def prohibition(symbol=None, number=""):
    image, draw = canvas()
    red_ring(draw)
    if number:
        text(draw, (S / 2, S / 2 + 8), number, 520 if len(number) < 3 else 410)
    if symbol:
        symbol(draw)
    return image


def end_of(symbol=None, number=""):
    """White disc with diagonal stripes: a restriction ends."""
    image, draw = canvas()
    dot(draw, S / 2, S / 2, 504, GREY)
    dot(draw, S / 2, S / 2, 486, WHITE)
    if number:
        text(draw, (S / 2, S / 2 + 8), number, 500 if len(number) < 3 else 400, GREY)
    if symbol:
        symbol(draw)
    stripes, over = canvas()
    for shift in (-96, -48, 0, 48, 96):
        over.line([(130 + shift, S - 130 + shift), (S - 130 + shift, 130 + shift)], fill=BLACK, width=20)
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).ellipse([30, 30, S - 30, S - 30], fill=255)
    image.paste(stripes, (0, 0), Image.fromarray(np.minimum(np.array(mask), np.array(stripes)[..., 3])))
    return image


def blue_disc(symbol):
    image, draw = canvas()
    dot(draw, S / 2, S / 2, 504, WHITE)
    dot(draw, S / 2, S / 2, 482, BLUE)
    symbol(draw)
    return image


def no_stopping(crosses):
    image, draw = canvas()
    dot(draw, S / 2, S / 2, 504, WHITE)
    dot(draw, S / 2, S / 2, 484, RED)
    dot(draw, S / 2, S / 2, 392, BLUE)
    for a, b in ([(230, 230), (794, 794)], [(794, 230), (230, 794)])[:crosses]:
        line(draw, [a, b], 88, RED)
    return image


def warning(symbol):
    image, draw = canvas()
    draw.polygon([(S / 2, 40), (S - 8, 900), (8, 900)], fill=WHITE)
    draw.polygon([(S / 2, 70), (S - 32, 884), (32, 884)], fill=RED)
    draw.polygon([(S / 2, 235), (S - 178, 795), (178, 795)], fill=WHITE)
    symbol(draw)
    return image


def give_way():
    image, draw = canvas()
    draw.polygon([(8, 110), (S - 8, 110), (S / 2, 970)], fill=WHITE)
    draw.polygon([(32, 124), (S - 32, 124), (S / 2, 944)], fill=RED)
    draw.polygon([(190, 215), (S - 190, 215), (S / 2, 785)], fill=WHITE)
    return image


def stop():
    image, draw = canvas()
    for r, colour in ((508, WHITE), (478, RED)):
        draw.polygon([(S / 2 + r * math.cos(math.pi / 8 * (2 * i + 1)), S / 2 + r * math.sin(math.pi / 8 * (2 * i + 1)))
                      for i in range(8)], fill=colour)
    text(draw, (S / 2, S / 2 + 10), "STOP", 390, WHITE)
    return image


def priority():
    image, draw = canvas()
    for r, colour in ((508, WHITE), (482, BLACK), (462, WHITE), (360, YELLOW)):
        draw.polygon([(S / 2, S / 2 - r), (S / 2 + r, S / 2), (S / 2, S / 2 + r), (S / 2 - r, S / 2)], fill=colour)
    return image


def square(symbol, fill=BLUE):
    image, draw = canvas()
    draw.rounded_rectangle([10, 10, S - 10, S - 10], 60, fill=WHITE)
    draw.rounded_rectangle([32, 32, S - 32, S - 32], 44, fill=fill)
    symbol(draw)
    return image


def plate(height, width=1.0, crossed=False):
    """Yellow plate, lettered by the engine; cropped by its alpha."""
    image, draw = canvas()
    x0, y0 = S * (1 - width) / 2, S * (1 - height) / 2
    draw.rounded_rectangle([x0 + 4, y0, S - x0 - 4, S - y0], 40, fill=BLACK)
    draw.rounded_rectangle([x0 + 22, y0 + 18, S - x0 - 22, S - y0 - 18], 26, fill=YELLOW)
    if crossed:
        line(draw, [(x0 + 60, S - y0 - 55), (S - x0 - 60, y0 + 55)], 46, RED)
    return image


def way(direction):
    """Yellow direction plate with its arrow: at the right end for right, else at the left end."""
    image = plate(0.3)
    draw = ImageDraw.Draw(image)
    if direction == "right":
        arrow(draw, [(800, 512), (900, 512)], 46, BLACK)
    elif direction == "left":
        arrow(draw, [(224, 512), (124, 512)], 46, BLACK)
    else:
        arrow(draw, [(150, 600), (150, 450)], 46, BLACK)
    return image


# symbols

def bend(side, second=False):
    def symbol(draw):
        if second:
            pts = [(512, 740), (512, 660), (512 + side * 90, 580), (512 + side * 90, 530), (512, 460), (512, 430)]
        else:
            pts = [(512 - side * 50, 740), (512 - side * 50, 620), (512 + side * 60, 510), (512 + side * 60, 470)]
        arrow(draw, pts, 60, BLACK)
    return symbol


def crossroads(draw):
    arrow(draw, [(512, 740), (512, 470)], 62, BLACK)
    line(draw, [(360, 640), (664, 640)], 62)


def lights(draw):
    draw.rounded_rectangle([442, 420, 582, 760], 40, fill=BLACK)
    for y, colour in ((480, RED), (590, (225, 160, 0)), (700, GREEN)):
        dot(draw, 512, y, 45, colour)


def walker(draw):
    person(draw, 512, 600, 0.95, BLACK)
    for x in range(330, 700, 80):
        line(draw, [(x, 772), (x + 40, 772)], 22)


def children(draw):
    person(draw, 450, 590, 0.9, BLACK)
    person(draw, 600, 640, 0.68, BLACK)


def danger(draw):
    draw.rounded_rectangle([478, 420, 546, 650], 30, fill=BLACK)
    dot(draw, 512, 720, 42)


def deer(draw):
    line(draw, [(400, 610), (560, 570)], 90)
    line(draw, [(560, 570), (625, 470)], 46)
    dot(draw, 635, 460, 30)
    line(draw, [(610, 445), (560, 390), (590, 360)], 16)
    line(draw, [(640, 430), (650, 360), (690, 350)], 16)
    for a, b in (((400, 610), (330, 700)), ((420, 620), (400, 750)), ((545, 590), (580, 750)), ((560, 580), (660, 690))):
        line(draw, [a, b], 30)


def bumps(count):
    def symbol(draw):
        draw.rectangle([330, 680, 694, 730], fill=BLACK)
        for i in range(count):
            x = 512 + (i - (count - 1) / 2) * 170
            draw.pieslice([x - 85, 615, x + 85, 745], 180, 360, fill=BLACK)
    return symbol


def slippery(draw):
    car(draw, 512, 520, 0.8, BLACK)
    for x in (440, 570):
        line(draw, [(x, 620), (x + 40, 665), (x - 25, 715), (x + 20, 760)], 24)


def narrows(draw):
    line(draw, [(420, 750), (420, 660), (465, 580), (465, 440)], 48)
    line(draw, [(604, 750), (604, 660), (559, 580), (559, 440)], 48)


def two_way(draw):
    arrow(draw, [(440, 470), (440, 680)], 52, BLACK)
    arrow(draw, [(584, 750), (584, 520)], 52, BLACK)


def pointing(*shafts):
    def symbol(draw):
        for pts in shafts:
            arrow(draw, pts, 100, WHITE)
    return symbol


def roundabout(draw):
    for i in range(3):
        a0 = math.radians(i * 120 - 40)
        pts = [(512 + 230 * math.cos(a0 - t * 0.14), 512 + 230 * math.sin(a0 - t * 0.14)) for t in range(10)]
        arrow(draw, pts, 72, WHITE)


def path_both(split):
    def symbol(draw):
        if split:
            line(draw, [(512, 180), (512, 844)], 30, WHITE)
            person(draw, 300, 520, 1.1, WHITE)
            bicycle(draw, 725, 500, 0.85, WHITE)
        else:
            person(draw, 512, 360, 1.0, WHITE)
            line(draw, [(190, 545), (834, 545)], 26, WHITE)
            bicycle(draw, 512, 690, 1.0, WHITE)
    return symbol


def overtaking(vehicle):
    def symbol(draw):
        car(draw, 350, 520, 0.9, RED)
        vehicle(draw, 670, 520, 0.9, BLACK)
    return symbol


def overtaking_end(vehicle):
    def symbol(draw):
        car(draw, 350, 520, 0.9, GREY)
        vehicle(draw, 670, 520, 0.9, (80, 80, 80))
    return symbol


def no_entry():
    image, draw = canvas()
    dot(draw, S / 2, S / 2, 504, WHITE)
    dot(draw, S / 2, S / 2, 482, RED)
    draw.rectangle([170, 440, S - 170, 584], fill=WHITE)
    return image


def parking(draw):
    text(draw, (512, 530), "P", 760, WHITE)


def bus_stop():
    image, draw = canvas()
    dot(draw, S / 2, S / 2, 504, GREEN)
    dot(draw, S / 2, S / 2, 450, YELLOW)
    text(draw, (512, 525), "H", 620, GREEN)
    return image


def crossing(draw):
    draw.polygon([(512, 110), (930, 850), (94, 850)], fill=WHITE)
    person(draw, 512, 590, 1.0, BLACK)
    for x in range(260, 780, 110):
        draw.polygon([(x, 800), (x + 55, 800), (x + 40, 830), (x - 15, 830)], fill=BLACK)


def u_turn(draw):
    draw.arc([360, 300, 640, 580], 180, 360, fill=BLACK, width=70)
    line(draw, [(605, 440), (605, 720)], 70)
    arrow(draw, [(395, 440), (395, 560)], 70, BLACK)
    line(draw, [(230, 230), (794, 794)], 60, RED)


def faces():
    out = {}
    for v in (30, 40, 50, 60, 70, 80, 100, 120):
        out["regulatory--maximum-speed-limit-%d" % v] = prohibition(number=str(v))
    zone = square(lambda d: None, WHITE)
    draw = ImageDraw.Draw(zone)
    dot(draw, 512, 420, 320, RED)
    dot(draw, 512, 420, 250, WHITE)
    text(draw, (512, 425), "30", 330)
    text(draw, (512, 870), "ZONE", 230)
    out["regulatory--speed-limit-zone"] = zone
    for v in (50, 60, 70):
        out["regulatory--end-of-maximum-speed-limit-%d" % v] = end_of(number=str(v))
    out["regulatory--priority-road"] = priority()
    out["regulatory--yield"] = give_way()
    out["regulatory--stop"] = stop()
    out["regulatory--keep-right"] = blue_disc(pointing([(330, 330), (640, 640)]))
    out["regulatory--keep-left"] = blue_disc(pointing([(694, 330), (384, 640)]))
    out["regulatory--go-straight"] = blue_disc(pointing([(512, 780), (512, 360)]))
    out["regulatory--turn-left"] = blue_disc(pointing([(780, 512), (360, 512)]))
    out["regulatory--turn-right"] = blue_disc(pointing([(244, 512), (664, 512)]))
    out["regulatory--turn-left-ahead"] = blue_disc(pointing([(620, 780), (620, 400), (370, 400)]))
    out["regulatory--turn-right-ahead"] = blue_disc(pointing([(404, 780), (404, 400), (654, 400)]))
    out["regulatory--roundabout"] = blue_disc(roundabout)
    out["regulatory--no-entry"] = no_entry()
    out["regulatory--road-closed-to-vehicles"] = prohibition()
    out["regulatory--no-stopping"] = no_stopping(2)
    out["regulatory--no-parking"] = no_stopping(1)
    out["regulatory--no-overtaking"] = prohibition(overtaking(car))
    out["regulatory--no-overtaking-by-heavy-goods-vehicles"] = prohibition(overtaking(truck))
    out["regulatory--end-of-no-overtaking"] = end_of(overtaking_end(car))
    out["regulatory--end-of-no-overtaking-by-heavy-goods-vehicles"] = end_of(overtaking_end(truck))
    out["regulatory--end-of-prohibition"] = end_of()
    out["regulatory--no-heavy-goods-vehicles"] = prohibition(lambda d: truck(d, 512, 520, 1.5, BLACK))

    def motor(d):
        car(d, 512, 390, 1.1, BLACK)
        bicycle(d, 512, 640, 0.9, BLACK)
        for w in (-1, 1):
            dot(d, 512 + w * 90, 670, 45)

    out["regulatory--no-motor-vehicles"] = prohibition(motor)
    out["regulatory--no-bicycles"] = prohibition(lambda d: bicycle(d, 512, 500, 1.6, BLACK))
    out["regulatory--no-pedestrians"] = prohibition(lambda d: person(d, 512, 520, 1.5, BLACK))
    out["regulatory--no-u-turn"] = prohibition(u_turn)
    out["regulatory--shared-path-pedestrians-and-bicycles"] = blue_disc(path_both(False))
    out["regulatory--dual-path-bicycles-and-pedestrians"] = blue_disc(path_both(True))
    out["regulatory--pedestrians-only"] = blue_disc(lambda d: person(d, 512, 530, 1.9, WHITE))
    out["regulatory--bicycles-only"] = blue_disc(lambda d: bicycle(d, 512, 490, 1.75, WHITE))
    for name, symbol in (("curve-left", bend(-1)), ("curve-right", bend(1)), ("double-curve-first-left", bend(-1, True)),
                         ("double-curve-first-right", bend(1, True)), ("crossroads", crossroads),
                         ("traffic-signals", lights), ("pedestrians-crossing", walker), ("children", children),
                         ("other-danger", danger), ("wild-animals", deer), ("uneven-road", bumps(2)),
                         ("slippery-road-surface", slippery), ("road-narrows", narrows), ("two-way-traffic", two_way)):
        out["warning--" + name] = warning(symbol)
    out["information--parking"] = square(parking)
    out["information--bus-stop"] = bus_stop()
    out["information--pedestrians-crossing"] = square(crossing)
    out["town"] = plate(0.64)
    out["town-end"] = plate(0.64, crossed=True)
    for direction in ("left", "right", "ahead"):
        out["way-" + direction] = way(direction)
    return out


def main(out):
    drawn = faces()
    assert len(drawn) <= 64
    atlas = Image.new("RGBA", (8 * CELL, 8 * CELL))
    rng = np.random.default_rng(2)
    cells = {}
    for i, (value, face) in enumerate(drawn.items()):
        a = np.array(face.resize((CELL, CELL), Image.LANCZOS)).astype(np.float32)
        # a little road dirt, stronger towards the foot of the sign
        grime = np.array(Image.fromarray((rng.random((32, 32)) * 255).astype(np.uint8))
                         .resize((CELL, CELL), Image.BICUBIC), np.float32) / 255
        a[..., :3] *= (1.0 - 0.14 * grime * np.linspace(0.3, 1.0, CELL)[:, None])[..., None]
        atlas.paste(Image.fromarray(a.astype(np.uint8), "RGBA"), ((i % 8) * CELL, (i // 8) * CELL))
        cells[value] = i
    atlas.save(os.path.join(out, "signs.png"), optimize=True)
    with open(os.path.join(out, "signs.json"), "w") as f:
        json.dump({"faces": cells}, f, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main(sys.argv[1])
