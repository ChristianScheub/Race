extends Screen
## The car large in the studio; buy, paint and upgrade it.

const PAINTS: PackedStringArray = ["#c8102e", "#ff6a13", "#f2b705", "#15803d", "#1d4ed8",
	"#6d28d9", "#e8e8ea", "#111418"]
const PAINT_NAMES: PackedStringArray = ["Rot", "Orange", "Gelb", "Grün", "Blau",
	"Violett", "Weiß", "Schwarz"]
## Speed, acceleration and braking are shown as numbers; the rest as bars.
const BARS: Array = [["handling", "Kurven"], ["nitro", "Nitro"]]
## The panel is wider while it holds the picture cards of the parts.
const PANEL_WIDTH: float = 520.0
const PARTS_WIDTH: float = 624.0

var _cars: Array[Dictionary] = []
var _index: int = 0
var _tab: String = "parts"
var _part: String = ""
var _side: VBoxContainer
var _name: Label
var _class: Label
var _tabs: HBoxContainer
var _panel: PanelContainer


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
	car_framing = -0.2


func _build() -> void:
	_cars = Catalog.cars()
	var wanted: String = params.get("car", Profile.selected_car)
	for i in _cars.size():
		if _cars[i]["id"] == wanted:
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

	var bottom: HBoxContainer = Ui.row(8)
	var previous: Button = Ui.button("‹", _browse.bind(-1), "", Vector2(80, 96))
	previous.name = "previous"
	var following: Button = Ui.button("›", _browse.bind(1), "", Vector2(80, 96))
	following.name = "next"
	bottom.add_child(previous)
	bottom.add_child(following)
	var gap := Control.new()
	gap.custom_minimum_size.x = 16
	bottom.add_child(gap)
	_tabs = Ui.row(8)
	bottom.add_child(_tabs)
	place(bottom, PRESET_BOTTOM_LEFT)

	_panel = PanelContainer.new()
	_side = Ui.column(8)
	_panel.add_child(_side)
	body.add_child(_panel)
	_panel.set_anchors_and_offsets_preset(PRESET_RIGHT_WIDE)
	# Wider content pushes the panel to the left, never over the margin.
	_panel.grow_horizontal = GROW_DIRECTION_BEGIN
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
	app.get("showroom").call("show_car", car, Profile.color_of(car), Profile.look_of(id))
	_name.text = str(car["name"])
	_class.text = "Klasse %s · %s" % [car["class"], "Dein Auto" if owned else "Noch nicht gekauft"]
	for child: Node in _side.get_children() + _tabs.get_children():
		child.get_parent().remove_child(child)
		child.queue_free()

	var width: float = PARTS_WIDTH if owned and _tab == "parts" else PANEL_WIDTH
	_panel.custom_minimum_size.x = width
	_panel.offset_left = -width

	var levels: Dictionary = Profile.upgrades_of(id)
	if owned:
		_tabs.add_child(Ui.chips(["parts", "sliders", "looks"], ["Teile", "Regler", "Optik"], _tab,
				func(tab: Variant) -> void:
					_tab = tab
					_part = ""
					_refresh(), 112.0))
	if not owned or _tab != "looks":
		_build_values(car, levels)
	_side.add_child(Ui.spacer())
	if not owned:
		_build_buy_car(car)
	elif _tab == "looks":
		_build_paint(car)
		_build_looks(car)
	elif _tab == "sliders":
		_build_sliders(car)
	else:
		_build_upgrades(car, levels)


## The car's values with units; with a part selected, what its next level gives.
func _build_values(car: Dictionary, levels: Dictionary) -> void:
	var setup: Dictionary = Profile.setup_of(car["id"])
	var current: Dictionary = Upgrades.apply(car, levels, setup)
	var preview: Dictionary = current
	if not _part.is_empty() and Upgrades.level(levels, _part) < Upgrades.MAX_LEVEL:
		var more: Dictionary = levels.duplicate()
		more[_part] = Upgrades.level(levels, _part) + 1
		preview = Upgrades.apply(car, more, setup)

	var numbers: HBoxContainer = Ui.row(8)
	var before: PackedStringArray = values(current)
	var after: PackedStringArray = values(preview)
	var captions: PackedStringArray = ["Spitze", "0–100 km/h", "Bremsweg"]
	for i in captions.size():
		var box: VBoxContainer = Ui.column(0)
		box.size_flags_horizontal = SIZE_EXPAND_FILL
		box.add_child(Ui.label(captions[i], "Muted"))
		var value: Label = Ui.label(after[i], "Title")
		value.name = ["speed_value", "accel_value", "braking_value"][i]
		value.add_theme_font_size_override("font_size", 36)
		if after[i] != before[i]:
			value.add_theme_color_override("font_color", UiTheme.GOOD)
		box.add_child(value)
		numbers.add_child(box)
	_side.add_child(numbers)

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
		bar.custom_minimum_size = Vector2(0, 22)
		bar.size_flags_horizontal = SIZE_EXPAND_FILL
		row.add_child(bar)
		_side.add_child(row)


## Top speed, 0-100 km/h and the way to stop from 100 km/h, as the physics has it.
static func values(data: Dictionary) -> PackedStringArray:
	var specs: DriveSpecs = DriveSpecs.from_car_data(data)
	var hundred: float = 100.0 / 3.6
	return PackedStringArray([
		"%d km/h" % roundi(float(data["top_speed_kmh"])),
		("%.1f s" % float(data["accel_0_100_s"])).replace(".", ","),
		("%.1f m" % (hundred * hundred / (2.0 * specs.brake_decel))).replace(".", ","),
	])


func _build_buy_car(car: Dictionary) -> void:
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


func _build_sliders(car: Dictionary) -> void:
	var setup: Dictionary = Profile.setup_of(car["id"])
	for entry: Array in [["gearing", "Beschleunigung", "Endtempo"], ["grip_drift", "Grip", "Drift"],
			["brake_balance", "Bremse vorn", "hinten"]]:
		var box: VBoxContainer = Ui.column(0)
		var captions: HBoxContainer = Ui.row(8)
		captions.add_child(Ui.label(entry[1], "Muted"))
		captions.add_child(Ui.spacer())
		captions.add_child(Ui.label(entry[2], "Muted"))
		box.add_child(captions)
		var slider := HSlider.new()
		slider.name = entry[0]
		slider.min_value = -1.0
		slider.max_value = 1.0
		slider.step = 0.1
		slider.value = Upgrades.slider(setup, entry[0])
		slider.custom_minimum_size = Vector2(440, 64)
		var key: String = entry[0]
		slider.value_changed.connect(func(v: float) -> void: Profile.set_slider(car["id"], key, v))
		# The bars follow once the thumb lets go.
		slider.drag_ended.connect(func(_changed: bool) -> void: _refresh.call_deferred())
		box.add_child(slider)
		_side.add_child(box)


func _build_looks(car: Dictionary) -> void:
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", 16)
	grid.add_theme_constant_override("v_separation", 12)
	var look: Dictionary = Profile.look_of(car["id"])
	for key: String in CarLook.OPTIONS:
		var current: String = CarLook.choice(look, key)
		var button: Button = Ui.button("%s\n%s  ›" % [CarLook.TITLES[key], CarLook.NAMES[current]], func() -> void:
			var options: Array = CarLook.OPTIONS[key]
			Profile.set_look(car["id"], key, options[(options.find(current) + 1) % options.size()])
			_refresh(), "Card", Vector2(232, 96))
		button.name = key
		grid.add_child(button)
	_side.add_child(grid)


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
	grid.add_theme_constant_override("v_separation", 8)
	for part: String in Upgrades.PARTS:
		var level: int = Upgrades.level(levels, part)
		var tile: PictureCard = PictureCard.make("part_" + part, Upgrades.NAMES[part],
				"%d von %d" % [level, Upgrades.MAX_LEVEL], func() -> void:
			_part = part
			_refresh(), Vector2(140, 144))
		tile.name = part
		tile.title_size = 28
		tile.detail_below = true
		tile.exposure = 1.15
		tile.progress = float(level) / Upgrades.MAX_LEVEL
		tile.size_flags_horizontal = SIZE_EXPAND_FILL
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
			_refresh(), "Primary", Vector2(440, 96))
	buy.name = "buy"
	buy.add_theme_font_size_override("font_size", 40)
	buy.disabled = not enabled
	_side.add_child(buy)
