# Look kit for roads generated from open data

`kit.gd` is the whole interface: `material(slot)`, `mesh(kind, lod, variant)`,
`variants(kind)`, `lod_ranges(kind)`, `add_instances(parent, instances)` and
`apply_lighting(track_root, preset)` (presets `day`, `night_rain`).

## Mesh contract (generator -> kit)

Each surface of a generated mesh gets `Kit.material(slot)`. Slots: road, sideroad, pavement,
kerb, ground, plaster, stone, brick, timber, cladding, roof_tile, roof_flat, glass, frame, door,
metal, concrete.

- `UV` in metres. Walls: x along the wall, y upwards. Roofs: x along the eaves, y up the slope.
- `COLOR.rgb` base colour, **linear**; `COLOR.a` baked ambient occlusion (1 = open).
- `UV2.x` random value 0..1 per house, `UV2.y` height above ground in metres.
- `road` / `sideroad`: `UV.x` metres from the centre line (positive = right of the route),
  `UV.y` metres along the route. `UV2.x` = half width of the carriageway in metres (0 = 3.5),
  `UV2.y` = centre line: 0 dashed, 1 solid, 2 none.
- `glass`: `UV` in metres from the window's lower left corner; `COLOR.r` = window width / 4,
  `COLOR.g` = window height / 4 (used to hang curtains and blinds).

Normals are needed, tangents are not.

## Instances

Use `add_instances`: it builds chunked MultiMeshes with distance LODs, shadow settings and
contact shading. Conventions for position, yaw, scale and tint are documented at the top of `kit.gd`.
