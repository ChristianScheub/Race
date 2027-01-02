class_name PlayerInput
extends Node
## Reads keyboard, gamepad, touch buttons and tilt and feeds them into the
## vehicle. Creates its own touch controls on devices with a touch screen.

const TILT_DEAD_ZONE_DEG: float = 2.0
## Button steering in two stages: a tap gives a small correction quickly, holding
## on turns further towards full lock.
const FIRST_STAGE: float = 0.45
const FIRST_STAGE_RATE: float = 4.5
const SECOND_STAGE_RATE: float = 1.8
const RETURN_RATE: float = 8.0
## Slip angle from which the countersteer help starts.
const TILT_RANGE_DEG: float = 15.0
## Above 1: finer around the middle, full lock at the same angle.
const TILT_PROGRESSION: float = 1.3
## Tilting steers finely already, so the line assist holds back.
const TILT_ASSIST_SHARE: float = 0.4
const COUNTERSTEER_FROM_DEG: float = 6.0

var vehicle: Vehicle
## "buttons" or "tilt".
var scheme: String = "buttons":
	set(value):
		scheme = value
		if _touch != null:
			_touch.show_steering = value != "tilt"
var auto_throttle: bool = false:
	set(value):
		auto_throttle = value
		if _touch != null:
			_touch.show_throttle = not value
## 0 = off, 1 = strong. Nudges the car along the track.
var steering_assist: float = 0.3
## 0.5 to 2: how fast the buttons turn the wheel.
var steering_sensitivity: float = 1.0
## 0 = off, 1 = strong. Steers into a slide, so drifts can be caught.
var countersteer_assist: float = 0.6
## Short buzz when nitro kicks in; follows the "vibration" setting.
var vibration: bool = true
## Moves the touch buttons in from the screen edges (x) and up (y), in pixels
## of the 1280x720 base resolution.
var controls_offset := Vector2.ZERO:
	set(value):
		controls_offset = value
		if _touch != null:
			_touch.inset = value
## Degrees of roll for full lock (tilt steering).
var tilt_range_deg: float = TILT_RANGE_DEG
## Flips tilt steering, for devices that report the sensor the other way round.
var tilt_inverted: bool = false
## Settings menus may hide the touch buttons (e.g. while paused).
var controls_visible: bool = true:
	set(value):
		controls_visible = value
		if _touch != null:
			_touch.visible = value and _wants_touch
## Button size factor and opacity of the touch controls.
var button_scale: float = 1.0:
	set(value):
		button_scale = value
		if _touch != null:
			_touch.button_scale = value
## Swaps the sides: steering right, pedals left.
var controls_mirrored: bool = false:
	set(value):
		controls_mirrored = value
		if _touch != null:
			_touch.mirrored = value
var button_opacity: float = 0.75:
	set(value):
		button_opacity = value
		if _touch != null:
			_touch.modulate.a = value

var _touch: TouchControls
var _wants_touch: bool = false
var _track := PackedVector3Array()
var _nearest: int = 0
var _steer: float = 0.0
var _nitro_held: bool = false
var _tilt_zero: float = 0.0
var _reported_go: bool = false
var _reported_moving: bool = false


func set_track(centerline: PackedVector3Array) -> void:
	_track = centerline
	_nearest = -1


## The same line with new numbers, after the world's origin moved.
func move_track(centerline: PackedVector3Array) -> void:
	_track = centerline


## Takes the current way of holding the phone as straight ahead.
func calibrate_tilt() -> void:
	_tilt_zero = _roll_deg()


func _ready() -> void:
	_wants_touch = DisplayServer.is_touchscreen_available() or OS.has_feature("mobile")
	_touch = TouchControls.new()
	_touch.show_steering = scheme != "tilt"
	_touch.show_throttle = not auto_throttle
	_touch.button_scale = button_scale
	_touch.mirrored = controls_mirrored
	_touch.inset = controls_offset
	var profile: Node = get_node_or_null("/root/Profile")
	if profile != null and profile.has_method("setting"):
		var wanted: Variant = profile.call("setting", "vibration")
		if wanted is bool:
			vibration = wanted
	_touch.modulate.a = button_opacity
	_touch.visible = _wants_touch and controls_visible
	add_child(_touch)
	# Markers for the emulator smoke test: the race is loaded ...
	print("RACE_LOADED")


func _physics_process(delta: float) -> void:
	if vehicle == null or not is_instance_valid(vehicle):
		return
	var touch_on: bool = _touch.visible
	var throttle: float = Input.get_action_strength("accelerate")
	var brake: float = Input.get_action_strength("brake")
	var wanted: float = Input.get_axis("steer_left", "steer_right")
	var handbrake: bool = Input.is_action_pressed("handbrake")
	var nitro: bool = Input.is_action_pressed("nitro")
	if touch_on:
		if _touch.is_down("throttle"):
			throttle = 1.0
		if _touch.is_down("brake"):
			brake = 1.0
		handbrake = handbrake or _touch.is_down("drift")
		nitro = nitro or _touch.is_down("nitro")
		var buttons: float = float(_touch.is_down("right")) - float(_touch.is_down("left"))
		if absf(buttons) > 0.0:
			wanted = buttons
		_touch.nitro_charge = vehicle.nitro_charge
	if scheme == "tilt" and is_zero_approx(wanted):
		wanted = _tilt_steer()
	if auto_throttle and brake < 0.1:
		throttle = 1.0

	# Buttons and keys are on/off: shape them into a wheel that can be fed.
	_steer = wanted if scheme == "tilt" and absf(_tilt_steer()) > 0.0 else ramp_steer(_steer, wanted, delta)
	var steer: float = countersteered(assisted_steer(_steer))
	var was_boosting: bool = vehicle.nitro_active
	vehicle.set_input(throttle, brake, steer, handbrake, nitro)
	if vibration and nitro and not _nitro_held and vehicle.nitro_charge > 0.05 and not was_boosting:
		Input.vibrate_handheld(40)
	_nitro_held = nitro
	_report()


## ... the countdown is over, and the car is moving.
func _report() -> void:
	if not _reported_go and vehicle.controls_enabled:
		_reported_go = true
		print("RACE_GO fps=%.1f" % Engine.get_frames_per_second())
	if not _reported_moving and vehicle.controls_enabled and vehicle.speed_kmh > 8.0:
		_reported_moving = true
		print("RACE_DRIVE_OK fps=%.1f" % Engine.get_frames_per_second())


## Next wheel position for on/off input held at `wanted` (-1, 0 or 1; analog
## sticks give values in between).
func ramp_steer(current: float, wanted: float, delta: float) -> float:
	var sensitivity: float = clampf(steering_sensitivity, 0.5, 2.0)
	if is_zero_approx(wanted) or wanted * current < 0.0:
		return move_toward(current, 0.0 if is_zero_approx(wanted) else wanted,
				RETURN_RATE * delta)
	var target: float = absf(wanted)
	var now: float = absf(current)
	var rate: float = FIRST_STAGE_RATE if now < FIRST_STAGE else SECOND_STAGE_RATE
	if now > target:
		rate = RETURN_RATE
	return move_toward(current, signf(wanted) * target, rate * sensitivity * delta)


## Adds opposite lock while the car slides.
func countersteered(steer: float) -> float:
	if countersteer_assist <= 0.0 or vehicle.handbrake_input \
			or vehicle.slip_angle_deg < COUNTERSTEER_FROM_DEG:
		return steer
	var local: Vector3 = vehicle.global_basis.inverse() * vehicle.linear_velocity
	# Positive: the car travels to the right of where it points.
	var towards: float = atan2(local.x, -local.z)
	var help: float = clampf(towards / Vehicle.MAX_STEER_RAD, -1.0, 1.0)
	return clampf(steer + help * clampf(countersteer_assist, 0.0, 1.0), -1.0, 1.0)


## The player's steering, nudged towards the line of the track.
func assisted_steer(player: float) -> float:
	if steering_assist <= 0.0 or _track.size() < 3 or vehicle.speed_kmh < 20.0 \
			or vehicle.handbrake_input or vehicle.forward_speed() < 0.0:
		return player
	_find_nearest(vehicle.global_position)
	var ahead: float = clampf(vehicle.speed_kmh / 3.6 * 0.5, 9.0, 40.0)
	var target: Vector3 = _point_ahead(ahead)
	var local: Vector3 = vehicle.global_transform.affine_inverse() * target
	# Pure pursuit: the steering angle that leads onto the target point.
	var angle: float = atan(2.0 * vehicle.get_specs().wheelbase * local.x
			/ maxf(local.x * local.x + local.z * local.z, 1.0))
	var v2: float = maxf(pow(vehicle.forward_speed(), 2.0), 1.0)
	var full_lock: float = minf(Vehicle.MAX_STEER_RAD,
			atan(vehicle.get_specs().wheelbase * vehicle.get_specs().lateral_accel * 1.08 / v2))
	var help: float = clampf(angle / maxf(full_lock, 0.02), -1.0, 1.0)
	# The stronger the player steers, the less the assist interferes.
	var weight: float = clampf(steering_assist, 0.0, 1.0) * (1.0 - 0.7 * absf(player))
	if scheme == "tilt":
		weight *= TILT_ASSIST_SHARE
	return clampf(lerpf(player, help, weight), -1.0, 1.0)


func _find_nearest(position: Vector3) -> void:
	var count: int = _track.size()
	var best: int = _nearest
	var best_distance: float = INF
	var first: int = 0
	var span: int = count
	if _nearest >= 0:
		first = _nearest - 8
		span = 24
	for i in span:
		var index: int = posmod(first + i, count)
		var distance: float = position.distance_squared_to(_track[index])
		if distance < best_distance:
			best_distance = distance
			best = index
	_nearest = best
	# Lost (reset or shortcut): search everything next time.
	if best_distance > 900.0:
		_nearest = -1
	_nearest = maxi(_nearest, -1)
	if _nearest < 0:
		for index in count:
			var distance: float = position.distance_squared_to(_track[index])
			if distance < best_distance:
				best_distance = distance
				best = index
		_nearest = best


func _point_ahead(distance: float) -> Vector3:
	var count: int = _track.size()
	var closed: bool = _track[0].distance_to(_track[count - 1]) < 15.0
	var index: int = maxi(_nearest, 0)
	var left: float = distance
	for i in count:
		if index + 1 >= count and not closed:
			return _track[count - 1]
		var next: int = (index + 1) % count
		var step: float = _track[index].distance_to(_track[next])
		if step >= left:
			return _track[index].lerp(_track[next], left / maxf(step, 0.001))
		left -= step
		index = next
	return _track[index]


func _roll_deg() -> float:
	var gravity: Vector3 = Input.get_gravity()
	if gravity.is_zero_approx():
		gravity = Input.get_accelerometer()
	if gravity.is_zero_approx():
		return 0.0
	return rad_to_deg(atan2(gravity.x, Vector2(gravity.y, gravity.z).length()))


func _tilt_steer() -> float:
	var angle: float = _roll_deg() - _tilt_zero
	if tilt_inverted:
		angle = -angle
	return tilt_curve(angle, tilt_range_deg)


## Steering for a roll angle against the calibrated middle, -1..1.
static func tilt_curve(angle_deg: float, range_deg: float) -> float:
	var magnitude: float = maxf(absf(angle_deg) - TILT_DEAD_ZONE_DEG, 0.0)
	var share: float = clampf(magnitude / (range_deg - TILT_DEAD_ZONE_DEG), 0.0, 1.0)
	return pow(share, TILT_PROGRESSION) * signf(angle_deg)
