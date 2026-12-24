"""Downloads of the third-party source files, pinned by SHA-256.

Authors and licences are listed in docs/ASSET_QUELLEN.md.
"""

import hashlib
import urllib.request
from pathlib import Path

CACHE = Path(__file__).resolve().parent / ".cache"

KHRONOS = ("https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/"
           "Models/CarConcept/glTF-Binary/")
HDRI = "https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/textures/equirectangular/"

FILES = {
    "CarConcept.glb": (KHRONOS, "c272098089d78c5cd9fd9f24ff50ee8acf8d932c55f2d55fc10adb6c8998966b"),
    "venice_sunset_1k.hdr": (HDRI, "0e72ed46b5316cb5fb67fc81ff85b024a09146fd89ef3811a8d2299647ada118"),
    "quarry_01_1k.hdr": (HDRI, "a3101f0ae89ed847dbed88da3ffa3ddb17b5acf8063099b26ceae08f640eea9b"),
    "pedestrian_overpass_1k.hdr": (HDRI, "3d2c4068676cfead5dce9a12896cf1ebcac4e97914938e3c2987b70cad4e4c4a"),
}


def fetch(name):
    base, digest = FILES[name]
    path = CACHE / name
    if not path.exists():
        CACHE.mkdir(exist_ok=True)
        urllib.request.urlretrieve(base + name, path)
    found = hashlib.sha256(path.read_bytes()).hexdigest()
    if found != digest:
        raise RuntimeError("%s: unexpected content (sha256 %s)" % (name, found))
    return path
