extends TestCase

const GameDataScript := preload("res://src/core/game_data.gd")
const FIXTURES: String = "res://tests/core/fixtures"

var _data: Node


func before_each() -> void:
	_data = GameDataScript.new()


func after_each() -> void:
	_data.free()


func test_loads_cars_and_tracks_sorted_by_id() -> void:
	_data.load_from(FIXTURES + "/ok/data")
	var ids: Array = _data.list_cars().map(func(car: Dictionary) -> String: return car["id"])
	assert_eq(ids, ["alpha", "beta"])
	assert_eq(_data.get_track("loop")["name"], "Loop")
	assert_eq(_data.list_tracks().size(), 1)
	assert_true(_data.errors.is_empty(), str(_data.errors))


func test_returns_copies() -> void:
	_data.load_from(FIXTURES + "/ok/data")
	var car: Dictionary = _data.get_car("alpha")
	car["mass_kg"] = 1
	assert_ne(_data.get_car("alpha")["mass_kg"], 1)


func test_reports_broken_files() -> void:
	expect_errors(4)
	_data.load_from(FIXTURES + "/broken/data")
	assert_eq(_data.errors.size(), 4)
	assert_true(_data.list_cars().is_empty())
	var all: String = "\n".join(_data.errors)
	for file: String in ["syntax.json", "list.json", "partial.json", "misnamed.json"]:
		assert_true(all.contains(file), file + " not reported")


func test_missing_directory_is_a_warning() -> void:
	_data.load_from(FIXTURES + "/nothing-here")
	assert_eq(_data.warnings.size(), 2)
	assert_true(_data.errors.is_empty())
	assert_true(_data.list_cars().is_empty())


func test_unknown_id_is_reported() -> void:
	expect_errors(2)
	assert_eq(_data.get_car("nope"), {})
	assert_eq(_data.get_track("nope"), {})
