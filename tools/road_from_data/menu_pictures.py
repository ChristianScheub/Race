"""Card picture and menu panorama of a built track, rendered from the track itself.

    python3 menu_pictures.py --card-at 5690 --pano-at 5700"""
import argparse, os, tempfile

import numpy as np
from PIL import Image

from contact_sheet import REPO, render


def equirect(folder, w=2048, h=1024):
    """Six 90 degree views (front, right, back, left, up, down) to one panorama, front in the middle."""
    faces = [np.asarray(Image.open("%s/face%d.png" % (folder, k)).convert("RGB"), float) for k in range(6)]
    n = faces[0].shape[0]
    lon = (np.arange(w) + 0.5) / w * 2 * np.pi - np.pi
    lat = np.pi / 2 - (np.arange(h) + 0.5) / h * np.pi
    lon, lat = np.meshgrid(lon, lat)
    # x right, y up, z forward
    d = np.stack([np.cos(lat) * np.sin(lon), np.sin(lat), np.cos(lat) * np.cos(lon)], -1)
    out = np.zeros((h, w, 3))
    # per face: forward, right, up
    frames = [((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((1, 0, 0), (0, 0, -1), (0, 1, 0)),
              ((0, 0, -1), (-1, 0, 0), (0, 1, 0)), ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),
              ((0, 1, 0), (1, 0, 0), (0, 0, -1)), ((0, -1, 0), (1, 0, 0), (0, 0, 1))]
    best = np.argmax(np.stack([d @ np.array(f, float) for f, _, _ in frames], -1), -1)
    for k, (f, r, u) in enumerate(frames):
        sel = best == k
        v = d[sel]
        z = v @ np.array(f, float)
        px = np.clip(((v @ np.array(r, float)) / z + 1) / 2 * n - 0.5, 0, n - 1.001)
        py = np.clip((1 - (v @ np.array(u, float)) / z) / 2 * n - 0.5, 0, n - 1.001)
        i, j = px.astype(int), py.astype(int)
        a, b = (px - i)[:, None], (py - j)[:, None]
        img = faces[k]
        out[sel] = (img[j, i] * (1 - a) * (1 - b) + img[j, i + 1] * a * (1 - b)
                    + img[j + 1, i] * (1 - a) * b + img[j + 1, i + 1] * a * b)
    return Image.fromarray(out.clip(0, 255).astype(np.uint8))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--id", default="b14_sulzbach")
    p.add_argument("--card-at", type=float, required=True)
    p.add_argument("--pano-at", type=float, required=True)
    p.add_argument("--godot", default=os.environ.get("GODOT", "godot"))
    a = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        render(a.godot, a.id, tmp, "card", [a.card_at], "960x720")
        Image.open(tmp + "/view00.png").convert("RGB").save("%s/src/ui/art/track_%s.jpg" % (REPO, a.id), quality=88)
        render(a.godot, a.id, tmp, "pano", [a.pano_at], "1024x1024")
        equirect(tmp).save("%s/src/ui/studio/photo/%s.jpg" % (REPO, a.id), quality=90)
    print("menu pictures written")


if __name__ == "__main__":
    main()
