extends TestCase

const PATH: String = "user://test_profile.json"

var _profile: Node


func before_each() -> void:
	DirAccess.remove_absolute(PATH)
	DirAccess.remove_absolute(PATH + ".broken")
	_profile = (load("res://src/career/profile.gd") as GDScript).new()
	_profile.save_path = PATH
	add_node(_profile)
	_profile.load_save()


func after_each() -> void:
	DirAccess.remove_absolute(PATH)
	DirAccess.remove_absolute(PATH + ".broken")


func test_new_game() -> void:
	assert_eq(_profile.money, 5000)
	assert_true(_profile.owns("lumo"))
	assert_true(_profile.owns("valden"))
	assert_eq(_profile.selected_car, "valden")
	assert_false(_profile.owns("axon"))


func _write(data: Dictionary) -> void:
	var file: FileAccess = FileAccess.open(PATH, FileAccess.WRITE)
	file.store_string(JSON.stringify(data))
	file.close()


func test_an_older_save_gets_the_valden_once() -> void:
	_write({"version": 2, "money": 9000, "selected_car": "tarva", "owned": ["lumo", "tarva"]})
	_profile.load_save()
	assert_true(_profile.owns("valden"))
	assert_true(_profile.owns("tarva"))
	assert_eq(_profile.selected_car, "valden")
	assert_eq(_profile.money, 9000)
	# The player's choice after that stays, also across a restart.
	assert_true(_profile.select_car("tarva"))
	_profile.load_save()
	assert_eq(_profile.selected_car, "tarva")


func test_the_switch_to_the_valden_is_saved_at_once() -> void:
	_write({"version": 2, "selected_car": "lumo", "owned": ["lumo"]})
	_profile.load_save()
	var stored: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(PATH))
	assert_eq(int(stored["version"]), 3)
	assert_eq(str(stored["selected_car"]), "valden")
	assert_eq((stored["owned"] as Array).count("valden"), 1)


func test_save_and_load() -> void:
	_profile.add_money(20000)
	assert_true(_profile.buy_car(Catalog.car("tarva")))
	_profile.set_color("tarva", Color("#15803d"))
	_profile.set_setting("scheme", "tilt")
	_profile.record_medal("rookie_1", 2)
	var other: Node = (load("res://src/career/profile.gd") as GDScript).new()
	other.save_path = PATH
	add_node(other)
	other.load_save()
	assert_eq(other.money, _profile.money)
	assert_eq(other.selected_car, "tarva")
	assert_eq(other.color_of(Catalog.car("tarva")), Color("#15803d"))
	assert_eq(other.setting("scheme"), "tilt")
	assert_eq(other.medal("rookie_1"), 2)


func test_no_purchase_without_money() -> void:
	assert_false(_profile.buy_car(Catalog.car("axon")))
	assert_eq(_profile.money, 5000)
	assert_false(_profile.select_car("axon"))


func test_upgrades_cost_money_and_stop_at_maximum() -> void:
	_profile.add_money(100000)
	var car: Dictionary = Catalog.car("lumo")
	for i in Upgrades.MAX_LEVEL:
		assert_true(_profile.buy_upgrade(car, "engine"))
	var money: int = _profile.money
	assert_false(_profile.buy_upgrade(car, "engine"))
	assert_eq(_profile.money, money)
	var better: Dictionary = Upgrades.apply(car, _profile.upgrades_of("lumo"))
	assert_true(float(better["top_speed_kmh"]) > float(car["top_speed_kmh"]))
	assert_true(float(better["accel_0_100_s"]) < float(car["accel_0_100_s"]))


func test_damaged_save_is_kept_aside() -> void:
	var file: FileAccess = FileAccess.open(PATH, FileAccess.WRITE)
	file.store_string("{ nonsense")
	file.close()
	_profile.load_save()
	assert_eq(_profile.money, 5000)
	assert_true(FileAccess.file_exists(PATH + ".broken"))


func test_reward_settlement() -> void:
	var result: Dictionary = {"mode": "circuit", "track_id": "harbor_night", "laps": 2, "finished": true,
			"place": 1, "time": 90.0, "difficulty": "easy", "distance_m": 4000.0}
	var first: Dictionary = Career.settle(_profile, result, "rookie_1")
	assert_eq(first["medal"], 3)
	assert_eq(first["money"], 4000)
	var again: Dictionary = Career.settle(_profile, result, "rookie_1")
	assert_true(again["money"] < first["money"] and again["money"] > 0)
	assert_eq(_profile.money, 5000 + first["money"] + again["money"])


func test_aborted_race_pays_nothing() -> void:
	assert_eq(Career.settle(_profile, {"aborted": true}, "rookie_1")["money"], 0)


func test_events_are_valid_and_reachable() -> void:
	var tracks: Dictionary = {}
	for track: Dictionary in Catalog.tracks():
		tracks[track["id"]] = track
	var seen: Dictionary = {}
	var possible: Dictionary = {}
	for series: Dictionary in Career.series():
		if series.has("requires"):
			var needed: Dictionary = series["requires"]
			assert_true(possible.get(needed["series"], 0) >= int(needed["medals"]), series["id"])
		possible[series["id"]] = series["events"].size() * 3
		for event: Dictionary in series["events"]:
			assert_false(seen.has(event["id"]), "duplicate " + str(event["id"]))
			seen[event["id"]] = true
			assert_true(tracks.has(event["track_id"]), str(event["track_id"]))
			if tracks.has(event["track_id"]):
				assert_true(RaceSetup.modes_for(tracks[event["track_id"]]["type"]).has(event["mode"]), str(event["id"]))


func test_every_part_improves_something() -> void:
	var car: Dictionary = Catalog.car("lumo")
	var stock: Dictionary = Upgrades.apply(car, {})
	for part: String in Upgrades.PARTS:
		var tuned: Dictionary = Upgrades.apply(car, {part: 3})
		assert_ne(Upgrades.ratings(tuned), Upgrades.ratings(stock), part)
