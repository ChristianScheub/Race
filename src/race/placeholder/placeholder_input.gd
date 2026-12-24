extends CanvasLayer
## Stand-in for scenes/vehicle/player_input.tscn: keyboard, gamepad, tilt and
## multi-touch buttons in the lower corners.

var vehicle: Node3D
var scheme: String = "buttons"
var auto_throttle: bool = true
var steering_assist: float = 0.5
var tilt_sensitivity: float = 1.0
var controls_scale: float = 1.0
var controls_opacity: float = 0.8
var controls_mirrored: bool = false

var _pads: Control
var _line: TrackPath


class Pads extends Control:
	var held: Dictionary = {}  # finger -> button name
	var rects: Dictionary = {}
	var owner_input: CanvasLayer

	func layout() -> void:
		var area: Rect2 = SafeArea.rect(self).grow(-24.0)
		var s: float = 168.0 * owner_input.controls_scale
		var y: float = area.end.y - s
		var left: float = area.position.x
		var right: float = area.end.x - s
		var steer: Dictionary = {}
		if owner_input.scheme == "buttons":
			steer = {"steer_left": Rect2(left, y, s, s), "steer_right": Rect2(left + s + 24.0, y, s, s)}
		var pedals: Dictionary = {"brake": Rect2(right - s - 24.0, y, s, s),
			"nitro": Rect2(right, y - s - 24.0, s, s),
			"handbrake": Rect2(right - s - 24.0, y - s - 24.0, s, s)}
		if owner_input.auto_throttle:
			pedals["brake"] = Rect2(right, y, s, s)
			pedals["handbrake"] = Rect2(right - s - 24.0, y, s, s)
		else:
			pedals["accelerate"] = Rect2(right, y, s, s)
		rects = steer
		rects.merge(pedals)
		if owner_input.controls_mirrored:
			for key: String in rects:
				var r: Rect2 = rects[key]
				r.position.x = size.x - r.position.x - r.size.x
				rects[key] = r
		queue_redraw()

	func pressed(name: String) -> bool:
		return held.values().has(name)

	func _input(event: InputEvent) -> void:
		var finger: int = -1
		var at := Vector2.ZERO
		if event is InputEventScreenTouch:
			finger = event.index
			at = event.position
			if not event.pressed:
				held.erase(finger)
				queue_redraw()
				return
		elif event is InputEventScreenDrag:
			finger = event.index
			at = event.position
		else:
			return
		# Thumbs may slide from one button to the next.
		held.erase(finger)
		for key: String in rects:
			if (rects[key] as Rect2).grow(10.0).has_point(at):
				held[finger] = key
		queue_redraw()

	func _draw() -> void:
		for key: String in rects:
			var r: Rect2 = rects[key]
			var c: Vector2 = r.get_center()
			var on: bool = pressed(key)
			var alpha: float = owner_input.controls_opacity
			draw_circle(c, r.size.x * 0.5, Color(1.0, 0.42, 0.1, alpha) if on else Color(0.03, 0.04, 0.07, 0.55 * alpha), true, -1.0, true)
			draw_arc(c, r.size.x * 0.5 - 2.0, 0.0, TAU, 64, Color(1, 1, 1, 0.75 * alpha), 3.0, true)
			var u: float = r.size.x * 0.18
			var ink := Color(1, 1, 1, alpha)
			match key:
				"steer_left":
					draw_colored_polygon(PackedVector2Array([c + Vector2(-u, 0), c + Vector2(u * 0.8, -u), c + Vector2(u * 0.8, u)]), ink)
				"steer_right":
					draw_colored_polygon(PackedVector2Array([c + Vector2(u, 0), c + Vector2(-u * 0.8, u), c + Vector2(-u * 0.8, -u)]), ink)
				_:
					var font: Font = get_theme_default_font()
					var text: String = {"accelerate": "GAS", "brake": "BREMSE", "nitro": "NITRO", "handbrake": "DRIFT"}[key]
					draw_string(font, c + Vector2(-r.size.x * 0.5, 11.0), text, HORIZONTAL_ALIGNMENT_CENTER, r.size.x, 32, ink)


func _ready() -> void:
	layer = 4
	var pads := Pads.new()
	pads.owner_input = self
	pads.theme = UiTheme.get_theme()
	pads.mouse_filter = Control.MOUSE_FILTER_IGNORE
	pads.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(pads)
	pads.resized.connect(pads.layout)
	pads.layout.call_deferred()
	pads.visible = DisplayServer.is_touchscreen_available()
	_pads = pads


func set_track(centerline: PackedVector3Array) -> void:
	_line = TrackPath.new(centerline, centerline.size() > 2 and centerline[0].distance_to(centerline[centerline.size() - 1]) < 12.0)


func _physics_process(_delta: float) -> void:
	if vehicle == null:
		return
	var pads: Pads = _pads as Pads
	var steer: float = Input.get_axis("steer_left", "steer_right")
	if pads.pressed("steer_left"):
		steer -= 1.0
	if pads.pressed("steer_right"):
		steer += 1.0
	if scheme == "tilt":
		var gravity: Vector3 = Input.get_gravity()
		steer += clampf(gravity.x / 9.81 * 2.5 * tilt_sensitivity, -1.0, 1.0)
	var brake: float = maxf(Input.get_action_strength("brake"), 1.0 if pads.pressed("brake") else 0.0)
	var throttle: float = maxf(Input.get_action_strength("accelerate"), 1.0 if pads.pressed("accelerate") else 0.0)
	if auto_throttle and brake <= 0.0:
		throttle = 1.0
	if _line != null and steering_assist > 0.0 and _line.size() > 2:
		var at: Dictionary = _line.project(vehicle.global_position)
		var target: Vector3 = vehicle.global_transform.affine_inverse() * _line.sample(float(at["s"]) + 18.0)
		var help: float = clampf(atan2(target.x, -target.z) * 2.0, -1.0, 1.0)
		steer = lerpf(steer, help, steering_assist * (0.6 if absf(steer) > 0.1 else 0.35))
	vehicle.call("set_input", throttle, brake, clampf(steer, -1.0, 1.0),
			Input.is_action_pressed("handbrake") or pads.pressed("handbrake"),
			Input.is_action_pressed("nitro") or pads.pressed("nitro"))
