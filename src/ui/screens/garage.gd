extends Screen
## The car large in the studio; buy, paint and upgrade it.

const PAINTS: PackedStringArray = ["#c8102e", "#ff6a13", "#f2b705", "#15803d", "#0e7490", "#1d4ed8",
	"#6d28d9", "#e8e8ea", "#8a9099", "#111418"]
const PAINT_NAMES: PackedStringArray = ["Rot", "Orange", "Gelb", "Grün", "Petrol", "Blau",
	"Violett", "Weiß", "Silber", "Schwarz"]
const BARS: Array = [["speed", "Tempo"], ["accel", "Antritt"], ["handling", "Kurven"],
	["braking", "Bremsen"], ["nitro", "Nitro"]]

var _cars: Array[Dictionary] = []
var _index: int = 0
var _tab: String = "upgrades"
var _part: String = ""
var _side: VBoxContainer
var _name: Label
var _class: Label
var _action_box: VBoxContainer


class Bar extends Control:
	var now: float = 0.0
	var next: float = 0.0

	func _draw() -> void:
		var cell: float = size.x / 20.0
		for i in 20:
			var start: float = i / 20.0
			var color := Color(1, 1, 1, 0.16)
			if start < now - 0.001:
				color = UiTheme.INK
			elif start < next - 0.001:
				color = UiTheme.GOOD
			draw_rect(Rect2(i * cell, 4, cell - 3, size.y - 8), color)


func _init() -> void:
	title = "GARAGE"
	car_framing = -0.16


func _build() -> void:
	_cars = Catalog.cars()
	for i in _cars.size():
		if _cars[i]["id"] == Profile.selected_car:
			_index = i

	var swipe := Control.new()
	swipe.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	swipe.gui_input.connect(func(event: InputEvent) -> void:
		if event is InputEventMouseMotion and event.button_mask & MOUSE_BUTTON_MASK_LEFT:
			app.get("showroom").call("drag", event.relative.x))
	body.add_child(swipe)

	var header: VBoxContainer = Ui.column(0)
	_name = Ui.label("", "Title")
	_class = Ui.label("", "Muted")
	header.add_child(_name)
	header.add_child(_class)
	place(header, PRESET_TOP_LEFT)

	var arrows: HBoxContainer = Ui.row(16)
	var previous: Button = Ui.button("‹", _browse.bind(-1), "", Vector2(128, 104))
	previous.name = "previous"
	var following: Button = Ui.button("›", _browse.bind(1), "", Vector2(128, 104))
	following.name = "next"
	arrows.add_child(previous)
	arrows.add_child(following)
	place(arrows, PRESET_BOTTOM_LEFT)

	var panel := PanelContainer.new()
	panel.custom_minimum_size.x = 496
	_side = Ui.column(8)
	panel.add_child(_side)
	body.add_child(panel)
	panel.set_anchors_and_offsets_preset(PRESET_RIGHT_WIDE)
	panel.offset_left = -496
	_refresh()


func _car() -> Dictionary:
	return _cars[_index]


func _browse(step: int) -> void:
	_index = posmod(_index + step, _cars.size())
	_part = ""
	_refresh()


func _refresh() -> void:
	var car: Dictionary = _car()
	var id: String = car["id"]
	var owned: bool = Profile.owns(id)
	if owned and Profile.selected_car != id:
		Profile.select_car(id)
	app.get("showroom").call("show_car", car, Profile.color_of(car))
	_name.text = str(car["name"])
	_class.text = "Klasse %s · %s" % [car["class"], "Dein Auto" if owned else "🔒 Noch nicht gekauft"]
	for child: Node in _side.get_children():
		_side.remove_child(child)
		child.queue_free()

	var levels: Dictionary = Profile.upgrades_of(id)
	var current: Dictionary = Upgrades.apply(car, levels)
	var preview: Dictionary = current
	if not _part.is_empty() and Upgrades.level(levels, _part) < Upgrades.MAX_LEVEL:
		var more: Dictionary = levels.duplicate()
		more[_part] = Upgrades.level(levels, _part) + 1
		preview = Upgrades.apply(car, more)
	var now: Dictionary = Upgrades.ratings(current)
	var next: Dictionary = Upgrades.ratings(preview)
	for entry: Array in BARS:
		var row: HBoxContainer = Ui.row(12)
		var caption: Label = Ui.label(entry[1], "Muted")
		caption.custom_minimum_size.x = 112
		row.add_child(caption)
		var bar := Bar.new()
		bar.now = now[entry[0]]
		bar.next = next[entry[0]]
		bar.custom_minimum_size = Vector2(0, 24)
		bar.size_flags_horizontal = SIZE_EXPAND_FILL
		row.add_child(bar)
		var number: String = "%d" % roundi(next[entry[0]] * 100.0)
		if next[entry[0]] > now[entry[0]] + 0.001:
			number = "▲" + number
		var value: Label = Ui.label(number, "Muted", HORIZONTAL_ALIGNMENT_RIGHT)
		value.custom_minimum_size.x = 56
		row.add_child(value)
		_side.add_child(row)

	if owned:
		_side.add_child(Ui.chips(["upgrades", "paint"], ["Tuning", "Lack"], _tab, func(tab: Variant) -> void:
			_tab = tab
			_part = ""
			_refresh(), 220.0))
	_side.add_child(Ui.spacer())
	if not owned:
		var price: int = int(car["price"])
		var missing: int = price - Profile.money
		_side.add_child(Ui.label(Ui.money(price), "Title", HORIZONTAL_ALIGNMENT_CENTER))
		if missing > 0:
			_side.add_child(Ui.label("Dir fehlen %s. Fahre Rennen." % Ui.money(missing), "Muted",
					HORIZONTAL_ALIGNMENT_CENTER))
		var buy: Button = Ui.button("KAUFEN", func() -> void:
			if Profile.buy_car(car):
				_refresh(), "Primary", Vector2(440, 120))
		buy.name = "buy"
		buy.disabled = missing > 0
		_side.add_child(buy)
	elif _tab == "paint":
		_build_paint(car)
	else:
		_build_upgrades(car, levels)


func _build_paint(car: Dictionary) -> void:
	var grid := GridContainer.new()
	grid.columns = 4
	grid.add_theme_constant_override("h_separation", 16)
	grid.add_theme_constant_override("v_separation", 16)
	var chosen: Color = Profile.color_of(car)
	for i in PAINTS.size():
		var color := Color(PAINTS[i])
		var swatch: Button = Ui.button("", func() -> void:
			Profile.set_color(car["id"], color)
			app.get("showroom").call("paint", color)
			_refresh(), "Chip", Vector2(100, 96))
		swatch.name = "paint_%d" % i
		swatch.tooltip_text = PAINT_NAMES[i]
		var active: bool = chosen.is_equal_approx(color)
		swatch.draw.connect(func() -> void:
			var centre: Vector2 = swatch.size * 0.5
			swatch.draw_circle(centre, 32.0, color, true, -1.0, true)
			swatch.draw_arc(centre, 32.0, 0.0, TAU, 48, Color(1, 1, 1, 0.5), 2.0, true)
			if active:
				swatch.draw_arc(centre, 39.0, 0.0, TAU, 48, Color.WHITE, 4.0, true))
		grid.add_child(swatch)
	_side.add_child(grid)


func _build_upgrades(car: Dictionary, levels: Dictionary) -> void:
	var grid := GridContainer.new()
	grid.columns = 4
	grid.add_theme_constant_override("h_separation", 8)
	for part: String in Upgrades.PARTS:
		var level: int = Upgrades.level(levels, part)
		var tile: Button = Ui.button("%s\n%s" % [Upgrades.NAMES[part],
				"■".repeat(level) + "□".repeat(Upgrades.MAX_LEVEL - level)], func() -> void:
			_part = part
			_refresh(), "Card", Vector2(110, 96))
		tile.name = part
		tile.add_theme_font_size_override("font_size", 24)
		tile.toggle_mode = true
		tile.button_pressed = part == _part
		grid.add_child(tile)
	_side.add_child(grid)
	var text: String = "Teil antippen"
	var enabled: bool = false
	if not _part.is_empty():
		var level: int = Upgrades.level(levels, _part)
		if level >= Upgrades.MAX_LEVEL:
			text = "Voll ausgebaut"
		else:
			var price: int = Upgrades.price(car, _part, level)
			enabled = Profile.money >= price
			text = ("KAUFEN · %s" if enabled else "Zu teuer · %s") % Ui.money(price)
	var buy: Button = Ui.button(text, func() -> void:
		if Profile.buy_upgrade(car, _part):
			_refresh(), "Primary", Vector2(440, 104))
	buy.name = "buy"
	buy.add_theme_font_size_override("font_size", 40)
	buy.disabled = not enabled
	_side.add_child(buy)
