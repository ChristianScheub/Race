# Track generator

`assets/tracks/<id>/` and `data/tracks/<id>.json` are produced by these scripts. So far: `harbor_night` and `alpine_pass`.

```sh
pip install bpy numpy pillow              # Python 3.13; tested with bpy 5.3.1
python build.py <work dir> [track id ...] # downloads CC0 sources and builds (harbor: bakes its light map)
python validate.py [track id ...]         # contract checks, needs numpy only
GODOT=/path/to/godot ./preview.sh <out> [mobile|forward_plus] [low|medium|high] [track id]
```

* `harbor.py` everything along the circuit, the Cycles light map bake and the data file
* `alpine.py` terrain, guardrails, forest cards (`impostor.py` renders them from a scan), landmarks
* `textures.py` textures from the Poly Haven photos plus generated signs and container paint
* `environment.py` sky, moon, lamps, quality steps, import settings
* `assets/tracks/_import/` runs on import: materials by surface name, batching, view distances
* `layouts.py` also holds the layout of the desert track that is still to come
