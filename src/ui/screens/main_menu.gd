extends Screen
## The overview: the story as the large picture, series, garage and a quick
## race beside it. The quick race sits bottom right, under the thumb.


func _init() -> void:
	has_back = false
	title = "RACE"
	car_framing = 2.0  # pictures instead of the live car


func _build() -> void:
	for entry: Array in [["EINSTELLUNGEN", "settings", 244], ["CREDITS", "credits", 132]]:
		var target: String = entry[1]
		var button: Button = Ui.button(entry[0], func() -> void: app.call("go", target), "",
				Vector2(entry[2], 96))
		button.name = target
		button.add_theme_font_size_override("font_size", 26)
		header.add_child(button)
		header.move_child(button, header.get_child_count() - 2)

	var saved: Dictionary = SavedRace.read()
	if not saved.is_empty():
		var resume: Button = Ui.button("WEITERFAHREN  %d %%" % int(SavedRace.share(saved) * 100.0),
				func() -> void: app.call("resume_race"), "Primary", Vector2(300, 96))
		resume.name = "resume"
		resume.add_theme_font_size_override("font_size", 30)
		header.add_child(resume)
		header.move_child(resume, header.get_child_count() - 4)

	var layout: HBoxContainer = Ui.row(16)
	layout.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	body.add_child(layout)

	var chapters: Array = Campaign.chapters()
	var events: int = 0
	var done: int = 0
	var current: String = "Geschafft: alle Kapitel"
	for chapter: Dictionary in chapters:
		for event: Dictionary in chapter["events"]:
			events += 1
			if Campaign.stars(event["id"], Profile.campaign) > 0:
				done += 1
			elif current.begins_with("Geschafft"):
				current = str(chapter["title"])
	var story: PictureCard = _card("hero_campaign", "NACHTSCHICHT", current, "campaign")
	story.title_size = 64
	story.progress = float(done) / maxf(events, 1)
	story.badge = "KAMPAGNE · %d %%" % roundi(story.progress * 100.0)
	story.size_flags_horizontal = SIZE_EXPAND_FILL
	story.size_flags_stretch_ratio = 1.35
	layout.add_child(story)

	var side: VBoxContainer = Ui.column(16)
	side.size_flags_horizontal = SIZE_EXPAND_FILL
	layout.add_child(side)
	var medals: int = 0
	var possible: int = 0
	for series: Dictionary in Career.series():
		medals += Career.medal_count(series, Profile.medals)
		possible += series["events"].size() * 3
	var pair: HBoxContainer = Ui.row(16)
	pair.size_flags_vertical = SIZE_EXPAND_FILL
	side.add_child(pair)
	var cup: PictureCard = _card("hero_series", "SERIEN", "%d/%d Medaillen" % [medals, possible], "career")
	cup.progress = float(medals) / maxf(possible, 1)
	var cars: Array[Dictionary] = Catalog.cars()
	var owned: int = cars.filter(func(c: Dictionary) -> bool: return Profile.owns(c["id"])).size()
	var garage: PictureCard = _card("hero_garage", "GARAGE", "%d von %d Autos" % [owned, cars.size()], "garage")
	garage.progress = float(owned) / maxf(cars.size(), 1)
	for card: PictureCard in [cup, garage]:
		card.size_flags_horizontal = SIZE_EXPAND_FILL
		pair.add_child(card)
	var quick: PictureCard = _card("hero_quick_" + Profile.selected_car, "SCHNELLES RENNEN",
			str(Catalog.car(Profile.selected_car)["name"]), "quick_race")
	quick.badge = "RENNEN  ›"
	quick.size_flags_vertical = SIZE_EXPAND_FILL
	side.add_child(quick)


func _card(art: String, caption: String, line: String, target: String) -> PictureCard:
	var card: PictureCard = PictureCard.make(art, caption, line, func() -> void:
		app.call("go", "cars" if target == "garage" else target))
	card.name = target
	return card
