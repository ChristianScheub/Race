class_name Hud
extends CanvasLayer
## In-race display: information at the top, the lower corners stay free for
## the thumbs, the middle stays free for the road.

signal restart_pressed
signal quit_pressed

var race: Node

var _view: View
var _pause: Control
var _pause_button: Button
var _holder: Control
var _since_layout: float = 0.0


static func format_time(seconds: float) -> String:
	var hundredths: int = int(round(maxf(seconds, 0.0) * 100.0))
	return "%d:%02d,%02d" % [hundredths / 6000, (hundredths / 100) % 60, hundredths % 100]


func _ready() -> void:
	layer = 6
	process_mode = Node.PROCESS_MODE_ALWAYS
	var holder := Control.new()
	_holder = holder
	holder.theme = UiTheme.get_theme()
	holder.mouse_filter = Control.MOUSE_FILTER_IGNORE
	holder.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(holder)
	_view = View.new()
	_view.race = race
	_view.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_view.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	holder.add_child(_view)
	_pause_button = Ui.button("", pause, "", Vector2(96, 96))
	_pause_button.name = "PauseButton"
	for state: String in ["normal", "hover", "pressed", "focus"]:
		_pause_button.add_theme_stylebox_override(state, StyleBoxEmpty.new())
	_pause_button.draw.connect(func() -> void:
		for x: float in [12.0, 27.0]:
			_pause_button.draw_rect(Rect2(x + 2.0, 12.0, 8, 34), Color(0, 0, 0, 0.55))
			_pause_button.draw_rect(Rect2(x, 10.0, 8, 34), UiTheme.INK))
	holder.add_child(_pause_button)
	_pause = _build_pause()
	_pause.visible = false
	holder.add_child(_pause)
	holder.resized.connect(_layout.bind(holder))
	_layout.call_deferred(holder)


func _layout(holder: Control) -> void:
	var area: Rect2 = SafeArea.rect(holder).grow(-24.0)
	_view.area = area
	_pause_button.position = area.position


func _build_pause() -> Control:
	var shade := ColorRect.new()
	shade.color = Color(0.01, 0.015, 0.03, 0.78)
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var centre := CenterContainer.new()
	centre.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	shade.add_child(centre)
	var box: VBoxContainer = Ui.column(24)
	box.add_child(Ui.label("PAUSE", "Title", HORIZONTAL_ALIGNMENT_CENTER))
	box.add_child(Ui.button("WEITER", resume, "Primary", Vector2(440, 112)))
	box.add_child(Ui.button("NEUSTART", func() -> void:
		resume()
		restart_pressed.emit(), "", Vector2(440, 104)))
	box.add_child(Ui.button("AUF DIE STRASSE ZURÜCK", func() -> void:
		resume()
		race.call("reset_player"), "", Vector2(440, 104)))
	box.add_child(Ui.button("RENNEN BEENDEN", func() -> void:
		resume()
		quit_pressed.emit(), "", Vector2(440, 104)))
	centre.add_child(box)
	return shade


func pause() -> void:
	_pause.visible = true
	_pause_button.visible = false
	get_tree().paused = true


func resume() -> void:
	_pause.visible = false
	_pause_button.visible = true
	get_tree().paused = false


func is_paused() -> bool:
	return _pause.visible


## A short message below the nitro bar.
func announce(text: String, seconds: float = 2.2) -> void:
	_view.message = text
	_view.message_left = seconds


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause") or event.is_action_pressed("ui_cancel"):
		if is_paused():
			resume()
		else:
			pause()
		get_viewport().set_input_as_handled()


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_GO_BACK_REQUEST:
		if is_paused():
			resume()
		else:
			pause()
	elif what == NOTIFICATION_APPLICATION_PAUSED and _pause != null:
		pause()


func _process(delta: float) -> void:
	# A phone turned over keeps its size but moves the cut-out to the other side.
	_since_layout += delta
	if _since_layout >= 0.5:
		_since_layout = 0.0
		_layout(_holder)
	if not is_paused():
		_view.message_left -= delta
		_view.clock += delta
		_view.queue_redraw()


class View extends Control:
	var race: Node
	var area := Rect2(24, 24, 1232, 672)
	var message: String = ""
	var message_left: float = 0.0
	var clock: float = 0.0
	var _digits: Font = UiTheme.tabular(UiTheme.FONT_TITLE)
	var _outline: PackedVector2Array
	var _outline_area: Rect2

	func _text(at: Vector2, text: String, size_px: int, color: Color = UiTheme.INK,
			align: int = HORIZONTAL_ALIGNMENT_LEFT, width: float = -1.0, font: Font = null) -> void:
		var used: Font = _digits if font == null else font
		draw_string_outline(used, at, text, align, width, size_px, maxi(8, size_px / 6), Color(0, 0, 0, 0.28))
		draw_string_outline(used, at, text, align, width, size_px, maxi(3, size_px / 16), Color(0, 0, 0, 0.45))
		draw_string(used, at + Vector2(1.5, 2.0), text, align, width, size_px, Color(0, 0, 0, 0.55))
		draw_string(used, at, text, align, width, size_px, color)

	func _draw() -> void:
		if race == null or race.get("player") == null:
			return
		var rules: RaceRules = race.get("rules")
		var player: Racer = race.get("player")
		var mid: float = area.get_center().x
		_draw_left(rules, player)
		_draw_right(rules, player)
		_draw_nitro(player, mid)
		_draw_extras(rules, player, mid)
		_draw_minimap(rules, player)
		var countdown: float = race.get("countdown")
		# During the countdown the number has the middle of the screen to itself.
		if countdown <= 0.0:
			_draw_tags(rules, player)
		if countdown > -0.8:
			var text: String = str(int(ceilf(countdown))) if countdown > 0.0 else "LOS!"
			_text(Vector2(mid - 300.0, size.y * 0.42), text, 176, UiTheme.INK if countdown > 0.0 else UiTheme.ACCENT,
					HORIZONTAL_ALIGNMENT_CENTER, 600.0)
		if message_left > 0.0:
			_text(Vector2(mid - 400.0, area.position.y + 128.0), message, 44, UiTheme.GOLD,
					HORIZONTAL_ALIGNMENT_CENTER, 800.0)
		if race.get("wrong_way") and fmod(clock, 0.8) < 0.55:
			_text(Vector2(mid - 400.0, area.position.y + 184.0), "⟲ FALSCHE RICHTUNG", 44, UiTheme.ACCENT,
					HORIZONTAL_ALIGNMENT_CENTER, 800.0)

	func _draw_left(rules: RaceRules, player: Racer) -> void:
		var x: float = area.position.x + 76.0
		var y: float = area.position.y
		if rules.racers.size() > 1:
			var place: String = str(rules.place_of(player))
			_text(Vector2(x, y + 46.0), place, 56)
			var w: float = _digits.get_string_size(place, HORIZONTAL_ALIGNMENT_LEFT, -1, 56).x
			_text(Vector2(x + w + 3.0, y + 46.0), "/%d" % rules.racers.size(), 28, UiTheme.INK)
			x += 100.0
		var title: String = "FORTSCHRITT"
		var value: String
		if rules.mode == "elimination":
			title = "IM RENNEN"
			value = "%d" % rules.remaining()
		elif not rules.path.closed:
			value = "%d %%" % int(clampf(player.progress / rules.finish_distance, 0.0, 1.0) * 100.0)
		else:
			title = "RUNDE"
			value = "%d/%d" % [mini(player.lap, rules.laps), rules.laps]
		_text(Vector2(x, y + 16.0), title, 18, UiTheme.INK, HORIZONTAL_ALIGNMENT_LEFT, -1.0, UiTheme.FONT_HEAD)
		_text(Vector2(x, y + 48.0), value, 34)

	func _draw_right(rules: RaceRules, player: Racer) -> void:
		var right: float = area.end.x
		var y: float = area.position.y
		_text(Vector2(right - 250.0, y + 28.0), Hud.format_time(rules.time), 32, UiTheme.INK,
				HORIZONTAL_ALIGNMENT_RIGHT, 250.0)
		var speed: int = int(absf(float(player.vehicle.get("speed_kmh"))))
		_text(Vector2(right - 250.0, y + 88.0), str(speed), 60, UiTheme.INK, HORIZONTAL_ALIGNMENT_RIGHT, 194.0)
		_text(Vector2(right - 48.0, y + 88.0), "km/h", 20, UiTheme.INK, HORIZONTAL_ALIGNMENT_LEFT, -1.0, UiTheme.FONT_HEAD)
		if player.best_lap > 0.0 and rules.path.closed:
			_text(Vector2(right - 250.0, y + 116.0), "BESTE " + Hud.format_time(player.best_lap), 18, UiTheme.INK,
					HORIZONTAL_ALIGNMENT_RIGHT, 250.0)

	## A narrow strip at the very top: the view ahead stays free. (The nitro
	## button carries the same charge as a ring.)
	func _draw_nitro(player: Racer, mid: float) -> void:
		var charge: float = clampf(float(player.vehicle.get("nitro_charge")), 0.0, 1.0)
		var width: float = minf(size.x * 0.18, 240.0)
		var ready: bool = charge >= 0.99
		# A full tank is told by size, pulse and a bolt, not by colour alone.
		var rect := Rect2(mid - width * 0.5, area.position.y - 10.0, width, 18.0 if ready else 10.0)
		var color: Color = Color("#35d3ff")
		if ready:
			color = color.lerp(Color.WHITE, 0.5 + 0.5 * sin(clock * 7.0))
		# Ten slanted cells: the fill is readable by shape, not only by colour.
		var cell: float = width / 10.0
		for i in 10:
			var fill: float = clampf(charge * 10.0 - i, 0.0, 1.0)
			var x: float = rect.position.x + cell * i
			var outline := PackedVector2Array([Vector2(x + 4, rect.position.y), Vector2(x + cell + 1, rect.position.y),
					Vector2(x + cell - 3, rect.end.y), Vector2(x, rect.end.y)])
			draw_colored_polygon(outline, Color(0, 0, 0, 0.3))
			if fill > 0.05:
				var w: float = (cell - 3.0) * fill
				draw_colored_polygon(PackedVector2Array([Vector2(x + 4, rect.position.y),
						Vector2(x + 4 + w, rect.position.y), Vector2(x + w, rect.end.y), Vector2(x, rect.end.y)]), color)
		if ready:
			var size_px: int = 26 + roundi(2.0 * sin(clock * 7.0))
			_text(Vector2(mid - 200.0, rect.end.y + 30.0), "NITRO BEREIT", size_px, color, HORIZONTAL_ALIGNMENT_CENTER,
					400.0, UiTheme.FONT_HEAD)
			var half: float = UiTheme.FONT_HEAD.get_string_size("NITRO BEREIT", HORIZONTAL_ALIGNMENT_LEFT, -1, size_px).x * 0.5
			for side: float in [-1.0, 1.0]:
				_draw_bolt(Vector2(mid + side * (half + 20.0), rect.end.y + 20.0), color)

	func _draw_bolt(at: Vector2, color: Color) -> void:
		var shape := PackedVector2Array([at + Vector2(3, -14), at + Vector2(-8, 2), at + Vector2(-1, 2),
				at + Vector2(-4, 14), at + Vector2(8, -3), at + Vector2(1, -3)])
		var rim: PackedVector2Array = shape.duplicate()
		rim.append(shape[0])
		draw_polyline(rim, Color(0, 0, 0, 0.6), 5.0, true)
		draw_colored_polygon(shape, color)

	func _draw_extras(rules: RaceRules, player: Racer, mid: float) -> void:
		var y: float = area.position.y + 72.0
		var drift: DriftScorer = race.get("drift")
		if drift != null:
			_text(Vector2(mid - 300.0, y), "%d PUNKTE" % drift.total, 44, UiTheme.INK,
					HORIZONTAL_ALIGNMENT_CENTER, 600.0)
			if drift.pending() > 0:
				_text(Vector2(mid - 300.0, y + 108.0), "DRIFT +%d  ×%d" % [drift.pending(), drift.multiplier], 40,
						UiTheme.ACCENT, HORIZONTAL_ALIGNMENT_CENTER, 600.0)
		elif rules.mode == "elimination" and player.active():
			var urgent: bool = rules.place_of(player) == rules.remaining()
			var text: String = "%s  %d s" % ["⚠ DU FLIEGST IN" if urgent else "NÄCHSTER FLIEGT IN",
					int(ceilf(rules.elimination_left))]
			_text(Vector2(mid - 300.0, y), text, 40, UiTheme.ACCENT if urgent else UiTheme.INK,
					HORIZONTAL_ALIGNMENT_CENTER, 600.0)
		elif rules.mode == "time_trial":
			if race.get("ghost") != null:
				var delta: float = race.get("ghost_delta")
				_text(Vector2(mid - 300.0, y), "GEIST %s%.2f s" % ["▲ +" if delta > 0.0 else "▼ −", absf(delta)], 40,
						UiTheme.ACCENT if delta > 0.0 else UiTheme.GOOD, HORIZONTAL_ALIGNMENT_CENTER, 600.0)
			else:
				var targets: Array = race.get("time_targets")
				if not targets.is_empty():
					_text(Vector2(mid - 300.0, y), "GOLD " + Hud.format_time(targets[0]), 32, UiTheme.GOLD,
							HORIZONTAL_ALIGNMENT_CENTER, 600.0)

	func _draw_minimap(rules: RaceRules, player: Racer) -> void:
		var box := Rect2(area.position.x, area.position.y + 72.0, 148.0, 136.0)
		if _outline.is_empty() or _outline_area != box:
			_outline = TrackOutline.fit((race.get("track") as Dictionary)["centerline"], box.grow(-10.0))
			_outline_area = box
		var line: PackedVector2Array = _outline.duplicate()
		if rules.path.closed:
			line.append(line[0])
		draw_polyline(line, Color(0, 0, 0, 0.45), 7.0, true)
		draw_polyline(line, Color(1, 1, 1, 0.75), 3.0, true)
		_draw_flag(_outline[_finish_index(rules)])
		var low: Vector2 = _outline[0]
		for racer: Racer in rules.racers:
			if racer.eliminated > 0:
				continue
			var i: int = clampi(racer.index, 0, _outline.size() - 1)
			low = _outline[i]
			if racer != player:
				# Squares, the own car is an arrow head.
				draw_rect(Rect2(low - Vector2(9.0, 9.0), Vector2(18.0, 18.0)), Color(0.0, 0.0, 0.0, 0.85))
				draw_rect(Rect2(low - Vector2(7.0, 7.0), Vector2(14.0, 14.0)), Color("#35d3ff"))
		# The own car is an arrow head, not just another colour.
		var here: Vector2 = _outline[clampi(player.index, 0, _outline.size() - 1)]
		var next: Vector2 = _outline[rules.path.wrap_index(player.index + 3)]
		var ahead: Vector2 = (next - here).normalized()
		var side: Vector2 = ahead.orthogonal()
		draw_colored_polygon(PackedVector2Array([here + ahead * 13.0, here - ahead * 8.0 + side * 9.0,
				here - ahead * 8.0 - side * 9.0]), UiTheme.ACCENT)

	## The finish: the start line of a circuit, the far end of a sprint.
	func _finish_index(rules: RaceRules) -> int:
		var checkpoints: Array = (race.get("track") as Dictionary)["checkpoints"]
		var index: int = int(checkpoints[0] if rules.path.closed else checkpoints[checkpoints.size() - 1])
		return clampi(index, 0, _outline.size() - 1)

	## A chequered flag on a pole: told from the cars by shape, not by colour.
	func _draw_flag(at: Vector2) -> void:
		var top: Vector2 = at + Vector2(0.0, -26.0)
		draw_line(at, top, Color(0, 0, 0, 0.7), 5.0, true)
		draw_line(at, top, Color.WHITE, 2.0, true)
		draw_rect(Rect2(top - Vector2(0.0, 2.0), Vector2(28.0, 18.0)), Color(0, 0, 0, 0.85))
		for row in 2:
			for column in 3:
				var cell := Rect2(top + Vector2(2.0 + 8.0 * column, 7.0 * row), Vector2(8.0, 7.0))
				draw_rect(cell, Color.WHITE if (row + column) % 2 == 0 else Color(0.05, 0.05, 0.05))

	## Place numbers above opponents in sight.
	func _draw_tags(rules: RaceRules, player: Racer) -> void:
		var camera: Camera3D = get_viewport().get_camera_3d()
		if camera == null or rules.racers.size() < 2:
			return
		var order: Array[Racer] = rules.standings()
		# Nearest first; a sign that would cover another one is left out.
		var near: Array[Racer] = rules.racers.duplicate()
		near.sort_custom(func(a: Racer, b: Racer) -> bool:
			return camera.global_position.distance_squared_to(a.vehicle.global_position) \
					< camera.global_position.distance_squared_to(b.vehicle.global_position))
		var taken: Array[Rect2] = []
		for racer: Racer in near:
			if racer == player or racer.eliminated > 0:
				continue
			var at: Vector3 = racer.vehicle.global_position + Vector3.UP * 1.9
			var distance: float = camera.global_position.distance_to(at)
			if distance > 90.0 or camera.is_position_behind(at):
				continue
			var screen: Vector2 = camera.unproject_position(at) * size / get_viewport().get_visible_rect().size
			if screen.y < area.position.y + 110.0 or not area.has_point(screen):
				continue
			var text: String = "%d  %s" % [order.find(racer) + 1, racer.name]
			var width: float = UiTheme.FONT_HEAD.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, 24).x + 24.0
			var sign_rect := Rect2(screen.x - width * 0.5, screen.y - 34.0, width, 34.0)
			if taken.any(func(other: Rect2) -> bool: return other.intersects(sign_rect.grow(14.0))):
				continue
			taken.append(sign_rect)
			# Names stand over bright road and sky: a second, wider shadow.
			draw_string_outline(UiTheme.FONT_HEAD, Vector2(screen.x - width * 0.5, screen.y - 9.0), text,
					HORIZONTAL_ALIGNMENT_CENTER, width, 24, 10, Color(0, 0, 0, 0.4))
			_text(Vector2(screen.x - width * 0.5, screen.y - 9.0), text, 24, UiTheme.INK,
					HORIZONTAL_ALIGNMENT_CENTER, width, UiTheme.FONT_HEAD)
