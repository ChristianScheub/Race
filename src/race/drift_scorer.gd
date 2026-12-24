class_name DriftScorer
extends RefCounted
## Drift points: angle times speed, with a chain multiplier. A collision loses
## the running chain.

const MIN_ANGLE: float = 12.0
const MAX_ANGLE: float = 100.0
const MIN_SPEED_KMH: float = 40.0
## Time without drifting after which the chain is banked.
const BANK_AFTER_S: float = 1.2
const MULTIPLIER_EVERY_S: float = 3.0
const MAX_MULTIPLIER: int = 5

var total: int = 0
var chain: float = 0.0
var multiplier: int = 1

var _drift_s: float = 0.0
var _idle_s: float = 0.0


func update(delta: float, slip_angle_deg: float, speed_kmh: float) -> void:
	var angle: float = absf(slip_angle_deg)
	if angle >= MIN_ANGLE and angle <= MAX_ANGLE and speed_kmh >= MIN_SPEED_KMH:
		_idle_s = 0.0
		_drift_s += delta
		multiplier = mini(MAX_MULTIPLIER, 1 + int(_drift_s / MULTIPLIER_EVERY_S))
		chain += minf(angle, 45.0) * speed_kmh * delta * 0.08
	elif chain > 0.0:
		_idle_s += delta
		if _idle_s >= BANK_AFTER_S:
			bank()


func bank() -> void:
	total += int(chain) * multiplier
	_reset_chain()


func collided() -> void:
	_reset_chain()


## Points of the running chain including the multiplier.
func pending() -> int:
	return int(chain) * multiplier


func _reset_chain() -> void:
	chain = 0.0
	multiplier = 1
	_drift_s = 0.0
	_idle_s = 0.0
