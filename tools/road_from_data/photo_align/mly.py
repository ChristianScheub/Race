"""Mapillary detections (semantic polygons) and SfM clusters, decoded without third-party libraries."""
import base64, json, os, sys, zlib, math
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw
from geo import utm32, SP
from mlyapi import get

DATA = SP + "/data"
# class codes of the combined mask
OTHER, SKY, BUILDING, VEG, ROAD, TERRAIN, OBJECT, VEHICLE, EGO, WALL = range(10)
CODE = {"nature--sky": SKY, "construction--structure--building": BUILDING, "nature--vegetation": VEG,
        "construction--flat--road": ROAD, "construction--flat--sidewalk": ROAD, "nature--terrain": TERRAIN,
        "construction--flat--service-lane": ROAD, "construction--flat--driveway": ROAD, "construction--flat--parking": ROAD,
        "construction--flat--parking-aisle": ROAD, "construction--flat--crosswalk-plain": ROAD,
        "construction--barrier--wall": WALL, "construction--barrier--fence": WALL, "construction--barrier--retaining-wall": WALL,
        "construction--barrier--guard-rail": WALL, "nature--mountain": TERRAIN}


def _varint(b, i):
    r = s = 0
    while True:
        c = b[i]; i += 1
        r |= (c & 0x7f) << s
        if c < 128:
            return r, i
        s += 7


def _fields(b):
    i = 0
    while i < len(b):
        k, i = _varint(b, i)
        f, w = k >> 3, k & 7
        if w == 0:
            v, i = _varint(b, i)
        elif w == 2:
            n, i = _varint(b, i); v = b[i:i + n]; i += n
        elif w == 1:
            v = b[i:i + 8]; i += 8
        else:
            v = b[i:i + 4]; i += 4
        yield f, v


def decode_rings(b64):
    """MVT geometry -> list of rings in 0..1 image coordinates."""
    rings = []
    for f, layer in _fields(base64.b64decode(b64)):
        if f != 3:
            continue
        feats, extent = [], 4096
        for g, v in _fields(layer):
            if g == 2:
                feats.append(v)
            elif g == 5:
                extent = v
        for feat in feats:
            geom = b""
            for g, v in _fields(feat):
                if g == 4:
                    geom = v
            i, x, y, ring = 0, 0, 0, []
            while i < len(geom):
                cmd, i = _varint(geom, i)
                op, n = cmd & 7, cmd >> 3
                if op == 7:
                    if len(ring) >= 3:
                        rings.append(np.array(ring, float) / extent)
                    ring = []
                    continue
                for _ in range(n):
                    dx, i = _varint(geom, i); dy, i = _varint(geom, i)
                    x += (dx >> 1) ^ -(dx & 1); y += (dy >> 1) ^ -(dy & 1)
                    if op == 1:
                        ring = []
                    ring.append((x, y))
    return rings


def detections(iid):
    path = f"{DATA}/det/{int(iid)}.json"
    if os.path.exists(path):
        return json.load(open(path))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    j = get(f"{int(iid)}/detections", fields="value,geometry").get("data", [])
    out = [{"value": d["value"], "geometry": d["geometry"]} for d in j]
    json.dump(out, open(path, "w"))
    return out


def classmask(iid, w=800, h=600):
    """uint8 (h,w) combined segmentation mask; None if Mapillary has no segmentation for the image."""
    path = f"{DATA}/mask/{int(iid)}_{w}x{h}.npz"
    if os.path.exists(path):
        m = np.load(path)["m"]
        return m if m.size else None
    os.makedirs(os.path.dirname(path), exist_ok=True)
    det = detections(iid)
    classes = {d["value"] for d in det}
    if not ({"construction--structure--building", "nature--sky"} & classes):
        np.savez_compressed(path, m=np.zeros(0, np.uint8))
        return None
    mask = np.zeros((h, w), np.uint8)

    def prio(v):
        c = CODE.get(v)
        if c == SKY: return 1
        if c in (ROAD, TERRAIN): return 2
        if c == BUILDING: return 3
        if c == WALL: return 4
        if c == VEG: return 5
        return 6

    for d in sorted(det, key=lambda d: prio(d["value"])):
        v = d["value"]
        if v.startswith("void--ego"):
            code = EGO
        elif v in CODE:
            code = CODE[v]
        elif v.startswith("object--vehicle") or v.startswith("human"):
            code = VEHICLE
        elif v.startswith("object--") and not v.startswith("object--traffic-sign--information"):
            code = OBJECT
        else:
            continue
        acc = np.zeros((h, w), bool)
        for ring in decode_rings(d["geometry"]):
            im = Image.new("1", (w, h))
            ImageDraw.Draw(im).polygon([(float(x * w), float(y * h)) for x, y in ring], fill=1)
            acc ^= np.array(im)
        mask[acc] = code
    np.savez_compressed(path, m=mask)
    return mask


def load_cluster(cid):
    raw = open(f"{DATA}/clusters/{int(cid)}.z", "rb").read()
    o = json.loads(zlib.decompress(raw))
    return o if isinstance(o, list) else [o]
