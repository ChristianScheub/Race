extends Screen

var _list: VBoxContainer


func _init() -> void:
	title = "EINSTELLUNGEN"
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
	_list = Ui.column(16)
	panel.add_child(_list)

	_heading("STEUERUNG")
	_choice("scheme", "Lenken", ["buttons", "tilt"], ["Knöpfe", "Neigen"])
	_choice("auto_throttle", "Gas", [false, true], ["Selbst", "Automatisch"])
	_choice("steering_assist", "Lenkhilfe", [0.0, 0.25, 0.5, 0.85], ["Aus", "Wenig", "Mittel", "Stark"])
	_slider("steering_sensitivity", "Lenken: Empfindlichkeit", 0.5, 2.0)
	_choice("countersteer_assist", "Gegenlenkhilfe", [0.0, 0.3, 0.6, 1.0], ["Aus", "Wenig", "Mittel", "Stark"])
	_slider("tilt_sensitivity", "Neigen: Empfindlichkeit", 0.5, 2.0)
	_slider("controls_scale", "Größe der Knöpfe", 0.8, 1.2)
	_slider("controls_opacity", "Deckkraft der Knöpfe", 0.3, 1.0)
	_slider("controls_inset", "Knöpfe: Abstand zum Rand", 0.0, 160.0, 8.0, "%d px")
	_slider("controls_raise", "Knöpfe: Höhe", 0.0, 120.0, 8.0, "%d px")
	if Parts.input_has("controls_mirrored"):
		_choice("controls_mirrored", "Seiten", [false, true], ["Normal", "Gespiegelt"])
	_heading("GRAFIK")
	_choice("quality", "Qualität", Array(MenuGraphics.LEVELS),
			Array(MenuGraphics.LEVELS).map(func(level: String) -> String: return MenuGraphics.NAMES[level]),
			MenuGraphics.resolve(self, str(Profile.setting("quality"))))
	_choice("camera_shake", "Kamerawackeln", [true, false], ["An", "Aus"])
	_choice("motion_blur", "Bewegungsunschärfe", [true, false], ["An", "Aus"])
	_fps_switch()
	_heading("TON")
	_slider("volume_engine", "Motor", 0.0, 1.0)
	_slider("volume_effects", "Effekte", 0.0, 1.0)
	_slider("volume_music", "Musik", 0.0, 1.0)
	_heading("SONSTIGES")
	_choice("vibration", "Vibration", [true, false], ["An", "Aus"])
	var test: Button = Ui.button("Starten", func() -> void: PerfTest.run_in(app), "", Vector2(368, 96))
	test.name = "perf_test"
	_row("Leistungstest (20 s)").add_child(test)


## The frame counter belongs to the Graphics service, which also stores it.
func _fps_switch() -> void:
	var service: Node = get_node_or_null("/root/Graphics")
	if service == null or not service.has_method("set_show_fps"):
		return
	var chips: HBoxContainer = Ui.chips([true, false], ["An", "Aus"], bool(service.get("show_fps")),
			func(value: Variant) -> void: service.call("set_show_fps", value), 176.0)
	chips.name = "show_fps"
	_row("FPS-Anzeige").add_child(chips)


func _heading(text: String) -> void:
	_list.add_child(Ui.label(text, "Accent"))


func _row(caption: String) -> HBoxContainer:
	var row: HBoxContainer = Ui.row(24)
	var label: Label = Ui.label(caption)
	label.custom_minimum_size = Vector2(400, 96)
	row.add_child(label)
	_list.add_child(row)
	return row


func _choice(key: String, caption: String, values: Array, names: Array, shown: Variant = null) -> void:
	var chips: HBoxContainer = Ui.chips(values, names, Profile.setting(key) if shown == null else shown, func(value: Variant) -> void:
		Profile.set_setting(key, value)
		app.call("apply_settings"), 176.0)
	chips.name = key
	_row(caption).add_child(chips)


func _slider(key: String, caption: String, low: float, high: float, step: float = 0.05,
		format: String = "%d %%") -> void:
	var scale: float = 100.0 if format == "%d %%" else 1.0
	var slider := HSlider.new()
	slider.name = key
	slider.min_value = low
	slider.max_value = high
	slider.step = step
	slider.value = float(Profile.setting(key))
	slider.custom_minimum_size = Vector2(560, 96)
	slider.mouse_filter = MOUSE_FILTER_PASS
	var value: Label = Ui.label(format % roundi(slider.value * scale), "Muted")
	slider.value_changed.connect(func(v: float) -> void:
		value.text = format % roundi(v * scale)
		Profile.settings[key] = v
		app.call("apply_settings"))
	slider.drag_ended.connect(func(_changed: bool) -> void: Profile.save())
	var row: HBoxContainer = _row(caption)
	row.add_child(slider)
	row.add_child(value)


func _exit_tree() -> void:
	Profile.save()
