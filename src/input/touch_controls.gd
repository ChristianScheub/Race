class_name TouchControls
extends CanvasLayer
## Large multi-touch buttons: steering bottom left, throttle, brake, drift and
## nitro bottom right. Fingers may slide from one button to the next
## (UX bar C1-C3, D2). Sizes are in the 1280x720 base resolution.

const MARGIN: float = 28.0
const GAP: float = 20.0
const SIZE: float = 168.0
## Touches slightly outside the drawn circle still count.
const HIT_GROW: float = 14.0
## The drawn circle at rest, as a share of the area that takes touches; the
## handbrake is the quietest.
const DRAWN: float = 0.86
const DRAWN_DRIFT: float = 0.76
const FONT := preload("res://src/ui/fonts/BarlowCondensed-Bold.ttf")
const PANEL := Color(0.035, 0.045, 0.07, 0.42)
const ACCENT := Color("#f0600f")
const NITRO_COLOR := Color("#22b8ff")
const WORDS: Dictionary = {"throttle": "GAS", "brake": "BREMSE", "nitro": "NITRO"}

var show_steering: bool = true:
	set(value):
		show_steering = value
		_layout()
var show_throttle: bool = true:
	set(value):
		show_throttle = value
		_layout()
var button_scale: float = 1.0:
	set(value):
		button_scale = clampf(value, 0.75, 1.4)
		_layout()
## Extra distance from the screen edges (x) and from the bottom (y).
var inset := Vector2.ZERO:
	set(value):
		inset = value.clamp(Vector2.ZERO, Vector2(120.0, 120.0))
		_layout()
var mirrored: bool = false:
	set(value):
		mirrored = value
		_layout()
## Fills the ring of the nitro button.
var nitro_charge: float = 1.0:
	set(value):
		if absf(value - nitro_charge) > 0.004:
			nitro_charge = value
			_canvas.queue_redraw()
var modulate := Color.WHITE:
	set(value):
		modulate = value
		_canvas.modulate = value

var _canvas := Control.new()
## name -> centre and radius
var _buttons: Dictionary = {}
## finger index -> button name
var _fingers: Dictionary = {}
var _reported: bool = false
## The safe area of the last layout, and the time since it was last compared.
var _laid_out_area := Rect2()
var _since_check: float = 0.0


func _init() -> void:
	layer = 5
	_canvas.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_canvas.set_anchors_preset(Control.PRESET_FULL_RECT)
	_canvas.draw.connect(_draw_buttons)
	add_child(_canvas)


func _ready() -> void:
	get_viewport().size_changed.connect(_layout)
	_layout()


func _process(delta: float) -> void:
	# A phone turned over keeps its size but moves the cut-out to the other side.
	_since_check += delta
	if _since_check < 0.5:
		return
	_since_check = 0.0
	if _safe_area(get_viewport().get_visible_rect().size) != _laid_out_area:
		# A button that moved away from a finger must not stay pressed.
		_fingers.clear()
		_layout()


func is_down(button: String) -> bool:
	return _fingers.values().has(button)


## Button under a point in viewport coordinates, or "".
func button_at(point: Vector2) -> String:
	var best: String = ""
	var best_distance: float = INF
	for id: String in _buttons:
		var spot: Vector3 = _buttons[id]
		var distance: float = point.distance_to(Vector2(spot.x, spot.y))
		if distance <= spot.z + HIT_GROW and distance < best_distance:
			best = id
			best_distance = distance
	return best


func button_rects() -> Dictionary:
	var rects: Dictionary = {}
	for id: String in _buttons:
		var spot: Vector3 = _buttons[id]
		rects[id] = Rect2(spot.x - spot.z, spot.y - spot.z, spot.z * 2.0, spot.z * 2.0)
	return rects


func _input(event: InputEvent) -> void:
	if not visible:
		if not _fingers.is_empty():
			_fingers.clear()
		return
	if event is InputEventScreenTouch:
		var touch := event as InputEventScreenTouch
		if touch.pressed:
			_move_finger(touch.index, touch.position)
		elif _fingers.erase(touch.index):
			_canvas.queue_redraw()
	elif event is InputEventScreenDrag:
		var drag := event as InputEventScreenDrag
		_move_finger(drag.index, drag.position)


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT or what == NOTIFICATION_APPLICATION_PAUSED:
		_fingers.clear()
		_canvas.queue_redraw()


func _move_finger(index: int, position: Vector2) -> void:
	var button: String = button_at(position)
	if _fingers.get(index, "") == button:
		return
	_fingers[index] = button
	if button != "" and not _reported:
		_reported = true
		# Marker for the emulator smoke test (tools/ci/emulator_smoke.sh).
		print("RACE_TOUCH_OK button=%s" % button)
	_canvas.queue_redraw()


func _safe_area(view: Vector2) -> Rect2:
	var window: Vector2 = Vector2(DisplayServer.window_get_size())
	var safe: Rect2 = Rect2(DisplayServer.get_display_safe_area())
	var full := Rect2(Vector2.ZERO, view)
	if not OS.has_feature("mobile") or window.x <= 0.0 or safe.size.x <= 0.0:
		return full
	var factor: Vector2 = view / window
	return Rect2(safe.position * factor, safe.size * factor).intersection(full)


func _layout() -> void:
	if not is_inside_tree():
		return
	_laid_out_area = _safe_area(get_viewport().get_visible_rect().size)
	var area: Rect2 = _laid_out_area.grow(-MARGIN)
	var size: float = SIZE * button_scale
	var r: float = size * 0.5
	area = area.grow_individual(-inset.x, 0.0, -inset.x, -inset.y)
	var bottom: float = area.end.y - r
	_buttons.clear()
	if show_steering:
		_buttons["left"] = Vector3(area.position.x + r, bottom, r)
		_buttons["right"] = Vector3(area.position.x + r + size + GAP, bottom, r)
	var right: float = area.end.x - r
	if show_throttle:
		_buttons["throttle"] = Vector3(right, bottom, r)
		_buttons["brake"] = Vector3(right - size - GAP, bottom, r)
		_buttons["nitro"] = Vector3(right, bottom - size - GAP, r)
		_buttons["drift"] = Vector3(right - size - GAP, bottom - size - GAP, r * 0.74)
	else:
		_buttons["brake"] = Vector3(right - size - GAP, bottom, r)
		_buttons["nitro"] = Vector3(right, bottom, r)
		_buttons["drift"] = Vector3(right, bottom - size - GAP, r * 0.72)
	if mirrored:
		# Pedals to the left, steering to the right; "left" stays left of "right".
		var centre: float = area.get_center().x
		for id: String in _buttons:
			var spot: Vector3 = _buttons[id]
			spot.x = 2.0 * centre - spot.x
			_buttons[id] = spot
		if show_steering:
			var swap: Vector3 = _buttons["left"]
			_buttons["left"] = _buttons["right"]
			_buttons["right"] = swap
	_canvas.queue_redraw()


func _draw_buttons() -> void:
	for id: String in _buttons:
		var spot: Vector3 = _buttons[id]
		var centre := Vector2(spot.x, spot.y)
		var down: bool = is_down(id)
		var accent: Color = NITRO_COLOR if id == "nitro" else ACCENT
		# Smaller than the area it answers to, so that less of the road is covered.
		var radius: float = spot.z * (DRAWN_DRIFT if id == "drift" else DRAWN)
		if down:
			radius *= 0.95
		# Faint at rest; solid accent while pressed.
		_canvas.draw_circle(centre, radius, accent if down else PANEL, true, -1.0, true)
		_canvas.draw_circle(centre, radius - 1.5,
				Color(1, 1, 1, 0.9) if down else Color(accent, 0.55), false, 2.0, true)
		var word: String = WORDS.get(id, "")
		var icon_at: Vector2 = centre - Vector2(0.0, radius * 0.14) if word != "" else centre
		_draw_icon(id, icon_at, radius * 0.34)
		if word != "":
			var size: int = int(radius * 0.3)
			_canvas.draw_string(FONT, centre + Vector2(-radius, radius * 0.62), word,
					HORIZONTAL_ALIGNMENT_CENTER, radius * 2.0, size, Color(1, 1, 1, 0.85))
		if id == "nitro":
			var colour := NITRO_COLOR if nitro_charge >= 0.25 else Color(0.55, 0.6, 0.65)
			_canvas.draw_arc(centre, radius - 8.0, -PI * 0.5, -PI * 0.5 + TAU * nitro_charge,
					64, Color.WHITE if down else colour, 7.0, true)


func _draw_icon(id: String, c: Vector2, s: float) -> void:
	var white := Color.WHITE
	match id:
		"left", "right":
			var d: float = -1.0 if id == "left" else 1.0
			_canvas.draw_colored_polygon(PackedVector2Array([c + Vector2(-0.75 * d, -1.05) * s,
					c + Vector2(0.95 * d, 0.0) * s, c + Vector2(-0.75 * d, 1.05) * s,
					c + Vector2(-0.35 * d, 0.0) * s]), white)
		"throttle", "brake":
			# A pedal: the throttle tall and narrow, the brake wide.
			var half := Vector2(0.55, 1.0) if id == "throttle" else Vector2(0.95, 0.7)
			var pedal := StyleBoxFlat.new()
			pedal.bg_color = white
			pedal.set_corner_radius_all(int(s * 0.3))
			_canvas.draw_style_box(pedal, Rect2(c - half * s, half * 2.0 * s))
			for i in 3:
				var y: float = (i - 1) * half.y * 0.5 * s
				_canvas.draw_line(c + Vector2(-half.x * 0.65 * s, y), c + Vector2(half.x * 0.65 * s, y),
						Color(0.1, 0.11, 0.13), s * 0.14, true)
		"nitro":
			_canvas.draw_colored_polygon(PackedVector2Array([c + Vector2(0.15, -1.0) * s,
					c + Vector2(-0.6, 0.12) * s, c + Vector2(-0.05, 0.12) * s,
					c + Vector2(-0.2, 1.0) * s, c + Vector2(0.6, -0.18) * s,
					c + Vector2(0.05, -0.18) * s]), white)
		"drift":
			# The handbrake warning lamp: (P) between brackets.
			_canvas.draw_circle(c, s * 0.75, white, false, s * 0.17, true)
			_canvas.draw_string(FONT, c + Vector2(-s, s * 0.45), "P", HORIZONTAL_ALIGNMENT_CENTER,
					s * 2.0, int(s * 1.3), white)
			for side: float in [-1.0, 1.0]:
				_canvas.draw_arc(c, s * 1.15, PI * (0.5 - 0.5 * side) - PI * 0.22,
						PI * (0.5 - 0.5 * side) + PI * 0.22, 12, white, s * 0.17, true)
