"""Downloads of the third-party source files, pinned by SHA-256.

Authors and licences are listed in docs/ASSET_QUELLEN.md.
"""

import hashlib
import urllib.request
from pathlib import Path

CACHE = Path(__file__).resolve().parent / ".cache"

KHRONOS = ("https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/"
           "Models/CarConcept/glTF-Binary/")
HDRI = "https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/2k/"
OBJAVERSE = "https://huggingface.co/datasets/allenai/objaverse/resolve/main/glbs/"

FILES = {
    # "Generic Electric sedan vector" by Antonis_zks, CC BY 4.0
    "saloon.glb": (OBJAVERSE, "20548c667165267210524a84f86fde477072e5f4bb0bfefb05ae8ede83d900b7"),
    "CarConcept.glb": (KHRONOS, "c272098089d78c5cd9fd9f24ff50ee8acf8d932c55f2d55fc10adb6c8998966b"),
    "quarry_01_2k.hdr": (HDRI, "14afaff71929dbb29624277100e03700925420f3c016e032a6d494672c34a7b4"),
}


# files served under another name than the one they are cached as
REMOTE = {"saloon.glb": "000-013/95f32d0d23bf4db48b1b28843385685f.glb"}


def fetch(name):
    base, digest = FILES[name]
    path = CACHE / name
    if not path.exists():
        CACHE.mkdir(exist_ok=True)
        request = urllib.request.Request(base + REMOTE.get(name, name), headers={"User-Agent": "car-build"})
        with urllib.request.urlopen(request) as response:
            path.write_bytes(response.read())
    found = hashlib.sha256(path.read_bytes()).hexdigest()
    if found != digest:
        raise RuntimeError("%s: unexpected content (sha256 %s)" % (name, found))
    return path
