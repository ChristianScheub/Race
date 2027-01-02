class_name Tunnels
extends Node
## Light and weather inside the tunnels of a generated road. Where they are stands in the track data:
## "tunnels": [{"from", "to", "height_m"}], first and last point of the centreline under the roof. The sun, the
## light of the sky and the rain on the lens fade out behind the portal, and the player's lamps go on.

## The eye needs this far to get used to the dark.
const BLEND_M: float = 15.0
## What is left of the sky's light deep inside, so that nothing turns black between two lamps.
const LEFT: float = 0.25
## Lamps hang below the roof at this distance; only those nearest to the camera are real lights.
const LAMP_EVERY_M: float = 16.0
const LIGHTS: Array[int] = [2, 3, 4, 6]  # per quality level
const HEIGHT_M: float = 5.2

## 0 outside, 1 deep inside: where the camera is.
var inside: float = 0.0

var _path: TrackPath
var _player: Racer
var _night: bool
## Per tunnel: from, to (metres along the line), height of the roof.
var _ranges: Array[Vector3] = []
var _lights: Array[OmniLight3D] = []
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
		_ranges.append(Vector3(path.distance_of(int(tunnel["from"])), path.distance_of(int(tunnel["to"])),
				float(tunnel.get("height_m", HEIGHT_M))))


func _ready() -> void:
	for node: Node in _world.find_children("*", "WorldEnvironment", true, false):
		_holder = node as WorldEnvironment
	for node: Node in _world.find_children("*", "DirectionalLight3D", true, false):
		_sun = node as DirectionalLight3D
		_sunshine = _sun.light_energy
	for i in LIGHTS[-1]:
		var light := OmniLight3D.new()
		light.light_color = Color(1.0, 0.86, 0.66)
		light.light_energy = 3.0
		light.omni_range = 14.0
		light.light_specular = 0.3
		light.visible = false
		light.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
		add_child(light)
		_lights.append(light)


## The lamps around the place `s`, nearest first ahead of the camera.
func lamps_near(s: float, count: int) -> PackedVector3Array:
	var places: Array[Vector2] = []
	for tunnel: Vector3 in _ranges:
		if s < tunnel.x - 60.0 or s > tunnel.y + 60.0:
			continue
		var n: int = maxi(1, int((tunnel.y - tunnel.x) / LAMP_EVERY_M))
		for k in n:
			var at: float = tunnel.x + (k + 0.5) * (tunnel.y - tunnel.x) / n
			if absf(at - s - 15.0) < 60.0:
				places.append(Vector2(at, tunnel.z))
	places.sort_custom(func(a: Vector2, b: Vector2) -> bool: return absf(a.x - s - 15.0) < absf(b.x - s - 15.0))
	var result := PackedVector3Array()
	for place: Vector2 in places.slice(0, count):
		result.append(_path.sample(place.x) + Vector3.UP * (place.y - 0.5))
	return result


## How deep inside a tunnel the place `s` on the line is, 0..1.
func depth_at(s: float) -> float:
	for tunnel: Vector3 in _ranges:
		if s > tunnel.x and s < tunnel.y:
			return clampf(minf(s - tunnel.x, tunnel.y - s) / BLEND_M, 0.0, 1.0)
	return 0.0


func _process(_delta: float) -> void:
	var camera: Camera3D = get_viewport().get_camera_3d()
	if camera == null:
		return
	var s: float = _path.project(camera.global_position, _player.index, 12)["s"]
	# World positions: set anew every frame, so that a shift of the world needs no care.
	var lamps: PackedVector3Array = lamps_near(s, LIGHTS[clampi(Graphics.quality, 0, 3)])
	for i in _lights.size():
		_lights[i].visible = i < lamps.size()
		if i < lamps.size():
			_lights[i].position = lamps[i]
	var now: float = depth_at(s)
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
