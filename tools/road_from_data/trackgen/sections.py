"""A route is built in sections. Where two meet, the later one (driving direction) owns the joint:
it publishes position, heading, height and width of its first sample, and the earlier section is
pinned to exactly that. Each section keeps only what lies on its own side of the joint's cross
plane, and both triangulate the ground along the same border points."""
import glob, json, os

import numpy as np

REACH = 600.0  # the cross plane only cuts near the joint; elsewhere a winding road may cross it
PIN_M = 220.0
BORDER_M = 460.0  # a winding road brings ground this far from the joint within reach


class Joint:
    def __init__(self, record, sign):
        """sign +1: this section ends here and owns what is behind; -1: it starts here."""
        self.p = np.array(record["xy"])
        self.d = np.array(record["dir"])
        self.r = np.array([self.d[1], -self.d[0]])
        self.z, self.bank = record["z"], record["bank"]
        self.slope, self.edge, self.barrier = record["slope"], record["edge"], record["barrier"]
        self.sign = sign

    def owns(self, pts):
        """For points (n, 2): are they this section's?"""
        rel = np.atleast_2d(pts) - self.p
        beyond = (rel @ self.d) * self.sign > 0
        return ~(beyond & (np.linalg.norm(rel, axis=1) < REACH))

    def border(self, dgm):
        """Ground points on the cross plane, computed from the joint alone, so both sides agree."""
        off = np.concatenate([np.arange(self.edge, BORDER_M, 4.0), -np.arange(self.edge, BORDER_M, 4.0)])
        pts = self.p + self.r * off[:, None]
        road = self.z + np.clip(off, -self.edge, self.edge) * self.bank
        w = np.clip((np.abs(off) - self.edge) / 7.0, 0, 1)
        z = road * (1 - w) + dgm(pts[:, 0], pts[:, 1]) * w - 0.05
        return pts, z


def owned(joints, pts):
    keep = np.ones(len(np.atleast_2d(pts)), bool)
    for j in joints:
        keep &= j.owns(pts)
    return keep


def record(line, surf, i):
    """What a neighbouring section needs to know about sample i."""
    k = 1 if i == 0 else -1
    slope = (line.z[i + k] - line.z[i]) / (line.s[i + k] - line.s[i])
    return {"xy": line.xy[i].tolist(), "z": float(line.z[i]), "dir": line.dir[i].tolist(),
            "bank": float(line.bank[i]), "slope": float(slope), "edge": float(surf.edge[i]),
            "barrier": float(surf.barrier[i])}


def read(datadir):
    path = datadir + "/joint.json"
    return json.load(open(path)) if os.path.exists(path) else None


def hermite(s, end_value, end_rate, want_value, want_rate):
    """Correction added to the last PIN_M metres so that value and rate at the end become the wanted ones."""
    t = np.clip((s - (s[-1] - PIN_M)) / PIN_M, 0, 1)
    dv, dr = want_value - end_value, want_rate - end_rate
    return (np.multiply.outer(3 * t ** 2 - 2 * t ** 3, dv) + np.multiply.outer((t ** 3 - t ** 2) * PIN_M, dr))


def pin_plan(p, joint):
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    rate = (p[-1] - p[-3]) / (s[-1] - s[-3])
    return p + hermite(s, p[-1], rate, joint.p, joint.d)


def pin_start(p, joint):
    """pin_plan for the first sample: the same correction, walked from the other end."""
    back = Joint({"xy": joint.p, "dir": -joint.d, "z": joint.z, "bank": 0, "slope": -joint.slope,
                  "edge": joint.edge, "barrier": joint.barrier}, 1)
    return pin_plan(p[::-1], back)[::-1]


def pin_profile_start(xy, z, joint):
    back = Joint({"xy": joint.p, "dir": -joint.d, "z": joint.z, "bank": 0, "slope": -joint.slope,
                  "edge": joint.edge, "barrier": joint.barrier}, 1)
    return pin_profile(xy[::-1], z[::-1], back)[::-1]


def pin_profile(xy, z, joint):
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))])
    return z + hermite(s, z[-1], (z[-1] - z[-3]) / (s[-1] - s[-3]), joint.z, joint.slope)


def other_lines(datadir):
    """Decimated centre lines of every section but this one, for the shared horizon."""
    own = os.path.basename(datadir)
    out = []
    for f in glob.glob(os.path.dirname(datadir) + "/*/line.json"):
        if os.path.basename(os.path.dirname(f)) != own:
            out.append(np.array(json.load(open(f))))
    return out
