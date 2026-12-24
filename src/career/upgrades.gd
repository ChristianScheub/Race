class_name Upgrades
extends RefCounted
## Upgrade parts. The race receives car data with the levels already applied.

const PARTS: PackedStringArray = ["engine", "turbo", "gearbox", "tires", "suspension", "brakes",
	"weight", "nitro"]
const NAMES: Dictionary = {"engine": "Motor", "turbo": "Turbo", "gearbox": "Getriebe", "tires": "Reifen",
	"suspension": "Fahrwerk", "brakes": "Bremsen", "weight": "Gewicht", "nitro": "Nitro"}
const MAX_LEVEL: int = 3
const BASE_PRICE: Dictionary = {"C": 2000, "B": 5000, "A": 10000}
const PRICE_FACTOR: Dictionary = {"engine": 1.4, "turbo": 1.3, "gearbox": 1.0, "tires": 1.0,
	"suspension": 0.8, "brakes": 0.8, "weight": 1.1, "nitro": 1.0}
## Free settings, each -1 .. 1.
const SLIDERS: PackedStringArray = ["gearing", "grip_drift", "brake_balance"]


## `levels` are the bought parts, `setup` the sliders. grip_drift and
## brake_balance are also passed on to the vehicle in the car data.
static func apply(car: Dictionary, levels: Dictionary, setup: Dictionary = {}) -> Dictionary:
	var result: Dictionary = car.duplicate(true)
	var engine: int = level(levels, "engine")
	var turbo: int = level(levels, "turbo")
	var gearbox: int = level(levels, "gearbox")
	var tires: int = level(levels, "tires")
	var suspension: int = level(levels, "suspension")
	var brakes: int = level(levels, "brakes")
	var weight: int = level(levels, "weight")
	var gearing: float = slider(setup, "gearing")
	var drift: float = slider(setup, "grip_drift")
	var balance: float = slider(setup, "brake_balance")
	result["top_speed_kmh"] = float(car["top_speed_kmh"]) * (1.0 + 0.025 * engine + 0.01 * gearbox) \
			* (1.0 + 0.06 * gearing)
	result["accel_0_100_s"] = float(car["accel_0_100_s"]) * (1.0 - 0.035 * engine) * (1.0 - 0.04 * turbo) \
			* (1.0 - 0.025 * gearbox) * (1.0 - 0.02 * weight) * (1.0 + 0.09 * gearing)
	result["handling"] = clampf(float(car["handling"]) + 0.045 * tires + 0.03 * suspension + 0.01 * weight
			- 0.08 * drift, 0.0, 1.0)
	result["braking"] = clampf(float(car["braking"]) + 0.06 * brakes + 0.01 * suspension
			- 0.04 * absf(balance), 0.0, 1.0)
	result["nitro"] = minf(1.0, float(car["nitro"]) + 0.08 * level(levels, "nitro") + 0.025 * turbo)
	result["mass_kg"] = float(car["mass_kg"]) * (1.0 - 0.035 * weight)
	result["grip_drift"] = drift
	result["brake_balance"] = balance
	return result


static func slider(setup: Dictionary, key: String) -> float:
	return clampf(float(setup.get(key, 0.0)), -1.0, 1.0)


static func level(levels: Dictionary, part: String) -> int:
	return clampi(int(levels.get(part, 0)), 0, MAX_LEVEL)


## Price of going from `current` to the next level.
static func price(car: Dictionary, part: String, current: int) -> int:
	return int(BASE_PRICE.get(car["class"], 2000) * float(PRICE_FACTOR.get(part, 1.0))) * (current + 1)


## Values 0..1 for the bars in the garage.
static func ratings(car: Dictionary) -> Dictionary:
	return {
		"speed": clampf((float(car["top_speed_kmh"]) - 150.0) / 250.0, 0.0, 1.0),
		"accel": clampf((9.0 - float(car["accel_0_100_s"])) / 7.0, 0.0, 1.0),
		"handling": float(car["handling"]),
		"braking": float(car["braking"]),
		"nitro": float(car["nitro"]),
	}
