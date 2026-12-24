class_name Upgrades
extends RefCounted
## Upgrade parts. The race receives car data with the levels already applied.

const PARTS: PackedStringArray = ["engine", "tires", "brakes", "nitro"]
const NAMES: Dictionary = {"engine": "Motor", "tires": "Reifen", "brakes": "Bremsen", "nitro": "Nitro"}
const MAX_LEVEL: int = 3
const BASE_PRICE: Dictionary = {"C": 2500, "B": 6000, "A": 12000}


static func apply(car: Dictionary, levels: Dictionary) -> Dictionary:
	var result: Dictionary = car.duplicate(true)
	var engine: int = level(levels, "engine")
	result["top_speed_kmh"] = float(car["top_speed_kmh"]) * (1.0 + 0.035 * engine)
	result["accel_0_100_s"] = float(car["accel_0_100_s"]) * (1.0 - 0.06 * engine)
	result["handling"] = minf(1.0, float(car["handling"]) + 0.06 * level(levels, "tires"))
	result["braking"] = minf(1.0, float(car["braking"]) + 0.07 * level(levels, "brakes"))
	result["nitro"] = minf(1.0, float(car["nitro"]) + 0.09 * level(levels, "nitro"))
	return result


static func level(levels: Dictionary, part: String) -> int:
	return clampi(int(levels.get(part, 0)), 0, MAX_LEVEL)


## Price of going from `current` to the next level.
static func price(car: Dictionary, part: String, current: int) -> int:
	var factor: float = 1.3 if part == "engine" else 1.0
	return int(BASE_PRICE.get(car["class"], 2500) * factor) * (current + 1)


## Values 0..1 for the bars in the garage.
static func ratings(car: Dictionary) -> Dictionary:
	return {
		"speed": clampf((float(car["top_speed_kmh"]) - 150.0) / 250.0, 0.0, 1.0),
		"accel": clampf((9.0 - float(car["accel_0_100_s"])) / 7.0, 0.0, 1.0),
		"handling": float(car["handling"]),
		"braking": float(car["braking"]),
		"nitro": float(car["nitro"]),
	}
