extends Screen
## Track, mode and field of a single race.

var _choice: Dictionary = {}
var _options: VBoxContainer
var _scroll: ScrollContainer
var _cards: HBoxContainer
var _hint: Label
var _difficulty: Button

const GAP: int = 24
## So many cards are seen at once; the cut one shows that there are more.
const SHOWN: float = 3.5

static var _last: Dictionary = {
	"track_id": "harbor_night", "mode": "circuit", "laps": 2, "opponents": 5, "difficulty": "medium",
}


func _init() -> void:
	title = "SCHNELLES RENNEN"
	car_framing = 2.0  # the car is not needed here


func _build() -> void:
	_choice = _last.duplicate()
	_choice.merge({"night": false})
	var column: VBoxContainer = Ui.column(16)
	column.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	body.add_child(column)
	_scroll = ScrollContainer.new()
	_scroll.name = "tracks"
	_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_SHOW_NEVER
	_scroll.scroll_deadzone = 12
	_scroll.size_flags_vertical = SIZE_EXPAND_FILL
	_scroll.resized.connect(_fit_cards)
	column.add_child(_scroll)
	_cards = Ui.row(GAP)
	_cards.size_flags_horizontal = SIZE_EXPAND_FILL
	_cards.size_flags_vertical = SIZE_EXPAND_FILL
	_scroll.add_child(_cards)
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
	_show_choice.call_deferred()


func _refresh() -> void:
	for child: Node in _cards.get_children() + _options.get_children():
		child.get_parent().remove_child(child)
		child.queue_free()
	var group := ButtonGroup.new()
	for track: Dictionary in Catalog.tracks():
		var line: String = "%s · %s km" % ["Sprint" if track["type"] == "sprint" else "Rundkurs",
				("%.1f" % (float(track["length_m"]) / 1000.0)).replace(".", ",")]
		var card: PictureCard = PictureCard.make("track_" + str(track["id"]), str(track["name"]), line,
				func() -> void:
					_choice["track_id"] = track["id"]
					_refresh(), Vector2(0, 240))
		card.name = str(track["id"])
		card.course = track["centerline"]
		card.course_closed = track["type"] != "sprint"
		card.toggle_mode = true
		card.button_group = group
		card.button_pressed = track["id"] == _choice["track_id"]
		card.size_flags_horizontal = SIZE_EXPAND_FILL
		card.mouse_filter = MOUSE_FILTER_PASS  # a swipe over a card scrolls the row
		_cards.add_child(card)
	_fit_cards()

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
	if RaceSetup.has_night(track):
		var times: HBoxContainer = Ui.chips([false, true], ["Tag", "Nacht & Regen"], _choice["night"],
				func(night: Variant) -> void:
					_choice["night"] = night
					_refresh(), 160.0)
		times.name = "time"
		line.add_child(times)
	_options.add_child(line)
	_difficulty.visible = RaceSetup.has_opponents(mode)
	_difficulty.text = "KI: %s" % RaceSetup.DIFFICULTY_NAMES[_choice["difficulty"]]


## Up to three tracks fill the row, more of them scroll sideways.
func _fit_cards() -> void:
	var count: int = _cards.get_child_count()
	var width: float = 0.0
	if count > int(SHOWN):
		width = floorf((_scroll.size.x - GAP * int(SHOWN)) / SHOWN)
	for card: Control in _cards.get_children():
		card.custom_minimum_size.x = maxf(width, 0.0)


## Opens with the chosen track in view.
func _show_choice() -> void:
	for frame: int in 2:  # until the row has its size
		if not is_inside_tree():
			return
		await get_tree().process_frame
	if not is_inside_tree():
		return
	var card: Control = _cards.get_node_or_null(str(_choice["track_id"])) as Control
	if card != null:
		_scroll.ensure_control_visible(card)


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
