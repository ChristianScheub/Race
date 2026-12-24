class_name DriveTest
extends TestCase
## Shared setup for tests that drive: flat endless ground and fast forward.

const VEHICLE := preload("res://scenes/vehicle/vehicle.tscn")
const SPEEDUP: int = 8
const DT: float = 1.0 / 60.0

## Extremes of the planned line-up (class C and class A).
const SLOW_CAR: Dictionary = {"id": "slow", "mass_kg": 1200, "top_speed_kmh": 220,
	"accel_0_100_s": 6.8, "handling": 0.6, "braking": 0.6, "nitro": 0.4,
	"wheelbase_m": 2.55, "track_width_m": 1.55, "wheel_radius_m": 0.32}
const FAST_CAR: Dictionary = {"id": "fast", "mass_kg": 1500, "top_speed_kmh": 345,
	"accel_0_100_s": 2.7, "handling": 0.9, "braking": 0.9, "nitro": 0.85,
	"wheelbase_m": 2.71, "track_width_m": 1.89, "wheel_radius_m": 0.372}

var _ticks: int
var _max_steps: int


func before_each() -> void:
	_ticks = Engine.physics_ticks_per_second
	_max_steps = Engine.max_physics_steps_per_frame
	# Same step size as in the game, many more steps per second of wall time.
	Engine.physics_ticks_per_second = 60 * SPEEDUP
	Engine.time_scale = SPEEDUP
	Engine.max_physics_steps_per_frame = SPEEDUP * 8


func after_each() -> void:
	Engine.physics_ticks_per_second = _ticks
	Engine.time_scale = 1.0
	Engine.max_physics_steps_per_frame = _max_steps


func flat_ground() -> void:
	# A long box: Jolt's world boundary plane is only 2 km wide.
	var body := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(400.0, 2.0, 12000.0)
	shape.shape = box
	shape.position = Vector3(0.0, -1.0, -5000.0)
	body.add_child(shape)
	add_node(body)


## A car standing still on the ground, settled.
func spawn(data: Dictionary) -> Vehicle:
	var car: Vehicle = VEHICLE.instantiate()
	car.setup(data, Color.RED)
	add_node(car)
	car.reset_to(Transform3D(Basis.IDENTITY, Vector3(0, 0.05, 0)))
	await drive(car, 1.0, 0.0, 0.0, 0.0)
	return car


func drive(car: Vehicle, seconds: float, throttle: float, brake: float, steer: float,
		handbrake: bool = false, nitro: bool = false) -> void:
	for i in int(round(seconds / DT)):
		car.set_input(throttle, brake, steer, handbrake, nitro)
		await tree.physics_frame


## Full throttle until `kmh`; returns the simulated seconds, or -1.
func accelerate_to(car: Vehicle, kmh: float, limit: float = 60.0) -> float:
	var steps: int = 0
	while car.speed_kmh < kmh:
		car.set_input(1.0, 0.0, 0.0, false, false)
		await tree.physics_frame
		steps += 1
		if steps * DT > limit:
			return -1.0
	return steps * DT


## Puts a car at speed without waiting for it to accelerate.
func launch(car: Vehicle, kmh: float) -> void:
	car.linear_velocity = -car.global_basis.z * (kmh / 3.6)
	await drive(car, 0.3, 0.5, 0.0, 0.0)
