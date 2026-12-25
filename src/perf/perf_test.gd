class_name PerfTest
extends Node
## The performance test of the settings screen: the autopilot drives the alpine
## pass for a while, then one screen shows what the phone made of it, so that a
## single screenshot is enough.

signal closed

## Seconds after the start signal that are not counted (first effects, shaders).
const WARMUP_S: float = 1.0
const MEASURE_S: float = 20.0
const TRACK: String = "alpine_pass"
## A frame slower than this is felt as a stutter.
const STUTTER_MS: float = 50.0

var app: Node

var _layer := CanvasLayer.new()
var _status: Label
var _frame_ms := PackedFloat32Array()
var _since_go: float = -1.0
var _last_us: int = 0
var _draws: int = 0
var _draws_most: int = 0
var _triangles: int = 0
var _triangles_most: int = 0
var _cpu_ms: float = 0.0
var _gpu_ms: float = 0.0
var _script_ms: float = 0.0
var _physics_ms: float = 0.0
## Steps of the automatic relief seen during the test; negative is sharper.
var _relief_least: int = Graphics.MAX_RELIEF
var _relief_most: int = -Graphics.SHARP_STEPS
var _running: bool = false
## The race being measured, once it has been loaded.
var _race_id: int = 0


## What the measured frame times add up to. "low" is the mean of the slowest
## hundredth of the frames, as a rate.
static func summary(frame_ms: PackedFloat32Array) -> Dictionary:
	if frame_ms.is_empty():
		return {"fps": 0.0, "low": 0.0, "stutters": 0}
	var sorted: PackedFloat32Array = frame_ms.duplicate()
	sorted.sort()
	var total: float = 0.0
	var stutters: int = 0
	for value: float in sorted:
		total += value
		if value > STUTTER_MS:
			stutters += 1
	var worst: int = maxi(1, int(sorted.size() * 0.01))
	var slowest: float = 0.0
	for i in worst:
		slowest += sorted[sorted.size() - 1 - i]
	return {"fps": 1000.0 * sorted.size() / total, "low": 1000.0 * worst / slowest,
			"stutters": stutters}


## Puts a test on top of the app and starts it.
static func run_in(owner_app: Node) -> PerfTest:
	var test := PerfTest.new()
	test.app = owner_app
	owner_app.add_child(test)
	return test


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_layer.layer = 50
	add_child(_layer)
	_status = Ui.label("LEISTUNGSTEST", "Accent", HORIZONTAL_ALIGNMENT_CENTER)
	_status.theme = UiTheme.get_theme()
	_status.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP, Control.PRESET_MODE_MINSIZE, 120)
	_status.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_status.add_theme_constant_override("outline_size", 8)
	_status.add_theme_color_override("font_outline_color", Color.BLACK)
	_layer.add_child(_status)
	_start.call_deferred()


func _start() -> void:
	var car: Dictionary = Catalog.car(Profile.selected_car)
	app.call("start_race", {"track_id": TRACK, "car_id": car["id"], "mode": "sprint", "laps": 1,
			"opponents": 5, "difficulty": "medium", "autopilot": true,
			"color": "#" + Profile.color_of(car).to_html(false)}, "")
	_running = true


func _process(_delta: float) -> void:
	if not _running:
		return
	var race: Node = app.get("race")
	if race == null:
		# Still loading, or the player has left the race.
		if _race_id != 0:
			_finish(false)
		return
	if _race_id == 0:
		_race_id = race.get_instance_id()
	elif _race_id != race.get_instance_id():
		# Restarted by hand: that is no longer this test.
		_finish(false)
		return
	if get_tree().paused:
		_last_us = Time.get_ticks_usec()
		return
	if float(race.get("countdown")) > 0.0:
		return
	var now: int = Time.get_ticks_usec()
	var viewport: RID = get_viewport().get_viewport_rid()
	if _since_go < 0.0:
		_since_go = 0.0
		_last_us = now
		RenderingServer.viewport_set_measure_render_time(viewport, true)
		return
	var frame_ms: float = (now - _last_us) / 1000.0
	_last_us = now
	# By the clock: a slow phone must not stretch the test.
	_since_go += frame_ms / 1000.0
	if _since_go < WARMUP_S:
		return
	_frame_ms.append(frame_ms)
	var draws: int = RenderingServer.get_rendering_info(
			RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME)
	var triangles: int = RenderingServer.get_rendering_info(
			RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)
	_draws += draws
	_draws_most = maxi(_draws_most, draws)
	_triangles += triangles
	_triangles_most = maxi(_triangles_most, triangles)
	_cpu_ms += RenderingServer.viewport_get_measured_render_time_cpu(viewport) \
			+ RenderingServer.get_frame_setup_time_cpu()
	_gpu_ms += RenderingServer.viewport_get_measured_render_time_gpu(viewport)
	_script_ms += Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0
	_physics_ms += Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS) * 1000.0
	_relief_least = mini(_relief_least, Graphics.relief)
	_relief_most = maxi(_relief_most, Graphics.relief)
	_status.text = "LEISTUNGSTEST  %d s" % ceili(WARMUP_S + MEASURE_S - _since_go)
	if _since_go >= WARMUP_S + MEASURE_S:
		_finish(true)


## The report as lines of text.
func _report() -> PackedStringArray:
	var result: Dictionary = summary(_frame_ms)
	var frames: int = maxi(1, _frame_ms.size())
	var window: Vector2 = Vector2(DisplayServer.window_get_size())
	var scale: float = get_viewport().scaling_3d_scale
	return PackedStringArray([
		"%.0f fps im Mittel   ·   schlechtestes 1 %%: %.0f fps" % [result["fps"], result["low"]],
		"3D %d×%d (%d %% von %d×%d)" % [roundi(window.x * scale), roundi(window.y * scale),
				roundi(scale * 100.0), roundi(window.x), roundi(window.y)],
		"%s · Stufe %s · Automatik: %d gespart, %d schärfer" % [
				RenderingServer.get_current_rendering_method(),
				Graphics.QUALITY_NAMES[Graphics.quality], maxi(_relief_most, 0),
				maxi(-_relief_least, 0)],
		"Zeichenaufrufe laut Godot %d (höchstens %d)" % [roundi(float(_draws) / frames), _draws_most],
		"Dreiecke %d Tsd. (höchstens %d Tsd.)" % [roundi(_triangles / 1000.0 / frames),
				roundi(_triangles_most / 1000.0)],
		("je Bild: GPU %.1f ms · Renderer-CPU %.1f ms · Skripte %.1f ms · Physik %.1f ms" % [
				_gpu_ms / frames, _cpu_ms / frames, _script_ms / frames,
				_physics_ms / frames]).replace(".", ","),
		"Ruckler über %d ms: %d · Texturen %d MB · %s" % [roundi(STUTTER_MS), result["stutters"],
				RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TEXTURE_MEM_USED)
				/ 1000000, RenderingServer.get_video_adapter_name()],
	])


func _finish(complete: bool) -> void:
	_running = false
	RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), false)
	if not complete:
		close()
		return
	var lines: PackedStringArray = _report()
	print("RACE_PERF " + " | ".join(lines))
	app.call("_on_race_quit")
	app.call("_show", "settings", {})
	_status.visible = false
	_show_result(lines)


func _show_result(lines: PackedStringArray) -> void:
	var back := ColorRect.new()
	back.theme = UiTheme.get_theme()
	back.color = Color(0.015, 0.02, 0.035, 0.97)
	back.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_layer.add_child(back)
	var center := CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	back.add_child(center)
	var column: VBoxContainer = Ui.column(14)
	center.add_child(column)
	column.add_child(Ui.label("LEISTUNGSTEST", "Accent", HORIZONTAL_ALIGNMENT_CENTER))
	column.add_child(Ui.label(lines[0], "Title", HORIZONTAL_ALIGNMENT_CENTER))
	for i in range(1, lines.size()):
		column.add_child(Ui.label(lines[i], "", HORIZONTAL_ALIGNMENT_CENTER))
	column.add_child(Ui.label("Bitte diesen Bildschirm fotografieren.", "Muted",
			HORIZONTAL_ALIGNMENT_CENTER))
	var button: Button = Ui.button("Zurück", close, "", Vector2(320, 96))
	button.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	column.add_child(button)


func close() -> void:
	closed.emit()
	queue_free()


## Android's back button closes the result.
func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_GO_BACK_REQUEST and not _running:
		close()
