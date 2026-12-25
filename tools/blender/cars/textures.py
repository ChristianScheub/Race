"""Own textures that replace the trademarked ones of the source model."""

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = "DejaVuSans-Bold.ttf"


def font(size):
    try:
        return ImageFont.truetype(FONT, size)
    except OSError:
        return ImageFont.load_default(size)


def arc_text(img, text, radius, centre_deg, size, fill):
    """Write text along a circle around the image centre; 0 deg = top, clockwise."""
    f = font(size)
    cx, cy = img.width / 2, img.height / 2
    widths = [f.getlength(c) + size * 0.12 for c in text]
    angle = math.radians(centre_deg) - sum(widths) / 2 / radius
    for ch, w in zip(text, widths):
        a = angle + w / 2 / radius
        glyph = Image.new("L", (size * 2, size * 2), 0)
        ImageDraw.Draw(glyph).text((size, size), ch, font=f, fill=255, anchor="mm")
        glyph = glyph.rotate(-math.degrees(a), resample=Image.BICUBIC)
        pos = (int(cx + radius * math.sin(a)) - size, int(cy - radius * math.cos(a)) - size)
        img.paste(Image.new(img.mode, glyph.size, fill), pos, glyph)
        angle += w / radius


def tire_lettering(mode, fill):
    img = Image.new(mode, (1024, 1024), 0)
    arc_text(img, "PICCO  SPORT", 458, 270, 46, fill)
    arc_text(img, "PICCO  SPORT", 458, 90, 46, fill)
    arc_text(img, "255/40 R19  100Y", 424, 0, 30, fill)
    arc_text(img, "TUBELESS  RADIAL", 424, 180, 28, fill)
    return img


def tire_color():
    base = Image.new("RGB", (1024, 1024), (30, 30, 30))
    base.paste(Image.new("RGB", base.size, (62, 62, 64)), (0, 0), tire_lettering("L", 255))
    return base


def tire_normal():
    """Raised rings and lettering as an OpenGL-style normal map."""
    height = tire_lettering("L", 255)
    draw = ImageDraw.Draw(height)
    for radius, width in ((397, 5), (407, 3), (442, 4), (484, 3), (498, 5)):
        draw.ellipse((512 - radius, 512 - radius, 512 + radius, 512 + radius),
                     outline=200, width=width)
    h = np.asarray(height.filter(ImageFilter.GaussianBlur(1.4)), dtype=np.float32) / 255 * 3.0
    dy, dx = np.gradient(h)
    n = np.dstack((-dx, dy, np.ones_like(h)))
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return Image.fromarray(np.uint8(np.round((n * 0.5 + 0.5) * 255)), "RGB")


def license_plate(label, size=(512, 128)):
    """Fictitious show plate: dark field, orange chevrons and the model name."""
    w, h = size
    img = Image.new("RGB", size, (20, 22, 26))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((3, 3, w - 4, h - 4), radius=18, outline=(190, 194, 200), width=5)
    for x0 in (26, w - 92):
        for k in range(3):
            x = x0 + k * 22
            d.polygon([(x, 30), (x + 14, 30), (x + 28, h / 2), (x + 14, h - 30), (x, h - 30),
                       (x + 14, h / 2)], fill=(240, 120, 20))
    d.text((w / 2, h / 2 + 2), label, font=font(56), fill=(236, 238, 242), anchor="mm")
    return img


def brake_disc(size=128):
    """Brushed metal with a few small drillings (tiled 20 x 10 on the disc)."""
    rng = np.random.default_rng(3)
    base = 150 + rng.normal(0, 5, (1, size)).repeat(size, axis=0) + rng.normal(0, 3, (size, size))
    img = Image.fromarray(np.uint8(np.clip(base, 0, 255)), "L").convert("RGB")
    d = ImageDraw.Draw(img)
    r = size * 0.14
    for x, y in ((size * 0.25, size * 0.25), (size * 0.75, size * 0.75)):
        d.ellipse((x - r, y - r, x + r, y + r), fill=(12, 12, 14))
    return img
