# Look kit for roads generated from open data

`kit.gd` is the whole interface: `material(slot)`, `mesh(kind, lod, variant)`,
`variants(kind)`, `lod_ranges(kind)`, `add_instances(parent, instances)` and
`apply_lighting(track_root, preset)` (presets `day`: broken cloud with sun, `day_overcast`, `night_rain`).

## Mesh contract (generator -> kit)

Each surface of a generated mesh gets `Kit.material(slot)`. Slots: road, sideroad, pavement,
kerb, ground, plaster, stone, brick, timber, cladding, roof_tile, roof_flat, glass, frame, door,
metal, concrete.

- `UV` in metres. Walls: x along the wall, y upwards. Roofs: x along the eaves, y up the slope.
- `COLOR.rgb` base colour, **linear**; `COLOR.a` baked ambient occlusion (1 = open).
- `UV2.x` random value 0..1 per house, `UV2.y` height above ground in metres.
- `road` / `sideroad`: `UV.x` metres from the centre line (positive = right of the route),
  `UV.y` metres along the route. `UV2.x` = half width of the carriageway in metres (0 = 3.5),
  `UV2.y` = centre line: 0 dashed, 1 solid, 2 none;
  add 4 where a kerb borders the road (no gravel at the asphalt edge there).
- `glass`: `UV` in metres from the window's lower left corner; `COLOR.r` = window width / 4,
  `COLOR.g` = window height / 4 (used to hang curtains and blinds).

Normals are needed, tangents are not.

## Instances

Use `add_instances`: it builds chunked MultiMeshes with distance LODs, shadow settings and
contact shading. Conventions for position, yaw, scale and tint are documented at the top of `kit.gd`.

## Instances, LODs and quality

`add_instances` only records the instances; one manager draws all of them with one MultiMesh per model
and LOD, sorted by 24 m cell around the camera, and removes them when their parent is freed.
`Kit.set_quality(node, 0..3)` overrides the level taken from the `Graphics` autoload. The kind
`delineator` (marker post, reflector towards +Z) exists too.

**Origin shifting:** keep the instances below the nodes that are shifted (the chunks). The kit keeps
no world position of its own; manager and night lamps follow when those nodes move.
The world moves in whole steps of 2048 m along x and z (`WORLD_STEP` in `shaders/tiled.gdshaderinc`). Patterns
laid out in world space must repeat exactly in that step: use `tiled()`, `tiled_cell()` and `world_wave()`
instead of dividing a world position (`tests/core/test_world_patterns.gd` checks it).

## What the generator should know

- **Parked cars** near the camera are the game's own saloon; tint = paint, so pass muted colours.
- **guard_rail**: the beam faces local -X. On the right of the road use the road heading, on the left heading + 180.
- **Signs** face traffic whose driving heading equals `yaw`. Pass the value of the map data as
  `text` (`regulatory--maximum-speed-limit-50--g1`; kind `sign`, or the older shape kinds): the kit has a
  face for the usual German signs (`tools/road_from_data/look/signs.py`) and places none for other
  values. Up to three values on one post: one per line in `text`, top to bottom. `sign_town`, `sign_town_end` and `sign_way` (yellow direction plate) are lettered with
  `text`, one name per line, from open data.
- **Grass density** that closes a verge: one `grass` every 0.9 m along per 0.8 m of width. Keep it within
  about 8 m of the kerb; the `ground` material carries the meadow beyond that.
- **Forest edge** that reads as a wood, from the road outwards: `bush` every 1.7 m (scale 0.7-1.6),
  small `tree_broad` (scale 0.6-0.85) every 7 m, full-size ones every 3.4 m in two rows, some `tree_conifer`.
- `tree_broad`, `bush` etc. pick a species from their position; nothing needs to be passed.
- **petrol_station**: no brand; origin in the middle of the forecourt on the ground, `yaw` = heading from
  the forecourt towards the road, footprint 20 x 17 m (pylon at the front right). Colours from the position,
  `text` "shop" adds a shop (by default none: the map data
  has the building). Keep buildings and plants out of the footprint. A parked car comes
  with it.
- **Road paint** (`mark_arrow`, `mark_stop`, `mark_yield`, `mark_hatch`) and **island**: origin on the road
  surface, `yaw` = driving direction. `mark_arrow` takes `text` "0".."4": straight, left, right, straight
  and right, straight and left. Arrows are 7.5 m long; other sizes: see `marks.gd`.
- **curve_board**: red and white chevron board, `yaw` = driving direction of the traffic addressed, `text`
  "right", "left", "right-row" or "left-row" (four plates, for the far side of a T-junction).
- **sign_way** (yellow direction plates): `left|Name 6`, `right|Name` or `ahead|Name` per line, one plate
  each, at most 3; without a direction no plate.

## Rebuilding the assets

`tools/road_from_data/look/build.sh <cache> <godot>` downloads the Poly Haven scans (CC0) and writes
`tex/`. `tools/road_from_data/look/render.sh <out> [day|night_rain] [views] [godot]` renders the test road
(`testscene.gd`) with the Mobile renderer.

## Night

`apply_lighting(root, "night_rain")` must be called after the instances are placed (it needs the lamp
positions). It wets all surfaces, mirrors the 24 nearest lamps in the road, moves 6 spot lights and halos
along with the camera and adds drops on the lens. `Kit.set_lens_drops(root, false)` switches the drops off;
make it a setting. The player car's headlights are the car's business. Call `apply_lighting` again with
"day" to switch back.
