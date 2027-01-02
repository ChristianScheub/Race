"""The corridor cache written by prepare.py, as samplers in world coordinates (UTM 32N)."""
import glob, json, os, pickle

import numpy as np

import geodata


class Data:
    def __init__(self, work, line):
        self.work = work
        tiles = [pickle.load(open(f, "rb")) for f in sorted(glob.glob(work + "/tile_*.pkl"))]
        xs = [t["tile"][0] * 1000.0 for t in tiles]
        ys = [t["tile"][1] * 1000.0 for t in tiles]
        box = (min(xs), min(ys), max(xs) + 2000, max(ys) + 2000)
        self.dgm = geodata.Raster(box, 1.0)
        self.dom = geodata.Raster(box, 1.0)
        self.dop = geodata.Raster(box, 1.0, 3, np.uint8)
        self.buildings = []
        for t in tiles:
            x0, y0 = t["tile"][0] * 1000.0, t["tile"][1] * 1000.0
            mask = np.unpackbits(t["mask"]).reshape(2000, 2000).astype(bool)
            col, row = int(x0 - box[0]), int(box[3] - (y0 + 2000))
            for raster, key in ((self.dgm, "dgm"), (self.dom, "dom"), (self.dop, "dop")):
                raster.d[row:row + 2000, col:col + 2000][mask] = t[key][mask]
            self.buildings += t["buildings"]
        self.buildings.sort(key=lambda b: b["id"])
        # cells without data take the nearest measured height, so that sampling never drops to 0
        from scipy.ndimage import distance_transform_edt
        empty = self.dgm.d <= 0
        idx = distance_transform_edt(empty, return_distances=False, return_indices=True)
        self.dgm.d = self.dgm.d[idx[0], idx[1]]
        self.dom.d = np.where(self.dom.d <= 0, self.dgm.d, self.dom.d)
        x, y = geodata.utm32([p[1] for p in line], [p[0] for p in line])
        self.raw_line = np.stack([x, y], 1)
