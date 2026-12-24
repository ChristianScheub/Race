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


func _init() -> void:
	layer = 5
	_canvas.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_canvas.set_anchors_preset(Control.PRESET_FULL_RECT)
	_canvas.draw.connect(_draw_buttons)
	add_child(_canvas)


func _ready() -> void:
	get_viewport().size_changed.connect(_layout)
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
	var area: Rect2 = _safe_area(get_viewport().get_visible_rect().size).grow(-MARGIN)
	var size: float = SIZE * button_scale
	var r: float = size * 0.5
	var bottom: float = area.end.y - r
	_buttons.clear()
	if show_steering:
		_buttons["left"] = Vector3(area.position.x + r, bottom, r)
		_buttons["right"] = Vector3(area.position.x + r + size + GAP, bottom, r)
	var right: float = area.end.x - r
	if show_throttle:
		_buttons["throttle"] = Vector3(right, bottom, r)
		_buttons["brake"] = Vector3(right - size - GAP, bottom, r)
		_buttons["nitro"] = Vector3(right, bottom - size - GAP, r * 0.86)
		_buttons["drift"] = Vector3(right - size - GAP, bottom - size - GAP, r * 0.72)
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
		var radius: float = spot.z
		var down: bool = is_down(id)
		var fill := Color(1, 1, 1, 0.34) if down else Color(0.02, 0.03, 0.05, 0.42)
		if down:
			radius *= 0.96
		_canvas.draw_circle(centre, radius, fill, true, -1.0, true)
		_canvas.draw_circle(centre, radius - 2.0, Color(1, 1, 1, 0.55), false, 3.0, true)
		_draw_icon(id, centre, radius * 0.42)
		if id == "nitro":
			var colour := Color("#35c8ff") if nitro_charge >= 0.25 else Color(0.6, 0.65, 0.7)
			_canvas.draw_arc(centre, radius - 9.0, -PI * 0.5, -PI * 0.5 + TAU * nitro_charge,
					64, colour, 10.0, true)


func _draw_icon(id: String, c: Vector2, s: float) -> void:
	var white := Color(1, 1, 1, 0.92)
	match id:
		"left", "right":
			var d: float = -1.0 if id == "left" else 1.0
			_canvas.draw_polyline(PackedVector2Array([c + Vector2(-0.35 * d, -0.8) * s,
					c + Vector2(0.45 * d, 0.0) * s, c + Vector2(-0.35 * d, 0.8) * s]), white, s * 0.28, true)
		"throttle":
			# Two chevrons pointing up.
			for offset: float in [-0.25, 0.45]:
				_canvas.draw_polyline(PackedVector2Array([c + Vector2(-0.7, offset + 0.3) * s,
						c + Vector2(0.0, offset - 0.4) * s, c + Vector2(0.7, offset + 0.3) * s]),
						white, s * 0.24, true)
		"brake":
			# A pedal with grooves.
			_canvas.draw_rect(Rect2(c + Vector2(-0.55, -0.75) * s, Vector2(1.1, 1.5) * s), white, false, s * 0.18)
			for y: float in [-0.3, 0.1, 0.5]:
				_canvas.draw_line(c + Vector2(-0.32, y) * s, c + Vector2(0.32, y) * s, white, s * 0.14, true)
		"nitro":
			_canvas.draw_colored_polygon(PackedVector2Array([c + Vector2(0.15, -0.9) * s,
					c + Vector2(-0.55, 0.12) * s, c + Vector2(-0.05, 0.12) * s,
					c + Vector2(-0.2, 0.9) * s, c + Vector2(0.55, -0.18) * s,
					c + Vector2(0.05, -0.18) * s]), white)
		"drift":
			# Two curved tyre marks.
			for x: float in [-0.35, 0.35]:
				_canvas.draw_arc(c + Vector2(x + 0.75, 0.0) * s, s, PI * 0.75, PI * 1.25, 16, white, s * 0.2, true)
