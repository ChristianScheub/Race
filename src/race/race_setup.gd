class_name RaceSetup
extends RefCounted
## The request race.tscn gets before the start (docs/ARCHITEKTUR.md).

const MODES: PackedStringArray = ["circuit", "sprint", "time_trial", "elimination", "drift"]
const MODE_NAMES: Dictionary = {
	"circuit": "Rundkurs", "sprint": "Sprint", "time_trial": "Zeitfahren",
	"elimination": "Eliminierung", "drift": "Drift",
}
const MODE_HINTS: Dictionary = {
	"circuit": "Wer nach allen Runden vorn liegt, gewinnt.",
	"sprint": "Einmal vom Start ins Ziel.",
	"time_trial": "Allein gegen die Uhr und den Geist deiner Bestzeit.",
	"elimination": "Der Letzte scheidet in festen Abständen aus.",
	"drift": "Punkte für lange, schnelle Drifts. Bandenkontakt kostet die Serie.",
}
const DIFFICULTIES: PackedStringArray = ["easy", "medium", "hard"]
const DIFFICULTY_NAMES: Dictionary = {"easy": "Leicht", "medium": "Mittel", "hard": "Schwer"}
const MAX_OPPONENTS: int = 7


## Tracks built with the road kit can also be driven at night in the rain.
static func has_night(track: Dictionary) -> bool:
	return str(track.get("id", "")).begins_with("b14_")


## Modes that make sense on a track of this type ("circuit" or "sprint").
static func modes_for(track_type: String) -> PackedStringArray:
	if track_type == "sprint":
		return PackedStringArray(["sprint", "time_trial", "drift"])
	return PackedStringArray(["circuit", "time_trial", "elimination", "drift"])


## Points for gold, silver and bronze. `metres`: on a long track they grow with its length, counted
## from a stage of 10 km.
static func drift_targets(laps: int, metres: float = 0.0) -> Array:
	var factor: float = maxf(maxi(1, laps), metres / 10000.0)
	return [9000, 5000, 2000].map(func(points: int) -> int: return int(round(points * factor / 500.0)) * 500)


static func has_opponents(mode: String) -> bool:
	return mode != "time_trial" and mode != "drift"


## Fills gaps and forces the values into range.
static func normalized(request: Dictionary, track: Dictionary) -> Dictionary:
	var result: Dictionary = {
		"track_id": "harbor_night", "car_id": "lumo", "color": "#c8102e", "mode": "circuit",
		"laps": 3, "opponents": 5, "difficulty": "medium", "night": false,
		# Story races: named drivers, a driver's ghost, a duel.
		"rivals": [], "ghost_driver": "", "duel": false, "story": false,
	}
	result.merge(request, true)
	var modes: PackedStringArray = modes_for(str(track.get("type", "circuit")))
	if not modes.has(str(result["mode"])):
		result["mode"] = modes[0]
	result["laps"] = clampi(int(result["laps"]), 1, 20)
	if track.get("type", "circuit") == "sprint":
		result["laps"] = 1
	result["opponents"] = clampi(int(result["opponents"]), 0, MAX_OPPONENTS)
	if not has_opponents(result["mode"]):
		result["opponents"] = 0
	elif result["mode"] == "elimination":
		result["opponents"] = maxi(1, int(result["opponents"]))
	result["night"] = bool(result["night"]) and has_night(track)
	if not DIFFICULTIES.has(str(result["difficulty"])):
		result["difficulty"] = "medium"
	return result
