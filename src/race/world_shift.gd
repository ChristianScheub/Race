class_name WorldShift
extends RefCounted
## Keeps a long race near the origin. 32 bit positions have steps of millimetres some ten
## kilometres out, and cars, camera and shadows tremble. When the player is too far away, everything
## with a world position moves by the same step within one physics frame, and nothing seems to happen.
##
## Track coordinates = world coordinates + origin. Who keeps a position beyond a frame either moves
## here or stores track coordinates (ghosts).

const AT_M: float = 2000.0
## Tyre smoke and sparks cannot be moved; for so long the shift waits until they are gone.
const LATEST_M: float = 2400.0
## Whole steps, so that moving rounds nothing.
const STEP_M: float = 256.0

var count: int = 0

var _race: Node
var _path: TrackPath
var _world: Node3D
var _on: bool


func _init(race: Node, path: TrackPath, on: bool) -> void:
	_race = race
	_path = path
	_on = on


## Before the world is built: start with the grid close to the origin.
func begin(start: Vector3) -> void:
	if _on:
		_path.move_origin(_snapped(start))
		_tell_shaders()


func attach(world: Node3D) -> void:
	_world = world
	if _on:
		# The world jumps; only the cars glide between two physics frames.
		world.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
		world.position = -_path.origin


func end() -> void:
	if _on:
		RenderingServer.global_shader_parameter_set("world_origin", Vector3.ZERO)


## Call at the start of a physics frame, before anyone uses a position.
func update(player: Node3D, vehicles: Array[Node3D]) -> void:
	if not _on:
		return
	var away: float = Vector2(player.global_position.x, player.global_position.z).length()
	if away < AT_M:
		return
	if away < LATEST_M and vehicles.any(func(v: Node3D) -> bool:
			return v.has_method("leaves_traces") and v.call("leaves_traces")):
		return
	move_by(_snapped(player.global_position), vehicles)


func move_by(step: Vector3, vehicles: Array[Node3D]) -> void:
	count += 1
	_path.move_origin(_path.origin + step)
	_world.position = -_path.origin
	_tell_shaders()
	for vehicle: Node3D in vehicles:
		if vehicle.has_method("shift_world"):
			vehicle.call("shift_world", step)
		else:
			vehicle.global_position -= step
			vehicle.reset_physics_interpolation()
	_race.call("world_shifted", step)


func _tell_shaders() -> void:
	RenderingServer.global_shader_parameter_set("world_origin", _path.origin)


static func _snapped(position: Vector3) -> Vector3:
	return Vector3(snappedf(position.x, STEP_M), 0.0, snappedf(position.z, STEP_M))
