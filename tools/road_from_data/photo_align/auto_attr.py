"""Attributes without any LLM: LoD2 + aerial photo + pixel statistics + two small open models on CPU.
Written and frozen before anybody looked at a facade cutout of the chosen houses.
usage: python3 auto_attr.py  -> data/attr_auto.json (nothing about the content is printed)"""
import json, math, os, sys, time, hashlib
SP = __import__("os").environ["ROAD_DATA"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import onnxruntime as ort
from tokenizers import Tokenizer
from houseinfo import lod2_attributes, roof_colour_from_dop

MD = SP + "/data/model"
CUT = SP + "/data/cutouts"
BUILDING, ROAD = 2, 4

opt = ort.SessionOptions(); opt.intra_op_num_threads = 4
_sess = {}


def sess(name):
    if name not in _sess:
        _sess[name] = ort.InferenceSession(f"{MD}/{name}", opt, providers=["CPUExecutionProvider"])
    return _sess[name]


# ---------------- SigLIP zero-shot ----------------
CLASSES = {
    "material": {
        "plaster": ["a house with a smooth plastered painted wall", "a house facade with stucco"],
        "half_timber": ["a german half timbered house with dark wooden beams", "a fachwerk house"],
        "brick": ["a house with a brick wall facade", "a clinker brick facade"],
        "stone": ["a building with a natural stone wall", "a sandstone facade"],
        "wood": ["a building clad with wooden boards", "a barn with a timber plank facade"],
        "panel": ["a building clad with metal sheets", "a facade covered with shingles or fibre cement panels"],
    },
    "shutters": {
        "yes": ["a house facade with window shutters", "windows with wooden shutters on both sides"],
        "no": ["a house facade with plain windows without shutters", "windows without shutters"],
    },
    "ground": {
        "shopfront": ["a shop front with large display windows and a sign", "a store on the ground floor"],
        "garage": ["garage doors on the ground floor", "a building with a large garage door"],
        "windows": ["an ordinary house ground floor with small windows and a front door", "a residential ground floor"],
        "blank": ["a blank wall without windows or doors", "a closed plain wall"],
    },
}
_text = {}


def text_embeddings():
    if _text:
        return _text
    tok = Tokenizer.from_file(f"{MD}/tokenizer.json")
    s = sess("siglip_text_q.onnx")
    for attr, classes in CLASSES.items():
        for name, prompts in classes.items():
            ids = []
            for p in prompts:
                e = tok.encode(p).ids[:64]
                ids.append(e + [1] * (64 - len(e)))
            out = s.run(["pooler_output"], {"input_ids": np.array(ids, np.int64)})[0]
            out /= np.linalg.norm(out, axis=1, keepdims=True)
            v = out.mean(0)
            _text[(attr, name)] = v / np.linalg.norm(v)
    return _text


def zero_shot(img, attr):
    x = np.asarray(img.convert("RGB").resize((224, 224), Image.BICUBIC), np.float32) / 255.0
    x = ((x - 0.5) / 0.5).transpose(2, 0, 1)[None]
    v = sess("siglip_vision_q.onnx").run(["pooler_output"], {"pixel_values": x})[0][0]
    v /= np.linalg.norm(v)
    names = list(CLASSES[attr])
    z = np.array([117.0 * float(v @ text_embeddings()[(attr, n)]) for n in names])
    p = np.exp(z - z.max()); p /= p.sum()
    k = int(p.argmax())
    return names[k], float(p[k])


# ---------------- OWLv2 window / door detector ----------------
QUERIES = ["a window", "a door", "a garage door", "a shop window"]
THRESH = 0.15


def detect(img):
    """Boxes (x0,y0,x1,y1 in pixels of img, score, query index)."""
    tok = Tokenizer.from_file(f"{MD}/owl_tokenizer.json")
    ids = []
    mask = []
    for q in QUERIES:
        e = tok.encode(q).ids[:16]
        ids.append(e + [0] * (16 - len(e))); mask.append([1] * len(e) + [0] * (16 - len(e)))
    W, H = img.size
    side = max(W, H)
    pad = Image.new("RGB", (side, side), (128, 128, 128)); pad.paste(img, (0, 0))
    x = np.asarray(pad.resize((960, 960), Image.BICUBIC), np.float32) / 255.0
    x = ((x - [0.48145466, 0.4578275, 0.40821073]) / [0.26862954, 0.26130258, 0.27577711]).astype(np.float32).transpose(2, 0, 1)[None]
    s = sess("owlv2_q.onnx")
    logits, boxes = s.run(["logits", "pred_boxes"], {"input_ids": np.array(ids, np.int64), "attention_mask": np.array(mask, np.int64), "pixel_values": x})
    score = 1 / (1 + np.exp(-logits[0]))
    best = score.max(1); q = score.argmax(1)
    out = []
    for i in np.nonzero(best > THRESH)[0]:
        cx, cy, w, h = boxes[0, i] * side
        out.append((float(cx - w / 2), float(cy - h / 2), float(cx + w / 2), float(cy + h / 2), float(best[i]), int(q[i])))
    out.sort(key=lambda b: -b[4])
    keep = []
    for b in out:
        def iou(a, c):
            ix = max(0, min(a[2], c[2]) - max(a[0], c[0])); iy = max(0, min(a[3], c[3]) - max(a[1], c[1]))
            i = ix * iy
            return i / max((a[2]-a[0])*(a[3]-a[1]) + (c[2]-c[0])*(c[3]-c[1]) - i, 1e-6)
        def contained(a, c):
            ix = max(0, min(a[2], c[2]) - max(a[0], c[0])); iy = max(0, min(a[3], c[3]) - max(a[1], c[1]))
            return ix * iy / max(min((a[2]-a[0])*(a[3]-a[1]), (c[2]-c[0])*(c[3]-c[1])), 1e-6)
        if all(iou(b, k) < 0.3 and contained(b, k) < 0.7 for k in keep):
            keep.append(b)
    return keep


# ---------------- colour ----------------
def rgb2lab(c):
    c = c / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    x = c @ M.T / [0.9505, 1.0, 1.089]
    f = np.where(x > 0.008856, np.cbrt(x), 7.787 * x + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def wall_colour(rgb, valid, road_rgb, eave_row):
    """Dominant colour of the visible wall below the eave, lifted out of the overcast light with the road as grey card."""
    v = valid.copy()
    v[:eave_row] = False
    px = rgb[v].astype(float)
    if len(px) < 300:
        px = rgb[valid].astype(float)
    if len(px) < 100:
        return None, 0.0
    gain = np.ones(3)
    if road_rgb is not None:
        road = np.array(road_rgb, float)
        gain = np.clip(105.0 / np.maximum(road, 1), 0.75, 1.9)
    px = np.clip(px[::max(len(px) // 6000, 1)] * gain, 0, 255)
    lab = rgb2lab(px)
    rng = np.random.default_rng(1)
    cen = lab[rng.choice(len(lab), 4, replace=False)]
    for _ in range(25):
        k = ((lab[:, None] - cen[None]) ** 2).sum(2).argmin(1)
        cen = np.array([lab[k == i].mean(0) if (k == i).any() else cen[i] for i in range(4)])
    share = np.array([(k == i).mean() for i in range(4)])
    weight = share * np.where(cen[:, 0] < 30, 0.4, 1.0) * np.where(cen[:, 0] > 55, 1.3, 1.0)
    i = int(weight.argmax())
    col = np.median(px[k == i], 0)
    return "#%02x%02x%02x" % tuple(int(round(c)) for c in col), float(share[i])


def attr(v, c, q):
    return {"v": v, "c": round(float(c), 2), "q": q}


def face_attributes(tag, info, timing):
    meta_path = f"{CUT}/{tag}.json"
    if not os.path.exists(meta_path):
        return None
    meta = json.load(open(meta_path))
    rgb = np.asarray(Image.open(f"{CUT}/{tag}.png").convert("RGB"))
    cls = np.asarray(Image.open(f"{CUT}/{tag}_cls.png"))
    valid = cls == BUILDING
    ppm = meta["ppm"]
    H, W = valid.shape
    visible = float(valid.sum() / max(meta["inside_px"], 1))
    if valid.sum() < 400:
        return None
    ys, xs = np.nonzero(valid)
    box = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    med = np.median(rgb[valid], axis=0).astype(np.uint8)
    filled = np.where(valid[..., None], rgb, med[None, None])
    crop = Image.fromarray(filled).crop(box)
    t = time.process_time()
    eave_row = max(int(H - (meta["eave"] - meta["ground"] + 0.0) * ppm), 0)
    col, colc = wall_colour(rgb, valid, meta.get("road_rgb"), eave_row)
    timing["colour"] += time.process_time() - t
    out = {"visible": round(visible, 2)}
    if col:
        out["wall_color"] = attr(col, min(1.0, colc * visible * 2), "photo")
    t = time.process_time()
    m, mc = zero_shot(crop, "material"); out["material"] = attr(m, mc, "photo")
    s, sc = zero_shot(crop, "shutters"); out["shutters"] = attr(s == "yes", sc, "photo")
    low = Image.fromarray(filled).crop((box[0], max(box[1], H - int(3.2 * ppm)), box[2], box[3])) if box[3] - max(box[1], H - int(3.2 * ppm)) > ppm else crop
    g, gc = zero_shot(low, "ground"); out["ground_floor"] = attr(g, gc, "photo")
    timing["siglip"] += time.process_time() - t
    t = time.process_time()
    up = 4 if max(W, H) < 500 else 2
    pic = Image.fromarray(np.where((cls > 0)[..., None], rgb, med[None, None]).astype(np.uint8))
    boxes = detect(pic.resize((W * up, H * up), Image.BICUBIC))
    timing["owl"] += time.process_time() - t
    wins, doors, garages = [], [], []
    for x0, y0, x1, y1, sc_, q in boxes:
        x0, y0, x1, y1 = (v / up / ppm for v in (x0, y0, x1, y1))
        w, h = x1 - x0, y1 - y0
        cx, cz = (x0 + x1) / 2, H / ppm - (y0 + y1) / 2  # metres from left edge / above ground
        r = [round(cx, 2), round(cz, 2), round(w, 2), round(h, 2), round(sc_, 2)]
        if not (0 <= cx <= W / ppm and cz > 0):
            continue
        if q in (0, 3) and 0.35 <= w <= 3.5 and 0.35 <= h <= 2.6:
            wins.append(r)
        elif q == 1 and 0.6 <= w <= 2.5 and 1.5 <= h <= 3.2 and cz < 2.2:
            doors.append(r)
        elif q == 2 and 1.8 <= w <= 6.0 and 1.6 <= h <= 3.5 and cz < 2.3:
            garages.append(r)
    conf = min(1.0, visible * (np.mean([w[4] for w in wins]) * 3 if wins else 0.0))
    out["windows_boxes"] = attr(wins, conf, "photo")
    out["door_boxes"] = attr(doors, 0.4 if doors else 0.0, "photo")
    out["garage_boxes"] = attr(garages, 0.4 if garages else 0.0, "photo")
    return out


def main():
    sel = json.load(open(SP + "/data/selection.json"))["houses"]
    t0 = time.process_time()
    text_embeddings()
    setup = time.process_time() - t0
    res = {}
    for h in sel:
        timing = {"colour": 0.0, "siglip": 0.0, "owl": 0.0, "lod2_dop": 0.0}
        t = time.process_time()
        info = lod2_attributes(h["id"])
        roof_col = roof_colour_from_dop(h["id"])
        timing["lod2_dop"] = time.process_time() - t
        w = time.time()
        r = {"roof_shape": attr(info["roof_shape"], 0.95, "lod2"), "storeys": attr(info["storeys"], 0.7, "lod2"),
             "roof_color": attr(roof_col, 0.8, "luftbild")}
        for face in ("front", "side"):
            a = face_attributes(f"{h['name']}_{face}", info, timing)
            if a:
                r[face] = a
        r["_cpu_s"] = {k: round(v, 2) for k, v in timing.items()}
        r["_wall_s"] = round(time.time() - w, 2)
        res[h["name"]] = r
        print(h["name"], "cpu", r["_cpu_s"], "wall", r["_wall_s"], flush=True)
    res["_meta"] = {"setup_cpu_s": round(setup, 1), "source_sha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(),
                    "models_mb": {f: round(os.path.getsize(f"{MD}/{f}") / 1e6, 1) for f in ("siglip_vision_q.onnx", "siglip_text_q.onnx", "owlv2_q.onnx")},
                    "written": time.strftime("%Y-%m-%d %H:%M:%S")}
    json.dump(res, open(SP + "/data/attr_auto.json", "w"), indent=1)


main()
