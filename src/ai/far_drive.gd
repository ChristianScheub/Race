class_name FarDrive
extends RefCounted
## A rival on a long track, far from the player: it runs along its line by distance and speed only,
## without physics, picture or sound. Progress, places and splits go on being counted from its
## position like for everybody else. It becomes a real car again well before it can be seen.

## Distance to the player at which a car turns real, and from which it may stop being so. At 600 m a
## car is three pixels wide.
const REAL_M: float = 600.0
const FAR_M: float = 750.0
## Room a car needs to come back onto the road.
const ROOM_M: float = 8.0
const LANES: Array[float] = [0.0, -3.2, 3.2]
## Real cars lose a little on their line, in bends and through mistakes.
const PACE: float = 1.0

var on: bool = false
var speed: float = 0.0

var _racer: Racer
var _path: TrackPath
var _lane: float = 0.0


func _init(racer: Racer, path: TrackPath) -> void:
	_racer = racer
	_path = path


## Where the car belongs right now, `aside` metres beside its lane.
func pose(aside: float = 0.0) -> Transform3D:
	var limit: float = maxf(0.0, _path.width * 0.5 - 1.6)
	var where: Transform3D = AiDriver.pose_on_track(_path, _racer.s)
	where.origin += _path.right(_racer.s) * clampf(_lane + aside, -limit, limit) - Vector3.UP * 0.5
	return where


func start() -> void:
	on = true
	speed = _racer.vehicle.call("forward_speed")
	_lane = _racer.lateral
	_racer.vehicle.visible = false
	_racer.vehicle.process_mode = Node.PROCESS_MODE_DISABLED


## Turns real if there is ground and room, else tries again next time. `others`: the real cars.
func stop(others: Array[Node3D]) -> bool:
	for aside: float in LANES:
		var where: Transform3D = _on_ground(pose(aside))
		if where == Transform3D.IDENTITY:
			return false
		if others.any(func(other: Node3D) -> bool:
				return other.global_position.distance_to(where.origin) < (ROOM_M if aside == 0.0 else 2.6) \
						or (aside != 0.0 and _beside(where, other.global_position))):
			continue
		on = false
		_racer.vehicle.process_mode = Node.PROCESS_MODE_INHERIT
		_racer.vehicle.visible = true
		_racer.vehicle.call("place_moving", where, speed)
		return true
	return false


## Whether another car stands in this lane, just ahead or behind.
func _beside(where: Transform3D, other: Vector3) -> bool:
	var local: Vector3 = where.affine_inverse() * other
	return absf(local.x) < 2.6 and absf(local.z) < ROOM_M


## The pose laid on the road, or IDENTITY without one.
func _on_ground(where: Transform3D) -> Transform3D:
	var query := PhysicsRayQueryParameters3D.create(where.origin + Vector3.UP * 3.0, where.origin + Vector3.DOWN * 4.0)
	var cars: Array[RID] = []
	for i in 8:
		query.exclude = cars
		var hit: Dictionary = _racer.vehicle.get_world_3d().direct_space_state.intersect_ray(query)
		if hit.is_empty():
			return Transform3D.IDENTITY
		if hit["collider"] is StaticBody3D:
			var up: Vector3 = hit["normal"]
			var ahead: Vector3 = (-where.basis.z).slide(up).normalized()
			return Transform3D(Basis.looking_at(ahead, up), hit["position"])
		cars.append(hit["rid"])
	return Transform3D.IDENTITY


func drive(delta: float) -> void:
	var driver: AiDriver = _racer.driver
	var specs: DriveSpecs = _racer.vehicle.call("get_specs")
	var at: int = _path.segment_at(_racer.s + speed * 0.35 + 3.0)
	var wanted: float = driver.target_speed(at) * PACE
	var aim: float = driver.line.offsets[at] + driver.bias * 0.5
	if driver.stop_left >= 0.0:
		driver.stop_left = maxf(driver.stop_left - speed * delta, 0.0)
		wanted = minf(wanted, sqrt(12.0 * driver.stop_left))
		aim = driver.roll_lane()
		if wanted < 1.0:
			speed = 0.0
	if speed < wanted:
		speed = minf(speed + specs.drive_accel(speed) * delta, wanted)
	else:
		speed = maxf(speed - specs.brake_decel * delta, wanted)
	_lane = move_toward(_lane, aim, delta * 2.0)
	# pose() reads the racer's place, which the rules update from the position once per frame.
	var next: float = _racer.s + speed * delta
	if not _racer.active():
		_racer.s = next
		_racer.index = _path.segment_at(next)
		_racer.lateral = _lane
	_racer.vehicle.global_transform = Transform3D(AiDriver.pose_on_track(_path, next).basis,
			_path.sample(next) + _path.right(next) * _lane)
