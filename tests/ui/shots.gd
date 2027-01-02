extends SceneTree
## Screenshots of every screen and state for the UX review (not a test).
##   xvfb-run -a -s "-screen 0 2340x1080x24" godot --path . --audio-driver Dummy \
##     --resolution 2340x1080 --script res://tests/ui/shots.gd -- <out dir> [filter]

var _out: String
var _filter: String = ""
var _app: Node


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	_out = args[0]
	_filter = args[1] if args.size() > 1 else ""
	DirAccess.make_dir_recursive_absolute(_out)
	var profile: Node = root.get_node("Profile")
	profile.save_path = "user://shots_profile.json"
	profile.reset()
	profile.money = 47500
	profile.owned = ["lumo", "axon"]
	profile.medals = {"rookie_1": 3, "rookie_2": 2, "rookie_3": 1}
	_app = (load("res://scenes/ui/main.tscn") as PackedScene).instantiate()
	root.add_child(_app)

	await _shot("menu")
	await _screen("quick_race", "quick_race")
	_press("elimination")
	await _shot("quick_race_elimination")
	if _wanted("quick_race_b14") and _app.screen_name == "quick_race":
		_press("b14_sulzbach")
		_app.screen.find_child("tracks", true, false).scroll_horizontal = 10000
		await _shot("quick_race_b14")
	await _screen("career", "career")
	_press("sport")
	await _shot("career_locked")
	await _screen("campaign", "campaign")
	if _wanted("dialog"):
		_app.start_story("p_1", Catalog.car("lumo"))
		await _shot("dialog")
		profile.set_campaign({"done": {"p_1": 1, "k1_1": 2, "k1_2": 1}})
		_app.start_story("k1_d", Catalog.car("lumo"))
		await _shot("dialog_duel")
	await _screen("campaign", "campaign_progress")
	await _screen("cars", "cars")
	await _screen("garage", "garage")
	_press("engine")
	await _shot("garage_upgrade_preview")
	_press("Chip_sliders")
	await _shot("garage_sliders")
	_press("Chip_looks")
	await _shot("garage_looks")
	_press("glow")
	_press("paint")
	_press("paint")
	await _shot("garage_looks_applied")
	_press("Chip_parts")
	_press("next")
	await _shot("garage_locked_car")
	profile.selected_car = "axon"
	await _screen("garage", "garage_axon")
	await _screen("main", "menu_axon")
	await _screen("settings", "settings")
	for entry: Array in [["settings_graphics", 640], ["settings_sound", 2000]]:
		if _wanted(entry[0]):
			(_app.screen.find_children("*", "ScrollContainer", true, false)[0] as ScrollContainer).scroll_vertical = entry[1]
			await _shot(entry[0])
	await _screen("credits", "credits")

	await _race("race_start", {"track_id": "harbor_night", "car_id": "axon", "mode": "circuit", "laps": 2, "opponents": 5}, 2.0)
	await _race("race_drive", {"track_id": "harbor_night", "car_id": "axon", "mode": "circuit", "laps": 2, "opponents": 5}, 12.0)
	if _wanted("race_pause"):
		_app.race.hud.pause()
		await _shot("race_pause")
		_app.race.hud.resume()
	await _race("race_drift", {"track_id": "harbor_night", "car_id": "axon", "mode": "drift", "laps": 1}, 8.0)
	await _race("race_elimination", {"track_id": "harbor_night", "car_id": "lumo", "mode": "elimination", "opponents": 5}, 9.0)
	if _wanted("results"):
		var result: Dictionary = {"mode": "circuit", "track_id": "harbor_night", "car_id": "axon", "laps": 2,
				"difficulty": "medium", "finished": true, "place": 2, "time": 131.42, "score": 0, "distance_m": 4700.0, "racers": []}
		var names: Array = ["Mara", "Du", "Jonas", "Kaito", "Lea", "Tarek"]
		for i in names.size():
			result["racers"].append({"name": names[i], "car_id": "axon", "is_player": i == 1,
					"eliminated": false, "time": 129.9 + i * 1.52})
		_app._close_race()
		if _app.showroom == null:
			_app._open_showroom()
		_app._show("results", {"result": result, "reward": {"medal": 2, "money": 8450, "record": true}})
		await create_timer(2.0).timeout
		await _shot("results")
		_press("table")
		await _shot("results_table")
	if _wanted("long_race"):
		await _long_race()
	if _wanted("intro"):
		for track: String in ["alpine_pass", "desert_loop", "harbor_night"]:
			if _app.showroom == null:
				_app._open_showroom()
			_app._close_screen()
			_app._loading.visible = true
			_app._introduce({"track_id": track, "car_id": "strix", "color": "#c8102e"})
			await create_timer(1.0).timeout
			await _shot("intro_" + track)
			_app._loading.visible = false
	DirAccess.remove_absolute("user://shots_profile.json")
	quit(0)


## What the long race adds: driving on from the menu, its card, the split time, the table.
func _long_race() -> void:
	SavedRace.path = "user://shots_long_race.json"
	var splits: Array = [{"name": "Mainhardt", "time": 51.3, "gap": 3.1}, {"name": "Großerlach", "time": 170.2, "gap": 8.64},
			{"name": "Sulzbach", "time": 349.8, "gap": 0.0}, {"name": "Oppenweiler", "time": 437.5, "gap": 2.9},
			{"name": "Backnang", "time": 587.1, "gap": 4.4}, {"name": "Nellmersbach", "time": 702.0, "gap": 2.1}]
	SavedRace.write({"config": {}, "time": 400.0, "distance": 32743.0, "racers": [{"is_player": true, "progress": 17700.0}]})
	await _screen("main", "long_race_menu")
	SavedRace.clear()
	_app._show("quick_race", {})
	_press("b14_long")
	await _shot("long_race_card")
	var result: Dictionary = {"mode": "sprint", "track_id": "b14_long", "car_id": "lumo", "laps": 1, "difficulty": "medium",
			"finished": true, "place": 2, "time": 722.4, "score": 0, "distance_m": 32743.0, "racers": [], "splits": splits}
	for i in 3:
		result["racers"].append({"name": ["Mara", "Du", "Jonas"][i], "car_id": "lumo", "is_player": i == 1,
				"eliminated": false, "time": 719.5 + i * 2.9})
	_app._show("results", {"result": result, "reward": {"medal": 2, "money": 8450, "record": false}})
	_press("table")
	await _shot("long_race_table")
	await _race("long_race_split", {"track_id": "b14_long", "car_id": "lumo", "mode": "sprint", "opponents": 5}, 1.0)
	_app.race.get("hud").announce("GROSSERLACH  2:50,20  +0:08,64", 9.0)
	await _shot("long_race_split")
	SavedRace.clear()


func _wanted(name: String) -> bool:
	return _filter.is_empty() or name.contains(_filter)


func _screen(screen: String, shot_name: String) -> void:
	_app._show(screen, {})
	await _shot(shot_name)


func _press(name: String) -> void:
	var found: Array[Node] = _app.screen.find_children(name, "Button", true, false)
	if found.is_empty():
		found = _app.screen.find_children(name + "*", "Button", true, false)
	if found.is_empty():
		printerr("no button " + name)
		return
	var button := found[0] as Button
	if button.toggle_mode:
		button.button_pressed = true
	button.pressed.emit()


## Starts a race with the player on autopilot and shoots after `seconds`.
func _race(shot_name: String, config: Dictionary, seconds: float) -> void:
	if not _wanted(shot_name):
		return
	_app._close_race()
	config["autopilot"] = true
	config["color"] = "#c8102e"
	_app.start_race(config, "")
	while _app.race == null:
		await process_frame
	# The touch buttons as a phone shows them (there is no touch screen here).
	# Without a vehicle they do not interfere with the autopilot.
	var touch: Node = Parts.player_input()
	_app.race.add_child(touch)
	if touch.get("_touch") != null:
		(touch.get("_touch") as CanvasLayer).visible = true
	# Skip ahead in simulated time; only the last frames need to be drawn.
	root.disable_3d = true
	RenderingServer.render_loop_enabled = false
	for i in int((seconds + 3.0) * 60.0):
		await physics_frame
	RenderingServer.render_loop_enabled = true
	root.disable_3d = false
	await _shot(shot_name)


func _shot(name: String) -> void:
	if not _wanted(name):
		return
	if _app.showroom != null:
		_app.showroom.settle()
	for i in 20:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(_out.path_join(name + ".png"))
	print("saved " + name)
