"""Downloads the Poly Haven textures (all CC0) used by the roadside props."""
import json
import os
import urllib.request

from PIL import Image, ImageStat

CACHE = os.path.join(os.path.dirname(__file__), ".cache")
AGENT = {"User-Agent": "race-asset-fetch"}


def _get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=120) as r:
        return r.read()


def maps(asset, size=1024, grey=False):
    """Paths of the colour, normal and roughness pictures of a texture, scaled to ``size``."""
    out = {}
    os.makedirs(CACHE, exist_ok=True)
    files = None
    for key, name in (("diff", "Diffuse"), ("nor", "nor_gl"), ("rough", "Rough")):
        path = os.path.join(CACHE, f"{asset}_{key}_{size}.jpg")
        if not os.path.exists(path):
            files = files or json.loads(_get(f"https://api.polyhaven.com/files/{asset}"))
            raw = path + ".src"
            with open(raw, "wb") as f:
                f.write(_get(files[name]["1k"]["jpg"]["url"]))
            Image.open(raw).convert("RGB").resize((size, size), 1).save(path, quality=82)
            os.remove(raw)
        out[key] = path
    if grey:    # keep the wear pattern, drop the hue, so the material's colour decides
        path = os.path.join(CACHE, f"{asset}_grey_{size}.jpg")
        if not os.path.exists(path):
            lum = Image.open(out["diff"]).convert("L")
            mean = ImageStat.Stat(lum).mean[0]
            lum.point(lambda v: min(255, int(205 + (v - mean) * 0.9))).convert("RGB").save(path, quality=82)
        out["diff"] = path
    return out
