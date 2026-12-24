class_name Campaign
extends RefCounted
## The story "Nachtschicht" (docs/STORY.md): chapters, events, the drivers, the
## final cup and the cars each chapter hands over.
##
## Progress lives in Profile.campaign: {"done": {event_id: stars}, "cup": {...}}.
## Stars: 1 = passed, 2 = passed on "hard".

const PATH: String = "res://data/events/campaign.json"
const DRIVERS_PATH: String = "res://data/events/drivers.json"
const CUP_POINTS: PackedInt32Array = [10, 8, 6, 5, 4, 3, 2, 1]
const PLAYER: String = "jo"


static func _read(path: String, key: String) -> Variant:
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not data is Dictionary:
		push_error("Campaign: cannot read " + path)
		return null
	return data[key]


## Chapters; events on a track that is not delivered yet run on one that is.
static func chapters() -> Array:
	var all: Variant = _read(PATH, "chapters")
	if all == null:
		return []
	Career.fit_to_tracks(all)
	return all


static func drivers() -> Dictionary:
	var all: Variant = _read(DRIVERS_PATH, "drivers")
	return {} if all == null else all


static func find_event(event_id: String) -> Dictionary:
	for chapter: Dictionary in chapters():
		for event: Dictionary in chapter["events"]:
			if event["id"] == event_id:
				return event
	return {}


static func chapter_of(event_id: String) -> Dictionary:
	for chapter: Dictionary in chapters():
		for event: Dictionary in chapter["events"]:
			if event["id"] == event_id:
				return chapter
	return {}


static func stars(event_id: String, progress: Dictionary) -> int:
	return int((progress.get("done", {}) as Dictionary).get(event_id, 0))


static func chapter_done(chapter: Dictionary, progress: Dictionary) -> bool:
	return chapter["events"].all(func(event: Dictionary) -> bool: return stars(event["id"], progress) > 0)


## Chapters open one after the other, and the events inside a chapter too.
static func is_open(event_id: String, progress: Dictionary) -> bool:
	for chapter: Dictionary in chapters():
		for event: Dictionary in chapter["events"]:
			if event["id"] == event_id:
				return true
			if stars(event["id"], progress) == 0:
				return false
	return false


## The next event of the story, or empty once it is over.
static func next_event(progress: Dictionary) -> Dictionary:
	for chapter: Dictionary in chapters():
		for event: Dictionary in chapter["events"]:
			if stars(event["id"], progress) == 0:
				return event
	return {}


static func passed(event: Dictionary, result: Dictionary) -> bool:
	if result.get("aborted", false):
		return false
	match str(result["mode"]):
		"drift":
			return Career.medal_for(event, result) > 0
		"time_trial":
			if not result.get("finished", false):
				return false
			var ghost_time: float = float(result.get("ghost_time", 0.0))
			if event.has("ghost"):
				return ghost_time > 0.0 and float(result["time"]) <= ghost_time
			return Career.medal_for(event, result) > 0
		_:
			if not result.get("finished", false):
				return false
			return int(result["place"]) <= (1 if event.get("duel", false) else 3)


## Race request for an event of the story (without car and colour).
static func request(event: Dictionary, difficulty: String) -> Dictionary:
	return {
		"track_id": event["track_id"], "mode": event["mode"], "laps": maxi(1, int(event["laps"])),
		"opponents": int(event["opponents"]), "rivals": event["rivals"], "difficulty": difficulty,
		"ghost_driver": event.get("ghost", ""), "duel": event.get("duel", false),
		"story": true,
	}


## Books a result. Returns {passed, money, stars, gift, cup}. `gift` is the id of
## a car handed over, `cup` the standings of the final cup if the event is part of it.
static func settle(profile: Node, event_id: String, result: Dictionary) -> Dictionary:
	var event: Dictionary = find_event(event_id)
	var chapter: Dictionary = chapter_of(event_id)
	var outcome: Dictionary = {"passed": false, "money": 0, "stars": 0, "gift": "", "cup": []}
	if event.is_empty() or result.get("aborted", false):
		return outcome
	var was_done: bool = chapter_done(chapter, profile.campaign)
	var progress: Dictionary = profile.campaign.duplicate(true)
	var done: Dictionary = progress.get("done", {})
	var before: int = int(done.get(event_id, 0))
	var success: bool = passed(event, result)

	if chapter.get("cup", false) and before == 0:
		success = _cup(chapter, event_id, result, progress, outcome)
		done = progress.get("done", {})

	var share: float = 1.0 if success else 0.15
	if before > 0:
		share *= Career.REPEAT_SHARE
	outcome["money"] = int(round(float(event["reward"]) * share / 50.0)) * 50
	if success:
		outcome["passed"] = true
		outcome["stars"] = 2 if result.get("difficulty", "") == "hard" else 1
		if not chapter.get("cup", false) or before > 0:
			done[event_id] = maxi(before, outcome["stars"])
	progress["done"] = done
	profile.set_campaign(progress)
	if not was_done and chapter_done(chapter, progress) and str(chapter.get("gift", "")) != "":
		if profile.give_car(chapter["gift"]):
			outcome["gift"] = chapter["gift"]
	profile.add_money(outcome["money"])
	return outcome


## The final cup: points over three races; losing it restarts it at no cost.
static func _cup(chapter: Dictionary, event_id: String, result: Dictionary, progress: Dictionary,
		outcome: Dictionary) -> bool:
	var events: Array = chapter["events"]
	var index: int = 0
	for i in events.size():
		if events[i]["id"] == event_id:
			index = i
	var cup: Dictionary = progress.get("cup", {})
	if index == 0:
		cup = {}
	var racers: Array = result.get("racers", [])
	for place in racers.size():
		var who: String = PLAYER if racers[place]["is_player"] else str(racers[place].get("driver", racers[place]["name"]))
		cup[who] = int(cup.get(who, 0)) + CUP_POINTS[mini(place, CUP_POINTS.size() - 1)]
	var table: Array = []
	for who: String in cup:
		table.append({"who": who, "points": cup[who]})
	# Ties go to the player, then by name.
	table.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		if a["points"] != b["points"]:
			return a["points"] > b["points"]
		return a["who"] == PLAYER or (b["who"] != PLAYER and str(a["who"]) < str(b["who"])))
	outcome["cup"] = table
	progress["cup"] = cup
	var done: Dictionary = progress.get("done", {})
	if index < events.size() - 1:
		done[event_id] = 1
		progress["done"] = done
		return true
	var won: bool = not table.is_empty() and table[0]["who"] == PLAYER
	if won:
		done[event_id] = 2 if result.get("difficulty", "") == "hard" else 1
	else:
		for event: Dictionary in events:
			done.erase(event["id"])
		progress["cup"] = {}
	progress["done"] = done
	return won
