extends Screen
class_name CareerScreen
## The series on the left, their events as cards, start bottom right.

var _series_index: int = 0
var _event_id: String = ""
var _content: Control

static var _last_series: int = 0

## Each series is shown with a car of its class.
const SERIES_ART: Dictionary = {"rookie": "car_lumo", "street": "car_tarva", "sport": "car_strix",
	"elite": "car_axon"}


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
	var layout: VBoxContainer = Ui.column(16)
	layout.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_content.add_child(layout)

	var tabs: HBoxContainer = Ui.row(16)
	layout.add_child(tabs)
	for i in all.size():
		var other: Dictionary = all[i]
		var locked: bool = not Career.lock_reason(other, Profile.medals).is_empty()
		var have: int = Career.medal_count(other, Profile.medals)
		var possible: int = other["events"].size() * 3
		var tab: PictureCard = PictureCard.make(str(SERIES_ART.get(other["id"], "car_lumo")), str(other["name"]),
				"Klasse %s · %d/%d" % [other["class"], have, possible], func() -> void:
					_series_index = i
					_last_series = i
					_event_id = ""
					_refresh(), Vector2(0, 176))
		tab.name = str(other["id"])
		tab.title_size = 32
		tab.locked = locked
		tab.progress = float(have) / possible
		tab.toggle_mode = true
		tab.button_pressed = i == _series_index
		tab.size_flags_horizontal = SIZE_EXPAND_FILL
		tabs.add_child(tab)

	var reason: String = Career.lock_reason(entry, Profile.medals)
	var events: HBoxContainer = Ui.row(16)
	events.size_flags_vertical = SIZE_EXPAND_FILL
	layout.add_child(events)
	if _event_id.is_empty() and reason.is_empty():
		for event: Dictionary in entry["events"]:
			if Profile.medal(event["id"]) == 0:
				_event_id = event["id"]
				break
		if _event_id.is_empty():
			_event_id = entry["events"][0]["id"]
	for event: Dictionary in entry["events"]:
		events.add_child(_event_card(event, reason.is_empty()))

	var bottom: HBoxContainer = Ui.row(24)
	layout.add_child(bottom)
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


func _event_card(event: Dictionary, open: bool) -> PictureCard:
	var track: Dictionary = Catalog.track(event["track_id"])
	var card: PictureCard = PictureCard.make("track_" + str(track["id"]), str(event["name"]),
			"%s\n%s" % [RaceSetup.MODE_NAMES[event["mode"]], track["name"]], func() -> void:
				_event_id = event["id"]
				_refresh(), Vector2(0, 200))
	card.name = str(event["id"])
	card.title_size = 32
	card.badge = "bis " + Ui.money(int(event["reward"]))
	card.medal = Profile.medal(event["id"])
	card.locked = not open
	card.disabled = not open
	card.toggle_mode = true
	card.button_pressed = event["id"] == _event_id
	card.size_flags_horizontal = SIZE_EXPAND_FILL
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
