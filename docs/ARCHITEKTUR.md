# Architektur und Schnittstellen

Diese Datei ist der Vertrag zwischen den parallelen Sessions. Wer eine Schnittstelle ändern muss, meldet das zuerst der koordinierenden Session.

## Verzeichnisse und Besitz

| Pfad | Besitzer |
|---|---|
| `project.godot`, `export_presets.cfg`, `.github/`, `src/core/`, `tests/run_tests.gd`, `tests/test_case.gd`, `tools/ci/` | Grundgerüst |
| `tools/blender/cars/`, `assets/cars/`, `data/cars/`, `docs/previews/cars/` | Autos |
| `tools/blender/tracks/`, `assets/tracks/`, `data/tracks/`, `docs/previews/tracks/` | Strecken |
| `src/vehicle/`, `src/input/`, `src/camera/`, `src/fx/`, `src/audio/`, `scenes/vehicle/` | Fahren |
| `src/race/`, `src/ai/`, `src/ui/`, `src/career/`, `scenes/race/`, `scenes/ui/`, `data/events/`, `docs/previews/ui/` | Rennen und Menüs |
| `docs/ux/` | UX-Prüfung |

Vorschaubilder zum Fahren (Effekte, Lack, Kamera) liegen unter `docs/previews/driving/` und gehören „Fahren“.

Tests liegen unter `tests/<bereich>/test_*.gd` und gehören dem jeweiligen Bereich.

## Koordinaten

- 1 Einheit = 1 m.
- Godot: Y oben, **vorne = -Z**, rechts = +X. In Blender zeigt die Fahrzeugfront nach **+Y** (ergibt nach dem glTF-Export -Z). Bitte mit einem Test absichern.
- Winkel `yaw_deg` entspricht `rotation_degrees.y`, 0 = Blick nach -Z.

## Auto-Modell: `assets/cars/<id>/<id>.glb`

- IDs: `lumo`, `tarva`, `strix`, `korvid`, `zephra`, `axon`
- Ursprung: Fahrzeugmitte auf Bodenhöhe (Unterkante der Räder bei y = 0).
- Knoten: `Body`, `Wheel_FL`, `Wheel_FR`, `Wheel_RL`, `Wheel_RR`. Jedes Rad hat seinen Ursprung in der Nabe und dreht um die lokale X-Achse.
- Materialnamen: `paint` (umfärbbar), `glass`, `trim`, `tire`, `rim`, `light_front`, `light_rear`
- Zusätzlich erlaubt: `trim_*`, `rim_*`, `tire_*`.
- Godot übernimmt den glTF-Klarlack nicht: „Fahren“ setzt `clearcoat` auf `paint` und `trim_gloss`.
- Budget: höchstens 250.000 Dreiecke je Auto und 25 MB je Datei, Texturen bis 2048 px. LODs erzeugt der Godot-Import; im Rennen müssen 6 Autos mit 60 fps laufen.

## Auto-Daten: `data/cars/<id>.json`

```json
{
  "id": "lumo", "name": "Lumo S", "class": "C",
  "model": "res://assets/cars/lumo/lumo.glb",
  "mass_kg": 1200, "top_speed_kmh": 220, "accel_0_100_s": 6.8,
  "handling": 0.6, "braking": 0.6, "nitro": 0.4,
  "wheelbase_m": 2.55, "track_width_m": 1.55, "wheel_radius_m": 0.32,
  "price": 0, "default_color": "#c8102e"
}
```

`handling`, `braking`, `nitro` liegen zwischen 0 und 1.

## Strecken-Modell: `assets/tracks/<id>/<id>.glb`

- IDs: `harbor_night` (circuit), `alpine_pass` (sprint), `desert_loop` (circuit)
- Godot-Importsuffixe: `Road-col`, `Ground-col`, `Barrier-colonly`; Kulisse ohne Suffix.
- Budget: höchstens 1.000.000 Dreiecke (sichtbar höchstens etwa 300.000) und 60 MB je Strecke, Texturen bis 2048 px. Wiederholte Objekte als Instanzen, Sichtweiten-Stufen für die Kulisse.

## Strecken-Daten: `data/tracks/<id>.json`

```json
{
  "id": "harbor_night", "name": "Hafen bei Nacht", "type": "circuit",
  "model": "res://assets/tracks/harbor_night/harbor_night.glb",
  "environment": "night", "length_m": 3200, "road_width_m": 14,
  "centerline": [[0, 0, 0], [0, 0, -5]],
  "checkpoints": [0, 40, 80],
  "start_grid": [{"pos": [2.5, 0.2, 8], "yaw_deg": 0}]
}
```

- `centerline`: Godot-Koordinaten in Fahrtrichtung, Punktabstand etwa 5 m.
- `checkpoints`: Indizes in `centerline`. Der erste ist Start/Ziel; beim Sprint ist der letzte das Ziel.
- `start_grid`: 8 Plätze, Platz 0 ist die Pole.
- `environment`: `night`, `day` oder `sunset`.

## Autoloads (legt das Grundgerüst an, samt leerer Hüllen)

- `GameData` (`src/core/game_data.gd`): lädt `data/`. `list_cars()`, `get_car(id)`, `list_tracks()`, `get_track(id)`. Fehlende oder kaputte Dateien werden gemeldet, nicht verschluckt.
- `Profile` (`src/career/profile.gd`): Spielstand. Die Hülle legt das Grundgerüst an, den Inhalt „Rennen und Menüs“.

Eingabe-Aktionen in `project.godot`: `accelerate`, `brake`, `steer_left`, `steer_right`, `handbrake`, `nitro`, `pause`.

## Fahrzeug-Schnittstelle: `scenes/vehicle/vehicle.tscn`

```gdscript
class_name Vehicle extends RigidBody3D

signal collided(impact: float)

var controls_enabled: bool
var speed_kmh: float        # nur lesen
var nitro_charge: float     # 0..1, nur lesen
var slip_angle_deg: float   # nur lesen, für Drift-Wertung

func setup(car_data: Dictionary, color: Color) -> void   # vor add_child
func set_input(throttle: float, brake: float, steer: float, handbrake: bool, nitro: bool) -> void
func reset_to(where: Transform3D) -> void
```

- `throttle`, `brake`: 0..1. `steer`: -1..1, **positiv = rechts**.
- Upgrades rechnet „Rennen und Menüs“ vorher in `car_data` ein.

`scenes/vehicle/player_input.tscn`: `var vehicle: Vehicle`, `var scheme: String` (`"buttons"`, `"tilt"`), `var auto_throttle: bool`, `var steering_assist: float`, `func set_track(centerline: PackedVector3Array)`.

`scenes/vehicle/chase_camera.tscn`: `var target: Node3D`.

KI-Fahrer steuern ihre Fahrzeuge ausschließlich über `set_input`.

## Rennen starten

`scenes/race/race.tscn` erhält vor dem Start:

```json
{"track_id": "harbor_night", "car_id": "lumo", "color": "#c8102e",
 "mode": "circuit", "laps": 3, "opponents": 5, "difficulty": "medium"}
```

`mode`: `circuit`, `sprint`, `time_trial`, `elimination`, `drift`.

## Platzhalter

Solange Modelle oder Daten fehlen, arbeiten „Fahren“ und „Rennen“ mit Quader-Autos und einer einfachen Teststrecke in ihrem eigenen Bereich.
