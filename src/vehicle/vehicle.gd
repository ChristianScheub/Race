class_name Vehicle
extends RigidBody3D
## Arcade car on four raycast wheels (see docs/ARCHITEKTUR.md).
##
## Origin: middle of the car at ground level, front is -Z. Call setup() before
## add_child(), then drive it with set_input() every physics frame.

signal collided(impact: float)

const SUSPENSION_HZ: float = 2.4
const SUSPENSION_DAMPING: float = 0.75
const SUSPENSION_TRAVEL: float = 0.18
const MAX_STEER_RAD: float = 0.56
const REVERSE_SPEED_MS: float = 9.0
const NITRO_DURATION_S: float = 3.5
const DRIFT_ANGLE_DEG: float = 12.0
## A car lying this far over for this long is put back on its wheels.
const TIPPED_UP_Y: float = 0.35
const RIGHTING_DELAY_S: float = 1.0

## When false the car ignores input and holds its position (countdown, finish).
var controls_enabled: bool = true
## Read only.
var speed_kmh: float = 0.0
## 0..1, read only.
var nitro_charge: float = 1.0
## Angle between nose and direction of travel, read only, for drift scoring.
var slip_angle_deg: float = 0.0

## Read only, for effects, audio and camera.
var nitro_active: bool = false
var wheels: Array[Wheel] = []
var throttle_input: float = 0.0
var brake_input: float = 0.0
var steer_input: float = 0.0
var handbrake_input: bool = false
var steer_angle: float = 0.0
var car_data: Dictionary = {}
var paint_color := Color("#c8102e")

var _nitro_input: bool = false
var _specs := DriveSpecs.new()
var _visuals: VehicleVisuals
var _last_velocity := Vector3.ZERO
var _impact_cooldown: float = 0.0
var _tipped_for: float = 0.0
## Pose of this and of the last physics frame, between which the picture glides.
var _pose_now := Transform3D.IDENTITY
var _pose_before := Transform3D.IDENTITY
var _effects: CarEffects


class Wheel:
	extends RefCounted
	var local_position := Vector3.ZERO
	var is_front: bool = false
	var is_left: bool = false
	var grounded: bool = false
	var contact_point := Vector3.ZERO
	var contact_normal := Vector3.UP
	## Suspension compression in metres.
	var compression: float = 0.0
	## Speed of the contact point across the tyre, m/s.
	var lateral_speed: float = 0.0
	var skidding: bool = false
	var spin: float = 0.0


func setup(data: Dictionary, color: Color) -> void:
	car_data = data.duplicate(true)
	paint_color = color
	_specs = DriveSpecs.from_car_data(car_data)
	mass = _specs.mass


func set_input(throttle: float, brake: float, steer: float, handbrake: bool, nitro: bool) -> void:
	throttle_input = clampf(throttle, 0.0, 1.0)
	brake_input = clampf(brake, 0.0, 1.0)
	steer_input = clampf(steer, -1.0, 1.0)
	handbrake_input = handbrake
	_nitro_input = nitro


func reset_to(where: Transform3D) -> void:
	global_transform = where
	PhysicsServer3D.body_set_state(get_rid(), PhysicsServer3D.BODY_STATE_TRANSFORM, where)
	linear_velocity = Vector3.ZERO
	angular_velocity = Vector3.ZERO
	_last_velocity = Vector3.ZERO
	steer_angle = 0.0
	speed_kmh = 0.0
	slip_angle_deg = 0.0
	nitro_active = false
	_pose_now = where
	_pose_before = where
	reset_physics_interpolation()


## Like reset_to(), but the car comes out of it driving (m/s along its nose).
func place_moving(where: Transform3D, speed: float) -> void:
	reset_to(where)
	linear_velocity = -where.basis.z * speed
	PhysicsServer3D.body_set_state(get_rid(), PhysicsServer3D.BODY_STATE_LINEAR_VELOCITY, linear_velocity)
	_last_velocity = linear_velocity
	speed_kmh = absf(speed) * 3.6


## The world's origin moves by `step` (see WorldShift): the same car at the same place, with new
## numbers. Velocities, steering and springs stay as they are, and so does the glide of the picture
## between two physics frames.
func shift_world(step: Vector3) -> void:
	var now: Transform3D = global_transform
	now.origin -= step
	_pose_before.origin -= step
	_pose_now.origin -= step
	global_transform = _pose_before if process_mode != Node.PROCESS_MODE_DISABLED else now
	notification(NOTIFICATION_RESET_PHYSICS_INTERPOLATION)
	global_transform = now
	PhysicsServer3D.body_set_state(get_rid(), PhysicsServer3D.BODY_STATE_TRANSFORM, now)
	for wheel: Wheel in wheels:
		wheel.contact_point -= step
	if _effects != null:
		_effects.shift_world(step)


## Smoke or sparks in the air, which a shift of the world would cut off.
func leaves_traces() -> bool:
	return _effects != null and _effects.has_particles()


## Speed along the nose in m/s, negative when rolling backwards.
func forward_speed() -> float:
	return linear_velocity.dot(-global_basis.z)


func is_grounded() -> bool:
	for wheel: Wheel in wheels:
		if wheel.grounded:
			return true
	return false


func get_specs() -> DriveSpecs:
	return _specs


func _ready() -> void:
	if car_data.is_empty():
		setup({}, paint_color)
	can_sleep = false
	# Drag is part of the drive model; the engine's default damping would
	# silently lower acceleration and top speed.
	linear_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
	linear_damp = 0.0
	angular_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
	angular_damp = 0.0
	continuous_cd = true
	contact_monitor = true
	max_contacts_reported = 8
	center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
	center_of_mass = Vector3(0.0, 0.32, 0.0)
	var material := PhysicsMaterial.new()
	material.friction = 0.15
	material.bounce = 0.1
	physics_material_override = material
	# Box inertia keeps pitch and roll calm regardless of the collision shape.
	var length: float = _specs.wheelbase + 1.7
	var width: float = _specs.track_width + 0.25
	inertia = Vector3(length * length + 1.0, length * length + width * width,
			width * width + 1.0) * (mass / 12.0)
	_build_collision(length, width)
	_build_wheels()
	_visuals = VehicleVisuals.new()
	add_child(_visuals)
	_visuals.build(self)
	_effects = CarEffects.new()
	add_child(_effects)
	_effects.build(self, _visuals)
	var audio := CarAudio.new()
	add_child(audio)
	audio.build(self)


func get_visuals() -> VehicleVisuals:
	return _visuals


func _build_collision(length: float, width: float) -> void:
	# Chamfered hull, so barriers deflect the corners instead of catching them.
	var half_w: float = width * 0.5
	var half_l: float = length * 0.5
	var points := PackedVector3Array()
	for y: float in [0.24, 1.05]:
		for x: float in [-1.0, 1.0]:
			for z: float in [-1.0, 1.0]:
				points.append(Vector3(x * half_w, y, z * (half_l - 0.35)))
				points.append(Vector3(x * (half_w - 0.35), y, z * half_l))
	var shape := ConvexPolygonShape3D.new()
	shape.points = points
	var collision := CollisionShape3D.new()
	collision.shape = shape
	add_child(collision)


func _build_wheels() -> void:
	wheels.clear()
	for z: float in [-1.0, 1.0]:
		for x: float in [-1.0, 1.0]:
			var wheel := Wheel.new()
			wheel.local_position = Vector3(x * _specs.track_width * 0.5,
					_specs.wheel_radius, z * _specs.wheelbase * 0.5)
			wheel.is_front = z < 0.0
			wheel.is_left = x < 0.0
			wheels.append(wheel)


func _integrate_forces(state: PhysicsDirectBodyState3D) -> void:
	var delta: float = state.step
	_pose_before = _pose_now
	_pose_now = state.transform
	var basis_now: Basis = state.transform.basis.orthonormalized()
	var up: Vector3 = basis_now.y
	var forward: Vector3 = -basis_now.z
	var velocity: Vector3 = state.linear_velocity
	var along: float = velocity.dot(forward)

	var throttle: float = throttle_input if controls_enabled else 0.0
	var brake: float = brake_input if controls_enabled else 1.0
	var handbrake: bool = handbrake_input and controls_enabled

	_report_impacts(state, delta)
	if _right_if_tipped(state, up, delta):
		return
	_update_steering(along, delta)
	var grounded_count: int = _update_suspension(state, up)
	var grounded: float = grounded_count / 4.0

	if grounded_count > 0:
		var ground_normal := Vector3.ZERO
		for wheel: Wheel in wheels:
			if wheel.grounded:
				ground_normal += wheel.contact_normal
		ground_normal = ground_normal.normalized()
		var drive_dir: Vector3 = forward.slide(ground_normal).normalized()
		_apply_drive(state, drive_dir, along, throttle, brake, grounded)
		_apply_tyres(state, ground_normal, handbrake)
		_apply_yaw_control(state, up, along, handbrake, grounded)
		# Downforce keeps fast cars planted over crests.
		state.apply_central_force(-up * mass * minf(along * along * 0.0012, 7.0) * grounded)
	else:
		nitro_active = false
		# In the air: stay level.
		var level: Vector3 = up.cross(Vector3.UP)
		state.apply_torque((level * 6.0 - state.angular_velocity * Vector3(2.0, 0.6, 2.0)) * mass)

	# Resist rolling over after collisions, on the ground too.
	if up.y < 0.8:
		var axis: Vector3 = up.cross(Vector3.UP)
		axis = basis_now.z if axis.length_squared() < 0.001 else axis.normalized()
		state.apply_torque((axis * 14.0 - state.angular_velocity * 2.0) * mass)

	_update_telemetry(state.linear_velocity, forward, up, delta)
	_last_velocity = state.linear_velocity


## Arcade safety net: a car left on its side or roof stands up again.
func _right_if_tipped(state: PhysicsDirectBodyState3D, up: Vector3, delta: float) -> bool:
	_tipped_for = _tipped_for + delta if up.y < TIPPED_UP_Y else 0.0
	if _tipped_for < RIGHTING_DELAY_S:
		return false
	_tipped_for = 0.0
	var nose: Vector3 = (-state.transform.basis.z).slide(Vector3.UP)
	if nose.length_squared() < 0.01:
		nose = Vector3.FORWARD
	state.transform = Transform3D(Basis.looking_at(nose.normalized()),
			state.transform.origin + Vector3.UP * 0.6)
	state.linear_velocity *= 0.3
	state.angular_velocity = Vector3.ZERO
	return true


func _update_steering(along: float, delta: float) -> void:
	# The wheels never turn further than the tyres can follow, so full lock
	# stays controllable at any speed.
	var v2: float = maxf(along * along, 1.0)
	var grip_limit: float = atan(_specs.wheelbase * _specs.lateral_accel * 1.08 / v2)
	var limit: float = minf(MAX_STEER_RAD, maxf(grip_limit, 0.018))
	if handbrake_input or absf(slip_angle_deg) > DRIFT_ANGLE_DEG:
		limit = minf(MAX_STEER_RAD, maxf(limit * 2.2, deg_to_rad(absf(slip_angle_deg)) * 1.1))
	var target: float = steer_input * limit if controls_enabled else 0.0
	steer_angle = move_toward(steer_angle, target, _specs.steer_rate * delta)


func _update_suspension(state: PhysicsDirectBodyState3D, up: Vector3) -> int:
	var space: PhysicsDirectSpaceState3D = state.get_space_state()
	var stiffness: float = mass * 0.25 * pow(TAU * SUSPENSION_HZ, 2.0)
	var damping: float = 2.0 * SUSPENSION_DAMPING * sqrt(stiffness * mass * 0.25)
	var sag: float = 9.81 / pow(TAU * SUSPENSION_HZ, 2.0)
	var count: int = 0
	for wheel: Wheel in wheels:
		var hub: Vector3 = state.transform * wheel.local_position
		var from: Vector3 = hub + up * SUSPENSION_TRAVEL
		var reach: float = SUSPENSION_TRAVEL + _specs.wheel_radius + sag
		var query := PhysicsRayQueryParameters3D.create(from, from - up * reach,
				collision_mask, [get_rid()])
		var hit: Dictionary = space.intersect_ray(query)
		wheel.grounded = not hit.is_empty() and (hit["normal"] as Vector3).dot(up) > 0.4
		if not wheel.grounded:
			wheel.compression = 0.0
			continue
		count += 1
		wheel.contact_point = hit["position"]
		wheel.contact_normal = hit["normal"]
		wheel.compression = reach - from.distance_to(wheel.contact_point)
		var offset: Vector3 = wheel.contact_point - state.transform.origin
		var point_velocity: Vector3 = state.get_velocity_at_local_position(offset)
		var force: float = stiffness * wheel.compression - damping * point_velocity.dot(up)
		# Bump stop.
		var overshoot: float = wheel.compression - (sag + SUSPENSION_TRAVEL * 0.6)
		if overshoot > 0.0:
			force += stiffness * 4.0 * overshoot
		state.apply_force(up * clampf(force, 0.0, mass * 12.0), offset)
	return count


func _apply_drive(state: PhysicsDirectBodyState3D, direction: Vector3, along: float,
		throttle: float, brake: float, grounded: float) -> void:
	var accel: float = 0.0
	var reversing: bool = brake > 0.05 and throttle < 0.05 and along < 0.6 and controls_enabled

	nitro_active = _nitro_input and controls_enabled and nitro_charge > 0.0 and along > -0.5
	var top: float = _specs.top_speed * (_specs.nitro_top_factor if nitro_active else 1.0)

	if throttle > 0.0 or nitro_active:
		if along < -0.5:
			accel += _specs.brake_decel * throttle
		else:
			var share: float = maxf(throttle, 1.0 if nitro_active else 0.0)
			accel += _specs.drive_accel(along) * share
			if nitro_active and along < top:
				accel += _specs.nitro_accel
	if reversing:
		if along > -REVERSE_SPEED_MS:
			accel -= 5.0 * brake
	elif brake > 0.0 and absf(along) > 0.05:
		var stop: float = minf(_specs.brake_decel * brake, absf(along) / state.step)
		accel -= stop * signf(along)

	# Rolling resistance, engine braking and the fall back after nitro.
	if throttle < 0.05 and not nitro_active and absf(along) > 0.3:
		accel -= (0.7 + absf(along) * 0.018) * signf(along)
	if along > top + 0.3:
		accel -= minf((along - top) * 0.6, 6.0)

	state.apply_central_force(direction * accel * mass * grounded)
	# Stand still when nothing is pressed (and on the starting grid).
	if absf(along) < 0.4 and throttle < 0.05 and not reversing:
		var drift: Vector3 = state.linear_velocity.slide(Vector3.UP)
		state.apply_central_force(-drift * mass * 8.0)


func _apply_tyres(state: PhysicsDirectBodyState3D, ground_normal: Vector3, handbrake: bool) -> void:
	var right: Vector3 = state.transform.basis.x
	for wheel: Wheel in wheels:
		wheel.skidding = false
		if not wheel.grounded:
			wheel.lateral_speed = 0.0
			continue
		var side: Vector3 = right
		if wheel.is_front:
			side = right.rotated(state.transform.basis.y.normalized(), -steer_angle)
		side = side.slide(ground_normal).normalized()
		var offset: Vector3 = state.transform * wheel.local_position - state.transform.origin
		var lateral: float = state.get_velocity_at_local_position(offset).dot(side)
		wheel.lateral_speed = lateral
		var limit: float = _specs.lateral_accel * 1.15
		var response: float = 14.0
		if not wheel.is_front:
			limit *= _specs.rear_grip
			# Braking moves grip away from the braked axle.
			if brake_input > 0.2 and controls_enabled:
				limit *= 1.0 - 0.3 * maxf(_specs.brake_balance, 0.0) * brake_input
			if handbrake:
				limit *= 0.32
				response = 3.0
		var accel: float = clampf(-lateral * response, -limit, limit)
		wheel.skidding = absf(lateral) > 2.6 or (handbrake and not wheel.is_front and absf(forward_speed()) > 4.0)
		# Applied level with the centre of mass so cornering does not roll the car over.
		var at: Vector3 = offset
		at -= state.transform.basis.y * (offset - state.center_of_mass).dot(state.transform.basis.y)
		state.apply_force(side * accel * mass * 0.25, at)


func _apply_yaw_control(state: PhysicsDirectBodyState3D, up: Vector3, along: float,
		handbrake: bool, grounded: float) -> void:
	var yaw_rate: float = state.angular_velocity.dot(up)
	# Positive steer means right, which is a negative rotation about up.
	var wanted: float = -along * tan(steer_angle) / _specs.wheelbase
	var cap: float = _specs.lateral_accel * 1.05 / maxf(absf(along), 6.0)
	wanted = clampf(wanted, -cap, cap)
	var strength: float = 7.0 * _specs.yaw_hold
	if brake_input > 0.2 and not handbrake:
		# Rear bias turns in harder under braking, front bias pushes wide.
		wanted *= 1.0 + 0.2 * _specs.brake_balance * brake_input
		strength *= 1.0 - 0.45 * maxf(_specs.brake_balance, 0.0)
	if handbrake and absf(along) > 6.0:
		wanted *= 1.8
		strength = 2.5
		if absf(slip_angle_deg) > 42.0:
			wanted = 0.0
			strength = 7.0
	state.apply_torque(up * (wanted - yaw_rate) * strength * inertia.y * grounded)


func _update_telemetry(velocity: Vector3, forward: Vector3, up: Vector3, delta: float) -> void:
	var flat: Vector3 = velocity.slide(up)
	speed_kmh = velocity.length() * 3.6
	slip_angle_deg = 0.0
	if flat.length() > 4.0 and flat.dot(forward) > -0.2 * flat.length():
		slip_angle_deg = rad_to_deg(flat.angle_to(forward.slide(up)))

	if nitro_active:
		nitro_charge = maxf(nitro_charge - delta / NITRO_DURATION_S, 0.0)
	elif controls_enabled:
		var gain: float = 0.015
		if slip_angle_deg > DRIFT_ANGLE_DEG and speed_kmh > 40.0 and is_grounded():
			gain += 0.22
		if not is_grounded():
			gain += 0.15
		nitro_charge = minf(nitro_charge + gain * _specs.nitro_refill * delta, 1.0)


func _report_impacts(state: PhysicsDirectBodyState3D, delta: float) -> void:
	_impact_cooldown = maxf(_impact_cooldown - delta, 0.0)
	var strongest: float = 0.0
	for i in state.get_contact_count():
		var normal: Vector3 = state.get_contact_local_normal(i)
		if absf(normal.y) > 0.7:
			continue
		strongest = maxf(strongest, state.get_contact_impulse(i).length() / mass)
	if strongest > 1.0 and _impact_cooldown <= 0.0:
		_impact_cooldown = 0.25
		collided.emit.call_deferred(strongest)
