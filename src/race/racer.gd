class_name Racer
extends RefCounted
## One car in a race: who drives it and how far it got.

var name: String = ""
var car_id: String = ""
## Id in data/events/drivers.json, empty for nameless opponents.
var driver_id: String = ""
var is_player: bool = false
var vehicle: Node3D
var driver: AiDriver
## Set on long tracks: drives the car without physics while the player is far away.
var far: FarDrive

## Metres driven past the start line (negative on the grid).
var progress: float = 0.0
var s: float = 0.0
var index: int = -1
var lateral: float = 0.0
var lap: int = 1
var lap_started: float = 0.0
var best_lap: float = 0.0
var finished: bool = false
var finish_time: float = 0.0
## Race time at each split passed so far.
var splits := PackedFloat32Array()
## 0 = still in; otherwise the order of elimination, first = 1.
var eliminated: int = 0


func active() -> bool:
	return not finished and eliminated == 0
