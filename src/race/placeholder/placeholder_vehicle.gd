extends RigidBody3D
## Stand-in for scenes/vehicle/vehicle.tscn with the same interface: a simple
## kinematic arcade model. Used only while the driving package is missing.

signal collided(impact: float)

var controls_enabled: bool = true
var speed_kmh: float = 0.0
var nitro_charge: float = 0.6
var slip_angle_deg: float = 0.0
## Ground height without physics (headless simulation).
var ground_provider: Callable
## True: nothing moves unless step() is called.
var manual: bool = false

var _car: Dictionary = {}
var _color := Color.RED
var _speed: float = 0.0
var _velocity_dir := Vector3.FORWARD
var _throttle: float = 0.0
var _brake: float = 0.0
var _steer: float = 0.0
var _steer_now: float = 0.0
var _handbrake: bool = false
var _nitro: bool = false
var _wheels: Array[Node3D] = []
var _front: Array[Node3D] = []


func setup(car_data: Dictionary, color: Color) -> void:
	_car = car_data
	_color = color


func _ready() -> void:
	freeze_mode = RigidBody3D.FREEZE_MODE_KINEMATIC
	freeze = true
	collision_layer = 2
	collision_mask = 1
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(1.9, 1.0, 4.2)
	shape.shape = box
	shape.position.y = 0.6
	add_child(shape)
	var model: Node3D = CarVisual.build(_car, _color)
	add_child(model)
	for node: Node in model.find_children("Wheel_*", "Node3D", true, false):
		_wheels.append(node as Node3D)
		if String(node.name).begins_with("Wheel_F"):
			_front.append(node as Node3D)


func set_input(throttle: float, brake: float, steer: float, handbrake: bool, nitro: bool) -> void:
	_throttle = clampf(throttle, 0.0, 1.0)
	_brake = clampf(brake, 0.0, 1.0)
	_steer = clampf(steer, -1.0, 1.0)
	_handbrake = handbrake
	_nitro = nitro


func reset_to(where: Transform3D) -> void:
	global_transform = where
	_speed = 0.0
	speed_kmh = 0.0
	slip_angle_deg = 0.0
	_velocity_dir = -where.basis.z


func _physics_process(delta: float) -> void:
	if not manual:
		step(delta)


func step(delta: float) -> void:
	var top: float = float(_car.get("top_speed_kmh", 220)) / 3.6
	var launch: float = (100.0 / 3.6) / float(_car.get("accel_0_100_s", 6.0))
	var handling: float = float(_car.get("handling", 0.6))
	var throttle: float = _throttle if controls_enabled else 0.0
	var brake: float = _brake if controls_enabled else 0.0
	var boosting: bool = controls_enabled and _nitro and nitro_charge > 0.0
	if boosting:
		nitro_charge = maxf(0.0, nitro_charge - delta * (0.45 - 0.2 * float(_car.get("nitro", 0.5))))
		top *= 1.15
		launch *= 1.6
		throttle = 1.0
	else:
		nitro_charge = minf(1.0, nitro_charge + delta * (0.03 + (0.15 if absf(slip_angle_deg) > 12.0 else 0.0)))

	var accel: float = throttle * launch * 1.25 * maxf(-1.0, 1.0 - pow(maxf(_speed, 0.0) / top, 2.0))
	accel -= brake * (10.0 + 9.0 * float(_car.get("braking", 0.6))) * signf(_speed if _speed > 0.5 else 1.0)
	accel -= 0.6 * signf(_speed)
	_speed += accel * delta
	_speed = clampf(_speed, -8.0 if brake > 0.0 else 0.0, top * 1.05)

	_steer_now = move_toward(_steer_now, _steer if controls_enabled else 0.0, delta * 5.0)
	var lateral: float = 9.0 + 8.0 * handling
	var pace: float = absf(_speed)
	var rate: float = minf(pace / 7.0, lateral / maxf(pace, 1.0)) * (1.6 if _handbrake else 1.0)
	rotate_y(-_steer_now * rate * signf(_speed) * delta)

	var forward: Vector3 = -global_transform.basis.z
	forward = Vector3(forward.x, 0.0, forward.z).normalized()
	_velocity_dir = Vector3(_velocity_dir.x, 0.0, _velocity_dir.z).normalized()
	if _velocity_dir.length_squared() < 0.5:
		_velocity_dir = forward
	var grip: float = 1.6 if _handbrake and pace > 8.0 else 7.0 + 6.0 * handling
	_velocity_dir = _velocity_dir.slerp(forward, 1.0 - exp(-grip * delta)).normalized()
	slip_angle_deg = rad_to_deg(forward.signed_angle_to(_velocity_dir, Vector3.UP)) if pace > 3.0 else 0.0

	var move: Vector3 = _velocity_dir * _speed * delta
	move = _against_barriers(move)
	var next: Vector3 = global_position + move
	next.y = _ground(next)
	global_position = next
	speed_kmh = _speed * 3.6

	var radius: float = float(_car.get("wheel_radius_m", 0.33))
	for wheel: Node3D in _wheels:
		wheel.rotate_object_local(Vector3.RIGHT, -_speed * delta / radius)
	for wheel: Node3D in _front:
		wheel.rotation.y = -_steer_now * 0.4


func _against_barriers(move: Vector3) -> Vector3:
	if manual or move.length_squared() < 0.000001 or not is_inside_tree():
		return move
	var from: Vector3 = global_position + Vector3.UP * 0.6
	var to: Vector3 = from + move + move.normalized() * 2.0
	var query := PhysicsRayQueryParameters3D.create(from, to, 1, [get_rid()])
	var hit: Dictionary = get_world_3d().direct_space_state.intersect_ray(query)
	if hit.is_empty() or absf((hit["normal"] as Vector3).y) > 0.5:
		return move
	var normal: Vector3 = hit["normal"]
	var impact: float = absf(_velocity_dir.dot(normal)) * absf(_speed)
	_velocity_dir = _velocity_dir.slide(normal).normalized()
	_speed *= clampf(1.0 - impact / 60.0, 0.4, 0.98)
	if impact > 3.0:
		collided.emit(impact)
	return move.slide(normal) * 0.8 + normal * 0.05


func _ground(at: Vector3) -> float:
	if not manual and is_inside_tree():
		var query := PhysicsRayQueryParameters3D.create(at + Vector3.UP * 2.0, at + Vector3.DOWN * 8.0, 1, [get_rid()])
		var hit: Dictionary = get_world_3d().direct_space_state.intersect_ray(query)
		if not hit.is_empty():
			return (hit["position"] as Vector3).y
	if ground_provider.is_valid():
		return ground_provider.call(at)
	return at.y
