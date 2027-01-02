#!/usr/bin/env python3
"""Sets the import of the kit's textures to compressed (ASTC/ETC2) with mip maps.
Usage: imports.py <tex dir>   (after one `godot --import`, then import again)"""
import glob
import os
import re
import sys

for path in glob.glob(os.path.join(sys.argv[1], "*.import")):
    with open(path) as f:
        text = f.read()
    if 'importer="texture"' not in text:
        continue
    # the sky stays uncompressed: block compression shows as steps in smooth clouds
    mode = "0" if os.path.basename(path) == "sky.jpg.import" else "2"
    for key, value in (("compress/mode", mode), ("mipmaps/generate", "true"), ("detect_3d/compress_to", "0")):
        text = re.sub(rf"^{key}=.*$", f"{key}={value}", text, flags=re.M)
    with open(path, "w") as f:
        f.write(text)
