extends Screen
class_name CareerScreen
## The series on the left, their events as cards, start bottom right.

var _series_index: int = 0
var _event_id: String = ""
var _content: Control

static var _last_series: int = 0


func _init() -> void:
	title = "SERIEN"
	car_framing = 2.0


func _build() -> void:
	_series_index = _last_series
	_content = Control.new()
	_content.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	body.add_child(_content)
	_refresh()


func _refresh() -> void:
	for child: Node in _content.get_children():
		_content.remove_child(child)
		child.queue_free()
	var all: Array = Career.series()
	var entry: Dictionary = all[_series_index]
	var layout: HBoxContainer = Ui.row(24)
	layout.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_content.add_child(layout)

	var tabs: VBoxContainer = Ui.column(16)
	for i in all.size():
		var other: Dictionary = all[i]
		var locked: bool = not Career.lock_reason(other, Profile.medals).is_empty()
		var tab: Button = Ui.button("%s\nKlasse %s · %d/%d" % [other["name"], other["class"],
				Career.medal_count(other, Profile.medals), other["events"].size() * 3],
				func() -> void:
					_series_index = i
					_last_series = i
					_event_id = ""
					_refresh(), "Card", Vector2(300, 96))
		tab.name = str(other["id"])
		if locked:
			tab.icon = UiTheme.lock_icon()
		tab.toggle_mode = true
		tab.button_pressed = i == _series_index
		tab.alignment = HORIZONTAL_ALIGNMENT_LEFT
		tabs.add_child(tab)
	layout.add_child(tabs)

	var right: VBoxContainer = Ui.column(16)
	right.size_flags_horizontal = SIZE_EXPAND_FILL
	layout.add_child(right)
	var reason: String = Career.lock_reason(entry, Profile.medals)
	var grid := GridContainer.new()
	grid.columns = 2
	grid.size_flags_vertical = SIZE_EXPAND_FILL
	grid.add_theme_constant_override("h_separation", 16)
	grid.add_theme_constant_override("v_separation", 16)
	right.add_child(grid)
	if _event_id.is_empty() and reason.is_empty():
		for event: Dictionary in entry["events"]:
			if Profile.medal(event["id"]) == 0:
				_event_id = event["id"]
				break
		if _event_id.is_empty():
			_event_id = entry["events"][0]["id"]
	for event: Dictionary in entry["events"]:
		grid.add_child(_event_card(event, reason.is_empty()))

	var bottom: HBoxContainer = Ui.row(24)
	right.add_child(bottom)
	var car: Dictionary = car_for(entry["class"])
	var info: Label = Ui.label("", "Muted")
	info.size_flags_horizontal = SIZE_EXPAND_FILL
	info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	bottom.add_child(info)
	var action: Button
	if not reason.is_empty():
		info.text = "Gesperrt: %s." % reason
		action = Ui.button("GESPERRT", Callable(), "Primary", Vector2(340, 120))
		action.disabled = true
	elif car.is_empty():
		info.text = "Für diese Serie brauchst du ein Auto der Klasse %s." % entry["class"]
		action = Ui.button("ZUR GARAGE  ›", func() -> void: app.call("go", "garage"), "Primary", Vector2(340, 120))
	else:
		info.text = "Du fährst: %s\n%s" % [car["name"],
				RaceSetup.MODE_HINTS[Career.find_event(_event_id)["mode"]]]
		action = Ui.button("START  ›", _start.bind(car), "Primary", Vector2(340, 120))
	action.name = "start"
	bottom.add_child(action)


func _event_card(event: Dictionary, open: bool) -> Button:
	var card: Button = Ui.button("", func() -> void:
		_event_id = event["id"]
		_refresh(), "Card", Vector2(0, 128))
	card.name = str(event["id"])
	card.disabled = not open
	card.toggle_mode = true
	card.button_pressed = event["id"] == _event_id
	card.size_flags_horizontal = SIZE_EXPAND_FILL
	card.size_flags_vertical = SIZE_EXPAND_FILL
	var row: HBoxContainer = Ui.row(16)
	row.mouse_filter = MOUSE_FILTER_IGNORE
	row.set_anchors_and_offsets_preset(PRESET_FULL_RECT, PRESET_MODE_MINSIZE, 16)
	var text: VBoxContainer = Ui.column(0)
	text.alignment = BoxContainer.ALIGNMENT_CENTER
	text.size_flags_horizontal = SIZE_EXPAND_FILL
	text.mouse_filter = MOUSE_FILTER_IGNORE
	var track: Dictionary = Catalog.track(event["track_id"])
	var name_label: Label = Ui.label(str(event["name"]), "Heading")
	name_label.clip_text = true
	text.add_child(name_label)
	var detail: String = "%s · %s" % [RaceSetup.MODE_NAMES[event["mode"]], track["name"]]
	var second: Label = Ui.label(detail, "Muted")
	second.clip_text = true
	text.add_child(second)
	text.add_child(Ui.label("bis " + Ui.money(int(event["reward"])), "Accent"))
	row.add_child(text)
	var medal: Medal = Medal.make(Profile.medal(event["id"]), 64.0)
	medal.size_flags_vertical = SIZE_SHRINK_CENTER
	row.add_child(medal)
	card.add_child(row)
	return card


## The selected car if it fits the class, else the best owned one that does.
static func car_for(car_class: String) -> Dictionary:
	var selected: Dictionary = Catalog.car(Profile.selected_car)
	if selected["class"] == car_class:
		return selected
	var best: Dictionary = {}
	for car: Dictionary in Catalog.cars():
		if car["class"] == car_class and Profile.owns(car["id"]):
			best = car
	return best


func _start(car: Dictionary) -> void:
	var event: Dictionary = Career.find_event(_event_id)
	app.call("start_race", {
		"track_id": event["track_id"], "car_id": car["id"],
		"color": "#" + Profile.color_of(car).to_html(false), "mode": event["mode"],
		"laps": maxi(1, int(event["laps"])), "opponents": int(event["opponents"]),
		"difficulty": event["difficulty"],
	}, _event_id)
