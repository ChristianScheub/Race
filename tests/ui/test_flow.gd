extends TestCase
## Menu -> race -> reward -> garage, and the screens themselves.

const PATH: String = "user://test_flow.json"

var _profile: Node
var _old_path: String
var _app: Node


func before_each() -> void:
	_profile = tree.root.get_node("Profile")
	_old_path = _profile.save_path
	_profile.save_path = PATH
	_profile.reset()
	_app = add_node((load("res://scenes/ui/main.tscn") as PackedScene).instantiate())
	await wait_frames(2)


func after_each() -> void:
	tree.paused = false
	Engine.time_scale = 1.0
	Engine.physics_ticks_per_second = 60
	DirAccess.remove_absolute(PATH)
	_profile.save_path = _old_path
	_profile.load_save()


func _press(name: String) -> void:
	var found: Array[Node] = _app.screen.find_children(name, "Button", true, false)
	assert_eq(found.size(), 1, "button " + name)
	if found.size() == 1:
		(found[0] as Button).pressed.emit()
	await wait_frames(2)


func test_every_screen_opens_and_goes_back() -> void:
	for name: String in ["career", "garage", "settings", "credits", "quick_race"]:
		await _press(name)
		assert_eq(_app.screen_name, name)
		await _press("BackButton")
		assert_eq(_app.screen_name, "main")


func test_start_to_race_takes_two_taps() -> void:
	await _press("quick_race")
	await _press("start")
	await wait_frames(4)
	assert_true(_app.race != null)


func test_career_race_pays_and_garage_spends() -> void:
	await _press("career")
	await _press("start")
	await wait_frames(4)
	assert_true(_app.race != null)
	var race: Node = _app.race
	# Let the AI drive the player's car and hurry to the end of the race.
	race.config["autopilot"] = true
	race.player.driver = AiDriver.new(RacingLine.new(race.path), race.player.vehicle,
			Catalog.car("lumo"), "hard", 0.0)
	Engine.physics_ticks_per_second = 480
	Engine.time_scale = 8.0
	var started: int = Time.get_ticks_msec()
	while _app.screen_name != "results" and Time.get_ticks_msec() - started < 45000:
		await tree.physics_frame
	Engine.time_scale = 1.0
	Engine.physics_ticks_per_second = 60
	assert_eq(_app.screen_name, "results", "race did not finish")
	assert_true(_profile.money > 5000, "no reward")
	await _press("continue")
	assert_eq(_app.screen_name, "career")
	await _press("BackButton")
	await _press("garage")
	_profile.add_money(100000)
	var money: int = _profile.money
	await _press("engine")
	await _press("buy")
	assert_true(_profile.money < money)
	assert_eq(_profile.upgrades_of("lumo")["engine"], 1)


func test_credits_name_every_cc_by_author() -> void:
	var shown: String = ""
	for entry: Dictionary in CreditsData.ENTRIES:
		shown += str(entry["title"]) + " " + str(entry["text"]) + "\n"
	var source: String = FileAccess.get_file_as_string("res://docs/ASSET_QUELLEN.md")
	for line: String in source.split("\n"):
		if line.begins_with("- Credits-Text:"):
			var author: String = line.get_slice(" von ", 1).get_slice(" (", 0).strip_edges()
			assert_true(shown.contains(author), "credits lack " + author)
	assert_true(shown.contains("Eric Chadwick"))
