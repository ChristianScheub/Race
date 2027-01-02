class_name AiDriver
extends RefCounted
## Drives a vehicle along the racing line, only through set_input(). What it does
## with the line, the brakes, the nitro and the other cars is its character.

const STUCK_AFTER_S: float = 3.0
const MISTAKE_S: float = 1.1

var line: RacingLine
var vehicle: Node3D
var persona: AiPersona
## Personal side offset, so that the field does not drive in single file.
var bias: float = 0.0
## Set by the race: small rubber band.
var boost: float = 1.0
var resets: int = 0
var mistakes: int = 0
## Metres left to roll after the finish; negative while still racing.
var stop_left: float = -1.0

var _lane: float = 0.0

var _speeds := PackedFloat32Array()
var _rng := RandomNumberGenerator.new()
var _stuck_s: float = 0.0
var _side_now: float = 0.0
var _mistake_left: float = 0.0
var _mistake_side: float = 0.0
var _clock: float = 0.0
var _angle: float = 0.0


func _init(racing_line: RacingLine, car_vehicle: Node3D, car_data: Dictionary,
		character: AiPersona, side_bias: float, seed_value: int = 0) -> void:
	line = racing_line
	vehicle = car_vehicle
	persona = character
	bias = side_bias
	_rng.seed = seed_value if seed_value != 0 else randi()
	var pace: float = persona.pace()
	var top: float = float(car_data["top_speed_kmh"]) / 3.6
	# The drifter gives away speed on the straights.
	if persona.trait_name == "drifter":
		top *= 0.95
	_speeds = line.speeds(top, (6.0 + 6.0 * float(car_data["handling"])) * pace,
			(6.0 + 6.0 * float(car_data["braking"])) * pace * lerpf(0.75, 1.35, persona.late_braking))


## After the finish: follow the road and come to rest `distance` metres on,
## `lane` metres beside the middle, without racing anyone.
func roll_out(racer: Racer, distance: float, lane: float) -> void:
	var path: TrackPath = line.path
	stop_left = maxf(distance, 0.0)
	if not path.closed:
		stop_left = clampf(path.length - racer.s - 6.0, 0.0, stop_left)
	_lane = lane


## Side of the road on which the car comes to rest.
func roll_lane() -> float:
	return _lane


func _roll(delta: float, racer: Racer) -> void:
	var path: TrackPath = line.path
	var at: Dictionary = path.project(vehicle.global_position, racer.index)
	racer.s = at["s"]
	racer.index = at["index"]
	racer.lateral = at["lateral"]
	var speed: float = absf(float(vehicle.get("speed_kmh"))) / 3.6
	stop_left = maxf(stop_left - speed * delta, 0.0)
	if speed < 2.0:
		# Holds the car; braking on would drive it backwards.
		vehicle.call("set_input", 0.0, 0.0, 0.0, false, false)
		vehicle.set("controls_enabled", false)
		return
	var ahead_s: float = racer.s + 8.0 + speed * 0.4
	var limit: float = maxf(0.0, path.width * 0.5 - 1.4)
	var target: Vector3 = path.sample(ahead_s) + path.right(ahead_s) * clampf(_lane, -limit, limit)
	var local: Vector3 = vehicle.global_transform.affine_inverse() * target
	var steer: float = clampf(atan2(local.x, -local.z) * 3.2, -1.0, 1.0)
	var wanted: float = minf(_speeds[path.segment_at(racer.s + speed * 0.4 + 3.0)], sqrt(12.0 * stop_left))
	var brake: float = clampf((speed - wanted) / 4.0, 0.0, 1.0) if speed > wanted else 0.0
	vehicle.call("set_input", 0.0, maxf(brake, 0.12), steer, false, false)


func drive(delta: float, racer: Racer, rules: RaceRules = null) -> void:
	var path: TrackPath = line.path
	if stop_left >= 0.0:
		_roll(delta, racer)
		return
	var speed: float = absf(float(vehicle.get("speed_kmh"))) / 3.6
	_clock += delta
	_maybe_err(delta, speed)

	var ahead_s: float = racer.s + 8.0 + speed * 0.4
	var i: int = path.segment_at(ahead_s)
	var limit: float = maxf(0.0, path.width * 0.5 - 1.4)
	# Line fidelity: the sloppy driver is between the middle and the ideal line
	# and sways.
	var offset: float = line.offsets[i] * lerpf(0.35, 1.0, persona.line)
	offset += sin(_clock * 0.9 + bias * 3.0) * (1.0 - persona.line) * 2.4
	_side_now = move_toward(_side_now, _side_step(racer, rules, offset), delta * (3.0 + 4.0 * persona.aggression))
	offset += bias * 0.5 + _side_now
	if _mistake_left > 0.0:
		offset += _mistake_side
	offset = clampf(offset, -limit, limit)
	var target: Vector3 = path.sample(ahead_s) + path.right(ahead_s) * offset
	var local: Vector3 = vehicle.global_transform.affine_inverse() * target
	# Positive = target is to the right.
	var angle: float = atan2(local.x, -local.z)
	# From about 160 km/h the steering is damped, or it weaves and runs wide.
	var turning: float = (angle - _angle) / maxf(delta, 0.001)
	_angle = angle
	var steer: float = clampf(angle * 3.2 + turning * 1.7 * clampf((speed - 45.0) / 10.0, 0.0, 1.0), -1.0, 1.0)

	# Late brakers look less far ahead.
	var look: int = path.segment_at(racer.s + speed * lerpf(0.5, 0.2, persona.late_braking) + 3.0)
	var wanted: float = target_speed(look)
	if _mistake_left > 0.0:
		_mistake_left -= delta
		wanted *= 1.18
	var throttle: float = 1.0 if speed < wanted else 0.0
	var brake: float = clampf((speed - wanted) / 4.0, 0.0, 1.0) if speed > wanted + 1.0 else 0.0
	if speed > wanted - 1.0 and speed <= wanted + 1.0:
		throttle = 0.45
	var handbrake: bool = persona.trait_name == "drifter" and absf(angle) > 0.2 and speed > 22.0 and speed < 45.0
	vehicle.call("set_input", throttle, brake, steer, handbrake, wants_nitro(racer, rules, angle, speed, wanted))

	_stuck_s = _stuck_s + delta if speed < 2.0 else maxf(0.0, _stuck_s - delta)
	if _stuck_s > STUCK_AFTER_S or absf(racer.lateral) > path.width * 0.5 + 6.0:
		reset_on_track(racer)


## What the driver wants to do at this point of the line, m/s.
func target_speed(index: int) -> float:
	return _speeds[index] * boost * lerpf(0.9, 1.0, persona.pace())


func _maybe_err(delta: float, speed: float) -> void:
	# error_rate 0.1 is about one mistake every 20 seconds.
	if _mistake_left <= 0.0 and speed > 15.0 and _rng.randf() < persona.error_rate * 0.5 * delta:
		_mistake_left = MISTAKE_S
		_mistake_side = (1.0 if _rng.randf() < 0.5 else -1.0) * 2.0
		mistakes += 1


## Sideways move because of other cars: make room, push or block.
func _side_step(racer: Racer, rules: RaceRules, own_offset: float) -> float:
	if rules == null:
		return 0.0
	var step: float = 0.0
	for other: Racer in rules.racers:
		if other == racer or not other.active():
			continue
		var gap: float = other.progress - racer.progress
		var beside: float = other.lateral - racer.lateral
		# Blockers move in front of the car that is closing in from behind.
		if persona.trait_name == "blocker" and other.is_player and gap < -2.0 and gap > -18.0:
			step = clampf(other.lateral - own_offset, -4.0, 4.0)
		elif persona.trait_name in ["rammer", "pusher"] and absf(gap) < 5.0 and absf(beside) < 5.0 \
				and _is_target(other):
			step = signf(beside) * 2.5 * persona.aggression
		elif gap > 0.0 and gap < 9.0 + 8.0 * (1.0 - persona.aggression) and absf(beside) < 2.6:
			# Pass: the gentle leave more room.
			var room: float = lerpf(3.6, 2.2, persona.aggression)
			step = room if racer.lateral >= other.lateral else -room
		elif persona.trait_name == "careful" and absf(gap) < 6.0 and absf(beside) < 4.0:
			step = -signf(beside) * 1.5
	return step


## A team mate only goes for the other side.
func _is_target(other: Racer) -> bool:
	if persona.team.is_empty() and persona.trait_name == "rammer":
		return true
	return other.is_player or persona.trait_name == "rammer"


func wants_nitro(racer: Racer, rules: RaceRules, angle: float, speed: float, wanted: float) -> bool:
	var charge: float = float(vehicle.get("nitro_charge"))
	var straight: bool = absf(angle) < 0.05 and wanted - speed > 12.0
	var progress: float = 0.0
	if rules != null and is_finite(rules.finish_distance):
		progress = racer.progress / rules.finish_distance
	match persona.trait_name:
		"rammer":
			# Too early, and even in gentle bends.
			return charge > 0.25 and absf(angle) < 0.15
		"blocker":
			return straight and charge > 0.2 and progress > 0.7
		"pusher":
			if rules != null and charge > 0.2 and absf(angle) < 0.1:
				for other: Racer in rules.racers:
					if other.is_player and bool(other.vehicle.get("nitro_active")):
						return true
	return persona.skill > 0.6 and straight and charge > 0.5


func reset_on_track(racer: Racer) -> void:
	_stuck_s = 0.0
	resets += 1
	vehicle.call("reset_to", AiDriver.pose_on_track(line.path, racer.s))


## Upright pose on the centerline at distance `s`, facing the driving direction.
static func pose_on_track(path: TrackPath, s: float) -> Transform3D:
	var forward: Vector3 = path.direction(s)
	var flat := Vector3(forward.x, 0.0, forward.z).normalized()
	return Transform3D(Basis.looking_at(flat, Vector3.UP), path.sample(s) + Vector3.UP * 0.5)
