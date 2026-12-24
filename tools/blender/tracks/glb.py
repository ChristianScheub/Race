"""Minimal GLB reader (numpy only), used by the checks."""
import json
import struct

import numpy as np

_TYPES = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
_SIZES = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


class Glb:
    def __init__(self, path):
        with open(path, "rb") as f:
            blob = f.read()
        length = struct.unpack_from("<I", blob, 12)[0]
        self.json = json.loads(blob[20:20 + length])
        self.bin = blob[28 + length:]

    def accessor(self, index):
        a = self.json["accessors"][index]
        view = self.json["bufferViews"][a["bufferView"]]
        dtype, size = _TYPES[a["componentType"]], _SIZES[a["type"]]
        start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        item = dtype().itemsize * size
        stride = view.get("byteStride", item)
        raw = np.frombuffer(self.bin, np.uint8, stride * (a["count"] - 1) + item, start)
        rows = np.lib.stride_tricks.sliding_window_view(raw, item)[::stride]
        return np.ascontiguousarray(rows).view(dtype).reshape(a["count"], size)

    def nodes(self):
        """(name, mesh index, 4x4 world matrix) for every node with a mesh."""
        def local(n):
            m = np.eye(4)
            x, y, z, w = n.get("rotation", [0, 0, 0, 1])
            rot = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
            m[:3, :3] = rot * np.array(n.get("scale", [1, 1, 1]))
            m[:3, 3] = n.get("translation", [0, 0, 0])
            return m

        out = []

        def walk(i, parent):
            n = self.json["nodes"][i]
            world = parent @ local(n)
            if "mesh" in n:
                out.append((n["name"], n["mesh"], world))
            for c in n.get("children", []):
                walk(c, world)

        for i in self.json["scenes"][self.json.get("scene", 0)]["nodes"]:
            walk(i, np.eye(4))
        return out

    def triangles(self, mesh):
        """(n, 3, 3) array of all triangles of a mesh."""
        out = []
        for p in self.json["meshes"][mesh]["primitives"]:
            pos = self.accessor(p["attributes"]["POSITION"]).astype(float)
            idx = self.accessor(p["indices"]).ravel().astype(int)
            out.append(pos[idx].reshape(-1, 3, 3))
        return np.concatenate(out)
