class_name Tunnels
extends Node
## Light and weather inside the tunnels of a generated road. Where they are stands in the track data:
## "tunnels": [{"from", "to"}], first and last point of the centreline under the roof. The sun, the
## light of the sky and the rain on the lens fade out behind the portal, and the player's lamps go on.

## The eye needs this far to get used to the dark.
const BLEND_M: float = 15.0
## What is left of the sky's light deep inside, so that nothing turns black between two lamps.
const LEFT: float = 0.25

## 0 outside, 1 deep inside: where the camera is.
var inside: float = 0.0

var _path: TrackPath
var _player: Racer
var _night: bool
var _ranges: Array[Vector2] = []
var _world: Node
var _holder: WorldEnvironment
## The graphics settings replace it by a copy of their own when they change.
var _environment: Environment
var _sun: DirectionalLight3D
var _ambient: float = 1.0
var _sunshine: float = 1.0
var _lamps_on: bool = false


func _init(track: Dictionary, path: TrackPath, player: Racer, world: Node, night: bool) -> void:
	name = "Tunnels"
	_path = path
	_player = player
	_world = world
	_night = night
	for tunnel: Dictionary in track["tunnels"]:
		_ranges.append(Vector2(path.distance_of(int(tunnel["from"])), path.distance_of(int(tunnel["to"]))))


func _ready() -> void:
	for node: Node in _world.find_children("*", "WorldEnvironment", true, false):
		_holder = node as WorldEnvironment
	for node: Node in _world.find_children("*", "DirectionalLight3D", true, false):
		_sun = node as DirectionalLight3D
		_sunshine = _sun.light_energy


## How deep inside a tunnel the place `s` on the line is, 0..1.
func depth_at(s: float) -> float:
	for tunnel: Vector2 in _ranges:
		if s > tunnel.x and s < tunnel.y:
			return clampf(minf(s - tunnel.x, tunnel.y - s) / BLEND_M, 0.0, 1.0)
	return 0.0


func _process(_delta: float) -> void:
	var camera: Camera3D = get_viewport().get_camera_3d()
	if camera == null:
		return
	var now: float = depth_at(_path.project(camera.global_position, _player.index, 12)["s"])
	var changed: bool = _holder != null and _holder.environment != _environment
	if changed:
		_environment = _holder.environment
		_ambient = _environment.ambient_light_energy
	if is_equal_approx(now, inside) and not changed:
		return
	inside = now
	if _environment != null:
		_environment.ambient_light_energy = _ambient * lerpf(1.0, LEFT, inside)
	if _sun != null:
		_sun.light_energy = _sunshine * (1.0 - inside)
	var lens := _world.find_child("KitLens", true, false) as CanvasLayer
	if lens != null:
		lens.visible = inside < 0.5
	var wanted: bool = inside > 0.3
	if wanted != _lamps_on and not _night and _player.vehicle.has_method("get_visuals"):
		_lamps_on = wanted
		_player.vehicle.call("get_visuals").call("set_headlights", wanted)
