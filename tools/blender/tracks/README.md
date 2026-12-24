# Track generator

`assets/tracks/<id>/` and `data/tracks/<id>.json` are produced by these scripts. So far: `harbor_night`.

```sh
pip install bpy numpy pillow              # Python 3.13; tested with bpy 5.3.1
python build.py <work dir>                # downloads CC0 sources, builds, bakes the light map
python validate.py                        # contract checks, needs numpy only
GODOT=/path/to/godot ./preview.sh <out> [mobile|forward_plus] [low|medium|high]
```

* `harbor.py` everything along the circuit, the Cycles light map bake and the data file
* `textures.py` textures from the Poly Haven photos plus generated signs and container paint
* `environment.py` sky, moon, lamps, quality steps, import settings
* `assets/tracks/_import/` runs on import: materials by surface name, batching, view distances
* `layouts.py` also holds the layouts of the two tracks that are still to come
