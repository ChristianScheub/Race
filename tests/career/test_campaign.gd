extends TestCase

var _profile: Node


func before_each() -> void:
	_profile = (load("res://src/career/profile.gd") as GDScript).new()
	_profile.save_path = "user://test_campaign.json"
	add_node(_profile)
	_profile.reset()


func after_each() -> void:
	DirAccess.remove_absolute("user://test_campaign.json")


## A result that passes `event`.
func _win(event: Dictionary) -> Dictionary:
	var result: Dictionary = {"mode": event["mode"], "finished": true, "place": 1, "time": 10.0,
			"score": 1000000, "difficulty": "medium", "targets": [20.0, 30.0, 40.0], "ghost_time": 20.0,
			"laps": event["laps"], "racers": [{"is_player": true, "name": "Du"}]}
	for rival: String in event["rivals"]:
		result["racers"].append({"is_player": false, "name": rival, "driver": rival})
	return result


func test_data_is_consistent() -> void:
	var cast: Dictionary = Campaign.drivers()
	var seen: Dictionary = {}
	for chapter: Dictionary in Campaign.chapters():
		assert_true(chapter["gift"] == "" or Catalog.CAR_ORDER.has(chapter["gift"]), chapter["id"])
		for event: Dictionary in chapter["events"]:
			assert_false(seen.has(event["id"]), event["id"])
			seen[event["id"]] = true
			assert_true(RaceSetup.modes_for(Catalog.track(event["track_id"])["type"]).has(event["mode"]), event["id"])
			for rival: String in event["rivals"]:
				assert_true(cast.has(rival), "%s: %s" % [event["id"], rival])
			assert_true(event["rivals"].size() <= RaceSetup.MAX_OPPONENTS)
			for card: Dictionary in event.get("intro", []) + event.get("outro", []):
				assert_true(cast.has(card["who"]), "%s: card of %s" % [event["id"], card["who"]])


func test_story_can_be_won_and_hands_over_every_car() -> void:
	# Every car is either in the garage from the start or handed over once.
	var given: Array = _profile.owned.duplicate()
	for chapter: Dictionary in Campaign.chapters():
		if str(chapter["gift"]) != "":
			assert_false(given.has(chapter["gift"]), "%s hands over a car twice" % chapter["id"])
			given.append(chapter["gift"])
	var guard: int = 0
	while not Campaign.next_event(_profile.campaign).is_empty() and guard < 60:
		guard += 1
		var event: Dictionary = Campaign.next_event(_profile.campaign)
		var car_class: String = Campaign.chapter_of(event["id"])["class"]
		var owns_class: bool = Catalog.cars().any(func(c: Dictionary) -> bool:
			return c["class"] == car_class and _profile.owns(c["id"]))
		assert_true(owns_class, "no class %s car for %s" % [car_class, event["id"]])
		assert_true(Campaign.settle(_profile, event["id"], _win(event))["passed"], event["id"])
	assert_true(Campaign.next_event(_profile.campaign).is_empty())
	for id: String in Catalog.CAR_ORDER:
		assert_true(_profile.owns(id), id)


func test_duel_needs_the_win_and_later_events_stay_locked() -> void:
	var duel: Dictionary = Campaign.find_event("k1_d")
	var second: Dictionary = _win(duel)
	second["place"] = 2
	assert_false(Campaign.passed(duel, second))
	assert_false(Campaign.is_open("k1_d", _profile.campaign))
	assert_true(Campaign.is_open("p_1", _profile.campaign))


func test_lost_cup_restarts_without_cost() -> void:
	var done: Dictionary = {}
	for chapter: Dictionary in Campaign.chapters():
		if not chapter.get("cup", false):
			for event: Dictionary in chapter["events"]:
				done[event["id"]] = 1
	_profile.set_campaign({"done": done})
	var money: int = _profile.money
	for id: String in ["v_1", "v_2", "v_3"]:
		var event: Dictionary = Campaign.find_event(id)
		var result: Dictionary = _win(event)
		# The player always comes last.
		result["racers"].push_back(result["racers"].pop_front())
		result["place"] = result["racers"].size()
		Campaign.settle(_profile, id, result)
	assert_eq(Campaign.next_event(_profile.campaign)["id"], "v_1")
	assert_true(_profile.money >= money)


## Every event of the story on its own track: each named driver gets to the end.
func test_every_story_driver_arrives_on_every_track() -> void:
	var lines: Dictionary = {}
	var seen: Dictionary = {}
	for chapter: Dictionary in Campaign.chapters():
		for event: Dictionary in chapter["events"]:
			var track: Dictionary = Catalog.track(event["track_id"])
			for rival: String in event["rivals"]:
				var key: String = "%s/%s" % [track["id"], rival]
				if seen.has(key):
					continue
				seen[key] = true
				if not lines.has(track["id"]):
					lines[track["id"]] = RacingLine.new(TrackPath.from_track(track))
				_drive(track, lines[track["id"]], rival, key)
	for id: String in Catalog.TRACK_ORDER:
		assert_true(seen.keys().any(func(k: String) -> bool: return k.begins_with(id)), id + " is raced")


func _drive(track: Dictionary, line: RacingLine, rival: String, key: String) -> void:
	var path: TrackPath = line.path
	var rules := RaceRules.new(track, path, "circuit" if path.closed else "sprint", 1)
	var car: Dictionary = Catalog.car("lumo")
	car["model"] = ""
	var vehicle: Node3D = (load("res://src/race/placeholder/placeholder_vehicle.gd") as GDScript).new()
	vehicle.manual = true
	vehicle.ground_provider = func(at: Vector3) -> float: return path.sample(path.project(at)["s"]).y
	vehicle.setup(car, Color.RED)
	add_node(vehicle)
	vehicle.reset_to(AiDriver.pose_on_track(path, rules.start_s))
	var racer := Racer.new()
	racer.vehicle = vehicle
	rules.add(racer, vehicle.global_position)
	var driver := AiDriver.new(line, vehicle, car, AiPersona.make(Campaign.drivers()[rival], "medium"), 0.0, 11)
	while not racer.finished and rules.time < rules.finish_distance / 15.0:
		driver.drive(1.0 / 20.0, racer, rules)
		vehicle.step(1.0 / 20.0)
		rules.advance(1.0 / 20.0, [vehicle.global_position])
	assert_true(racer.finished, "%s stops at %.0f of %.0f m" % [key, racer.progress, rules.finish_distance])
	vehicle.queue_free()
