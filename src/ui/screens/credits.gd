extends Screen


func _init() -> void:
	title = "CREDITS"
	car_framing = 2.0
	show_money = false


func _build() -> void:
	var scroll := ScrollContainer.new()
	scroll.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	body.add_child(scroll)
	var panel := PanelContainer.new()
	panel.size_flags_horizontal = SIZE_EXPAND_FILL
	panel.mouse_filter = MOUSE_FILTER_PASS
	scroll.add_child(panel)
	var list: VBoxContainer = Ui.column(24)
	panel.add_child(list)
	for entry: Dictionary in CreditsData.ENTRIES:
		var block: VBoxContainer = Ui.column(4)
		block.add_child(Ui.label(entry["title"], "Accent"))
		var text: Label = Ui.label(entry["text"], "Muted")
		text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		text.mouse_filter = MOUSE_FILTER_PASS
		block.add_child(text)
		list.add_child(block)
