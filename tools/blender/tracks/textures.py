"""Writes the track textures from the CC0 sources. Usage: textures.py <sources> <out> <track id>"""
import glob
import os
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SRC, OUT, TRACK = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(OUT, exist_ok=True)


def noise(h, w, cells, seed, octaves=4):
    """Tileable value noise in 0..1."""
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w))
    amp, total = 1.0, 0.0
    for o in range(octaves):
        c = cells * 2 ** o
        g = rng.random((c, c))
        y, x = np.arange(h) / h * c, np.arange(w) / w * c
        yi, xi = y.astype(int), x.astype(int)
        fy, fx = y - yi, x - xi
        fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
        a, b = g[yi % c][:, xi % c], g[yi % c][:, (xi + 1) % c]
        cc, d = g[(yi + 1) % c][:, xi % c], g[(yi + 1) % c][:, (xi + 1) % c]
        out += amp * ((a + (b - a) * fx) * (1 - fy[:, None]) + (cc + (d - cc) * fx) * fy[:, None])
        total += amp
        amp *= 0.55
    return out / total


def load(path, size):
    return np.asarray(Image.open(os.path.join(SRC, path)).convert("RGB").resize(size, Image.LANCZOS), np.float32) / 255


def save(name, a, quality=88):
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, name + ".jpg"), quality=quality)


def lum(a):
    return a @ np.array([0.299, 0.587, 0.114], np.float32)


ASPHALT = "asphalt_02" if TRACK == "alpine_pass" else "asphalt_pit_lane"
save("asphalt_albedo", load(f"tex/{ASPHALT}_diff.jpg", (2048, 2048)), 84)
save("asphalt_normal", load(f"tex/{ASPHALT}_normal.jpg", (2048, 2048)), 86)
save("asphalt_rough", load(f"tex/{ASPHALT}_rough.jpg", (2048, 2048)), 86)
save("concrete_albedo", load("tex/concrete_floor_worn_001_diff.jpg", (1024, 1024)))
save("concrete_normal", load("tex/concrete_floor_worn_001_normal.jpg", (1024, 1024)))
rusty = load("tex/rusty_metal_02_diff.jpg", (1024, 1024))
save("metal_albedo", np.repeat(((lum(rusty) - lum(rusty).mean()) * 0.45 + 0.72)[..., None], 3, 2))
save("metal_normal", load("tex/rusty_metal_02_normal.jpg", (1024, 1024)))
save("noise", np.stack([noise(1024, 1024, 4, s, 6) for s in (1, 2, 3)], axis=2))

def scans(*models):
    """Scanned models: colour and normal map only, under fixed names."""
    for model, size in models:
        for kind, suffix in (("diff", "albedo"), ("nor_gl", "normal")):
            found = sorted(glob.glob(os.path.join(SRC, "models", model, "textures", f"*{kind}*")))
            save(f"{model}_{suffix}", load(os.path.relpath(found[0], SRC), (size, size)))


if TRACK == "harbor_night":
    scans(("concrete_road_barrier", 1024), ("Barrel_01", 512), ("barrel_03", 512),
          ("wooden_crate_02", 512), ("old_tyre", 256))
elif TRACK == "desert_loop":
    scans(("namaqualand_boulder_02", 1024), ("namaqualand_boulder_05", 512), ("concrete_road_barrier", 1024),
          ("old_tyre", 256))
    for name, asset in (("grass", "red_sand"), ("rock", "cliff_side"), ("snow", "red_sand")):
        save(name + "_albedo", load(f"tex/{asset}_diff.jpg", (1024, 1024)))
        save(name + "_normal", load(f"tex/{asset}_normal.jpg", (1024, 1024)))
else:
    scans(("rock_moss_set_01", 1024), ("boulder_01", 512))
    for name, asset in (("grass", "forrest_ground_01"), ("rock", "rock_face_03"), ("snow", "snow_02")):
        size = 1024 if name == "snow" else 2048
        save(name + "_albedo", load(f"tex/{asset}_diff.jpg", (size, size)), 84)
        save(name + "_normal", load(f"tex/{asset}_normal.jpg", (size, size)), 84)
    for name, asset in (("planks", "brown_planks_05"), ("plaster", "painted_plaster_wall"),
                        ("rooftile", "grey_roof_tiles"), ("stone", "old_stone_wall")):
        save(name + "_albedo", load(f"tex/{asset}_diff.jpg", (1024, 1024)))
        save(name + "_normal", load(f"tex/{asset}_normal.jpg", (1024, 1024)))

if TRACK == "harbor_night":
    # ---- six painted, rusty containers in one atlas
    W, H = 2048, 512
    rust = load("tex/rusty_metal_02_diff.jpg", (W, W))[:H]
    rust = np.clip((0.45 + 1.1 * lum(rust))[..., None] * np.array([0.36, 0.17, 0.08], np.float32), 0, 1)
    grain = lum(load("tex/rusty_metal_02_diff.jpg", (W, W))[:H])


    def paint(colour, label, code, seed):
        rng = np.random.default_rng(seed)
        img = np.ones((H, W, 3), np.float32) * np.array(colour, np.float32) / 255
        img *= (0.92 + (grain - grain.mean()) * 0.5)[..., None]
        img *= (0.84 + 0.32 * noise(H, W, 5, seed, 5))[..., None]
        text = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(text)
        if label:
            d.text((W // 2, H // 2 - 20), label, font=ImageFont.load_default(size=190), fill=235, anchor="mm",
                   stroke_width=3, stroke_fill=235)
        d.text((W - 60, 60), code, font=ImageFont.load_default(size=44), fill=220, anchor="rm")
        d.text((W - 60, 112), "MAX GROSS 30480 KG", font=ImageFont.load_default(size=40), fill=200, anchor="rm")
        t = np.asarray(text, np.float32)[..., None] / 255
        img = img * (1 - t * 0.8) + 0.8 * t * 0.8
        yy = np.linspace(0, 1, H)[:, None]
        edge = np.clip((yy - 0.86) * 7, 0, 1) + np.clip((0.07 - yy) * 14, 0, 1)
        patches = np.clip((noise(H, W, 24, seed + 1, 5) - 0.72 + edge * 0.2) * 9, 0, 1)
        streak = np.zeros((H, W), np.float32)
        for _ in range(90):
            x, y = rng.integers(0, W - 7), rng.integers(0, H - 40)
            stop, width = min(H, y + int(rng.integers(40, 260))), int(rng.integers(2, 7))
            streak[y:stop, x:x + width] += np.linspace(rng.uniform(0.3, 0.8), 0, stop - y)[:, None]
        mix = np.clip(np.clip(streak, 0, 1) * 0.6 + patches, 0, 1)[..., None]
        img = img * (1 - mix) + rust * 0.85 * mix
        img *= (1 - 0.35 * np.clip((yy - 0.6) * 2.2, 0, 1) * (0.5 + noise(H, W, 40, seed + 2, 3)))[..., None]
        return img


    rows = [paint(c, l, n, 40 + k) for k, (c, l, n) in enumerate((
        ((150, 34, 30), "VOLTARA", "VTRU 204518 3"), ((24, 62, 118), "MAREA LINE", "MRLU 881204 0"),
        ((26, 96, 82), "NEONBYTE", "NBTU 339051 7"), ((172, 104, 24), "", "PCCU 550912 4"),
        ((168, 170, 166), "ORBIT", "ORBU 127734 1"), ((88, 36, 30), "", "KJCU 902266 8")))]
    atlas = Image.fromarray((np.clip(np.concatenate(rows), 0, 1) * 255).astype(np.uint8))
    atlas.resize((2048, 2048), Image.LANCZOS).save(os.path.join(OUT, "containers_albedo.jpg"), quality=86)

    # ---- lit windows
    rng = np.random.default_rng(7)
    alb, emi = Image.new("RGB", (1024, 1024), (30, 33, 40)), Image.new("RGB", (1024, 1024), (0, 0, 0))
    da, de = ImageDraw.Draw(alb), ImageDraw.Draw(emi)
    for row in range(16):
        busy = rng.random() < 0.18
        for col in range(16):
            x0, y0 = col * 64 + 6, row * 64 + 12
            da.rectangle((x0, y0, x0 + 52, y0 + 40), fill=(10, 14, 22))
            if rng.random() < (0.85 if busy else 0.2):
                tint = [(255, 196, 120), (255, 224, 170), (190, 220, 255), (235, 240, 255)][rng.integers(4)]
                k = rng.uniform(0.25, 1.0)
                de.rectangle((x0, y0, x0 + 52, y0 + 40), fill=tuple(int(c * k) for c in tint))
                de.rectangle((x0, y0, x0 + 52, y0 + int(rng.integers(0, 18))), fill=tuple(int(c * k * 0.4) for c in tint))
                for mx in (x0 + 17, x0 + 34):
                    de.line((mx, y0, mx, y0 + 40), fill=(20, 18, 16), width=3)
    alb.save(os.path.join(OUT, "facade_albedo.jpg"), quality=88)
    emi.save(os.path.join(OUT, "facade_emit.jpg"), quality=88)

# ---- wire mesh for fences
if TRACK != "desert_loop":
    S = 512
    y, x = np.mgrid[0:S, 0:S].astype(np.float32)
    cell = S / 8
    wire = np.clip(3.6 - np.minimum(np.abs(((x + y) % cell) - cell / 2), np.abs(((x - y) % cell) - cell / 2)), 0, 1)
    rgba = np.zeros((S, S, 4), np.uint8)
    rgba[..., :3] = 140
    rgba[..., 3] = (wire * 255).astype(np.uint8)
    Image.fromarray(rgba).save(os.path.join(OUT, "chainlink.png"))

# ---- sign atlas: eight boards of 1024 x 128
TITLE = {"harbor_night": "HARBOR NIGHT", "alpine_pass": "ALPENPASS", "desert_loop": "DESERT LOOP"}[TRACK]
SIGNS = [(TITLE, (240, 244, 255), (8, 14, 30)), ("KAIJU COLA", (255, 235, 235), (170, 14, 36)),
         ("NEONBYTE", (255, 70, 210), (12, 4, 22)), ("VOLTARA", (60, 220, 255), (4, 10, 24)),
         ("ORBIT OIL", (20, 20, 24), (240, 180, 10)), ("MAREA LINE", (150, 255, 215), (4, 60, 56)),
         ("PICCO TYRES", (255, 210, 30), (16, 16, 16)), ("", (255, 255, 255), (200, 24, 24))]
atlas = Image.new("RGB", (1024, 1024))
for k, (label, fg, bg) in enumerate(SIGNS):
    im = Image.new("RGB", (1024, 128), bg)
    d = ImageDraw.Draw(im)
    d.rectangle((4, 4, 1019, 123), outline=fg, width=5)
    if label:
        mark = k % 4
        if mark == 0:
            for j in range(3):
                d.polygon([(40 + j * 34, 34), (72 + j * 34, 64), (40 + j * 34, 94), (52 + j * 34, 64)], fill=fg)
        elif mark == 1:
            d.ellipse((50, 22, 134, 106), outline=fg, width=10)
            d.polygon([(70, 84), (92, 40), (114, 84)], fill=fg)
        elif mark == 2:
            d.polygon([(96, 18), (142, 64), (96, 110), (50, 64)], outline=fg, width=10)
        else:
            d.polygon([(108, 14), (58, 72), (92, 72), (78, 114), (134, 52), (100, 52)], fill=fg)
        d.text((580, 64), label, font=ImageFont.load_default(size=82), fill=fg, anchor="mm", stroke_width=2, stroke_fill=fg)
    else:  # chevrons
        for j in range(8):
            x0 = 40 + j * 122
            d.polygon([(x0, 16), (x0 + 60, 16), (x0 + 112, 64), (x0 + 60, 112), (x0, 112), (x0 + 52, 64)], fill=fg)
    if TRACK == "alpine_pass":  # daylight: printed banners that have seen weather, not neon
        a = np.asarray(im, np.float32) / 255
        a = lum(a)[..., None] * 0.35 + a * 0.65
        dirt = noise(128, 1024, 16, 40 + k)
        a = a * (0.72 + 0.2 * dirt)[..., None] + 0.05
        a[96:] *= np.linspace(1.0, 0.7, 32)[:, None, None]
        im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    atlas.paste(im, (0, k * 128))
atlas.save(os.path.join(OUT, "signs_albedo.jpg"), quality=90)
shutil.copyfile(os.path.join(SRC, f"sky_{TRACK}.hdr"), os.path.join(os.path.dirname(OUT.rstrip("/")), "sky.hdr"))
print("textures written")
