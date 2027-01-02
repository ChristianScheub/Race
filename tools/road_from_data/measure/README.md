# Measured data for a track along a real road

Programs that produce `../data/b14_sulzbach/`. No language model reads single houses, nothing is placed by hand.

    export MAPILLARY_TOKEN=...            # never commit it
    export ROAD_ROUTE=route.json          # ../route.py output: ordered centre line
    export ROAD_CACHE=/some/folder        # downloads, outside the repository (about 1 GB per section)
    export ROAD_NAME=b14_sulzbach         # output folder below ../data; one per section
    python3 furniture.py                  # furniture.json         (1 min)
    python3 tiles.py                      # LoD2, roof pixels, camera ground heights (30 min, mostly download)
    python3 walls.py                      # wall colour observations from street photos (20 to 40 min, ROAD_WORKERS=4)
    export ROAD_POOL=/cache/a:/cache/b    # optional: caches of the neighbouring sections, after walls.py ran for all
    python3 attributes.py [--sheet x.jpg] # attributes.json and validation.json; the sheet shows photos: do not commit it

Needs `numpy`, `pillow`.

## Files

- `furniture.json`: `{type, x, y, heading?, value}`, UTM 32N metres, ordered along the route. `heading` is the compass
  direction the front faces. `value` is the Mapillary class. Positions nearer than 4.5 m to the centre line were moved
  out to 4.5 m.
- `attributes.json`: per LoD2 building within 50 m of the centre line. Colours are linear RGB albedo. `source` says
  whether the wall colour comes from photos or from a regional palette (`rule`, confidence 0). `drives` is the number
  of independent trips behind a photo colour. `storeys` and `material` are always rules from the LoD2 shape (material
  also uses the colour for brick). `roof_color` comes from the aerial photo, with a rule that turns its mauve
  red-brown towards brick.
- `validation.json`: shares, agreement between independent drives, held-out tests and palette figures. `groups` counts
  main houses (floor area from 60 m2), garages and sheds, and other structures (bridges, canopies) separately, with the
  step where the remaining houses were `lost`.

## How a wall gets its colour

1. All photos within about 95 m of the route, side streets included. For every house the best photos of the best drives
   are read; houses with fewer than 8 good drives get further rounds. In each photo that was read, all other houses in
   view are read too.
2. Light and camera are removed per trip and drive, so that drives agree on the houses they share: one gain, plus a
   slope for walls the sun shines on (from date, time and wall direction). Hue is corrected less than brightness.
   Every section then gets the same typical wall brightness; real differences between sections are lost.
3. The wall colour is the weighted mean of all drives; more photos and more pixels weigh more.
4. Each colour gets an expected error (dE) from its weight, the spread of its drives and the number of houses these
   drives share with others. The formula was fitted to held-out trips. Up to 10 the colour is used, also from a single
   drive (at least 3 photos); above that the house keeps the palette. `wall_confidence` = 1 - expected error / 20,
   where 20 is the typical error of a palette colour.
5. Held-out test: colours from one or two trips against three or more other trips of the same house. A section where
   fewer than 8 houses can be tested this way keeps the palette.

## Limits

- Houses behind plants, embankments, noise barriers or above a tunnel stay `rule`; so do rows behind the front row.
- The held-out test only covers houses that four or more trips saw; for the others the expected error is an estimate.
- Most of the remaining error is brightness, not hue.
- Brightness is normalised, not measured: the overall level and the white balance are set so that the walls have a
  plausible albedo and white walls are a warm white.
- Patterned walls (half-timbering, two colours) end up as one mixed colour.
- Very dark drives are skipped, rain is not detected as such. Blurred drives are kept: their colours are as good.
- 360 degree photos are left out: they add 10 main houses in stage 6 and almost none elsewhere, with larger errors
  (median dE 11 instead of 9, every tenth above 28).
- Tried without gain: fitting the poses to the skyline, gains per 200 to 1000 m of a drive, stricter wall margins.
- Furniture: the kerb distance assumes a two-lane road; on wider stretches check for objects on the outer lanes.

## Credits

© LGL, www.lgl-bw.de (dl-de/by-2-0). Street data: Mapillary contributors (CC BY-SA 4.0).
