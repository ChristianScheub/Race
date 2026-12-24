class_name Ui
extends RefCounted
## Small builders for the screens.


static func label(text: String, variation: String = "", align: int = HORIZONTAL_ALIGNMENT_LEFT) -> Label:
	var node := Label.new()
	node.text = text
	node.theme_type_variation = variation
	node.horizontal_alignment = align
	node.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	node.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return node


static func button(text: String, action: Callable, variation: String = "",
		minimum: Vector2 = Vector2(96, 96)) -> Button:
	var node := Button.new()
	node.text = text
	node.theme_type_variation = variation
	node.custom_minimum_size = minimum
	node.focus_mode = Control.FOCUS_NONE
	node.action_mode = BaseButton.ACTION_MODE_BUTTON_RELEASE
	node.pressed.connect(func() -> void:
		Ui.click(node)
		if action.is_valid():
			action.call())
	return node


static func click(node: Node) -> void:
	if not node.is_inside_tree():
		return
	var player := AudioStreamPlayer.new()
	player.stream = Sound.click_stream()
	if AudioServer.get_bus_index("Effects") >= 0:
		player.bus = "Effects"
	node.get_tree().root.add_child(player)
	player.finished.connect(player.queue_free)
	player.play()


## A row of chips of which exactly one is chosen.
static func chips(options: Array, names: Array, current: Variant, chosen: Callable,
		width: float = 160.0) -> HBoxContainer:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 16)
	var group := ButtonGroup.new()
	for i in options.size():
		var option: Variant = options[i]
		var chip: Button = button(str(names[i]), func() -> void: chosen.call(option), "Chip", Vector2(width, 96))
		chip.toggle_mode = true
		chip.button_group = group
		chip.button_pressed = typeof(option) == typeof(current) and option == current
		chip.name = "Chip_%s" % str(option)
		row.add_child(chip)
	return row


static func panel(content: Control) -> PanelContainer:
	var node := PanelContainer.new()
	node.add_child(content)
	return node


static func column(separation: int = 16) -> VBoxContainer:
	var node := VBoxContainer.new()
	node.add_theme_constant_override("separation", separation)
	return node


static func row(separation: int = 16) -> HBoxContainer:
	var node := HBoxContainer.new()
	node.add_theme_constant_override("separation", separation)
	return node


static func spacer() -> Control:
	var node := Control.new()
	node.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	node.size_flags_vertical = Control.SIZE_EXPAND_FILL
	node.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return node


static func money(amount: int) -> String:
	var digits: String = str(absi(amount))
	var result: String = ""
	while digits.length() > 3:
		result = "." + digits.right(3) + result
		digits = digits.left(digits.length() - 3)
	return ("-" if amount < 0 else "") + digits + result + " Cr"
