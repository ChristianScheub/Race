extends Screen
## Dialogue cards of the story: name, text and the speaker's car in the studio.
## A tap shows the next card; "Überspringen" jumps over the rest.

var _cards: Array = []
var _index: int = 0
var _who: Label
var _role: Label
var _text: Label


func _init() -> void:
	has_back = false
	show_money = false
	car_framing = 0.0


func _build() -> void:
	_cards = params["cards"]
	var tap := Control.new()
	tap.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	tap.gui_input.connect(func(event: InputEvent) -> void:
		if event is InputEventMouseButton and event.pressed:
			_advance())
	body.add_child(tap)
	var panel := PanelContainer.new()
	panel.mouse_filter = MOUSE_FILTER_IGNORE
	var box: VBoxContainer = Ui.column(8)
	box.mouse_filter = MOUSE_FILTER_IGNORE
	panel.add_child(box)
	_who = Ui.label("", "Title")
	_role = Ui.label("", "Accent")
	_text = Ui.label("", "Heading")
	_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_text.custom_minimum_size = Vector2(0, 112)
	box.add_child(_who)
	box.add_child(_role)
	box.add_child(_text)
	var buttons: HBoxContainer = Ui.row(24)
	buttons.alignment = BoxContainer.ALIGNMENT_END
	var skip: Button = Ui.button("ÜBERSPRINGEN", _finish, "", Vector2(300, 96))
	skip.name = "skip"
	buttons.add_child(skip)
	var next: Button = Ui.button("WEITER  ›", _advance, "Primary", Vector2(300, 96))
	next.name = "continue"
	buttons.add_child(next)
	box.add_child(buttons)
	body.add_child(panel)
	panel.set_anchors_and_offsets_preset(PRESET_BOTTOM_WIDE, PRESET_MODE_MINSIZE)
	panel.grow_vertical = GROW_DIRECTION_BEGIN
	_show_card()


func _show_card() -> void:
	var card: Dictionary = _cards[_index]
	var driver: Dictionary = Campaign.drivers()[card["who"]]
	_who.text = str(driver["name"]).to_upper()
	_role.text = str(driver["role"])
	_text.text = str(card["text"])
	var car: Dictionary = Catalog.car(params["car_id"])
	app.get("showroom").call("show_car", car, Color(str(driver["color"])))
	app.get("showroom").call("paint", Color(str(driver["color"])))


func _advance() -> void:
	_index += 1
	if _index >= _cards.size():
		_index = _cards.size() - 1
		_finish()
	else:
		_show_card()


func _finish() -> void:
	(params["then"] as Callable).call_deferred()
