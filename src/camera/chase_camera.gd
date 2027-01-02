class_name ChaseCamera
extends Camera3D
## Low follow camera. The car stays at roughly a third of the screen width; the
## view widens with speed and nitro (UX bar T2, T10).

const BASE_FOV: float = 65.0
const MAX_FOV: float = 80.0
## Short extra widening when nitro kicks in, degrees.
const NITRO_KICK: float = 7.0
const BASE_DISTANCE: float = 7.4
const HEIGHT: float = 2.15
const LOOK_AHEAD: float = 6.0
const MIN_DISTANCE: float = 4.5

## The node to follow, normally a Vehicle.
var target: Node3D:
	set(value):
		target = value
		_snap = true
		if target != null:
			VehicleVisuals.set_full_detail.call_deferred(target)

## Camera shake; the settings menu may switch it off.
var shake_enabled: bool = true
## Edge blur at speed; also off when Graphics.motion_blur is off.
var motion_blur_enabled: bool = true
## Read only, 0..1: how fast it feels, for the screen effects.
var speed_factor: float = 0.0

## Direction the camera looks along, as an angle around the up axis.
var _yaw: float = 0.0
var _snap: bool = true
var _impact: float = 0.0
var _blur: SpeedBlur
var _time: float = 0.0
var _kick: float = 0.0
var _boost: float = 0.0
var _was_nitro: bool = false
var _probe: ReflectionProbe
var _car_lights: Array[DirectionalLight3D] = []
var _flare: LensFlare
var _sun: DirectionalLight3D


func _ready() -> void:
	# The fov is horizontal, so the car has the same width on every screen shape.
	keep_aspect = Camera3D.KEEP_WIDTH
	fov = BASE_FOV
	far = 2500.0
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	_blur = SpeedBlur.new()
	add_child(_blur)
	Graphics.quality_changed.connect(_update_probe)
	_update_probe()
	_add_car_lights.call_deferred()
	_flare = LensFlare.new()
	add_child(_flare)


## Photographer's lights that only touch the cars: a soft fill from behind the
## camera and an edge light from the front. Strong at night, almost off in
## sunshine.
func _add_car_lights() -> void:
	var sun_energy: float = 0.0
	for node: Node in get_tree().root.find_children("*", "DirectionalLight3D", true, false):
		if (node as DirectionalLight3D).light_energy > sun_energy:
			sun_energy = (node as DirectionalLight3D).light_energy
			_sun = node
	var strength: float = clampf(1.15 - sun_energy, 0.1, 1.0)
	# pitch, yaw relative to the camera, energy, colour
	for setup: Array in [[-25.0, 30.0, 0.9, Color("#cfd8ff")], [-30.0, 195.0, 1.6, Color("#ffd9b0")]]:
		var light := DirectionalLight3D.new()
		light.light_cull_mask = VehicleVisuals.CAR_LAYER
		light.light_energy = float(setup[2]) * strength
		light.light_color = setup[3]
		light.shadow_enabled = false
		# Fill only: highlights from these lamps burn out on glass and paint.
		light.light_specular = 0.0
		light.sky_mode = DirectionalLight3D.SKY_MODE_LIGHT_ONLY
		light.rotation_degrees = Vector3(setup[0], setup[1], 0.0)
		add_child(light)
		_car_lights.append(light)

## Surroundings in the paint of the followed car (from "medium" on). The probe
## is re-rendered over a few frames each time it is moved; on "medium" it moves
## half as often.
func _update_probe() -> void:
	if Graphics.quality >= Graphics.Quality.MEDIUM and _probe == null:
		_probe = ReflectionProbe.new()
		_probe.top_level = true
		_probe.size = Vector3(60.0, 24.0, 60.0)
		_probe.origin_offset = Vector3(0.0, -0.4, 0.0)
		_probe.max_distance = 160.0
		_probe.update_mode = ReflectionProbe.UPDATE_ONCE
		_probe.ambient_mode = ReflectionProbe.AMBIENT_DISABLED
		_probe.cull_mask = 0xFFFFF & ~VehicleVisuals.CAR_LAYER
		_probe.enable_shadows = false
		_probe.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
		add_child(_probe)
	elif Graphics.quality < Graphics.Quality.MEDIUM and _probe != null:
		_probe.queue_free()
		_probe = null


func _process(delta: float) -> void:
	if target == null or not is_instance_valid(target):
		return
	var vehicle := target as Vehicle
	var car: Transform3D = target.get_global_transform_interpolated()
	var speed: float = 0.0
	var nitro: bool = false
	var yaw: float = _yaw_of(-car.basis.z, _yaw)
	if vehicle != null:
		if _snap and not vehicle.collided.is_connected(_on_collided):
			vehicle.collided.connect(_on_collided)
		speed = vehicle.speed_kmh
		nitro = vehicle.nitro_active
		# Lean towards the direction of travel so drifts stay readable.
		var velocity: Vector3 = vehicle.linear_velocity
		if speed > 25.0 and velocity.dot(-car.basis.z) > 0.0:
			yaw = lerp_angle(yaw, _yaw_of(velocity, yaw), 0.45)
	if _snap:
		_yaw = yaw
		speed_factor = 0.0
	else:
		_yaw = lerp_angle(_yaw, yaw, 1.0 - exp(-7.0 * delta))
	var heading := Vector3(-sin(_yaw), 0.0, -cos(_yaw))

	var wanted: float = clampf((speed - 60.0) / 240.0, 0.0, 1.0)
	if nitro:
		wanted = minf(wanted + 0.35, 1.0)
	speed_factor = wanted if _snap else lerpf(speed_factor, wanted, 1.0 - exp(-4.0 * delta))
	if nitro and not _was_nitro:
		_kick = 1.0
	_was_nitro = nitro
	_kick = move_toward(_kick, 0.0, delta * 1.4)
	_boost = lerpf(_boost, 1.0 if nitro else 0.0, 1.0 - exp(-8.0 * delta))
	var kick: float = sin(_kick * PI) * NITRO_KICK
	fov = lerpf(BASE_FOV, MAX_FOV, speed_factor) + kick
	# Move in while the view widens, so the car does not shrink away.
	# The kick is not compensated: the car visibly drops back.
	var zoom: float = tan(deg_to_rad(BASE_FOV * 0.5)) / tan(deg_to_rad((fov - kick) * 0.5))
	var distance: float = BASE_DISTANCE * lerpf(1.0, zoom, 0.75)

	var at: Vector3 = car.origin - heading * distance + Vector3.UP * HEIGHT
	var look: Vector3 = car.origin + heading * LOOK_AHEAD + Vector3.UP * 0.75
	if is_inside_tree():
		var from: Vector3 = car.origin + Vector3.UP * 1.2
		var hit: Dictionary = _scenery_between(from, at)
		if not hit.is_empty():
			at = keep_outside((hit["position"] as Vector3).lerp(from, 0.08), car.origin)

	_time += delta
	if shake_enabled:
		var shake: float = speed_factor * speed_factor * 0.012 + _impact * 0.12
		at += Vector3(sin(_time * 47.0), sin(_time * 61.0 + 1.7), 0.0) * shake
	if _probe != null:
		var spot: Vector3 = car.origin + Vector3.UP * 1.4
		var step: float = 5.0 if Graphics.quality >= Graphics.Quality.HIGH else 11.0
		if _snap or (Graphics.probe_may_move() and _probe.global_position.distance_to(spot) > step):
			_probe.global_position = spot
	_impact = move_toward(_impact, 0.0, delta * 2.5)
	look_at_from_position(at, look, Vector3.UP)
	# The road stays sharp: only nitro smears towards the edges, and at high
	# speed just the outer sides of the picture.
	_blur.amount = _boost * 0.8 if motion_blur_enabled else 0.0
	_blur.rush = rush_for(speed) if motion_blur_enabled else 0.0
	_blur.boost = _boost
	_keep_car_sharp(car)
	_flare.update(self, _sun if is_instance_valid(_sun) else null, delta)
	_snap = false


## The first wall or other scenery on the way. Cars do not count: a rival close
## behind must not pull the camera into the own car.
func _scenery_between(from: Vector3, to: Vector3) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(from, to)
	var skip: Array[RID] = []
	if target is CollisionObject3D:
		skip.append((target as CollisionObject3D).get_rid())
	for i in 8:
		query.exclude = skip
		var hit: Dictionary = get_world_3d().direct_space_state.intersect_ray(query)
		if hit.is_empty() or not hit["collider"] is RigidBody3D:
			return hit
		skip.append(hit["rid"])
	return {}


## A camera pushed close to the car by a wall rises above it instead of ending
## up inside: it always stays MIN_DISTANCE from the car.
static func keep_outside(at: Vector3, car: Vector3) -> Vector3:
	var flat: float = Vector2(at.x - car.x, at.z - car.z).length()
	if flat >= MIN_DISTANCE:
		return at
	at.y = maxf(at.y, car.y + sqrt(MIN_DISTANCE * MIN_DISTANCE - flat * flat))
	return at


## Strength of the side blur at this speed, 0..1.
static func rush_for(kmh: float) -> float:
	return smoothstep(170.0, 215.0, kmh)


func _keep_car_sharp(car: Transform3D) -> void:
	var view: Vector2 = get_viewport().get_visible_rect().size
	var middle: Vector3 = car.origin + Vector3.UP * 0.6
	if view.x <= 0.0 or view.y <= 0.0 or is_position_behind(middle):
		return
	var centre: Vector2 = unproject_position(middle)
	var side: Vector2 = unproject_position(middle + global_basis.x * 1.25)
	var top: Vector2 = unproject_position(middle + Vector3.UP * 0.85)
	_blur.set_car_area(centre / view,
			Vector2(absf(side.x - centre.x) / view.x, absf(top.y - centre.y) / view.y))


## The world's origin moves by `step` (see WorldShift).
func shift_world(step: Vector3) -> void:
	global_position -= step
	if _probe != null:
		_probe.global_position -= step


## Yaw of a direction (0 = towards -Z); `fallback` if it points straight up.
func _yaw_of(direction: Vector3, fallback: float) -> float:
	if Vector2(direction.x, direction.z).length_squared() < 0.0001:
		return fallback
	return atan2(-direction.x, -direction.z)


func _on_collided(impact: float) -> void:
	_impact = clampf(impact / 12.0, 0.0, 1.0)
