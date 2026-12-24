extends Screen
## Track, mode and field of a single race.

var _choice: Dictionary = {}
var _options: VBoxContainer
var _cards: HBoxContainer
var _hint: Label
var _difficulty: Button

static var _last: Dictionary = {
	"track_id": "harbor_night", "mode": "circuit", "laps": 2, "opponents": 5, "difficulty": "medium",
}


func _init() -> void:
	title = "SCHNELLES RENNEN"
	car_framing = 2.0  # the car is not needed here


func _build() -> void:
	_choice = _last.duplicate()
	var column: VBoxContainer = Ui.column(16)
	column.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	body.add_child(column)
	_cards = Ui.row(24)
	_cards.size_flags_vertical = SIZE_EXPAND_FILL
	column.add_child(_cards)
	var bottom: HBoxContainer = Ui.row(32)
	column.add_child(bottom)
	_options = Ui.column(16)
	_options.size_flags_horizontal = SIZE_EXPAND_FILL
	bottom.add_child(_options)
	var side: VBoxContainer = Ui.column(8)
	side.alignment = BoxContainer.ALIGNMENT_END
	_difficulty = Ui.button("", _cycle_difficulty, "", Vector2(300, 96))
	_difficulty.name = "difficulty"
	side.add_child(_difficulty)
	var start: Button = Ui.button("START  ›", _start, "Primary", Vector2(300, 128))
	start.name = "start"
	side.add_child(start)
	bottom.add_child(side)
	_refresh()


func _refresh() -> void:
	for child: Node in _cards.get_children() + _options.get_children():
		child.get_parent().remove_child(child)
		child.queue_free()
	var group := ButtonGroup.new()
	for track: Dictionary in Catalog.tracks():
		var card := Ui.button("", func() -> void:
			_choice["track_id"] = track["id"]
			_refresh(), "Card")
		card.name = str(track["id"])
		card.toggle_mode = true
		card.button_group = group
		card.button_pressed = track["id"] == _choice["track_id"]
		card.size_flags_horizontal = SIZE_EXPAND_FILL
		var inner: VBoxContainer = Ui.column(4)
		inner.mouse_filter = MOUSE_FILTER_IGNORE
		inner.set_anchors_and_offsets_preset(PRESET_FULL_RECT, PRESET_MODE_MINSIZE, 12)
		var outline: TrackOutline = TrackOutline.make(track, Vector2(0, 64))
		outline.size_flags_vertical = SIZE_EXPAND_FILL
		inner.add_child(outline)
		inner.add_child(Ui.label(str(track["name"]), "Heading"))
		inner.add_child(Ui.label("%s · %s km" % ["Sprint" if track["type"] == "sprint" else "Rundkurs",
				("%.1f" % (float(track["length_m"]) / 1000.0)).replace(".", ",")], "Muted"))
		card.add_child(inner)
		_cards.add_child(card)

	var track: Dictionary = Catalog.track(_choice["track_id"])
	_choice = RaceSetup.normalized(_choice, track)
	var modes: PackedStringArray = RaceSetup.modes_for(track["type"])
	_options.add_child(Ui.chips(Array(modes), Array(modes).map(func(m: String) -> String: return RaceSetup.MODE_NAMES[m]),
			_choice["mode"], func(mode: Variant) -> void:
				_choice["mode"] = mode
				_refresh(), 190.0))
	var line: HBoxContainer = Ui.row(32)
	var mode: String = _choice["mode"]
	if mode in ["circuit", "time_trial", "drift"] and track["type"] != "sprint":
		line.add_child(_stepper("laps", "Runden", 1, 8))
	if RaceSetup.has_opponents(mode):
		line.add_child(_stepper("opponents", "Gegner", 1, RaceSetup.MAX_OPPONENTS))
	else:
		_hint = Ui.label(RaceSetup.MODE_HINTS[mode], "Muted")
		_hint.custom_minimum_size.y = 96
		line.add_child(_hint)
	_options.add_child(line)
	_difficulty.visible = RaceSetup.has_opponents(mode)
	_difficulty.text = "KI: %s" % RaceSetup.DIFFICULTY_NAMES[_choice["difficulty"]]


func _cycle_difficulty() -> void:
	var next: int = RaceSetup.DIFFICULTIES.find(_choice["difficulty"]) + 1
	_choice["difficulty"] = RaceSetup.DIFFICULTIES[next % RaceSetup.DIFFICULTIES.size()]
	_difficulty.text = "KI: %s" % RaceSetup.DIFFICULTY_NAMES[_choice["difficulty"]]


func _stepper(key: String, caption: String, low: int, high: int) -> HBoxContainer:
	var row: HBoxContainer = Ui.row(8)
	var value: Label = Ui.label("%d" % _choice[key], "Number", HORIZONTAL_ALIGNMENT_CENTER)
	value.custom_minimum_size.x = 56
	var change := func(step: int) -> void:
		_choice[key] = clampi(int(_choice[key]) + step, low, high)
		value.text = "%d" % _choice[key]
	row.add_child(Ui.label(caption, "Muted"))
	var minus: Button = Ui.button("−", change.bind(-1), "Chip")
	minus.name = key + "_minus"
	row.add_child(minus)
	row.add_child(value)
	var plus: Button = Ui.button("+", change.bind(1), "Chip")
	plus.name = key + "_plus"
	row.add_child(plus)
	return row


func _start() -> void:
	_last = _choice.duplicate()
	var car: Dictionary = Catalog.car(Profile.selected_car)
	var config: Dictionary = _choice.duplicate()
	config["car_id"] = car["id"]
	config["color"] = "#" + Profile.color_of(car).to_html(false)
	app.call("start_race", config, "")
