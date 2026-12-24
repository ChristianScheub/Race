"""Rebuild the tracks: python build.py [track_id ...]   (needs `pip install bpy numpy`)."""
import importlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import environment  # noqa: E402

TRACKS = {"harbor_night": "harbor", "alpine_pass": "alpine", "desert_loop": "desert"}

if __name__ == "__main__":
    for track_id in sys.argv[1:] or TRACKS:
        print("building", track_id)
        importlib.import_module(TRACKS[track_id]).build()
        environment.write(track_id)
