extends Screen
## The story: chapters on the left, their races, the next one preselected.

var _chapter: int = 0
var _event_id: String = ""
var _content: Control


func _init() -> void:
	title = "NACHTSCHICHT"
	car_framing = 2.0


func _build() -> void:
	var next: Dictionary = Campaign.next_event(Profile.campaign)
	var all: Array = Campaign.chapters()
	_chapter = all.size() - 1
	for i in all.size():
		if not next.is_empty() and all[i]["events"].any(func(e: Dictionary) -> bool: return e["id"] == next["id"]):
			_chapter = i
	_content = Control.new()
	_content.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	body.add_child(_content)
	_refresh()


func _refresh() -> void:
	for child: Node in _content.get_children():
		_content.remove_child(child)
		child.queue_free()
	var all: Array = Campaign.chapters()
	var chapter: Dictionary = all[_chapter]
	var layout: VBoxContainer = Ui.column(16)
	layout.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_content.add_child(layout)

	var tabs: HBoxContainer = Ui.row(12)
	layout.add_child(tabs)
	for i in all.size():
		var other: Dictionary = all[i]
		var passed: int = other["events"].filter(func(e: Dictionary) -> bool:
			return Campaign.stars(e["id"], Profile.campaign) > 0).size()
		# "Kapitel 4: Rosas Geist" is split into the number and the name.
		var parts: PackedStringArray = str(other["title"]).split(": ")
		var tab: PictureCard = PictureCard.make("chapter_" + str(other["id"]), parts[parts.size() - 1], parts[0],
				func() -> void:
					_chapter = i
					_event_id = ""
					_refresh(), Vector2(0, 176))
		tab.name = str(other["id"])
		tab.title_size = 28
		tab.locked = not Campaign.is_open(other["events"][0]["id"], Profile.campaign)
		tab.progress = float(passed) / other["events"].size()
		tab.toggle_mode = true
		tab.button_pressed = i == _chapter
		tab.size_flags_horizontal = SIZE_EXPAND_FILL
		tabs.add_child(tab)

	if _event_id.is_empty():
		_event_id = chapter["events"][0]["id"]
		for event: Dictionary in chapter["events"]:
			if Campaign.stars(event["id"], Profile.campaign) == 0:
				_event_id = event["id"]
				break
	var events: HBoxContainer = Ui.row(16)
	events.size_flags_vertical = SIZE_EXPAND_FILL
	layout.add_child(events)
	for event: Dictionary in chapter["events"]:
		events.add_child(_card(event))

	var bottom: HBoxContainer = Ui.row(24)
	layout.add_child(bottom)
	var difficulty: Button = Ui.button("KI: %s" % RaceSetup.DIFFICULTY_NAMES[Profile.setting("difficulty")],
			func() -> void:
				var i: int = RaceSetup.DIFFICULTIES.find(Profile.setting("difficulty"))
				Profile.set_setting("difficulty", RaceSetup.DIFFICULTIES[(i + 1) % RaceSetup.DIFFICULTIES.size()])
				_refresh(), "", Vector2(240, 112))
	difficulty.name = "difficulty"
	bottom.add_child(difficulty)
	var car: Dictionary = CareerScreen.car_for(chapter["class"])
	var info: Label = Ui.label("", "Muted")
	info.size_flags_horizontal = SIZE_EXPAND_FILL
	info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	bottom.add_child(info)
	var action: Button
	if not Campaign.is_open(_event_id, Profile.campaign):
		info.text = "Gesperrt: erst die Rennen davor bestehen."
		action = Ui.button("GESPERRT", Callable(), "Primary", Vector2(300, 112))
		action.disabled = true
	elif car.is_empty():
		info.text = "Du brauchst ein Auto der Klasse %s." % chapter["class"]
		action = Ui.button("ZUR GARAGE  ›", func() -> void: app.call("go", "garage"), "Primary", Vector2(300, 112))
	else:
		info.text = "%s\nDu fährst: %s" % [chapter["story"], car["name"]]
		action = Ui.button("START  ›", func() -> void: app.call("start_story", _event_id, car),
				"Primary", Vector2(300, 112))
	action.name = "start"
	bottom.add_child(action)


func _card(event: Dictionary) -> PictureCard:
	var open: bool = Campaign.is_open(event["id"], Profile.campaign)
	var track: Dictionary = Catalog.track(event["track_id"])
	var card: PictureCard = PictureCard.make("track_" + str(track["id"]), str(event["name"]),
			"%s\n%s" % [RaceSetup.MODE_NAMES[event["mode"]], track["name"]], func() -> void:
				_event_id = event["id"]
				_refresh(), Vector2(0, 200))
	card.name = str(event["id"])
	card.title_size = 32
	card.badge = Ui.money(int(event["reward"]))
	card.stars = Campaign.stars(event["id"], Profile.campaign)
	card.locked = not open
	card.disabled = not open
	card.toggle_mode = true
	card.button_pressed = event["id"] == _event_id
	card.size_flags_horizontal = SIZE_EXPAND_FILL
	# A chapter with a single race does not stretch its picture across the screen.
	if Campaign.chapter_of(event["id"])["events"].size() == 1:
		card.size_flags_horizontal = SIZE_FILL
		card.custom_minimum_size.x = 600
	return card
