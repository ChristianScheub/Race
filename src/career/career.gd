class_name Career
extends RefCounted
## Series and events from data/events/series.json, unlocking and rewards.
##
## Medals: 3 gold, 2 silver, 1 bronze, 0 none. Money is only earned by driving.

const PATH: String = "res://data/events/series.json"
const REWARD_SHARE: Array[float] = [0.15, 0.4, 0.65, 1.0]
## A repeated event that already has gold pays less.
const REPEAT_SHARE: float = 0.6
const DIFFICULTY_FACTOR: Dictionary = {"easy": 0.75, "medium": 1.0, "hard": 1.3}


static func series() -> Array:
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(PATH))
	if not data is Dictionary:
		push_error("Career: cannot read " + PATH)
		return []
	fit_to_tracks(data["series"])
	return data["series"]


## Events on a track that is not delivered yet run on the first one that is.
static func fit_to_tracks(all: Array) -> void:
	var types: Dictionary = {}
	for track: Dictionary in Catalog.tracks():
		types[track["id"]] = track["type"]
	var spare: String = types.keys()[0]
	for entry: Dictionary in all:
		for event: Dictionary in entry["events"]:
			if types.has(event["track_id"]):
				continue
			event["track_id"] = spare
			var modes: PackedStringArray = RaceSetup.modes_for(types[spare])
			if not modes.has(str(event["mode"])):
				event["mode"] = modes[0]
				event["laps"] = 2


static func find_event(event_id: String) -> Dictionary:
	for entry: Dictionary in series():
		for event: Dictionary in entry["events"]:
			if event["id"] == event_id:
				return event
	return {}


static func medal_count(entry: Dictionary, medals: Dictionary) -> int:
	var total: int = 0
	for event: Dictionary in entry["events"]:
		total += int(medals.get(event["id"], 0))
	return total


## Empty string if the series is open, otherwise what is missing.
static func lock_reason(entry: Dictionary, medals: Dictionary) -> String:
	if not entry.has("requires"):
		return ""
	var needed: Dictionary = entry["requires"]
	for other: Dictionary in series():
		if other["id"] == needed["series"]:
			var have: int = medal_count(other, medals)
			if have >= int(needed["medals"]):
				return ""
			return "Noch %d Medaillenpunkte in „%s“" % [int(needed["medals"]) - have, other["name"]]
	return "Unbekannte Serie"


## Medal for a race result of an event (see RaceResult keys).
static func medal_for(event: Dictionary, result: Dictionary) -> int:
	if result.get("aborted", false):
		return 0
	match str(result["mode"]):
		"drift":
			var score: int = int(result.get("score", 0))
			var usual: Array = result.get("targets", [])
			if usual.is_empty():
				usual = RaceSetup.drift_targets(int(result.get("laps", 1)))
			var targets: Array = event.get("targets", usual)
			for i in 3:
				if score >= int(targets[i]):
					return 3 - i
			return 0
		"time_trial":
			if not result.get("finished", false):
				return 0
			var targets: Array = event.get("targets", result.get("targets", []))
			for i in targets.size():
				if float(result["time"]) <= float(targets[i]):
					return 3 - i
			return 0
		_:
			if not result.get("finished", false):
				return 0
			return clampi(4 - int(result["place"]), 0, 3)


static func event_reward(event: Dictionary, medal: int, previous_medal: int) -> int:
	var share: float = REWARD_SHARE[clampi(medal, 0, 3)]
	if previous_medal >= 3:
		share *= REPEAT_SHARE
	return int(round(float(event["reward"]) * share / 50.0)) * 50


## Money for a race outside the career: grows with distance, place and difficulty.
static func quick_reward(result: Dictionary) -> int:
	if result.get("aborted", false):
		return 0
	var medal: int = medal_for({}, result)
	var base: float = 1200.0 + float(result.get("distance_m", 0.0)) * 0.25
	base *= REWARD_SHARE[medal]
	base *= float(DIFFICULTY_FACTOR.get(result.get("difficulty", "medium"), 1.0))
	return int(round(base / 50.0)) * 50


## Books a finished race into the profile and returns what was earned.
static func settle(profile: Node, result: Dictionary, event_id: String = "") -> Dictionary:
	var event: Dictionary = find_event(event_id) if not event_id.is_empty() else {}
	var medal: int
	var money: int
	if result.get("aborted", false):
		return {"medal": 0, "money": 0, "record": false}
	if event.is_empty():
		medal = medal_for({}, result)
		money = quick_reward(result)
	else:
		medal = medal_for(event, result)
		money = event_reward(event, medal, profile.medal(event_id))
		profile.record_medal(event_id, medal)
	var record: bool = false
	var key: String = "%s:%s:%d" % [result["track_id"], result["mode"], int(result.get("laps", 1))]
	if result["mode"] == "drift":
		record = profile.record_score(key, int(result.get("score", 0)))
	elif result.get("finished", false) and result["mode"] != "elimination":
		record = profile.record_time(key, float(result["time"]))
	profile.add_money(money)
	return {"medal": medal, "money": money, "record": record}
