extends Screen


func _init() -> void:
	has_back = false
	car_framing = 0.14


func _build() -> void:
	var menu: VBoxContainer = Ui.column(16)
	var bottom_row: HBoxContainer = Ui.row(16)
	for entry: Array in [["KAMPAGNE", "campaign", 392], ["SERIEN", "career", 392], ["GARAGE", "garage", 392],
			["EINSTELLUNGEN", "settings", 244], ["CREDITS", "credits", 132]]:
		var target: String = entry[1]
		var button: Button = Ui.button(entry[0], func() -> void: app.call("go", target), "", Vector2(entry[2], 96))
		button.name = target
		button.alignment = HORIZONTAL_ALIGNMENT_LEFT
		if target in ["settings", "credits"]:
			button.add_theme_font_size_override("font_size", 26)
			bottom_row.add_child(button)
		else:
			menu.add_child(button)
	menu.add_child(bottom_row)
	var logo: VBoxContainer = Ui.column(0)
	var word: Label = Ui.label("RACE", "Logo")
	word.add_theme_font_size_override("font_size", 112)
	logo.add_child(word)
	var claim: Label = Ui.label("STRASSEN BEI NACHT", "Accent")
	# Readable on the bright wall of the hall.
	claim.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
	claim.add_theme_constant_override("outline_size", 8)
	logo.add_child(claim)
	place(logo, PRESET_TOP_LEFT).position.y -= 112.0
	place(menu, PRESET_BOTTOM_LEFT)

	var car: Dictionary = Catalog.car(Profile.selected_car)
	var right: VBoxContainer = Ui.column(16)
	right.alignment = BoxContainer.ALIGNMENT_END
	right.add_child(Ui.label(str(car["name"]), "Title", HORIZONTAL_ALIGNMENT_RIGHT))
	right.add_child(Ui.label("Klasse %s" % car["class"], "Muted", HORIZONTAL_ALIGNMENT_RIGHT))
	var race: Button = Ui.button("RENNEN  ›", func() -> void: app.call("go", "quick_race"), "Primary", Vector2(440, 144))
	race.name = "quick_race"
	right.add_child(race)
	place(right, PRESET_BOTTOM_RIGHT)
