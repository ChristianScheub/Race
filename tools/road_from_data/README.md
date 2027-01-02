# Road from open data (probe)

Turns a start and an end coordinate into a 3D excerpt of a real road, a Godot screenshot from the driver's view
and a comparison with a real street photo. No language model, no hand placement. Not part of the game.

**Read [`docs/TRACKS_FROM_DATA.md`](../../docs/TRACKS_FROM_DATA.md) first**: goal, findings, known faults and the plan.

## Building a drivable track

    pip install numpy pillow scipy shapely pyarrow
    GODOT=/path/to/godot python3 build_track.py            # --config configs/b14_sulzbach.json

One command: downloads (cached, raw files deleted tile by tile), generates, packs into
`assets/tracks/<id>/`, writes `data/tracks/<id>.json` and runs `check_track.py`. About 3 minutes with a
filled cache; the first run downloads about 2 GB. Measured data in `data/<id>/` (`furniture.json`,
`attributes.json`) is used when present.

- `prepare.py` corridor cache · `trackgen/` generator · `godot_pack/pack.gd` chunk scenes
- `check_track.py` checks by program · `contact_sheet.py` many driver views in one picture ·
  `menu_pictures.py` card and menu panorama · AI race: `tests/tracks/race_b14.gd`

Everything below describes the older one-spot probe (`build.py`).

## Requirements
- Python 3 with `numpy` and `Pillow`; `pyarrow` for `route.py`
- Godot 4.8 (`--godot` or environment variable `GODOT`) with Vulkan. On Linux without a display also `xvfb-run` and `mesa-vulkan-drivers`
- Mapillary token in `MAPILLARY_TOKEN` or `--token-file` (without it: no signs, no lamps, no comparison). Never commit it.
- The game textures in `assets/tracks/alpine_pass/tex`, found automatically inside this repo, else `--assets`

Tested on Linux only. macOS is untested; behind a TLS-inspecting proxy set `SSL_CERT_FILE`.

## Usage
Run from this folder:

    pip install numpy pillow pyarrow
    python3 route.py --start 49.1115,9.7370 --end 48.7885,9.1925 --ref B14 --out /path/route.json
    python3 build.py --start 49.0043741,9.4958161 --end 49.0043521,9.4955697 --out /path/output \
        --road /path/route.json --car ../../assets/cars/axon/axon.glb

Output: `drive.jpg` (driver view), `comparison.jpg` (photo next to engine), `stats.json`.

- `--photo auto` (default) takes a photo on the road just before the stretch, months with foliage first; `none` skips it.
  It does not check the weather yet: a rainy photo makes the wall colours too grey.
- Without `--pose` the camera pose computed by Mapillary is used; it is often a few metres off.
- `--road`: centre lines as GeoJSON or `[{"pts": [[lon, lat], ...]}]`. **Always pass it**: the built-in Overpass download
  was unreachable in our environment and has never run successfully; without a road the program falls back to a straight line.
- `--pose`, `--attributes`: optional better camera pose or house attributes from another program.

## Cache and download size
`<cache>/32_<x>_<y>/{dgm,dom,lod2,dop}` per 2 km tile, safe to delete at any time. Baden-Württemberg only.

| Download | per 2 km tile (measured) |
|---|---|
| Aerial photo DOP20 | 291 MB |
| Terrain DGM1 | 14 MB |
| Surface DOM1 | 13 MB |
| Buildings LoD2 | 2 MB in a village, 5 MB on average along the B14 |
| Poly Haven, once | about 12 MB |

First run with an empty cache for the example (2 tiles): about 10 minutes, 880 MB on disk.
With a filled cache: 65 to 80 s on 4 CPU cores without a graphics card, about half of it software rendering.

## What comes from which data
- Houses: LoD2 shape. Storeys, windows, door, gutter, downpipe and chimney by rule. Roof colour from the aerial photo,
  wall colour from the street photo (only with a comparison photo) or a palette. Shutters by building type.
- Terrain: DGM1. Grass, paving and soil by aerial colour. Retaining wall where the terrain steps next to the pavement.
- Road: centre line, one fixed width (`--road-width`), standard markings.
- Trees and hedges: DOM1 minus DGM1 minus buildings, only where the aerial photo is green. Species and shapes are invented.
- Lamps, traffic lights, signs: Mapillary map features, duplicates merged, a few metres accurate.

## Files
`build.py` entry point · `route.py` road line · `geodata.py` downloads and loading · `buildings.py` houses ·
`world.py` terrain, road, plants, furniture · `meshlib.py`, `textures.py` helpers · `compose.py` final images ·
`godot/` render project · `photo_align/` research code for matching photos to houses ([README](photo_align/README.md))

## Licences
© LGL, www.lgl-bw.de (dl-de/by-2-0) · photos: Mapillary contributors, CC BY-SA 4.0 · Poly Haven CC0 ·
© OpenStreetMap contributors, Overture Maps Foundation (ODbL)
