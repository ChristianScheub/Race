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
	var layout: HBoxContainer = Ui.row(24)
	layout.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_content.add_child(layout)

	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size.x = 340
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	var tabs: VBoxContainer = Ui.column(8)
	tabs.size_flags_horizontal = SIZE_EXPAND_FILL
	scroll.add_child(tabs)
	for i in all.size():
		var other: Dictionary = all[i]
		var open: bool = Campaign.is_open(other["events"][0]["id"], Profile.campaign)
		var mark: String = "✔ " if Campaign.chapter_done(other, Profile.campaign) else ""
		var tab: Button = Ui.button(mark + str(other["title"]), func() -> void:
			_chapter = i
			_event_id = ""
			_refresh(), "Card", Vector2(330, 96))
		tab.name = str(other["id"])
		if not open:
			tab.icon = UiTheme.lock_icon()
		tab.toggle_mode = true
		tab.button_pressed = i == _chapter
		tab.alignment = HORIZONTAL_ALIGNMENT_LEFT
		tabs.add_child(tab)
	layout.add_child(scroll)
	# The chosen chapter is never left cut off at the bottom.
	scroll.ready.connect(func() -> void:
		(func() -> void:
			if is_instance_valid(scroll):
				scroll.ensure_control_visible(tabs.get_child(_chapter))).call_deferred(), CONNECT_ONE_SHOT)

	var right: VBoxContainer = Ui.column(12)
	right.size_flags_horizontal = SIZE_EXPAND_FILL
	layout.add_child(right)
	var story: Label = Ui.label(str(chapter["story"]), "Muted")
	story.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	story.custom_minimum_size.y = 64
	right.add_child(story)

	if _event_id.is_empty():
		_event_id = chapter["events"][0]["id"]
		for event: Dictionary in chapter["events"]:
			if Campaign.stars(event["id"], Profile.campaign) == 0:
				_event_id = event["id"]
				break
	var grid := GridContainer.new()
	grid.columns = 2
	grid.size_flags_vertical = SIZE_EXPAND_FILL
	grid.add_theme_constant_override("h_separation", 16)
	grid.add_theme_constant_override("v_separation", 12)
	right.add_child(grid)
	for event: Dictionary in chapter["events"]:
		grid.add_child(_card(event))

	var bottom: HBoxContainer = Ui.row(24)
	right.add_child(bottom)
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
		info.text = "Du fährst: %s" % car["name"]
		action = Ui.button("START  ›", func() -> void: app.call("start_story", _event_id, car),
				"Primary", Vector2(300, 112))
	action.name = "start"
	bottom.add_child(action)


func _card(event: Dictionary) -> Button:
	var open: bool = Campaign.is_open(event["id"], Profile.campaign)
	var card: Button = Ui.button("", func() -> void:
		_event_id = event["id"]
		_refresh(), "Card", Vector2(0, 112))
	card.name = str(event["id"])
	card.disabled = not open
	card.toggle_mode = true
	card.button_pressed = event["id"] == _event_id
	card.size_flags_horizontal = SIZE_EXPAND_FILL
	var text: VBoxContainer = Ui.column(0)
	text.alignment = BoxContainer.ALIGNMENT_CENTER
	text.mouse_filter = MOUSE_FILTER_IGNORE
	text.set_anchors_and_offsets_preset(PRESET_FULL_RECT, PRESET_MODE_MINSIZE, 12)
	var stars: int = Campaign.stars(event["id"], Profile.campaign)
	if not open:
		card.icon = UiTheme.lock_icon()
		card.icon_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	var name_label: Label = Ui.label(str(event["name"]) + "  " + "★".repeat(stars), "Heading")
	name_label.clip_text = true
	text.add_child(name_label)
	var track: Dictionary = Catalog.track(event["track_id"])
	var detail: Label = Ui.label("%s · %s · %s" % [RaceSetup.MODE_NAMES[event["mode"]], track["name"],
			Ui.money(int(event["reward"]))], "Muted")
	detail.clip_text = true
	text.add_child(detail)
	card.add_child(text)
	return card
