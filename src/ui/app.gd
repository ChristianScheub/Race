extends Node
## The whole game: the menu screens over the studio, and the running race.

const SCREENS: Dictionary = {
	"main": preload("res://src/ui/screens/main_menu.gd"),
	"quick_race": preload("res://src/ui/screens/quick_race.gd"),
	"cars": preload("res://src/ui/screens/cars.gd"),
	"career": preload("res://src/ui/screens/career.gd"),
	"campaign": preload("res://src/ui/screens/campaign.gd"),
	"dialog": preload("res://src/ui/screens/dialog.gd"),
	"garage": preload("res://src/ui/screens/garage.gd"),
	"settings": preload("res://src/ui/screens/settings.gd"),
	"credits": preload("res://src/ui/screens/credits.gd"),
	"results": preload("res://src/ui/screens/results.gd"),
}
const SHOWROOM: GDScript = preload("res://src/ui/studio/showroom.gd")
## Frames the photo gets to appear before the race is loaded.
const INTRO_FRAMES: int = 4

var showroom: Node3D
var screen: Screen
var screen_name: String = ""
var race: Node

var _history: Array[String] = []
var _ui := Control.new()
var _shade := ColorRect.new()
var _loading: Label
var _race_config: Dictionary = {}
var _event_id: String = ""
var _story_id: String = ""
var _loader: RaceLoader


func _ready() -> void:
	get_tree().quit_on_go_back = false
	Sound.apply_volumes(Profile)
	var layer := CanvasLayer.new()
	layer.layer = 2
	add_child(layer)
	_ui.theme = UiTheme.get_theme()
	_ui.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_ui.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	layer.add_child(_ui)
	_shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_ui.add_child(_shade)
	_loading = Ui.label("LADEN …", "Title", HORIZONTAL_ALIGNMENT_CENTER)
	_loading.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_loading.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	_loading.visible = false
	_ui.add_child(_loading)
	_open_showroom()
	go("main")
	# Marker for the emulator smoke test (tools/ci/emulator_smoke.sh).
	print("RACE_BOOT_OK cars=%d tracks=%d renderer=%s" % [
		GameData.list_cars().size(), GameData.list_tracks().size(),
		RenderingServer.get_current_rendering_method()])


func _open_showroom() -> void:
	showroom = SHOWROOM.new()
	add_child(showroom)
	var car: Dictionary = Catalog.car(Profile.selected_car)
	showroom.show_car(car, Profile.color_of(car), Profile.look_of(car["id"]))
	_grade_showroom()


func _grade_showroom() -> void:
	MenuGraphics.apply(showroom, str(Profile.setting("quality")))
	showroom.set_detail(MenuGraphics.resolve(self, str(Profile.setting("quality"))))


## Opens a screen and remembers the current one for "back".
func go(name: String, params: Dictionary = {}) -> void:
	if not screen_name.is_empty() and screen_name not in ["results", "dialog"]:
		_history.append(screen_name)
	_show(name, params)


func back() -> void:
	if screen_name == "results":
		leave_results()
	elif screen_name == "dialog":
		(screen.params["then"] as Callable).call_deferred()
	elif not _history.is_empty():
		_show(_history.pop_back(), {})
	elif screen_name != "main":
		_show("main", {})
	else:
		Profile.save()
		get_tree().quit()


func _show(name: String, params: Dictionary) -> void:
	_close_screen()
	screen_name = name
	screen = SCREENS[name].new()
	screen.app = self
	screen.params = params
	screen.name = name
	# The own car first: a screen that shows another one (garage, dialogue)
	# does so while it is built, and that must stay.
	if showroom != null:
		var car: Dictionary = Catalog.car(Profile.selected_car)
		showroom.show_car(car, Profile.color_of(car), Profile.look_of(car["id"]))
	_ui.add_child(screen)
	if showroom != null:
		showroom.framing = clampf(screen.car_framing, -0.5, 0.5)
		# Screens without the car get a dimmed studio behind their panels.
		var dim: float = 0.0 if screen.car_framing < 1.0 else 0.82
		_shade.color = Color(0.015, 0.02, 0.035, dim)
		# A dialogue shows the speaker's car, above its text panel.
		showroom.lift = 0.14 if name == "dialog" else 0.0
		showroom.set_place(screen.backdrop)


func _close_screen() -> void:
	if screen != null:
		_ui.remove_child(screen)
		screen.queue_free()
		screen = null


func apply_settings() -> void:
	Sound.apply_volumes(Profile)
	if showroom != null:
		_grade_showroom()


## A race of the story: its dialogue cards first, then the race.
func start_story(event_id: String, car: Dictionary) -> void:
	var event: Dictionary = Campaign.find_event(event_id)
	var config: Dictionary = Campaign.request(event, str(Profile.setting("difficulty")))
	config["car_id"] = car["id"]
	config["color"] = "#" + Profile.color_of(car).to_html(false)
	var begin := func() -> void: start_race(config, "", event_id)
	_tell(event.get("intro", []), car["id"], begin)


func _tell(cards: Array, car_id: String, then: Callable) -> void:
	if cards.is_empty():
		then.call()
		return
	_show("dialog", {"cards": cards, "car_id": car_id, "then": then})


func start_race(config: Dictionary, event_id: String, story_id: String = "") -> void:
	if race != null or _loader != null:
		return
	_story_id = story_id
	_race_config = config.duplicate()
	_event_id = event_id
	_close_screen()
	screen_name = ""
	_loading.visible = true
	_ui.move_child(_loading, -1)
	_introduce(config)
	# Let the picture appear before the heavy work starts; it stays on the
	# screen while the race loads.
	print("RACE_LOADING ms=%d" % Time.get_ticks_msec())
	_loader = RaceLoader.new(config, Catalog.track(str(config.get("track_id", ""))), Graphics.quality)
	for i in INTRO_FRAMES:
		await get_tree().process_frame
	while not _loader.is_done():
		_loading.text = "%s\nLADEN  %d %%" % [_loading.text.get_slice("\n", 0), int(_loader.progress() * 100.0)]
		await get_tree().process_frame
	if not is_inside_tree():  # closed while loading
		_loader.cancel()
		_loader = null
		return
	if showroom != null:
		remove_child(showroom)
		showroom.queue_free()
		showroom = null
	race = (load("res://scenes/race/race.tscn") as PackedScene).instantiate()
	race.set("config", _race_config.duplicate())
	race.set("prepared_line", _loader.line)
	race.connect("finished", _on_race_finished)
	race.connect("restart_requested", restart_race)
	race.connect("quit_requested", _on_race_quit)
	add_child(race)
	_loader = null
	_loading.visible = false
	_shade.color = Color(0, 0, 0, 0)


## The car at the place of the track while the race loads.
func _introduce(config: Dictionary) -> void:
	var id: String = str(config.get("track_id", ""))
	_loading.text = "%s\nLADEN …" % str(Catalog.track(id).get("name", "")).to_upper()
	if showroom == null:
		_shade.color = Color(0.01, 0.012, 0.02, 1.0)
		return
	var car: Dictionary = Catalog.car(str(config.get("car_id", Profile.selected_car)))
	showroom.set_place(id)
	showroom.show_car(car, Color(str(config.get("color", Profile.color_of(car).to_html()))), Profile.look_of(car["id"]))
	showroom.framing = 0.0
	showroom.lift = 0.08
	showroom.settle()
	_shade.color = Color(0, 0, 0, 0)


## Drives on with the long race that was interrupted.
func resume_race() -> void:
	var saved: Dictionary = SavedRace.read()
	if saved.is_empty():
		_show("main", {})
		return
	var config: Dictionary = (saved["config"] as Dictionary).duplicate()
	config["resume"] = saved
	start_race(config, "")


func _close_race() -> void:
	get_tree().paused = false
	if race != null:
		remove_child(race)
		race.queue_free()
		race = null


func restart_race() -> void:
	_close_race()
	_race_config.erase("resume")
	start_race(_race_config, _event_id, _story_id)


func _on_race_finished(result: Dictionary) -> void:
	var event: Dictionary = {}
	var reward: Dictionary
	var story: Dictionary = {}
	if not _story_id.is_empty():
		event = Campaign.find_event(_story_id)
		story = Campaign.settle(Profile, _story_id, result)
		var medal: int = Career.medal_for(event, result)
		reward = {"medal": maxi(medal, 1) if story["passed"] else 0, "money": story["money"], "record": false}
	else:
		event = Career.find_event(_event_id) if not _event_id.is_empty() else {}
		reward = Career.settle(Profile, result, _event_id)
	_close_race()
	_open_showroom()
	_show("results", {"result": result, "reward": reward, "story": story,
			"event_targets": event.get("targets", [])})


func _on_race_quit() -> void:
	if race.call("is_long"):
		SavedRace.clear()
	_close_race()
	_open_showroom()
	_show(_race_menu(), {})


func _race_menu() -> String:
	if not _story_id.is_empty():
		return "campaign"
	return "career" if not _event_id.is_empty() else "quick_race"


func leave_results() -> void:
	var target: String = _race_menu()
	if target == "quick_race":
		target = "main"
	var back_to_menu := func() -> void:
		_show(target, {})
		_history.assign(["main"] if target != "main" else [])
	# The story goes on with its cards after a passed race.
	var passed: bool = screen.params.get("story", {}).get("passed", false)
	if passed:
		var event: Dictionary = Campaign.find_event(_story_id)
		_tell(event.get("outro", []), str(_race_config["car_id"]), back_to_menu)
	else:
		back_to_menu.call()


func _unhandled_input(event: InputEvent) -> void:
	if race == null and event.is_action_pressed("ui_cancel"):
		back()


func _exit_tree() -> void:
	if _loader != null:
		_loader.cancel()


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_GO_BACK_REQUEST and race == null and screen != null:
		back()
	elif what == NOTIFICATION_WM_CLOSE_REQUEST:
		Profile.save()
