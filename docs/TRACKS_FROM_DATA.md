# Generating real roads automatically from open data

As of 2026-12-26. Handover for any person or agent (Claude, Codex, …) continuing this work.
The code is in `tools/road_from_data/`. Nothing of it is in the game yet.

## 1. What the owner wants

- Drive the **B14 from Schwäbisch Hall town centre to Stuttgart Neckartor / main station**, also selectable as a quick race like the Alpine pass.
- Towns must look like the real ones when driving through. **Uniform facades are rejected.** Small deviations on single houses are fine.
- **As photorealistic as possible.** The owner explicitly says the picture of the current probe (below) is not good enough.
- **Fully automatic:** programs generate everything. No language model per house or per kilometre, no hand placement. The owner's token budget is small.
- Nothing that costs money.
- Build the whole road and put it into the game only once one spot looks convincing.

## 2. Status at a glance

| Part | Result |
|---|---|
| House shapes, roofs, terrain | **good**, official data, available for the whole route |
| Positions of trees, hedges, lamps, traffic lights, signs | **good to medium**, automatic; poles up to a few metres off |
| Road line | **good**, `route.py` returns the B14 in one piece |
| Look in the engine | **not good enough**, resembles an older game |
| Reading facades from photos (colour, windows, shutters) | **poor**, 1 of 10 houses clearly recognisable |
| Placing photos exactly on houses | **unsolved**, roof edges mostly still 1–3 m too high |
| Continuous track, phone performance, game integration | **not started** |

![Driver view of the probe](previews/road_from_data/probe_driver_view.jpg)

## 3. The B14 in numbers

Measured with `route.py` and the LoD2 tiles, Schwäbisch Hall (49.1115, 9.7370) to Neckartor (48.7885, 9.1925):

- **67.0 km**, 46 tiles of 2 km along the road, 49 with a 250 m margin.
- **697 buildings within 25 m** and **1,606 within 50 m** of the centre line, garages and sheds included.
- LoD2 for all 46 tiles: 217 MB. With aerial photos about 320 MB per tile, so roughly 15 GB in total (extrapolated from two tiles). Download, process and delete tile by tile.
- The line starts 451 m from the town centre because the B14 does not run through it. That piece needs its own line.
- 67 km take almost 27 minutes at 150 km/h. For a quick race, offer **stages**.

## 4. Data sources

| Source | Content | Access | Licence and credit |
|---|---|---|---|
| LGL LoD2 | building shape, height, roof form; no facades | `https://opengeodata.lgl-bw.de/data/lod2/LoD2_32_<E>_<N>_2_bw.zip` | dl-de/by-2-0, "© LGL, www.lgl-bw.de" |
| LGL DOP20 | aerial photo, 20 cm | `…/data/dop20/dop20rgb_32_<E>_<N>_2_bw.zip` | as above |
| LGL DGM1 | terrain, 1 m | `…/data/dgm/dgm1_32_<E>_<N>_2_bw.zip` | as above |
| LGL DOM1 | surface with trees and roofs, 1 m | `…/data/dom1/dom1_32_<E>_<N>_2_bw.zip` | as above |
| Overture Maps | road lines with road numbers | public S3 bucket, see `route.py` | ODbL, "© OpenStreetMap contributors, Overture Maps Foundation" |
| Mapillary | street photos, camera poses, segmentation, signs and lamps | `https://graph.mapillary.com`, free token | CC BY-SA 4.0, credit the contributor |
| Poly Haven | textures, skies, models | `api.polyhaven.com`, `dl.polyhaven.org` | CC0 |

Tiles: UTM 32N (EPSG:25832), `<E>` odd km, `<N>` even km. Baden-Württemberg only, which covers the whole route.

**Mapillary, lessons learned**
- Token (`MLY|…`, the "Access Token", not the "Client Secret") only through the environment variable `MAPILLARY_TOKEN`. **Never commit it.**
- It works as the `access_token` query parameter. An unusable token can return an **empty list** with HTTP 200 instead of an error.
- Image URLs expire; fetch them again by photo id. Images come from changing `*.fbcdn.net` hosts.
- Sulzbach an der Murr alone has 10,826 photos from 53 drives (2017–2026). **Bright and sharp: May 2026 and September 2025.** The facade probe used almost only one rainy drive from December 2023 because it aligned best. That hurt the result.
- `map_features` returns positions: in the area around Sulzbach 183 traffic signs, 51 street lights, 42 traffic lights.

**Do not use**
- **Google Photorealistic 3D Tiles, Maps, Earth or Street View**, not even as a template. Shipping them offline is not intended, there are restrictions for new projects from the EEA (<https://developers.google.com/maps/comms/eea/map-tiles>), and the Godot plugin did not support phones when we checked. The data is also blurry from the driver's view.
- `overpass-api.de` was unreachable from the cloud environment. `route.py` replaces it; the Overpass download inside `build.py` has **never run successfully**.

## 5. What was built

`tools/road_from_data/` (usage in its [README](../tools/road_from_data/README.md)):

- `route.py`: start, end, road number → one continuous centre line.
- `build.py` and modules: start and end coordinate → 3D scene, Godot image from the driver's view, comparison with a real photo.
- `photo_align/`: research code that aligns photos to house shapes and measures facade attributes without a language model.

**Probe 1, facades from photos (10 houses, Sulzbach an der Murr)**
- Aligning whole drives to building outlines raised the median overlap from 0.42 to 0.72, with a typical shift of 6 m. The chosen photo shows the right house for 7 of 10.
- Aligning each road window on its own picked the wrong house once (over 40 m off). Always align whole drives.
- A **height error of mostly 1–3 m** remains. Fixing the camera at 1.6 m did not help. Agreement between drives does not reveal the error. Cause unknown.
- Attributes without a language model, compared with a language model's reading (not verified ground truth): storeys from LoD2 7/8; wall hue 12/14 but brightness only 2/14 (exposure not corrected); existing shutters missed; 36 windows found instead of 62. About 37 CPU seconds per house.

**Probe 2, look in the engine (one spot, 18 m of road, 45 m detail radius)**
- One run takes 65 to 80 s on 4 CPU cores without a graphics card once the data is downloaded.
- Per frame 1.02 M triangles plus 1.39 M for shadows, 402 draw calls. About 80 % of the triangles are plants. Probably too much for 60 fps on a Pixel 8 Pro; not measured on any device.
- Densities, colours and rules were tuned by eye **at this spot only**. No second place was tested.
- The image above is a fully unattended run with the README command. Two known faults show in it: the house is **grey, but really blue**, because the automatically chosen photo is a rainy one with an inaccurate camera pose (with a hand-picked photo and corrected pose it came out blue); and the **asphalt is too bright and cracked**, because the colours were tuned on an older version of the game's road texture. The tool should get its own road textures.

**Why it does not look real**, most important first:
1. Trees are invented shapes in one bright green.
2. Flat light, oversaturated colours, hardly any contact shadows.
3. Surfaces without dirt, cracks, patches or colour variation.
4. Missing clutter: fences, parked cars, bins, cables, driveways.
5. Facades come from a kit instead of real images.

## 5b. The first drivable track: B14 Sulzbach–Backnang

`build_track.py` builds `b14_sulzbach` (10.1 km race, sprint, quick race only). Section 2 describes the state before it.

- 11 m drivable everywhere (as wide as the Alpine pass; the real road is about 7.5 m), invisible walls behind kerb or shoulder.
- Houses within 40 m of the centre line get recessed windows, shutters, doors, gutters and chimneys; further ones are simplified.
- Bridges are found where the smoothed road leaves the terrain; crossings above come from Overture `level_rules`.
- Findings:
  - LGL throttles each connection to a few hundred kB/s. Aerial photos are read as single zip members with parallel
    range requests (`rangezip.py`), only the 1 km squares the road touches.
  - A Delaunay triangulation of paved outline plus a distance-graded grid closes ground, road and junctions without gaps.
  - Pushing the centre line away from houses creates kinks of 11 m radius; they have to be eased afterwards.
  - Aerial photo colours are too bright as ground colour; they are darkened by 0.68.
  - Long straights reach speeds no other track has; the AI weaved there until its steering got a damping term.
- Horizon: DGM1 thinned to 25 m out to 2.8 km (`prepare_far.py`), forest, field and settlement polygons from Overture,
  woods raised into a canopy (`trackgen/horizon.py`, about 42,000 triangles, always loaded).
- Guard rails only above drops and outside curves; elsewhere the invisible wall stands 2 m further out behind grass,
  a ditch and marker posts. The start moves up to 300 m to avoid a dark wood.
- Measured on "high" from positions every 100 m: p95 371k visible and 66k shadow triangles, median 169 draw calls;
  "low" 125k visible, no shadows. 28 MB for 9.8 km race length. Nothing measured on a phone.

## 5c. Phase 2: the whole route (ordered, not started)

- One world, seven races in quick race: six stages and one long race over all 67 km (about 25 to 27 minutes).
- Cuts in km: 0-12 Schwäbisch Hall to near Mainhardt, 12-24 to before Sulzbach, 24-34 the current track, 34-45
  Backnang to Winnenden, 45-56 towards Fellbach, 56-67 to Stuttgart Neckartor; each may move by 1 km to a straight,
  wide piece for grid and finish.
- A race is only a data file (section range, grid, checkpoints, finish); all share the generated sections and the kit.
- The long race needs origin shifting, background chunk loading, sensible AI pace over 27 minutes, resets that always
  work and a pause that survives the app going to the background.
- Size: about 15 MB per km allowed, APK below 2 GiB, no file above 50 MB; generated sections preferably as release
  assets fetched by CI with a checksum.
- **Sections work** (first proof): `b14_mainhardt` is stage 2, km 11.76 to 23.76 of the full route, built from
  `configs/b14_mainhardt.json` and pinned to the first sample of the 10 km (`data/b14_sulzbach/joint.json`: position,
  heading, height, bank, width). Each section keeps what lies on its side of the joint's cross plane and both
  triangulate the ground along the same border points; `check_joint.py` measured all border vertices shared with at
  most 3 cm height difference. Both sit in one world with one coordinate origin; either race loads both.
  Order: build the later section, then the earlier, then the later again (it cuts itself at its start).
- Lesson (bare ground at the start): side roads taken at their full length filed geometry kilometres away into the
  first chunk; its mesh centre then lay beyond the mesh's own view range and the engine hid the whole ground there.
  Ray casts against the geometry saw nothing wrong. Side roads now end 200 m beside the road, ground and road have no
  view range, and `ground_check.py` probes the drawn meshes every 5 m out to 200 m and limits the size of chunk meshes.
- The long race over the finished stages, origin shifting and loading by sections exist: [LONG_RACE.md](LONG_RACE.md).
- What is not done:
  generating from one command for all sections, tunnels, separate carriageways with several lanes, grade-separated
  junctions, dense city, the missing stages.

- Stage 4 (`b14_winnenden`, km 34.3 to 45, 10.7 km) hangs onto the other end: pinned at its start (`starts_at`),
  the 10 km cuts itself at its end (`joins_next`). It is built as one 11 m carriageway; the real road has two
  carriageways with interchanges in places. The Murr viaduct needed `span_dips` (steeper than 11 % means a straight
  span from rim to rim). Origin shifting was not needed: everything lies within about 20 km of the shared origin.
  Build order: 10 km, stage 4, 10 km again.

- Signs (owner feedback after driving on a phone: too many and wrong): `trackgen/signs.py` keeps only detections
  within 12 m that face the road, merges repeats, stacks neighbours on one post, sends the real face (values without
  one are left out), allows at most 4 posts in 50 m, and letters town and direction signs only with names from Overture
  divisions and distances along the route. On the 10 km: 531 posts before, about 160 now. Needs the kit's `sign` kind.

## 6. Plan

More roads and the page for choosing them: [`ROAD_SELECTION.md`](ROAD_SELECTION.md).

Keep the order: **first one convincing spot, then many places, then length.** After stages 1, 1b and 2, show the owner photo and engine image side by side.

### Stage 0: reproduce the probe
Run `route.py` and `build.py` locally with the commands from the README.
*Done when* `drive.jpg` matches the image above.

### Stage 1: better look at the same spot
1. **Trees:** free scanned models (CC0/CC-BY). Real model up close, flat images from several directions (impostors) beyond about 25 m. Size from DOM1 − DGM1, colour from the aerial photo. This also saves most of the triangles.
2. **Light:** matching sky and sun, ambient occlusion baked into the vertices per chunk, haze in the distance, muted colours. Check the exposure against the comparison photo.
3. **Surfaces:** blend large-scale colour variation from the aerial photo into asphalt, pavement and grass; cracks, patches, manhole covers; dirt at plinths and below window sills.
4. **Clutter:** fences, walls, hedges, unbranded parked cars and bins by rule.

*Done when* the owner judges the image to be clearly closer to the photo.

### Stage 1b: night and rain version of the same spot
Techniques requested by the owner. They form one look: a wet road at night, lit by lamps and signs. Darkness hides what is
still weak in the data (trees, facades, missing detail), and light and reflections carry the image. So this is probably the
cheapest way to a convincing picture, but it does **not** repair the daylight version. All of it is shader and light work done
once and applied to every house, so it needs no work per kilometre.

Phone limits are taken from the Godot 4.8 class reference; the game uses the **Mobile** renderer on phones.

| Technique | Purpose | On the phone | In the game so far |
|---|---|---|---|
| Normal mapping | grain in the asphalt, plaster, tiles | yes | yes |
| Metallic/roughness | metal looks like metal, wet looks wet | yes | yes |
| Interior mapping | a room behind every window, from one shader | yes, plain shader maths | no |
| Ambient occlusion | dark gaps and contact shadows | **no SSAO on Mobile**: bake it per chunk | SSAO, desktop only |
| Procedural night sky | clouds, glow above the town | yes, render it to a small sky map | no |
| Emissive materials | signs, windows and lamps switch on | yes | yes (harbour) |
| Area lights | long light patches from signs and shop windows | limited and expensive: `AreaLight3D` for one or two nearby, else baked | no |
| Planar reflection | wet road as a mirror | **no SSR on Mobile**; a mirrored second render is expensive | `road.gdshader` computes lamp reflections from known positions, reuse that |
| Volumetric fog | light cones, haze between houses | **not on Mobile**: depth fog plus soft transparent cones at lamps | desktop only (`src/core/graphics.gd`) |
| Rain on the lens | drops and streaks on the camera | yes, one screen shader; must be switchable | no |
| HDR bloom | lights glow | yes, looks different because of the lower range | yes |
| Film tone mapping | bright signs keep their colour | yes | yes |

Order by expected effect: wet road with lamp reflections, emissive windows with interior mapping, bloom and tone mapping,
fog, rain on the lens, area lights last. Signs only with invented names (rule in `CLAUDE.md`). Village streets have street lamps
and lit windows, not neon; keep strong neon for the city part in Stuttgart.

*Done when* the owner prefers the night image and it is clear whether the B14 is first built as a night, rain or day track.

### Stage 2: real photos as surfaces
The biggest lever towards photorealism, and still **untested**.
1. **Roofs and ground first**, because the aerial photo is already in the right place: correct its colour and overlay fine structure. Used raw it is too coarse from the driver's view.
2. **Fix the height error.** Hypotheses to check: lens distortion, camera pitch, roof overhang in LoD2, outlines hidden by trees. Metric: distance of eaves and ridge edges between LoD2 and photo, per house.
3. **Walls:** rectify many photos per wall from different drives, mask cars and plants with the Mapillary segmentation, equalise exposure, then take the median across drives. Cars vanish because they are not parked in the same place on every drive. Permanent obstacles remain a problem.
4. **Fallback per wall:** no good photo → kit facade with measured colour. Windows always as recessed geometry with glass.
5. Make company logos and readable advertising unrecognisable (rule in `CLAUDE.md`).

*Done when* edges fit within 0.5 m for at least 70 % of the houses within 25 m and the image is visibly better than stage 1. **Otherwise drop wall photos** and stay with the kit and measured colours.

### Stage 3: other places without re-tuning
Run the same programs unchanged at three or more very different places: village street (Oppenweiler), forest and slope (Mainhardt Forest), city (Stuttgart Neckartor). Then improve the rules in general, never for a single house.

### Stage 4: continuous track
- Split `route.json` into chunks of about 250 m, each with its own origin and levels of detail, seamless at the edges.
- Download tile → generate chunks → delete raw data. Must be interruptible and resumable.
- Special handling for bridges, underpasses, tunnels, junctions and the multi-lane section before Stuttgart. `build.py` only knows **one fixed road width**, and terrain models like DGM1 contain no bridges.

### Stage 5: phone
- Keep only a few chunks loaded. Over 67 km the world origin has to move with the car, otherwise limited number precision makes the image jitter.
- Budgets in `ARCHITEKTUR.md`. The Alpine pass takes 44.9 MB for 3.1 km; the B14 cannot be stored that way. Store repeated parts once plus placements only, or ship the track as an extra download.
- Example for wall photos: 512 × 512 in ASTC 6×6 is about 0.15 MB. Two per house for 697 houses are about 220 MB, so use full resolution for prominent houses only.
- Measure on a real device.

### Stage 6: game integration
Stages as entries in `data/tracks/*.json` (format like `alpine_pass.json`), quick race, opponents, minimap, credits, tests.

### Side path, unchecked
**Gaussian splatting** from the Mapillary drives can look like a photo. It needs a graphics card for training, almost all photos face forward, weather and season vary, and the storage for 67 km on a phone is doubtful. At most a short experiment at one spot.

## 6b. The look kit (`assets/tracks/_open_road/`)

Built after the probe to answer "it does not look real". Its interface and mesh contract are in the
[README](../assets/tracks/_open_road/README.md); previews in [previews/open_road](previews/open_road/).

![Day](previews/open_road/driver_day.jpg)

What made the difference, most effective first:
- **Leaves cut from scanned plants** (alpha maps of Poly Haven models), composed into clusters on twigs in
  numpy, placed on trees grown by rule. Crown-shaped normals plus backlight. A 12 m tree is 2,500 triangles.
- **A photographed overcast sky** as background and ambient light, one warm sun, AgX. The real road
  is usually seen under such a sky; a deep blue sky looked like a toy.
- **Asphalt without cracks in the scan** (`asphalt_pit_lane`); cracks, repairs, tracks and seam come from
  the shader. A scan with its own cracks repeats them visibly.
- **Interior mapping** behind every window.

Traps:
- Godot's front faces are clockwise; a tube builder with the wrong winding looks almost right but is inside out.
- `godot --headless --import` rewrites other packages' `.import` files: check them out again.
- Sky pictures must not be block compressed (visible steps in the clouds).
- Normalising a scan to mid grey makes it tintable, but grass and soil then need their colour in the shader.

Measured on the 220 m test road (Mobile renderer on a software GPU): about 211,000 visible and 251,000
shadow triangles, 540 draw calls, about 22 MB of kit textures. **Frame rate on a phone is unmeasured.**

Still looks fake: foliage at 40-90 m has a painted, streaky grain; verge grass reads as separate leafy tufts
from above; house walls and roofs are too clean and regular; no wires, driveways, people or traffic;
shadows are soft and weak; parked cars are one model; at night there is no rain in the air.

### Quality levels (owner: slightly slower is fine, levels are selectable)

Targets for track and kit together, per level of `src/core/graphics.gd`. Estimates by the coordinating
session until measured on a Pixel 8 Pro.

| Level | Visible triangles | Shadow triangles | Draw calls |
|---|---|---|---|
| Low | 150k | 0 | 200 |
| Medium | 250k | 60k | 250 |
| High (default) | 400k | 150k | 350 |
| Ultra | 800k | 300k | 500 |

Texture memory about 600 MB on High, more on Ultra; kit assets up to 250 MB in the app. The track switches
chunk range and house detail; the kit switches itself (`manager.gd`: plant distances and density, shadow
casters and range, interiors, night lights and lens drops) and gives up a level when `Graphics.relief` does.

Measured on the generated B14 (kit share and track together, software GPU, views at s = 300/4200/6000 m):
Low 58-112k / 0 / 32-80; High 155-263k / 51-205k / 41-92; Ultra 310-360k / 220-370k / 46-92; texture
memory about 150 MB. The village view exceeds the High shadow target.

### Second round on the real B14

![Before and after](previews/open_road/b14_round2_villages.jpg)

- **Measured house colours vanished** although the data had them: AgX compresses pastels towards grey, and the
  plaster scan added large blotches. Filmic tone mapping, an almost flat plaster and a little extra saturation
  bring them back.
- Roof scans must be almost colourless, or their orange overrides dark measured roofs.
- `day` is now broken cloud with sun, `day_overcast` keeps the heavy sky with very soft shadows.
- Check the vertex colours in the packed chunks before blaming the generator.

Still looks fake: leaf clumps at the kerb are crisp and large, some lie on paving where instances are placed
there; halls are plain grey; ground around houses is flat and featureless; pale slopes read as plastic; long
straight house shadows have hard corners; night has no falling rain.

### Third round: what the real data needed

![Round 4](previews/open_road/b14_round4.jpg)

- **Bright slits across shadows** came from one-sided walls: drawing built surfaces double-sided closes the
  shadow casters. A lower shadow bias did not help.
- **Shoulder seam:** the asphalt edge and the ground now call the same gravel function in world space.
- **Grey streets:** most walls that measure neutral grey are repainted in the shader from a palette by the
  house's random value (`repaint`). This overrides the measurement on purpose: photos under a grey sky lose
  colour, and the owner wants a varied street. About one house in five stays as measured.
- **Broad vertical bands on walls** were the generator's vertex occlusion, which jumps between far apart
  vertices; `UV2.y` is negative on hillside houses, so height does not help. Plaster takes only a hint of it.
- **Pink banks** were the `pavement` slot, laid from grey aerial-photo areas onto slopes with the photo's tint.
  The kit desaturates paving and grows grass where it is steep.

### Look kit: how to work on it

**Where things are.** Kit: `assets/tracks/_open_road/` (interface and mesh contract in its
[README](../assets/tracks/_open_road/README.md)). Build and test tools: `tools/road_from_data/look/`.

| Task | Command (from the repo root) |
|---|---|
| Rebuild textures, sky, signs, impostors (needs network, about 10 min) | `tools/road_from_data/look/build.sh <cache> <godot>` |
| Import after editing kit files | `tools/road_from_data/look/reimport.sh <godot>` |
| Fixed views of the B14 with numbers | `GODOT=<godot> tools/road_from_data/look/views.sh <out> day 2 12 1500 5900` |
| Small test road (own houses, chase and night views) | `tools/road_from_data/look/render.sh <out> day driver,village <godot>` |
| Comparison sheet | `tools/road_from_data/look/sheet.py out.jpg before.png after.png ...` |
| What surface is this? | `<godot> --headless --path . --script res://tools/road_from_data/look/probe.gd -- <s> <from> <to>` |

Spots that show the usual faults: `12` (start, forest), `1500` and `3791` (fields), `4200:5.5:0:1.4:-18`
(shoulder, rail), `5700:3:0:2.5:35` and `5900` (village), `5900:3:0:1.7:-45` (yard, halls, banks).
Without a GPU every run takes 1-5 minutes. Delete or ignore `.import` changes outside the kit.

**Which file does what**

| File | Does |
|---|---|
| `kit.gd` | the interface; variant choice per instance |
| `batch.gd`, `manager.gd` | instances packed per 24 m cell, drawn with one MultiMesh per model and LOD; quality levels |
| `plants.gd`, `props.gd` | meshes built by rule |
| `shaders/road.gdshader` | asphalt, markings, wear, gravel edge, wet night with mirrored lamps |
| `shaders/ground.gdshader` | verge, meadow, parcels, shoulder and yards, chosen by the vertex colour |
| `shaders/gravel.gdshaderinc` | the shoulder gravel shared by road and ground |
| `shaders/surface.gdshader` | every built slot: plaster repaint, boards, joints, banks, weathering |
| `shaders/glass.gdshader` | interior mapping |
| `shaders/foliage.gdshader`, `impostor.gdshader` | leaves and distant plants |
| `lighting.gd`, `sun.gd`, `night.gd` | the three presets, shadow levels, lamp lights |

**Tried and did not help**

- Lowering `shadow_normal_bias` for the bright slits across shadows (the fix was double-sided walls).
- Pushing walls inward in the shadow pass (`IN_SHADOW_PASS`) against bands on walls (the bands were the
  generator's vertex occlusion).
- A height rule on that occlusion: `UV2.y` is negative on hillside houses.
- AgX tone mapping: it washes the measured house colours to grey.
- Asphalt scans that contain cracks: they repeat visibly.
- Hand-lofted parked cars: they look low-poly; the game's own saloon is used near the road.
- Fixed `visibility_range` LODs on large chunks: near plants turned into impostors or vanished.

**Known limits**

- Measured on a software GPU only. No phone, nothing judged in motion (LOD and cell switches unseen).
- HIGH targets are 400k visible / 150k shadow triangles. Most views are 200-350k / 20-110k;
  s = 12 is the heaviest, at 383k / 145k (ULTRA 681k / 221k). Draw calls 44-96, texture memory about 170 MB.
- The plaster repaint overrides measured greys on purpose. One house in five stays as measured.
- Night and rain is a choice in the quick race for the B14 (`RaceSetup.has_night`). Headlight cones are
  drawn by the road shader; only the player's car has lamps.

**Open faults, worst first** (after round 6; "generator" = track package)

1. Fences and walls run across side roads and driveways; one grey hall has a floating roof (generator).
   Low stone walls are left out until the fence lines are fixed.
2. In villages gravel still lies before the kerb: the road shader is ready, the generator has to add
   4 to `UV2.y` of the road there.
3. `UV2.y` (height above ground) is metres off on hillside houses, so those get no dirt at the foot
   (generator).
4. No rain streaks below sills and no gable trim yet: the shader does not know where windows are.
5. Bare embankments need real blades and bushes (instances), not only colour.
6. Halls are plain boxes: profiled sheet, gates, roof edge.
7. Building shadows on the road have hard corners.

## 7. Working with few tokens

- Write programs and run them. The two probes cost about 400,000 tokens together, almost all for writing, looking and fixing. Generating itself costs none.
- Measure quality **by program**: outline overlap, edge distance, colour distance to the photo, triangles, runtime, file size.
- To look at results, build one contact sheet with many small images instead of opening each image.
- Keep parameters in a file, not in the code. No exceptions for single houses.

## 8. Legal

- The credits from section 4 belong in `docs/ASSET_QUELLEN.md` and on the credits screen as soon as data goes into the game.
- **Open before any release:** Mapillary photos are CC BY-**SA**. Wall textures made from them would have to be shared under the same licence, and the licence forbids technical protection measures. Whether that fits the App Store is not settled. Keep such textures separate so they can be removed.
- No photos of private houses and no residential addresses in the repo. Keep comparison images local; refer to photos by id.
