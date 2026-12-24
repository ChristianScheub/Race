extends Screen
## Choice of car: one large picture per car with what matters in real units.


func _init() -> void:
	title = "AUTOS"
	car_framing = 2.0


func _build() -> void:
	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 16)
	grid.add_theme_constant_override("v_separation", 16)
	grid.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	body.add_child(grid)
	for car: Dictionary in Catalog.cars():
		var id: String = car["id"]
		var tuned: Dictionary = Profile.tuned(car)
		var line: String = "%s · %d km/h · 0–100: %s s" % [car["class"],
				roundi(float(tuned["top_speed_kmh"])), ("%.1f" % float(tuned["accel_0_100_s"])).replace(".", ",")]
		var card: PictureCard = PictureCard.make("car_" + id, str(car["name"]).to_upper(), line, func() -> void:
			app.call("go", "garage", {"car": id}))
		card.name = id
		# Only the hall of class C was rendered dim.
		card.exposure = 1.25 if car["class"] == "C" else 1.0
		card.size_flags_horizontal = SIZE_EXPAND_FILL
		card.size_flags_vertical = SIZE_EXPAND_FILL
		if Profile.owns(id):
			card.badge = "IM BESITZ" if Profile.selected_car != id else "AUSGEWÄHLT"
			var levels: Dictionary = Profile.upgrades_of(id)
			var built: int = 0
			for part: String in Upgrades.PARTS:
				built += Upgrades.level(levels, part)
			card.progress = float(built) / (Upgrades.PARTS.size() * Upgrades.MAX_LEVEL)
		else:
			card.locked = true
			card.badge = Ui.money(int(car["price"]))
		grid.add_child(card)
