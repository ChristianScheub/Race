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
	for name: String in ["campaign", "career", "settings", "credits", "quick_race"]:
		await _press(name)
		assert_eq(_app.screen_name, name)
		await _press("BackButton")
		assert_eq(_app.screen_name, "main")


func test_garage_goes_through_the_car_pictures() -> void:
	await _press("garage")
	assert_eq(_app.screen_name, "cars")
	for car: Dictionary in Catalog.cars():
		var card: PictureCard = _app.screen.find_child(car["id"], true, false)
		assert_true(card != null and card.picture != null, "picture of " + str(car["id"]))
	await _press("axon")
	assert_eq(_app.screen_name, "garage")
	assert_false(_profile.owns("axon"))
	# The car on the stage is the one the card promised, not the own one.
	assert_eq(_app.showroom.car_id(), "axon")
	await _press("BackButton")
	assert_eq(_app.screen_name, "cars")
	assert_eq(_app.showroom.car_id(), _profile.selected_car)


func test_a_new_game_drives_the_valden_and_class_c_takes_the_lumo() -> void:
	assert_eq(_profile.selected_car, "valden")
	assert_eq(_app.showroom.car_id(), "valden")
	# The prologue and the first series are class C.
	var career: GDScript = load("res://src/ui/screens/career.gd")
	assert_eq(str(career.car_for("C")["id"]), "lumo")
	assert_eq(str(career.car_for("B")["id"]), "valden")


## Fresh save and migrated save alike: the quick race takes the Valden against
## its class, the prologue takes the Lumo.
func test_first_races_with_a_fresh_and_an_older_save() -> void:
	for older: bool in [false, true]:
		if older:
			var file: FileAccess = FileAccess.open(_profile.save_path, FileAccess.WRITE)
			file.store_string(JSON.stringify({"version": 2, "owned": ["lumo"], "selected_car": "lumo"}))
			file.close()
			_profile.load_save()
		await _press("quick_race")
		await _press("start")
		await _wait_for_race()
		assert_eq(_app.race.player.car_id, "valden")
		for racer: Racer in _app.race.rules.racers:
			assert_eq(Catalog.car(racer.car_id)["class"], "B")
		_app._on_race_quit()
		_app.go("campaign")
		await wait_frames(2)
		await _press("start")
		# The prologue tells its story first.
		var guard: int = 0
		while _app.screen_name == "dialog" and guard < 8:
			guard += 1
			_app.back()
			await wait_frames(2)
		await _wait_for_race()
		assert_eq(_app.race.player.car_id, "lumo")
		_app._on_race_quit()
		_app.go("main")
		await wait_frames(2)


func _wait_for_race() -> void:
	var from: int = Time.get_ticks_msec()
	while _app.race == null and Time.get_ticks_msec() - from < 20000:
		await tree.process_frame
	await wait_frames(2)


func test_quick_race_card_shows_the_selected_car() -> void:
	for car: Dictionary in Catalog.cars():
		assert_true(ResourceLoader.exists(PictureCard.ART % ("hero_quick_" + str(car["id"]))), str(car["id"]))
	var quick: PictureCard = _app.screen.find_child("quick_race", true, false)
	assert_true(quick.picture.resource_path.ends_with("hero_quick_%s.jpg" % _profile.selected_car))


func test_night_and_rain_only_for_tracks_built_with_the_road_kit() -> void:
	var b14: Dictionary = Catalog.track("b14_sulzbach")
	assert_true(RaceSetup.normalized({"night": true}, b14)["night"])
	assert_true(not RaceSetup.normalized({"night": true}, Catalog.track("harbor_night"))["night"])
	await _press("quick_race")
	assert_true(_app.screen.find_child("time", true, false) == null)
	await _press("b14_sulzbach")
	await _press("Chip_true")
	assert_true(_app.screen._choice["night"])


## The baked shadow below the car on the turntable: white is open floor. One picture kept its shadow
## in the alpha channel, and the phone showed a black slab under the car.
func test_the_floor_around_a_cars_shadow_is_open() -> void:
	for car: Dictionary in Catalog.cars():
		var path: String = "res://src/ui/studio/shadow/%s.png" % car["id"]
		if ResourceLoader.exists(path):
			var picture: Image = (load(path) as Texture2D).get_image()
			assert_true(picture.get_pixel(1, 1).r > 0.95, "%s: open floor in the corner" % car["id"])
			assert_true(picture.get_pixel(picture.get_width() / 2, picture.get_height() / 2).r < 0.2,
					"%s: dark below the car" % car["id"])


## More tracks than fit: the row scrolls by a swipe, a swipe chooses nothing, and the chosen track
## is in view when the screen opens.
func test_every_track_can_be_reached_in_the_quick_race() -> void:
	await _press("quick_race")
	await wait_frames(4)
	var scroll: ScrollContainer = _app.screen.find_child("tracks", true, false)
	var view: Rect2 = scroll.get_global_rect()
	for track: Dictionary in Catalog.tracks():
		var card: PictureCard = _app.screen.find_child(str(track["id"]), true, false)
		scroll.ensure_control_visible(card)
		await wait_frames(2)
		assert_true(view.grow(1.0).encloses(card.get_global_rect()), str(track["id"]))
		assert_true(card.size.x >= 280.0, "%s is %d wide" % [track["id"], card.size.x])

	scroll.scroll_horizontal = 0
	await wait_frames(2)
	var before: String = _app.screen._choice["track_id"]
	var at: Vector2 = view.get_center()
	await _finger(at, true)
	for step: int in 20:
		at.x -= 20.0
		var drag := InputEventScreenDrag.new()
		drag.position = _on_screen(at)
		drag.relative = _on_screen(at) - _on_screen(at + Vector2(20.0, 0.0))
		Input.parse_input_event(drag)
		await wait_frames(1)
	await _finger(at, false)
	assert_true(scroll.scroll_horizontal > 100, "scrolled by %d" % scroll.scroll_horizontal)
	assert_eq(_app.screen._choice["track_id"], before)

	var last: String = str(Catalog.tracks()[-1]["id"])
	await _press(last)
	_app.back()
	await wait_frames(2)


func _finger(at: Vector2, down: bool) -> void:
	var touch := InputEventScreenTouch.new()
	touch.position = _on_screen(at)
	touch.pressed = down
	Input.parse_input_event(touch)
	await wait_frames(3)


func _on_screen(at: Vector2) -> Vector2:
	return _app.get_viewport().get_screen_transform() * at


func test_no_text_tiles_in_the_race_menus() -> void:
	for screen_name: String in ["career", "campaign", "quick_race"]:
		_app.go(screen_name)
		await wait_frames(2)
		var cards: Array[Node] = _app.screen.find_children("*", "Button", true, false).filter(
				func(node: Node) -> bool: return node is PictureCard)
		assert_true(cards.size() >= 3, screen_name)
		for card: PictureCard in cards:
			assert_true(card.picture != null, "%s: %s has no picture" % [screen_name, card.title])
		_app.back()
		await wait_frames(2)


func test_tuning_parts_are_picture_cards_with_values_in_units() -> void:
	await _press("garage")
	await _press("lumo")
	for part: String in Upgrades.PARTS:
		var card: PictureCard = _app.screen.find_child(part, true, false)
		assert_true(card != null and card.picture != null, "picture of " + part)
		assert_eq(card.detail, "0 von 3")
	var speed: Label = _app.screen.find_child("speed_value", true, false)
	assert_true(speed.text.ends_with(" km/h"), speed.text)
	var before: String = speed.text
	await _press("engine")
	speed = _app.screen.find_child("speed_value", true, false)
	assert_true(speed.text != before, "the next level is previewed")
	var braking: Label = _app.screen.find_child("braking_value", true, false)
	assert_true(braking.text.ends_with(" m"), braking.text)


func test_every_track_and_car_has_its_photo_and_shadow() -> void:
	var showroom: GDScript = load("res://src/ui/studio/showroom.gd")
	var places: Dictionary = showroom.get_script_constant_map()["PLACES"]
	for track: Dictionary in Catalog.tracks():
		assert_true(places.has(track["id"]), str(track["id"]))
	for place: String in places:
		assert_true(ResourceLoader.exists("res://src/ui/studio/photo/%s.jpg" % places[place].get("photo", place)), place)
	for car: Dictionary in Catalog.cars():
		assert_true(ResourceLoader.exists("res://src/ui/studio/shadow/%s.png" % car["id"]), str(car["id"]))


## The emulator start test taps fixed points of a 2400x1080 screen.
func test_quick_race_stays_where_the_start_test_taps() -> void:
	var quick: Control = _app.screen.find_child("quick_race", true, false)
	var view: Vector2 = _app.screen.size
	var tap: Vector2 = Vector2(2088, 936) / Vector2(2400, 1080) * view
	assert_true(quick.get_global_rect().has_point(tap), str(quick.get_global_rect()) + " " + str(tap))


func test_start_to_race_takes_two_taps() -> void:
	await _press("quick_race")
	await _press("start")
	await _wait_for_race()
	assert_true(_app.race != null)


func test_start_signal_disappears() -> void:
	await _press("quick_race")
	await _press("start")
	await _wait_for_race()
	await wait_physics_frames(int(Engine.physics_ticks_per_second * 4.5))
	assert_true(_app.race.countdown <= -0.8, "LOS! would stay on screen")


func test_career_race_pays_and_garage_spends() -> void:
	await _press("career")
	await _press("start")
	await _wait_for_race()
	assert_true(_app.race != null)
	var race: Node = _app.race
	# Let the AI drive the player's car and hurry to the end of the race.
	race.config["autopilot"] = true
	# The player's input would overrule the autopilot.
	race._controls.queue_free()
	race.player.driver = AiDriver.new(RacingLine.new(race.path), race.player.vehicle,
			Catalog.car("lumo"), AiPersona.make({}, "hard"), 0.0)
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
	await _press("lumo")
	_profile.add_money(100000)
	var money: int = _profile.money
	await _press("engine")
	await _press("buy")
	assert_true(_profile.money < money)
	assert_eq(_profile.upgrades_of("lumo")["engine"], 1)


## Every driver of the story has to get round every track with the real vehicle.
func test_field_keeps_up_on_harbor() -> void:
	await _field_round(Catalog.track("harbor_night"), ["jonas", "lea", "kaito", "tarek", "nika"])


func test_voltara_keeps_up_on_harbor() -> void:
	await _field_round(Catalog.track("harbor_night"), ["mara", "vito"])


func test_field_keeps_up_on_alpine() -> void:
	await _field_round(Catalog.track("alpine_pass"), ["jonas", "lea", "kaito", "tarek", "nika"])


func test_voltara_keeps_up_on_alpine() -> void:
	await _field_round(Catalog.track("alpine_pass"), ["mara", "vito"])


func test_field_keeps_up_on_desert() -> void:
	await _field_round(Catalog.track("desert_loop"), ["jonas", "lea", "kaito", "tarek", "nika"])


func test_voltara_keeps_up_on_desert() -> void:
	await _field_round(Catalog.track("desert_loop"), ["mara", "vito"])


func _field_round(track: Dictionary, rivals: Array) -> void:
	var race: Node = (load("res://scenes/race/race.tscn") as PackedScene).instantiate()
	race.config = {"track_id": track["id"], "car_id": "lumo", "mode": "circuit", "laps": 1,
			"opponents": rivals.size(), "rivals": rivals, "difficulty": "medium", "autopilot": true}
	var done: Array = []
	race.finished.connect(func(result: Dictionary) -> void: done.append(result))
	_app.add_child(race)
	Engine.physics_ticks_per_second = 480
	Engine.time_scale = 8.0
	var started: int = Time.get_ticks_msec()
	while done.is_empty() and Time.get_ticks_msec() - started < 50000:
		await tree.physics_frame
	Engine.time_scale = 1.0
	Engine.physics_ticks_per_second = 60
	assert_false(done.is_empty(), "no result on " + str(track["id"]))
	for racer: Racer in race.rules.racers:
		var share: float = racer.progress / race.rules.finish_distance
		assert_true(racer.finished or share > 0.7, "%s on %s only at %.0f %%" % [racer.name, track["id"], share * 100.0])
		if racer.finished:
			# Rolled out after the finish: still on the road and much slower.
			var beside: float = race.path.project(racer.vehicle.global_position)["lateral"]
			print("      rest %s %s: %.0f km/h, %.1f m" % [track["id"], racer.name, racer.vehicle.speed_kmh, beside])
			assert_true(absf(beside) <= race.path.width * 0.5, "%s left the road after the finish" % racer.name)
		print("      %s %s: %.0f %%, %d resets" % [track["id"], racer.name, share * 100.0, racer.driver.resets])
		assert_true(racer.driver.resets <= 2, "%s needed %d resets" % [racer.name, racer.driver.resets])
	race.queue_free()
	await wait_frames(2)


func test_story_prologue_runs_with_its_cards() -> void:
	await _press("campaign")
	await _press("start")
	assert_eq(_app.screen_name, "dialog")
	await _press("continue")
	await _wait_for_race()
	assert_true(_app.race != null, "race after the last card")
	assert_eq(_app.race.config["mode"], "time_trial")


func test_garage_tuning_changes_the_car_that_is_raced() -> void:
	await _press("garage")
	await _press("lumo")
	await _press("Chip_looks")
	await _press("glow")
	await _press("paint")
	assert_eq(_profile.look_of("lumo")["glow"], "blue")
	assert_eq(_profile.look_of("lumo")["paint"], "matt")
	await _press("Chip_sliders")
	var slider: HSlider = _app.screen.find_child("gearing", true, false)
	var before: Dictionary = _profile.tuned(Catalog.car("lumo"))
	slider.value = 1.0
	await wait_frames(2)
	var after: Dictionary = _profile.tuned(Catalog.car("lumo"))
	assert_true(after["top_speed_kmh"] > before["top_speed_kmh"])
	assert_true(after["accel_0_100_s"] > before["accel_0_100_s"])
	await _press("BackButton")
	await _press("BackButton")
	await _press("quick_race")
	await _press("start")
	await _wait_for_race()
	assert_true(_app.race.player.vehicle.get_node_or_null("Underglow") != null)


func test_lowest_quality_spares_the_studio() -> void:
	_profile.set_setting("quality", "low")
	_app.apply_settings()
	var mirror: SubViewport = _app.showroom._mirror_view
	assert_eq(mirror.render_target_update_mode, SubViewport.UPDATE_DISABLED)
	_profile.set_setting("quality", "high")
	_app.apply_settings()
	assert_eq(mirror.render_target_update_mode, SubViewport.UPDATE_ALWAYS)


func test_fps_switch() -> void:
	var service: Node = tree.root.get_node("Graphics")
	var before: bool = service.show_fps
	await _press("settings")
	var chips: Node = _app.screen.find_child("show_fps", true, false)
	assert_true(chips != null, "no switch")
	(chips.get_node("Chip_true") as Button).pressed.emit()
	assert_true(service.show_fps)
	(chips.get_node("Chip_false") as Button).pressed.emit()
	assert_false(service.show_fps)
	service.set_show_fps(before)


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
