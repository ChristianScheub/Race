"""SfM clusters in UTM32: camera poses, points, image ids."""
import json, math, sys
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import numpy as np
from common import *
from mly import load_cluster, DATA


def rodrigues(v):
    v = np.asarray(v, float); a = np.linalg.norm(v)
    if a < 1e-12:
        return np.eye(3)
    k = v / a
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K


def enu_to_utm(ref, enu):
    """Topocentric east/north/up at the reference point -> ECEF -> geodetic -> UTM32 x, y and height."""
    a, f = 6378137.0, 1 / 298.257222101
    e2 = f * (2 - f); b = a * (1 - f); ep2 = e2 / (1 - e2)
    la, lo, h0 = math.radians(ref["latitude"]), math.radians(ref["longitude"]), ref.get("altitude", 0.0)
    sl, cl, so, co = math.sin(la), math.cos(la), math.sin(lo), math.cos(lo)
    n = a / math.sqrt(1 - e2 * sl * sl)
    o = np.array([(n + h0) * cl * co, (n + h0) * cl * so, (n * (1 - e2) + h0) * sl])
    basis = np.array([[-so, co, 0], [-sl * co, -sl * so, cl], [cl * co, cl * so, sl]])  # rows east, north, up
    X = o + np.atleast_2d(enu) @ basis
    x, y, z = X[:, 0], X[:, 1], X[:, 2]
    p = np.hypot(x, y); th = np.arctan2(z * a, p * b)
    lat = np.arctan2(z + ep2 * b * np.sin(th) ** 3, p - e2 * a * np.cos(th) ** 3)
    lon = np.arctan2(y, x)
    nn = a / np.sqrt(1 - e2 * np.sin(lat) ** 2)
    h = p / np.cos(lat) - nn
    ux, uy = utm32(np.degrees(lat), np.degrees(lon))
    return np.stack([ux, uy, h], 1)


def Rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def read_cluster(cid):
    """shots: list of dicts (C utm, R utm->camera, f, k1, k2, w, h, time); pts: (n,3) utm."""
    shots, pts, cols = [], [], []
    for rec in load_cluster(cid):
        ref = rec["reference_lla"]
        for key, s in rec["shots"].items():
            R = rodrigues(s["rotation"])
            C = -R.T @ np.array(s["translation"])
            cam = rec["cameras"][s["camera"]]
            u = enu_to_utm(ref, C)[0]
            J = (enu_to_utm(ref, C + np.eye(3) * 10.0) - u).T / 10.0  # local ENU axes -> UTM axes
            U, _, Vt = np.linalg.svd(J)
            shots.append({"key": key, "C": u, "R": R @ (U @ Vt).T, "f": cam.get("focal", 0.0), "k1": cam.get("k1", 0.0),
                          "k2": cam.get("k2", 0.0), "w": cam["width"], "h": cam["height"], "time": s["capture_time"],
                          "type": cam.get("projection_type", "perspective"), "cid": cid})
        if rec.get("points"):
            p = np.array([q["coordinates"] for q in rec["points"].values()], float)
            pts.append(enu_to_utm(ref, p))
    return shots, (np.vstack(pts) if pts else np.zeros((0, 3)))


def project(shot, P, w=800, h=600):
    """World points (n,3) -> pixel (n,2) in a w x h version of the photo, depth (n,)."""
    c = (P - shot["C"]) @ shot["R"].T
    z = c[:, 2]
    zz = np.where(z > 0.1, z, np.nan)
    xn, yn = c[:, 0] / zz, c[:, 1] / zz
    r2 = xn * xn + yn * yn
    d = 1 + shot["k1"] * r2 + shot["k2"] * r2 * r2
    d = np.where((d > 0.5) & (r2 < 1.6), d, np.nan)
    m = max(w, h)
    px = w / 2 + shot["f"] * d * xn * m
    py = h / 2 + shot["f"] * d * yn * m
    return np.stack([px, py], 1), z
