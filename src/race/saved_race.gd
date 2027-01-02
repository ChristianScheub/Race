class_name SavedRace
extends RefCounted
## A long race must survive a phone call: the system may end an app in the background. The race writes
## down where everyone is, and the main menu offers to drive on from there.

const VERSION: int = 1
## Also written now and then while driving, in case the app ends without notice.
const EVERY_S: float = 30.0

static var path: String = "user://long_race.json"


static func write(race: Dictionary) -> void:
	race["version"] = VERSION
	var file: FileAccess = FileAccess.open(path + ".tmp", FileAccess.WRITE)
	if file == null:
		push_warning("SavedRace: cannot write " + path)
		return
	file.store_string(JSON.stringify(race))
	file.close()
	DirAccess.rename_absolute(path + ".tmp", path)


## The race to drive on, or {} if there is none that fits this version of the game.
static func read() -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var parser := JSON.new()
	if parser.parse(FileAccess.get_file_as_string(path)) != OK or not parser.data is Dictionary:
		clear()
		return {}
	var race: Dictionary = parser.data
	if int(race.get("version", 0)) != VERSION or not race.has_all(["config", "time", "distance", "racers"]):
		clear()
		return {}
	return race


static func clear() -> void:
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(path)


## 0..1, how far the player had come.
static func share(race: Dictionary) -> float:
	for racer: Dictionary in race["racers"]:
		if racer["is_player"]:
			return clampf(float(racer["progress"]) / maxf(float(race["distance"]), 1.0), 0.0, 1.0)
	return 0.0
