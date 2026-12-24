class_name DriveSpecs
extends RefCounted
## Turns the car data (data/cars/<id>.json, upgrades already applied) into the
## numbers the physics uses.

var mass: float = 1300.0
## m/s
var top_speed: float = 61.0
## Acceleration at standstill, m/s².
var base_accel: float = 6.0
var brake_decel: float = 11.0
var lateral_accel: float = 13.0
var steer_rate: float = 2.5
var nitro_accel: float = 4.0
var nitro_top_factor: float = 1.12
var nitro_refill: float = 1.0
var wheelbase: float = 2.6
var track_width: float = 1.6
var wheel_radius: float = 0.33
## Tuning sliders, 0 in the middle. Drift: how loose the rear is (-1 grip,
## +1 drift).
var rear_grip: float = 1.0
var yaw_hold: float = 1.0
## -1 brakes in front (stable), +1 at the rear (turns in under braking).
var brake_balance: float = 0.0

## The pull fades with speed; the curve ends slightly above top speed so that
## top speed is actually reached.
const CURVE_MARGIN: float = 1.02


static func from_car_data(data: Dictionary) -> DriveSpecs:
	var specs := DriveSpecs.new()
	specs.mass = float(data.get("mass_kg", 1300.0))
	specs.top_speed = float(data.get("top_speed_kmh", 220.0)) / 3.6
	specs.wheelbase = float(data.get("wheelbase_m", 2.6))
	specs.track_width = float(data.get("track_width_m", 1.6))
	specs.wheel_radius = float(data.get("wheel_radius_m", 0.33))
	var handling: float = clampf(float(data.get("handling", 0.6)), 0.0, 1.0)
	var braking: float = clampf(float(data.get("braking", 0.6)), 0.0, 1.0)
	var nitro: float = clampf(float(data.get("nitro", 0.5)), 0.0, 1.0)
	specs.lateral_accel = lerpf(11.0, 17.0, handling)
	specs.steer_rate = lerpf(1.8, 3.2, handling)
	specs.brake_decel = lerpf(9.0, 14.0, braking)
	specs.nitro_accel = lerpf(2.5, 6.0, nitro)
	specs.nitro_top_factor = lerpf(1.08, 1.18, nitro)
	specs.nitro_refill = lerpf(0.8, 1.4, nitro)
	# Solve  dv/dt = a0 (1 - (v/vm)^2)  for a0 so that 0-100 km/h takes the
	# time in the data:  t = vm / a0 * atanh(v100 / vm).
	var seconds: float = maxf(float(data.get("accel_0_100_s", 6.0)), 1.0)
	var vm: float = specs.top_speed * CURVE_MARGIN
	var v100: float = minf(100.0 / 3.6, vm * 0.95)
	specs.base_accel = vm / seconds * atanh(v100 / vm)
	var drift: float = clampf(float(data.get("grip_drift", 0.0)), -1.0, 1.0)
	specs.rear_grip = 1.0 - 0.24 * maxf(drift, 0.0) + 0.1 * maxf(-drift, 0.0)
	specs.yaw_hold = 1.0 - 0.4 * maxf(drift, 0.0) + 0.25 * maxf(-drift, 0.0)
	specs.brake_balance = clampf(float(data.get("brake_balance", 0.0)), -1.0, 1.0)
	# Braking is best with the balance in the middle.
	specs.brake_decel *= 1.0 - 0.07 * absf(specs.brake_balance)
	return specs


## Engine acceleration at full throttle for a forward speed in m/s.
func drive_accel(speed: float) -> float:
	if speed >= top_speed:
		return 0.0
	var ratio: float = maxf(speed, 0.0) / (top_speed * CURVE_MARGIN)
	return base_accel * (1.0 - ratio * ratio)
