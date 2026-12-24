class_name Catalog
extends RefCounted
## Cars and tracks as the game sees them: everything GameData loaded, completed
## with stand-ins for the planned ids that have not been delivered yet.

const CAR_ORDER: PackedStringArray = ["lumo", "tarva", "strix", "korvid", "zephra", "axon"]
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
	return _ordered(by_id, CAR_ORDER)


static func car(id: String) -> Dictionary:
	for entry: Dictionary in cars():
		if entry["id"] == id:
			return entry
	push_error("Catalog: unknown car '%s'" % id)
	return {}


static func tracks() -> Array[Dictionary]:
	var by_id: Dictionary = {}
	for track: Dictionary in _game_data().list_tracks():
		by_id[track["id"]] = track
	for id: String in TRACK_ORDER:
		if not by_id.has(id):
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
