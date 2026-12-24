extends Node
## The whole game: the menu screens over the studio, and the running race.

const SCREENS: Dictionary = {
	"main": preload("res://src/ui/screens/main_menu.gd"),
	"quick_race": preload("res://src/ui/screens/quick_race.gd"),
	"career": preload("res://src/ui/screens/career.gd"),
	"garage": preload("res://src/ui/screens/garage.gd"),
	"settings": preload("res://src/ui/screens/settings.gd"),
	"credits": preload("res://src/ui/screens/credits.gd"),
	"results": preload("res://src/ui/screens/results.gd"),
}
const SHOWROOM: GDScript = preload("res://src/ui/studio/showroom.gd")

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
	showroom.show_car(car, Profile.color_of(car))
	MenuGraphics.apply(showroom, str(Profile.setting("quality")))


## Opens a screen and remembers the current one for "back".
func go(name: String, params: Dictionary = {}) -> void:
	if not screen_name.is_empty() and screen_name != "results":
		_history.append(screen_name)
	_show(name, params)


func back() -> void:
	if screen_name == "results":
		leave_results()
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
	_ui.add_child(screen)
	if showroom != null:
		showroom.framing = clampf(screen.car_framing, -0.5, 0.5)
		# Screens without the car get a dimmed studio behind their panels.
		var dim: float = 0.0 if screen.car_framing < 1.0 else 0.82
		_shade.color = Color(0.015, 0.02, 0.035, dim)
		var car: Dictionary = Catalog.car(Profile.selected_car)
		showroom.show_car(car, Profile.color_of(car))


func _close_screen() -> void:
	if screen != null:
		_ui.remove_child(screen)
		screen.queue_free()
		screen = null


func apply_settings() -> void:
	Sound.apply_volumes(Profile)
	MenuGraphics.apply(self, str(Profile.setting("quality")))


func start_race(config: Dictionary, event_id: String) -> void:
	if race != null:
		return
	_race_config = config.duplicate()
	_event_id = event_id
	_close_screen()
	screen_name = ""
	_shade.color = Color(0.01, 0.012, 0.02, 1.0)
	_loading.visible = true
	_ui.move_child(_loading, -1)
	if showroom != null:
		remove_child(showroom)
		showroom.queue_free()
		showroom = null
	# Let the loading screen appear before the heavy work starts.
	await get_tree().process_frame
	await get_tree().process_frame
	print("RACE_LOADING ms=%d" % Time.get_ticks_msec())
	race = (load("res://scenes/race/race.tscn") as PackedScene).instantiate()
	race.set("config", _race_config.duplicate())
	race.connect("finished", _on_race_finished)
	race.connect("restart_requested", restart_race)
	race.connect("quit_requested", _on_race_quit)
	add_child(race)
	_loading.visible = false
	_shade.color = Color(0, 0, 0, 0)


func _close_race() -> void:
	get_tree().paused = false
	if race != null:
		remove_child(race)
		race.queue_free()
		race = null


func restart_race() -> void:
	_close_race()
	start_race(_race_config, _event_id)


func _on_race_finished(result: Dictionary) -> void:
	var event: Dictionary = Career.find_event(_event_id) if not _event_id.is_empty() else {}
	var reward: Dictionary = Career.settle(Profile, result, _event_id)
	_close_race()
	_open_showroom()
	_show("results", {"result": result, "reward": reward, "event_targets": event.get("targets", [])})


func _on_race_quit() -> void:
	_close_race()
	_open_showroom()
	_show("career" if not _event_id.is_empty() else "quick_race", {})


func leave_results() -> void:
	_show("career" if not _event_id.is_empty() else "main", {})
	_history.assign(["main"] if screen_name != "main" else [])


func _unhandled_input(event: InputEvent) -> void:
	if race == null and event.is_action_pressed("ui_cancel"):
		back()


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_GO_BACK_REQUEST and race == null and screen != null:
		back()
	elif what == NOTIFICATION_WM_CLOSE_REQUEST:
		Profile.save()
