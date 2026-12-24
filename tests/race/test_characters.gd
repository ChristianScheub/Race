extends TestCase
## The drivers of the story behave measurably differently.

const STEP: float = 1.0 / 30.0

var _track: Dictionary
var _path: TrackPath
var _line: RacingLine


func before_each() -> void:
	_track = Catalog.tracks()[0]
	_path = TrackPath.from_track(_track)
	_line = RacingLine.new(_path)


func _vehicle(s: float) -> Node3D:
	var car: Dictionary = Catalog.car("lumo")
	car["model"] = ""
	var vehicle: Node3D = (load("res://src/race/placeholder/placeholder_vehicle.gd") as GDScript).new()
	vehicle.manual = true
	vehicle.ground_provider = func(at: Vector3) -> float: return _path.sample(_path.project(at)["s"]).y
	vehicle.setup(car, Color.RED)
	add_node(vehicle)
	vehicle.reset_to(AiDriver.pose_on_track(_path, s))
	return vehicle


## One lap of a driver from drivers.json; returns what can be measured.
func _lap(id: String) -> Dictionary:
	var rules := RaceRules.new(_track, _path, "circuit", 1)
	var vehicle: Node3D = _vehicle(rules.start_s)
	var racer := Racer.new()
	racer.vehicle = vehicle
	rules.add(racer, vehicle.global_position)
	var car: Dictionary = Catalog.car("lumo")
	var driver := AiDriver.new(_line, vehicle, car,
			AiPersona.make(Campaign.drivers()[id], "medium"), 0.0, 42)
	var deviation: float = 0.0
	var top: float = 0.0
	var samples: int = 0
	while not racer.finished and rules.time < 300.0:
		driver.drive(STEP, racer, rules)
		vehicle.step(STEP)
		rules.advance(STEP, [vehicle.global_position])
		var i: int = _path.segment_at(racer.s)
		deviation += absf(racer.lateral - _line.offsets[i])
		top = maxf(top, vehicle.speed_kmh)
		samples += 1
	assert_true(racer.finished, id + " finishes")
	return {"time": rules.time, "deviation": deviation / samples, "top": top,
			"mistakes": driver.mistakes, "resets": driver.resets}


func test_skill_line_and_errors_show_in_a_lap() -> void:
	var jonas: Dictionary = _lap("jonas")
	var nika: Dictionary = _lap("nika")
	var vito: Dictionary = _lap("vito")
	print("      jonas %s\n      nika %s\n      vito %s" % [jonas, nika, vito])
	assert_true(jonas["time"] > vito["time"] * 1.05, "the beginner is clearly slower than Vito")
	assert_true(jonas["time"] > nika["time"] * 1.03, "and than Nika")
	assert_true(nika["deviation"] < jonas["deviation"] * 0.8, "Nika keeps the line, Jonas does not")
	assert_true(jonas["mistakes"] > nika["mistakes"], "Jonas makes more mistakes")


func test_late_braker_brakes_later() -> void:
	var early: Dictionary = Campaign.drivers()["jonas"].duplicate()
	var late: Dictionary = early.duplicate()
	late["late_braking"] = 0.95
	var car: Dictionary = Catalog.car("lumo")
	var vehicle: Node3D = _vehicle(0.0)
	var a := AiDriver.new(_line, vehicle, car, AiPersona.make(early, "medium"), 0.0, 1)
	var b := AiDriver.new(_line, vehicle, car, AiPersona.make(late, "medium"), 0.0, 1)
	var higher: int = 0
	for i in _path.size():
		assert_true(b._speeds[i] >= a._speeds[i] - 0.01)
		if b._speeds[i] > a._speeds[i] + 1.0:
			higher += 1
	assert_true(higher > 10, "on the way into bends the late braker is still faster: %d" % higher)


## The side the driver `id` steers to with the player at `gap` metres and
## `lateral` metres to the side. Positive = right.
func _reaction(id: String, gap: float, lateral: float) -> float:
	var rules := RaceRules.new(_track, _path, "circuit", 3)
	var own := Racer.new()
	var player := Racer.new()
	player.is_player = true
	own.vehicle = _vehicle(100.0)
	player.vehicle = _vehicle(100.0 + gap)
	rules.racers = [own, player]
	own.progress = 100.0
	player.progress = 100.0 + gap
	player.lateral = lateral
	var driver := AiDriver.new(_line, own.vehicle, Catalog.car("lumo"),
			AiPersona.make(Campaign.drivers()[id], "medium"), 0.0, 3)
	return driver._side_step(own, rules, 0.0)


func test_blocking_pushing_and_giving_room() -> void:
	assert_true(_reaction("mara", -10.0, 3.0) > 2.0, "Mara moves in front of the player")
	assert_eq(_reaction("nika", -10.0, 3.0), 0.0, "Nika does not block")
	assert_true(_reaction("kaito", 2.0, 2.0) > 0.0, "Kaito steers into the car beside")
	assert_true(_reaction("jonas", 2.0, 2.0) < 0.0, "Jonas makes room")


func test_nitro_habits() -> void:
	var rules := RaceRules.new(_track, _path, "circuit", 1)
	var racer := Racer.new()
	var vehicle: Node3D = _vehicle(0.0)
	vehicle.nitro_charge = 0.4
	var habits: Dictionary = {}
	for id: String in ["kaito", "mara"]:
		var driver := AiDriver.new(_line, vehicle, Catalog.car("lumo"),
				AiPersona.make(Campaign.drivers()[id], "medium"), 0.0, 5)
		racer.progress = rules.finish_distance * 0.1
		habits[id + "_early"] = driver.wants_nitro(racer, rules, 0.0, 20.0, 50.0)
		racer.progress = rules.finish_distance * 0.85
		habits[id + "_late"] = driver.wants_nitro(racer, rules, 0.0, 20.0, 50.0)
	assert_true(habits["kaito_early"], "Kaito fires at once")
	assert_false(habits["mara_early"], "Mara saves it")
	assert_true(habits["mara_late"])


func test_difficulty_scales_skill_and_errors() -> void:
	var data: Dictionary = Campaign.drivers()["tarek"]
	var easy: AiPersona = AiPersona.make(data, "easy")
	var hard: AiPersona = AiPersona.make(data, "hard")
	assert_true(easy.skill < hard.skill)
	assert_true(easy.error_rate > hard.error_rate)
