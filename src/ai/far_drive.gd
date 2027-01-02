class_name FarDrive
extends RefCounted
## A rival on a long track, far from the player: it runs along its line by distance and speed only,
## without physics, picture or sound. Progress, places and splits go on being counted from its
## position like for everybody else. It becomes a real car again well before it can be seen.

## Distance to the player at which a car turns real, and from which it may stop being so. At 600 m a
## car is three pixels wide.
static var real_m: float = 600.0
static var far_m: float = 750.0
## Room a car needs to come back onto the road.
const ROOM_M: float = 8.0
const LANES: Array[float] = [0.0, -3.2, 3.2]
## The learned pace starts at 1 and gives in to what was driven after some hundred metres.
const DOUBT_M: float = 200.0

var on: bool = false
var speed: float = 0.0
## Place on the line. Counted here and not taken back from the position: on the inside of a tight bend
## the nearest point of the line stands still.
var s: float = 0.0

var _racer: Racer
var _path: TrackPath
var _lane: float = 0.0
## Metres really driven, and metres this simple model would have driven meanwhile. Nitro, mistakes and
## traffic make the difference, a few percent either way.
var _real: float = 0.0
var _model: float = 0.0
var _model_speed: float = 0.0


func _init(racer: Racer, path: TrackPath) -> void:
	_racer = racer
	_path = path


## Where the car belongs right now, `aside` metres beside its lane.
func pose(aside: float = 0.0) -> Transform3D:
	var limit: float = maxf(0.0, _path.width * 0.5 - 1.6)
	var where: Transform3D = AiDriver.pose_on_track(_path, s)
	where.origin += _path.right(s) * clampf(_lane + aside, -limit, limit) - Vector3.UP * 0.5
	return where


func start() -> void:
	on = true
	speed = _racer.vehicle.call("forward_speed")
	_lane = _racer.lateral
	s = _racer.s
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


## Call every physics frame while the car is real.
func learn(delta: float) -> void:
	if not _racer.active():
		return
	_model_speed = _next_speed(_model_speed, _racer.driver.target_speed(_index_ahead(_racer.s, _model_speed)), delta)
	var driven: float = _racer.vehicle.call("forward_speed")
	if driven < _model_speed * 0.5:
		# a crash or a reset says nothing about the pace: start over from here
		_model_speed = maxf(driven, 0.0)
		return
	_model += _model_speed * delta
	_real += driven * delta


## How far the real car gets in the time the model needs for one metre.
func pace() -> float:
	return clampf((_real + DOUBT_M) / (_model + DOUBT_M), 0.9, 1.1)


## Takes over a pace learned earlier.
func trust(known: float) -> void:
	_model = DOUBT_M * 10.0
	_real = (_model + DOUBT_M) * known - DOUBT_M


func _index_ahead(from: float, at_speed: float) -> int:
	return _path.segment_at(from + at_speed * 0.35 + 3.0)


func _next_speed(now: float, wanted: float, delta: float) -> float:
	var specs: DriveSpecs = _racer.vehicle.call("get_specs")
	if now < wanted:
		return minf(now + specs.drive_accel(now) * delta, wanted)
	return maxf(now - specs.brake_decel * delta, wanted)


func drive(delta: float) -> void:
	var driver: AiDriver = _racer.driver
	var at: int = _index_ahead(s, speed)
	var wanted: float = driver.target_speed(at)
	var aim: float = driver.line.offsets[at] + driver.bias * 0.5
	if driver.stop_left >= 0.0:
		driver.stop_left = maxf(driver.stop_left - speed * delta, 0.0)
		wanted = minf(wanted, sqrt(12.0 * driver.stop_left))
		aim = driver.roll_lane()
		if wanted < 1.0:
			speed = 0.0
			wanted = 0.0
	speed = _next_speed(speed, wanted, delta)
	_lane = move_toward(_lane, aim, delta * 2.0)
	s += speed * pace() * delta
	if not _racer.active():
		# the rules no longer follow a car that has finished
		_racer.s = s
		_racer.index = _path.segment_at(s)
		_racer.lateral = _lane
	_racer.vehicle.global_transform = Transform3D(AiDriver.pose_on_track(_path, s).basis,
			_path.sample(s) + _path.right(s) * _lane)
