# The long B14 race

One race over several generated stages. Today: Mainhardt, Sulzbach, Winnenden, 32.1 km, about 12 to 13 minutes.

## Adding a stage

One line in `data/tracks/b14_long.json`, in driving order:

```json
{"id": "b14_winnenden", "places": [["Backnang", -2306, 4526], ["Nellmersbach", -4694, 9764]]}
```

- `id`: a finished stage (`data/tracks/<id>.json`, `assets/tracks/<id>/`). Its line must overlap or touch the one
  before (at most 6 m); `GameData` reports it otherwise.
- `places`: towns for split times, with x and z in the shared coordinate frame: UTM 32N east - 534010 and
  5426180 - north. The split is where the road passes closest; list a town once.
- Road line, grid, checkpoints, finish and length come from the stages (`src/race/long_track.gd`).
- Also change `name` in the same file. Run the checks below.

## How it works

| Part | File |
|---|---|
| Sections in memory | `assets/tracks/b14_sulzbach/streamed_track.gd`, `section.gd` |
| Origin shifting | `src/race/world_shift.gd` |
| Rivals far away | `src/ai/far_drive.gd` |
| Driving on after the app was closed | `src/race/saved_race.gd`, end of `src/race/race.gd` |

- **Coordinates.** Data, chunks and ghosts use *track coordinates*. World position = track coordinates -
  `TrackPath.origin`. The track node stands at `-origin`; `TrackPath.points` are always world positions.
- **Sections** are read 3 km before a car or the camera needs them (the camera sees 2.5 km) and dropped beyond
  3.6 km. Files are read and cut up in the background; collision enters the world in pieces of 250 m, one at a
  time, 350 m around every real car. Plants of a chunk reach the kit in portions of 220.
- **Origin shift** when the player is more than 2 km away, in whole steps of 2048 m along x and z, at the start of
  a physics frame. Every race on a generated road uses it and starts close to the origin. It waits up to 2.4 km while tyre smoke or sparks are in the air, which cannot be moved.
  `WorldShift.move_by()` is the only place that moves things. **Whoever keeps a world position longer than a
  frame must be added there** (or in `Race.world_shifted`); `tests/race/test_world_shift.gd` finds nodes that
  stay behind. Patterns that shaders lay out by world position repeat exactly in 2048 m, see the
  [README of the road kit](../assets/tracks/_open_road/README.md).
- **Far rivals** (beyond 750 m, back at 600 m) run along their line by distance and speed, without physics,
  picture or sound. While a rival is a real car it runs the same model beside it and learns its own factor, so
  that changing the mode gives nobody an advantage (within about 0.3 % without incidents). It only comes back where
  collision lies and where there is room.
- **Saving.** A running sprint is written every 30 s and when the app goes to the background. The main menu then
  shows WEITERFAHREN; the race starts again with a countdown and everybody's old speed.

Single stages use the same world and the origin shift, but all their rivals stay real cars. The world streams only
after `prepare()`, which the race calls; tools and tests that just load the scene get the whole road.

## Optional keys in a stage file

- `"kit": "open_road"`: a generated road; offers night and rain, and the export check drives along it.
- `"tunnels": [{"from": 812, "to": 1043, "height_m": 5.2}]`: first and last centreline point under the roof.
  `src/race/tunnels.gd` dims sun, sky light and lens drops inside, hangs lamps every 16 m and switches the player's
  headlights on. The long race shifts the numbers itself. Underpasses shorter than 30 m need no entry. Known
  weakness: the light changes for the whole picture, so the day beyond the exit looks too dim.
- `"finish_gate": "game"`: the game puts a gate and a line at the finish (`src/race/finish_gate.gd`). For a finish that was
  moved without building the road again; the generator builds its own gate and does not write the key.
- Bridges need no key: 4.6 m clear height, and the centreline is the raced surface. Cars more than 3 m below it are
  put back.

## Checks

```
godot --headless --path . --script res://tests/run_tests.gd -- test_long_race
godot --headless --path . --script res://tests/run_tests.gd -- test_world_shift
godot --headless --fixed-fps 60 --path . --script res://tests/tracks/race_long.gd      # about 3 minutes
godot --headless --path . -s tools/ci/check_export.gd -- b14_long                      # ground along the whole road
```

`tests/tracks/views_long.gd` renders places along the route with their costs.

## Measured

Taken before the finish moved 620 m forward, in front of the unbuilt Leutenbach tunnel (now 742 s).

Software only, desktop processor; **nothing on a phone**.

- Whole race, 8 AI cars, the player dawdling for two minutes: all finish in 753 s, 11 shifts, 32 changes
  between real and far, no car moved otherwise than by driving.
- Memory: peak 206 MB static memory above the empty game (172 to 196 MB most of the time, flat over the route);
  at most 2 of 3 sections, 10 collision pieces, 8 picture chunks. Headless, so without textures and meshes on the GPU.
  Video memory in the rendered views: 212 to 257 MB.
- The same field after 20 s on the single stages, before and with the sectioned world: Mainhardt 208 -> 173 MB and
  8,158 -> 521 nodes, Sulzbach 235 -> 188 MB and 11,835 -> 592, Winnenden 207 -> 184 MB and 7,783 -> 593.
- The same drive with and without a shift: path 1 mm apart, velocity 0.0001 m/s, springs 0.02 mm. The same drive
  23 km away from the origin: 4 mm.
- Longest frame while streaming past a border: 7 ms, about half of it the kit sorting its plants.
- Costs at the section borders, 960 x 540:

| Level | Visible triangles | Shadow triangles | Draw calls |
|---|---|---|---|
| Low | 45-52k | 0 | 35-39 |
| Medium | 74-107k | 0-14k | 44-58 |
| High | 116-327k | 10-135k | 51-72 |
| Ultra | 254-719k | 19-227k | 60-80 |

## Known limits

- The points for drift medals grow with the length, counted from a 10 km stage; nobody has tried them. The medal times of the time trial
  come from the line and speeds of a good computer driver (gold 3 % above its estimate).
- Smoke and sparks end abruptly if a shift cannot wait any longer.
