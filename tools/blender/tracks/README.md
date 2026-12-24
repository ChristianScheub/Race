# Track generator

Everything under `assets/tracks/` and `data/tracks/` is produced by these scripts.

```sh
pip install bpy numpy pillow              # Python 3.13; tested with bpy 5.3.1
python build.py [track_id ...]            # models, textures, sky, environment scene, JSON
python validate.py [track_id ...]         # contract checks, needs numpy only
GODOT=/path/to/godot ./preview.sh         # pictures in docs/previews/tracks/ (Xvfb + Vulkan)
```

* `path.py` centreline: a polygon with a radius per corner, sampled every ~2.5 m
* `common.py` road, curbs, barriers, terrain, start area, data files
* `props.py` instanced scenery, `textures.py` generated textures
* `harbor.py`, `alpine.py`, `desert.py` the three layouts
* `assets/tracks/_import/track_post_import.gd` runs on import: batching, view distances, glow

All random numbers are seeded, so a rebuild gives the same tracks.
