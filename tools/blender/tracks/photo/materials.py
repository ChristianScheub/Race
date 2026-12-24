"""Composes the slice materials from CC0 Poly Haven photo textures. Usage: materials.py <poly haven dir> <out>"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from textures import noise  # noqa: E402

SRC, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)


def load(path, size=(2048, 2048)):
    return np.asarray(Image.open(os.path.join(SRC, path)).convert("RGB").resize(size, Image.LANCZOS), np.float32) / 255


def save(name, a):
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, name + ".jpg"), quality=93)


def lum(a):
    return a @ np.array([0.299, 0.587, 0.114], np.float32)


def grey(a, contrast, level):
    v = lum(a)
    return np.repeat(((v - v.mean()) * contrast + level)[..., None], 3, 2)


rusty = load("tex/rusty_metal_02_diff.jpg")
for name, asset in (("asphalt", "asphalt_02"), ("concrete", "concrete_floor_worn_001"), ("iron", "corrugated_iron_02")):
    save(name + "_albedo", load(f"tex/{asset}_diff.jpg"))
    save(name + "_normal", load(f"tex/{asset}_normal.jpg"))
    save(name + "_rough", load(f"tex/{asset}_rough.jpg"))
save("steel_normal", load("tex/rusty_metal_02_normal.jpg", (1024, 1024)))
save("steel_albedo", grey(rusty, 0.25, 0.36)[::2, ::2])
mask = np.stack([noise(1024, 1024, 4, s, 6) for s in (1, 2, 3)], axis=2)
save("noise", mask)

# ---- painted, weathered steel
W, H = 2048, 512
rust_photo = load("tex/rusty_metal_02_diff.jpg", (W, W))[:H]
# keep the photographed grain, but in the colour of rust
rust_photo = np.clip((0.45 + 1.1 * lum(rust_photo))[..., None] * np.array([0.36, 0.17, 0.08], np.float32), 0, 1)
FONT = ImageFont.load_default(size=190)
SMALL = ImageFont.load_default(size=44)


def paint(name, colour, label, code, seed):
    rng = np.random.default_rng(seed)
    base = np.array(colour, np.float32) / 255
    img = np.ones((H, W, 3), np.float32) * base
    fine = lum(rusty)[::4, ::1][:H, :W]
    img *= (0.9 + (fine - fine.mean()) * 0.7)[..., None]
    img *= (0.86 + 0.28 * noise(H, W, 5, seed, 5))[..., None]
    text = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(text)
    if label:
        d.text((W // 2, H // 2 - 20), label, font=FONT, fill=235, anchor="mm", stroke_width=3, stroke_fill=235)
    d.text((W - 60, 60), code, font=SMALL, fill=220, anchor="rm")
    d.text((W - 60, 112), "MAX GROSS 30480 KG", font=SMALL, fill=200, anchor="rm")
    t = np.asarray(text, np.float32)[..., None] / 255
    img = img * (1 - t * 0.85) + 0.82 * t * 0.85
    yy = np.linspace(0, 1, H)[:, None]
    edge = np.clip((yy - 0.86) * 7, 0, 1) + np.clip((0.07 - yy) * 14, 0, 1)
    blotch = noise(H, W, 24, seed + 1, 5)
    rust = np.clip((blotch - 0.72 + edge * 0.2) * 9, 0, 1)
    # streaks running down from scratches
    streak = np.zeros((H, W), np.float32)
    for _ in range(90):
        x, y = rng.integers(0, W - 6), rng.integers(0, H - 40)
        length = int(rng.integers(40, 260))
        stop = min(H, y + length)
        width = int(rng.integers(2, 7))
        streak[y:stop, x:x + width] += np.linspace(rng.uniform(0.3, 0.8), 0, stop - y)[:, None]
    streak = np.clip(streak, 0, 1)
    img = img * (1 - streak[..., None] * 0.6) + rust_photo * 0.75 * (streak[..., None] * 0.6)
    img = img * (1 - rust[..., None]) + rust_photo * 0.8 * rust[..., None]
    dirt = np.clip((yy - 0.6) * 2.2, 0, 1) * (0.5 + noise(H, W, 40, seed + 2, 3))
    img *= (1 - 0.35 * dirt)[..., None]
    save(name + "_albedo", img)
    rough = 0.38 + 0.45 * rust + 0.3 * dirt + 0.15 * (noise(H, W, 30, seed + 3) - 0.5)
    save(name + "_rough", np.repeat(rough[..., None], 3, 2))


for n, (col, label, code) in enumerate((
        ((150, 34, 30), "VOLTARA", "VTRU 204518 3"), ((24, 62, 118), "MAREA LINE", "MRLU 881204 0"),
        ((26, 96, 82), "NEONBYTE", "NBTU 339051 7"), ((172, 104, 24), "", "PCCU 550912 4"),
        ((168, 170, 166), "ORBIT", "ORBU 127734 1"), ((88, 36, 30), "", "KJCU 902266 8"))):
    paint(f"container{n}", col, label, code, 40 + n)
paint("yellowsteel", (196, 148, 20), "", "", 61)
paint("darksteel", (52, 56, 62), "", "", 62)

# ---- chain link fence (alpha)
S = 512
y, x = np.mgrid[0:S, 0:S].astype(np.float32)
cell = S / 8
d1 = np.abs(((x + y) % cell) - cell / 2)
d2 = np.abs(((x - y) % cell) - cell / 2)
wire = np.clip(3.4 - np.minimum(d1, d2), 0, 1)
rgba = np.zeros((S, S, 4), np.uint8)
rgba[..., :3] = 150
rgba[..., 3] = (wire * 255).astype(np.uint8)
Image.fromarray(rgba).save(os.path.join(OUT, "chainlink.png"))

# ---- lit windows
rng = np.random.default_rng(7)
alb = Image.new("RGB", (1024, 1024), (30, 33, 40))
emi = Image.new("RGB", (1024, 1024), (0, 0, 0))
da, de = ImageDraw.Draw(alb), ImageDraw.Draw(emi)
for row in range(16):
    floor_on = rng.random() < 0.18
    for col in range(16):
        x0, y0 = col * 64 + 6, row * 64 + 12
        da.rectangle((x0, y0, x0 + 52, y0 + 40), fill=(10, 14, 22))
        if rng.random() < (0.85 if floor_on else 0.2):
            tint = [(255, 196, 120), (255, 224, 170), (190, 220, 255), (235, 240, 255)][rng.integers(4)]
            k = rng.uniform(0.25, 1.0)
            de.rectangle((x0, y0, x0 + 52, y0 + 40), fill=tuple(int(c * k) for c in tint))
            de.rectangle((x0, y0, x0 + 52, y0 + int(rng.integers(0, 18))), fill=tuple(int(c * k * 0.4) for c in tint))
            for mx in (x0 + 17, x0 + 34):
                de.line((mx, y0, mx, y0 + 40), fill=(20, 18, 16), width=3)
            for _ in range(3):
                fx = x0 + int(rng.integers(0, 40))
                de.rectangle((fx, y0 + 40 - int(rng.integers(5, 20)), fx + int(rng.integers(5, 14)), y0 + 40),
                             fill=tuple(int(c * k * 0.25) for c in tint))
alb.save(os.path.join(OUT, "facade_albedo.jpg"), quality=92)
emi.filter(ImageFilter.GaussianBlur(0.6)).save(os.path.join(OUT, "facade_emit.jpg"), quality=92)


def sign(name, text, fg, bg):
    im = Image.new("RGB", (1024, 192), bg)
    d = ImageDraw.Draw(im)
    # a mark per brand in front of the word
    if name == "sign_kaiju":
        d.ellipse((44, 40, 156, 152), outline=fg, width=14)
        d.polygon([(72, 118), (100, 60), (128, 118)], fill=fg)
    elif name == "sign_neon":
        d.polygon([(100, 34), (162, 96), (100, 158), (38, 96)], outline=fg, width=14)
        d.rectangle((86, 82, 114, 110), fill=fg)
    elif name == "sign_volt":
        d.polygon([(118, 30), (50, 108), (94, 108), (78, 164), (152, 80), (104, 80)], fill=fg)
    else:
        for k in range(3):
            d.polygon([(44 + k * 42, 56), (84 + k * 42, 96), (44 + k * 42, 136), (60 + k * 42, 96)], fill=fg)
    d.text((590, 96), text, font=ImageFont.load_default(size=112), fill=fg, anchor="mm", stroke_width=2, stroke_fill=fg)
    d.rectangle((6, 6, 1017, 185), outline=fg, width=6)
    im.save(os.path.join(OUT, name + ".jpg"), quality=93)


sign("sign_start", "HARBOR NIGHT", (240, 244, 255), (8, 14, 30))
sign("sign_kaiju", "KAIJU COLA", (255, 235, 235), (170, 14, 36))
sign("sign_neon", "NEONBYTE", (255, 70, 210), (12, 4, 22))
sign("sign_volt", "VOLTARA", (60, 220, 255), (4, 10, 24))
print("materials written")
