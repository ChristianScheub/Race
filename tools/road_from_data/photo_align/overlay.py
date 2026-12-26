"""Check picture: LoD2 edges on photos, Mapillary pose (left) vs corrected pose (right)."""
import sys, json, random
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw
from sfm import *
from scene import Scene, camera_planes, clip, to_pixels
from photo import load_photo


def wire(img, scene, C, R, f, k1, k2, col):
    W, H = img.size
    d = ImageDraw.Draw(img)
    cam = (scene.V - C) @ R.T
    planes = camera_planes(f, k1, k2, W, H)
    for i in range(len(scene.start)):
        if np.linalg.norm(scene.bc[i] - C[:2]) > 130 or (C - scene.p0[i]) @ scene.n[i] < -0.05:
            continue
        p = clip(cam[scene.start[i]:scene.start[i] + scene.count[i]], planes)
        if p is None:
            continue
        q = to_pixels(p, f, k1, k2, W, H)
        d.line([tuple(v) for v in q] + [tuple(q[0])], fill=col, width=2)


if __name__ == "__main__":
    al = json.load(open(DATA + "/align.json"))
    near = {i["id"]: i for i in json.load(open(DATA + "/near.json"))["near"]}
    rng = random.Random(int(sys.argv[2]))
    th, n = float(sys.argv[1]), int(sys.argv[3])
    good = sorted([r for r in al if r["iou_after"] >= th], key=lambda r: (r["cid"], r["cx"]))
    rows = []
    for r in rng.sample(good, n):
        iid = rng.choice(sorted(r["poses"]))
        p = r["poses"][iid]
        shots, P = read_cluster(r["cid"])
        ts = np.array([s["time"] for s in shots])
        s = shots[int(np.abs(ts - near[iid]["captured_at"] / 1000).argmin())]
        C0 = s["C"].copy(); C0[2] = TER(C0[0], C0[1]) + 1.45
        im = load_photo(iid).resize((960, 720))
        scene = Scene(np.array([r["cx"], 5428080]), 220.0)
        a, b = im.copy(), im.copy()
        wire(a, scene, C0, s["R"], s["f"], s["k1"], s["k2"], (255, 60, 60))
        wire(b, scene, np.array(p["C"]), np.array(p["R"]), p["f"], p["k1"], p["k2"], (60, 255, 90))
        row = Image.new("RGB", (1930, 720), (255, 255, 255)); row.paste(a, (0, 0)); row.paste(b, (970, 0))
        ImageDraw.Draw(row).text((975, 6), f'{r["cid"]} x{r["cx"]} iou {r["iou_after"]:.2f} img {iid}', fill=(255, 255, 0))
        rows.append(row)
    out = Image.new("RGB", (1930, 730 * len(rows)), (255, 255, 255))
    for i, row in enumerate(rows):
        out.paste(row, (0, 730 * i))
    out.save(DATA + f"/explore/overlay_{sys.argv[2]}.jpg", quality=80)
