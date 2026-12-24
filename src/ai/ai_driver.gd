class_name AiDriver
extends RefCounted
## Drives a vehicle along the racing line, only through set_input().

const SKILL: Dictionary = {"easy": 0.80, "medium": 0.90, "hard": 0.99}
const STUCK_AFTER_S: float = 3.0

var line: RacingLine
var vehicle: Node3D
var skill: float = 0.9
## Personal side offset, so that the field does not drive in single file.
var bias: float = 0.0
## Set by the race: small rubber band and side step around a slower car.
var boost: float = 1.0
var avoid: float = 0.0
var resets: int = 0

var _speeds := PackedFloat32Array()
var _stuck_s: float = 0.0
var _avoid_now: float = 0.0


func _init(racing_line: RacingLine, car_vehicle: Node3D, car_data: Dictionary,
		difficulty: String, side_bias: float) -> void:
	line = racing_line
	vehicle = car_vehicle
	skill = SKILL.get(difficulty, 0.9)
	bias = side_bias
	var top: float = float(car_data["top_speed_kmh"]) / 3.6
	_speeds = line.speeds(top, (6.0 + 6.0 * float(car_data["handling"])) * skill,
			(6.0 + 6.0 * float(car_data["braking"])) * skill)


func drive(delta: float, racer: Racer) -> void:
	var path: TrackPath = line.path
	var speed: float = absf(float(vehicle.get("speed_kmh"))) / 3.6
	var position: Vector3 = vehicle.global_position
	var ahead_s: float = racer.s + 8.0 + speed * 0.4
	var i: int = path.segment_at(ahead_s)
	_avoid_now = move_toward(_avoid_now, avoid, delta * 4.0)
	var limit: float = maxf(0.0, path.width * 0.5 - 1.4)
	var offset: float = clampf(line.offsets[i] + bias + _avoid_now, -limit, limit)
	var target: Vector3 = path.sample(ahead_s) + path.right(ahead_s) * offset
	var local: Vector3 = vehicle.global_transform.affine_inverse() * target
	# Positive = target is to the right.
	var angle: float = atan2(local.x, -local.z)
	var steer: float = clampf(angle * 3.2, -1.0, 1.0)

	var look: int = path.segment_at(racer.s + speed * 0.35 + 3.0)
	var wanted: float = _speeds[look] * boost * lerpf(0.9, 1.0, skill)
	var throttle: float = 1.0 if speed < wanted else 0.0
	var brake: float = clampf((speed - wanted) / 4.0, 0.0, 1.0) if speed > wanted + 1.0 else 0.0
	if speed > wanted - 1.0 and speed <= wanted + 1.0:
		throttle = 0.45
	var nitro: bool = skill > 0.85 and absf(angle) < 0.05 and wanted - speed > 12.0 \
			and float(vehicle.get("nitro_charge")) > 0.5
	vehicle.call("set_input", throttle, brake, steer, false, nitro)

	_stuck_s = _stuck_s + delta if speed < 2.0 else maxf(0.0, _stuck_s - delta)
	if _stuck_s > STUCK_AFTER_S or absf(racer.lateral) > path.width * 0.5 + 6.0:
		reset_on_track(racer)


func reset_on_track(racer: Racer) -> void:
	_stuck_s = 0.0
	resets += 1
	vehicle.call("reset_to", AiDriver.pose_on_track(line.path, racer.s))


## Upright pose on the centerline at distance `s`, facing the driving direction.
static func pose_on_track(path: TrackPath, s: float) -> Transform3D:
	var forward: Vector3 = path.direction(s)
	var flat := Vector3(forward.x, 0.0, forward.z).normalized()
	return Transform3D(Basis.looking_at(flat, Vector3.UP), path.sample(s) + Vector3.UP * 0.5)
