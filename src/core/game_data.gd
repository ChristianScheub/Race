extends Node
## Autoload "GameData": reads the car and track descriptions below data/.
##
## Missing or broken files are never skipped silently: each problem is pushed as
## an engine error (or warning) and kept in `errors` / `warnings`.

const CAR_KEYS: PackedStringArray = [
	"id", "name", "class", "model", "mass_kg", "top_speed_kmh", "accel_0_100_s",
	"handling", "braking", "nitro", "wheelbase_m", "track_width_m",
	"wheel_radius_m", "price", "default_color",
]
const TRACK_KEYS: PackedStringArray = [
	"id", "name", "type", "model", "environment", "length_m", "road_width_m",
	"centerline", "checkpoints", "start_grid",
]

var errors: PackedStringArray = []
var warnings: PackedStringArray = []

var _cars: Dictionary = {}
var _tracks: Dictionary = {}


func _ready() -> void:
	load_from("res://data")


## (Re)loads everything below `base_path`. Tests point this at fixtures.
func load_from(base_path: String) -> void:
	errors.clear()
	warnings.clear()
	_cars = _load_dir(base_path.path_join("cars"), CAR_KEYS)
	_tracks = _load_dir(base_path.path_join("tracks"), TRACK_KEYS)


## All cars, sorted by id. Returns copies, so callers may apply upgrades.
func list_cars() -> Array[Dictionary]:
	return _list(_cars)


func get_car(id: String) -> Dictionary:
	return _get_entry(_cars, id, "car")


func list_tracks() -> Array[Dictionary]:
	return _list(_tracks)


func get_track(id: String) -> Dictionary:
	return _get_entry(_tracks, id, "track")


func _list(source: Dictionary) -> Array[Dictionary]:
	var ids: Array = source.keys()
	ids.sort()
	var result: Array[Dictionary] = []
	for id: String in ids:
		result.append((source[id] as Dictionary).duplicate(true))
	return result


func _get_entry(source: Dictionary, id: String, kind: String) -> Dictionary:
	if not source.has(id):
		push_error("GameData: unknown %s '%s'" % [kind, id])
		return {}
	return (source[id] as Dictionary).duplicate(true)


func _load_dir(path: String, required: PackedStringArray) -> Dictionary:
	var result: Dictionary = {}
	if not DirAccess.dir_exists_absolute(path):
		_warn("%s does not exist yet" % path)
		return result
	var files: PackedStringArray = DirAccess.get_files_at(path)
	files.sort()
	for file: String in files:
		if file.get_extension() != "json":
			continue
		var entry: Dictionary = _load_file(path.path_join(file), required)
		if not entry.is_empty():
			result[entry["id"]] = entry
	if result.is_empty():
		_warn("%s contains no usable JSON files" % path)
	return result


func _load_file(path: String, required: PackedStringArray) -> Dictionary:
	var file: FileAccess = FileAccess.open(path, FileAccess.READ)
	if file == null:
		_fail("%s: cannot be opened (%s)" % [path, error_string(FileAccess.get_open_error())])
		return {}
	var parser := JSON.new()
	if parser.parse(file.get_as_text()) != OK:
		_fail("%s:%d: %s" % [path, parser.get_error_line(), parser.get_error_message()])
		return {}
	if not parser.data is Dictionary:
		_fail("%s: top level must be a JSON object" % path)
		return {}
	var entry: Dictionary = parser.data
	if entry.has("stages"):
		var problem: String = LongTrack.compose(entry, func(id: String) -> Dictionary:
			return _load_file(path.get_base_dir().path_join(id + ".json"), required))
		if not problem.is_empty():
			_fail("%s: %s" % [path, problem])
			return {}
	var missing: PackedStringArray = []
	for key: String in required:
		if not entry.has(key):
			missing.append(key)
	if not missing.is_empty():
		_fail("%s: missing keys %s" % [path, ", ".join(missing)])
		return {}
	var expected_id: String = path.get_file().get_basename()
	if str(entry["id"]) != expected_id:
		_fail("%s: id '%s' does not match the file name" % [path, entry["id"]])
		return {}
	return entry


func _fail(message: String) -> void:
	errors.append(message)
	push_error("GameData: " + message)


func _warn(message: String) -> void:
	warnings.append(message)
	push_warning("GameData: " + message)
