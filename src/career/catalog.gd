class_name Catalog
extends RefCounted
## Cars and tracks as the game sees them: everything GameData loaded, completed
## with stand-ins for the planned ids that have not been delivered yet.

const CAR_ORDER: PackedStringArray = ["lumo", "tarva", "strix", "korvid", "zephra", "valden", "axon"]
const TRACK_ORDER: PackedStringArray = ["harbor_night", "alpine_pass", "desert_loop"]
const CLASS_ORDER: PackedStringArray = ["C", "B", "A"]


static func _game_data() -> Node:
	return (Engine.get_main_loop() as SceneTree).root.get_node("GameData")


static func cars() -> Array[Dictionary]:
	var by_id: Dictionary = {}
	for car: Dictionary in PlaceholderData.cars():
		by_id[car["id"]] = car
	for car: Dictionary in _game_data().list_cars():
		by_id[car["id"]] = car
	_lend_models(by_id)
	return _ordered(by_id, CAR_ORDER)


## A car whose model is not there yet borrows a delivered one (repainted in its
## own colour) together with the measures that belong to that model.
static func _lend_models(by_id: Dictionary) -> void:
	var donor: Dictionary = {}
	for id: String in CAR_ORDER:
		if by_id.has(id) and ResourceLoader.exists(str(by_id[id]["model"])):
			donor = by_id[id]
			break
	if donor.is_empty():
		return
	for entry: Dictionary in by_id.values():
		if ResourceLoader.exists(str(entry["model"])):
			continue
		for key: String in ["model", "wheelbase_m", "track_width_m", "wheel_radius_m"]:
			entry[key] = donor[key]
		entry["stand_in"] = true


static func car(id: String) -> Dictionary:
	for entry: Dictionary in cars():
		if entry["id"] == id:
			return entry
	push_error("Catalog: unknown car '%s'" % id)
	return {}


## The delivered tracks. Only if there is none at all, stand-ins.
static func tracks() -> Array[Dictionary]:
	var by_id: Dictionary = {}
	for track: Dictionary in _game_data().list_tracks():
		by_id[track["id"]] = track
	if by_id.is_empty():
		for id: String in TRACK_ORDER:
			by_id[id] = PlaceholderData.track(id)
	return _ordered(by_id, TRACK_ORDER)


static func track(id: String) -> Dictionary:
	for entry: Dictionary in tracks():
		if entry["id"] == id:
			return entry
	push_error("Catalog: unknown track '%s'" % id)
	return {}


static func _ordered(by_id: Dictionary, order: PackedStringArray) -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	for id: String in order:
		if by_id.has(id):
			result.append(by_id[id])
	for id: String in by_id:
		if not order.has(id):
			result.append(by_id[id])
	return result
