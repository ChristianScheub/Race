class_name Screen
extends Control
## Base of all menu screens: safe margins, a header with the back button at the
## same place everywhere, the money top right.

var app: Node
var params: Dictionary = {}
var title: String = ""
var has_back: bool = true
var show_money: bool = true
## Horizontal place of the car behind this screen, see Showroom.framing.
var car_framing: float = 0.0
## The photographed place behind the car, see Showroom.PLACES.
var backdrop: String = "garage"

## Everything below the header.
var body: Control
## The top bar with back button, title and money.
var header: HBoxContainer
var _money_label: Label
var _margin: MarginContainer


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_margin = MarginContainer.new()
	_margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_margin.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_margin)
	var column: VBoxContainer = Ui.column(16)
	column.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_margin.add_child(column)
	header = Ui.row(24)
	header.mouse_filter = Control.MOUSE_FILTER_IGNORE
	header.custom_minimum_size.y = 96
	if has_back:
		var back: Button = Ui.button("‹  ZURÜCK", func() -> void: app.call("back"), "", Vector2(184, 96))
		back.name = "BackButton"
		header.add_child(back)
	if not title.is_empty():
		header.add_child(Ui.label(title, "Title"))
	header.add_child(Ui.spacer())
	if show_money:
		_money_label = Ui.label("", "Money", HORIZONTAL_ALIGNMENT_RIGHT)
		_money_label.name = "Money"
		header.add_child(_money_label)
		Profile.changed.connect(_update_money)
		_update_money()
	column.add_child(header)
	body = Control.new()
	body.size_flags_vertical = Control.SIZE_EXPAND_FILL
	body.mouse_filter = Control.MOUSE_FILTER_IGNORE
	column.add_child(body)
	resized.connect(_apply_margins)
	_apply_margins()
	_build()
	modulate.a = 0.0
	create_tween().tween_property(self, "modulate:a", 1.0, 0.2)


func _apply_margins() -> void:
	var area: Rect2 = SafeArea.rect(self)
	_margin.add_theme_constant_override("margin_left", int(area.position.x) + 32)
	_margin.add_theme_constant_override("margin_top", int(area.position.y) + 24)
	_margin.add_theme_constant_override("margin_right", int(size.x - area.end.x) + 32)
	_margin.add_theme_constant_override("margin_bottom", int(size.y - area.end.y) + 24)


func _update_money() -> void:
	_money_label.text = "%s" % Ui.money(Profile.money)


## Pins `child` to a corner or side of the body.
func place(child: Control, preset: Control.LayoutPreset) -> Control:
	body.add_child(child)
	child.set_anchors_and_offsets_preset(preset, Control.PRESET_MODE_MINSIZE)
	var right: bool = preset in [PRESET_TOP_RIGHT, PRESET_BOTTOM_RIGHT, PRESET_CENTER_RIGHT, PRESET_RIGHT_WIDE]
	var bottom: bool = preset in [PRESET_BOTTOM_LEFT, PRESET_BOTTOM_RIGHT, PRESET_CENTER_BOTTOM, PRESET_BOTTOM_WIDE]
	if right:
		child.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	if bottom:
		child.grow_vertical = Control.GROW_DIRECTION_BEGIN
	return child


## Overridden by the screens.
func _build() -> void:
	pass
