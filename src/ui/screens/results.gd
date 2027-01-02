extends Screen
## Standings, medal and the money counting up. A tap skips the counting.

const COUNT_S: float = 1.4

var _money: Label
var _earned: int = 0
var _shown: float = 0.0


func _init() -> void:
	has_back = false
	car_framing = 0.15  # the car beside the headline


func _build() -> void:
	var result: Dictionary = params["result"]
	var reward: Dictionary = params["reward"]
	var mode: String = result["mode"]
	_earned = reward["money"]
	backdrop = str(result.get("track_id", "garage"))

	var layout: HBoxContainer = Ui.row(32)
	layout.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	body.add_child(layout)

	var story: Dictionary = params.get("story", {})
	var left: VBoxContainer = Ui.column(8)
	left.custom_minimum_size.x = 440
	left.add_child(Ui.label(headline(result, reward["medal"]), "Title"))
	if not story.is_empty():
		left.add_child(Ui.label("✔ Geschafft" if story["passed"] else "✘ Noch nicht geschafft – versuch es erneut", "Accent"))
		if str(story["gift"]) != "":
			left.add_child(Ui.label("★ Neues Auto: %s" % Catalog.car(story["gift"])["name"], "Accent"))
		if not (story["cup"] as Array).is_empty():
			var cast: Dictionary = Campaign.drivers()
			var lines: PackedStringArray = []
			for i in mini(3, story["cup"].size()):
				var entry: Dictionary = story["cup"][i]
				var who: String = "Du" if entry["who"] == Campaign.PLAYER else str(cast.get(entry["who"], {}).get("name", entry["who"]))
				lines.append("%d. %s  %d P" % [i + 1, who, entry["points"]])
			left.add_child(Ui.label("Cup-Stand\n" + "\n".join(lines), "Muted"))
	var medal: Medal = Medal.make(reward["medal"], 144.0)
	medal.size_flags_horizontal = SIZE_SHRINK_BEGIN
	left.add_child(medal)
	if mode == "drift":
		left.add_child(Ui.label("%d Punkte" % result["score"], "Number"))
	elif result["finished"]:
		left.add_child(Ui.label(Hud.format_time(result["time"]), "Number"))
	if reward["record"]:
		left.add_child(Ui.label("★ NEUE BESTLEISTUNG", "Accent"))
	left.add_child(Ui.spacer())
	left.add_child(Ui.label("Belohnung", "Muted"))
	_money = Ui.label("+ 0 Cr", "Title")
	_money.add_theme_color_override("font_color", UiTheme.GOLD)
	left.add_child(_money)
	var backing := PanelContainer.new()
	backing.add_child(left)
	layout.add_child(backing)

	var right: VBoxContainer = Ui.column(16)
	right.size_flags_horizontal = SIZE_EXPAND_FILL
	layout.add_child(right)
	var above := Control.new()
	above.size_flags_vertical = SIZE_EXPAND_FILL
	right.add_child(above)
	# The picture first; the standings come on request.
	var scroll := ScrollContainer.new()
	scroll.name = "standings"
	scroll.visible = false
	scroll.size_flags_vertical = SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	right.add_child(scroll)
	var panel := PanelContainer.new()
	# Solid: the car behind must not shine through the standings.
	panel.add_theme_stylebox_override("panel", UiTheme.box(UiTheme.PANEL_SOLID, Color(1, 1, 1, 0.18), 0.0, 8, 4.0))
	panel.size_flags_horizontal = SIZE_EXPAND_FILL
	scroll.add_child(panel)
	var table: VBoxContainer = Ui.column(8)
	panel.add_child(table)
	if result["racers"].size() > 1:
		for i in result["racers"].size():
			var racer: Dictionary = result["racers"][i]
			var row: HBoxContainer = Ui.row(8)
			var tint: String = "Accent" if racer["is_player"] else "Heading"
			var place_label: Label = Ui.label("%d." % (i + 1), tint)
			place_label.custom_minimum_size.x = 44
			row.add_child(place_label)
			var who: Label = Ui.label("%s%s" % ["▶ " if racer["is_player"] else "", racer["name"]], tint)
			who.size_flags_horizontal = SIZE_EXPAND_FILL
			row.add_child(who)
			row.add_child(Ui.label(str(Catalog.car(racer["car_id"])["name"]), "Muted"))
			var time: Label = Ui.label("raus" if racer["eliminated"] else
					("—" if mode == "elimination" else Hud.format_time(racer["time"])), tint, HORIZONTAL_ALIGNMENT_RIGHT)
			time.custom_minimum_size.x = 132
			row.add_child(time)
			if racer["is_player"]:
				# The own line stands out by size and a plate, not by colour alone.
				for label: Label in [place_label, who, time]:
					label.add_theme_font_size_override("font_size", 40)
				var plate := PanelContainer.new()
				plate.add_theme_stylebox_override("panel", UiTheme.box(Color(1.0, 0.39, 0.08, 0.22), UiTheme.ACCENT, 0.0, 6, 4.0))
				plate.add_child(row)
				table.add_child(plate)
			else:
				table.add_child(row)
	else:
		var targets: Array = result.get("targets", [])
		if mode == "drift" and targets.is_empty():
			targets = RaceSetup.drift_targets(result["laps"])
		if params.has("event_targets") and not (params["event_targets"] as Array).is_empty():
			targets = params["event_targets"]
		table.add_child(Ui.label("MEDAILLENZIELE", "Accent"))
		for i in targets.size():
			var row: HBoxContainer = Ui.row(24)
			row.add_child(Medal.make(3 - i, 56.0))
			row.add_child(Ui.label("%d Punkte" % targets[i] if mode == "drift" else Hud.format_time(targets[i]), "Heading"))
			table.add_child(row)

	if not (result.get("splits", []) as Array).is_empty():
		_add_splits(table, result["splits"])

	var buttons: HBoxContainer = Ui.row(16)
	buttons.alignment = BoxContainer.ALIGNMENT_END
	var table_button: Button = Ui.button("TABELLE" if result["racers"].size() > 1 else "ZIELE", func() -> void:
		scroll.visible = not scroll.visible
		above.visible = not scroll.visible, "", Vector2(160, 120))
	table_button.name = "table"
	buttons.add_child(table_button)
	var again: Button = Ui.button("NOCHMAL", func() -> void: app.call("restart_race"), "", Vector2(200, 120))
	again.name = "again"
	buttons.add_child(again)
	var next: Button = Ui.button("WEITER  ›", func() -> void: app.call("leave_results"), "Primary", Vector2(280, 120))
	next.name = "continue"
	buttons.add_child(next)
	right.add_child(buttons)


## Split times in two columns, each with the time behind the best car there.
func _add_splits(table: VBoxContainer, splits: Array) -> void:
	table.add_child(Ui.label("ZWISCHENZEITEN  ·  RÜCKSTAND", "Accent"))
	var grid := GridContainer.new()
	grid.name = "splits"
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", 40)
	grid.add_theme_constant_override("v_separation", 0)
	table.add_child(grid)
	for split: Dictionary in splits:
		var row: HBoxContainer = Ui.row(8)
		row.size_flags_horizontal = SIZE_EXPAND_FILL
		var town: Label = Ui.label(str(split["name"]), "Muted")
		town.size_flags_horizontal = SIZE_EXPAND_FILL
		row.add_child(town)
		row.add_child(Ui.label(Hud.format_time(split["time"]), "Heading"))
		var gap: float = split["gap"]
		var behind: Label = Ui.label("+" + Hud.format_time(gap) if gap > 0.0 else "Bester",
				"Muted" if gap > 0.0 else "Accent", HORIZONTAL_ALIGNMENT_RIGHT)
		behind.custom_minimum_size.x = 104
		row.add_child(behind)
		grid.add_child(row)


static func headline(result: Dictionary, medal: int) -> String:
	if result["mode"] in ["drift", "time_trial"]:
		return ["GESCHAFFT", "BRONZE", "SILBER", "GOLD"][medal]
	if not result["finished"]:
		return "AUSGESCHIEDEN" if result["mode"] == "elimination" else "NICHT IM ZIEL"
	return "SIEG!" if result["place"] == 1 else "PLATZ %d" % result["place"]


func _input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed:
		_shown = _earned


func _process(delta: float) -> void:
	_shown = minf(_earned, _shown + delta * maxf(_earned, 1) / COUNT_S)
	_money.text = "+ " + Ui.money(int(_shown))
