"""LoD2 edges of each house drawn onto the photo view used for it (alignment check by eye)."""
import json, sys
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from common import *
DATA = SP + "/data"
E = json.load(open(DATA + "/extract.json"))
SEL = json.load(open(DATA + "/selection.json"))["houses"]
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
import pickle
names = [h["name"] for h in SEL if E[h["name"]]["facades"]]
sheet = Image.new("RGB", (480 * 3, 360 * 3), (30, 30, 30))
for k, n in enumerate(names):
    tag = E[n]["facades"][0]["used"][0]["tag"]
    m = json.load(open(f"{DATA}/cutouts/{tag}.json"))["cam"]
    im = Image.open(f"{DATA}/cutouts/{tag}_view.jpg").convert("RGB")
    im = Image.eval(im, lambda v: min(255, int(v * 1.6)))
    d = ImageDraw.Draw(im)
    b = BY_ID[[h["id"] for h in SEL if h["name"] == n][0]]
    C, R = np.array(m["C"]), np.array(m["R"])
    f = m["f"] * max(m["w"], m["h"])
    for kind, poly in b["surf"]:
            col = {"W": (255, 60, 40), "R": (60, 255, 80)}.get(kind)
            if col is None:
                continue
            poly = np.asarray(poly)
            c = (poly - C) @ R.T
            for i in range(len(c)):
                a, e = c[i], c[(i + 1) % len(c)]
                if a[2] < 1 or e[2] < 1:
                    continue
                d.line([(m["w"] / 2 + f * a[0] / a[2], m["h"] / 2 + f * a[1] / a[2]),
                        (m["w"] / 2 + f * e[0] / e[2], m["h"] / 2 + f * e[1] / e[2])], fill=col, width=2)
    d.text((8, 6), n, font=font, fill=(255, 255, 0), stroke_width=3, stroke_fill=(0, 0, 0))
    sheet.paste(im.resize((480, 360), Image.LANCZOS), (480 * (k % 3), 360 * (k // 3)))
sheet.save(DATA + "/sheets/outline.jpg", quality=90)
