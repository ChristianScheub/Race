# Measured data for a track along a real road

Programs that produce `../data/b14_sulzbach/`. No language model reads single houses, nothing is placed by hand.

    export MAPILLARY_TOKEN=...            # never commit it
    export ROAD_ROUTE=route.json          # ../route.py output: ordered centre line
    export ROAD_CACHE=/some/folder        # downloads, outside the repository (about 983 MB)
    export ROAD_NAME=b14_sulzbach         # output folder below ../data; one per section
    python3 furniture.py                  # furniture.json         (1 min)
    python3 tiles.py                      # LoD2, roof pixels, camera ground heights (30 min, mostly download)
    python3 walls.py                      # wall colour observations from street photos (20 to 40 min, 4 cores)
    python3 attributes.py [--sheet x.jpg] # attributes.json and validation.json; the sheet shows photos: do not commit it

Needs `numpy`, `pillow`.

## Files

- `furniture.json`: `{type, x, y, heading?, value}`, UTM 32N metres, ordered along the route. `heading` is the compass
  direction the front faces. `value` is the Mapillary class. Positions nearer than 4.5 m to the centre line were moved
  out to 4.5 m.
- `attributes.json`: per LoD2 building within 50 m of the centre line. Colours are linear RGB albedo. `source` says
  whether the wall colour comes from photos or from a regional palette (`rule`, confidence 0). `storeys` and
  `material` are always rules from the LoD2 shape (material also uses the colour for brick). `roof_color` comes from
  the aerial photo, with a rule that turns its mauve red-brown towards brick.
- `validation.json`: agreement between independent drives, shares and palette figures.

## Limits

- Only houses that the segmentation actually sees from two drives get a photo colour (with fewer than 8 such houses on a section all walls follow the palette; agreement figures of 0 in `validation.json` then mean "not enough houses to compare"). Vegetation and rows behind the
  front row stay `rule`.
- Brightness is normalised, not measured: the overall level and the white balance are set so that the walls have a
  plausible albedo and white walls are a warm white.
- Patterned walls (half-timbering, two colours) end up as one mixed colour.
- Dark and blurred drives are skipped, rain is not detected as such.
- Furniture: the kerb distance assumes a two-lane road; on wider stretches check for objects on the outer lanes.

## Credits

© LGL, www.lgl-bw.de (dl-de/by-2-0). Street data: Mapillary contributors (CC BY-SA 4.0).
