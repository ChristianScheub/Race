"""Textures: Poly Haven downloads (all CC0) and leaf cards drawn by program."""
import json, math, os, urllib.request
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from geodata import UA, download

# key: (Poly Haven asset id, {map: api name})
POLY = {
    "grass": ("leafy_grass", {"albedo": "Diffuse", "normal": "nor_gl"}),
    "bark": ("bark_brown_02", {"albedo": "Diffuse", "normal": "nor_gl"}),
    "roof": ("clay_roof_tiles_02", {"albedo": "Diffuse", "normal": "nor_gl", "rough": "Rough"}),
}
SKY = ("kloofendal_48d_partly_cloudy_puresky", "2k")


def polyhaven(cache, log=print):
    root = os.path.join(cache, "polyhaven")
    os.makedirs(root, exist_ok=True)

    def files(asset):
        f = os.path.join(root, asset + ".json")
        download("https://api.polyhaven.com/files/" + asset, f, log=lambda *_: None)
        return json.load(open(f))

    out = {}
    for key, (asset, maps) in POLY.items():
        info = files(asset)
        for m, api in maps.items():
            out["%s_%s" % (key, m)] = download(info[api]["1k"]["jpg"]["url"], "%s/%s_%s.jpg" % (root, asset, m), log)
    out["sky"] = download(files(SKY[0])["hdri"][SKY[1]]["hdr"]["url"], "%s/%s.hdr" % (root, SKY[0]), log)
    return out


def _leaf(d, x, y, size, ang, col):
    pts = []
    for t in np.linspace(0, 2 * math.pi, 14, endpoint=False):
        u, v = math.cos(t), math.sin(t) * 0.55 * (1 - 0.25 * math.cos(t))
        pts.append((x + size * (u * math.cos(ang) - v * math.sin(ang)), y + size * (u * math.sin(ang) + v * math.cos(ang))))
    d.polygon(pts, fill=col)
    d.line([x - size * math.cos(ang), y - size * math.sin(ang), x + size * 0.8 * math.cos(ang), y + size * 0.8 * math.sin(ang)],
           fill=tuple(int(c * 1.25) for c in col[:3]) + (255,), width=2)


def leaf_cluster(path, seed, needles=False):
    rng = np.random.default_rng(seed)
    S = 1024
    im = Image.new("RGBA", (S, S), (70, 92, 40, 0))
    d = ImageDraw.Draw(im)
    for _ in range(9):  # twigs
        a = rng.uniform(0, 2 * math.pi)
        d.line([S / 2, S / 2, S / 2 + math.cos(a) * S * 0.36, S / 2 + math.sin(a) * S * 0.36], fill=(74, 58, 40, 255), width=7)
    n = 2600 if needles else 520
    for i in range(n):
        r, a = S * 0.46 * rng.random() ** 0.55, rng.uniform(0, 2 * math.pi)
        x, y = S / 2 + r * math.cos(a), S / 2 + r * math.sin(a)
        k = 0.55 + 0.6 * i / n + rng.uniform(-0.12, 0.12)  # later leaves lie on top and catch more light
        col = (int(86 * k), int(116 * k), int(46 * k), 255)
        if needles:
            b = a + rng.uniform(-0.9, 0.9)
            d.line([x, y, x + 46 * math.cos(b), y + 46 * math.sin(b)], fill=(int(58 * k), int(92 * k), int(56 * k), 255), width=6)
        else:
            _leaf(d, x, y, rng.uniform(26, 44), rng.uniform(0, 2 * math.pi), col)
    im.resize((512, 512), Image.LANCZOS).save(path)
    return path


def aerial(dop, path, size=2048):
    Image.fromarray(dop.d).resize((size, size), Image.BILINEAR).save(path, quality=90)
    return path
