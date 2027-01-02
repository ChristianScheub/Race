"""Do two neighbouring sections meet? Compares the ground vertices both have on the cross plane.

    python3 check_joint.py --a b14_mainhardt --b b14_sulzbach [--cache DIR]"""
import argparse, json, os, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def border_vertices(build, joint, frame):
    """Godot positions of the ground vertices lying on the joint's cross plane."""
    index = json.load(open(build + "/index.json"))
    p = np.array([joint["xy"][0] - frame[0], -(joint["xy"][1] - frame[1])])
    d = np.array([joint["dir"][0], -joint["dir"][1]])
    found = []
    for chunk in index["chunks"]:
        blob = open("%s/chunks/%03d.bin" % (build, chunk["id"]), "rb").read()
        for name, surfaces in chunk["nodes"].items():
            if not name.startswith("ground"):
                continue
            for s in surfaces:
                v = np.frombuffer(blob, np.float32, s["vertices"] * 14, s["v_off"]).reshape(-1, 14)[:, :3]
                v = v + np.array(chunk["origin"], np.float32)
                rel = v[:, [0, 2]] - p
                on = (np.abs(rel @ d) < 0.05) & (np.linalg.norm(rel, axis=1) < 300)
                found.append(v[on])
    return np.unique(np.round(np.concatenate(found), 2), axis=0) if found else np.zeros((0, 3))


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--a", required=True)
    a.add_argument("--b", required=True)
    a.add_argument("--cache", default=os.path.expanduser("~/.cache/road_from_data"))
    args = a.parse_args()
    record = json.load(open("%s/data/%s/joint.json" % (HERE, args.b)))
    va = border_vertices("%s/%s/build" % (args.cache, args.a), record["start"], record["frame"])
    vb = border_vertices("%s/%s/build" % (args.cache, args.b), record["start"], record["frame"])
    from scipy.spatial import cKDTree
    d, i = cKDTree(vb[:, [0, 2]]).query(va[:, [0, 2]])
    shared = d < 0.05
    gap = np.abs(va[shared, 1] - vb[i[shared], 1])
    ok = shared.mean() > 0.95 and gap.max() < 0.05
    print("%s  border vertices %d / %d, shared %.0f %%, largest height difference %.3f m"
          % ("ok" if ok else "FAIL", len(va), len(vb), shared.mean() * 100, gap.max() if len(gap) else -1))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
