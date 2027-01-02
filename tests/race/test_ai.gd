extends TestCase
## The AI finishes every track. Runs the stand-in vehicle step by step without
## physics, so barriers are not part of this; see test_race_flow for the scene.

const STEP: float = 1.0 / 30.0


func test_racing_line_stays_on_the_road() -> void:
	for track: Dictionary in Catalog.tracks():
		var path: TrackPath = TrackPath.from_track(track)
		var line := RacingLine.new(path)
		var widest: float = 0.0
		for offset: float in line.offsets:
			widest = maxf(widest, absf(offset))
		assert_true(widest <= path.width * 0.5 - 1.9, "%s: %.1f" % [track["id"], widest])


func test_a_long_line_in_blocks_equals_one_in_a_piece() -> void:
	var path: TrackPath = TrackPath.from_track(Catalog.track("b14_long"))
	assert_true(path.size() > RacingLine.LONG_POINTS)
	var blocks := RacingLine.new(path)
	var sides := PackedVector3Array()
	for i in path.size():
		sides.append(path.right(path.distance_of(i)))
	var whole: PackedFloat32Array = RacingLine._relaxed(path.points, sides, path.width * 0.5 - RacingLine.EDGE_MARGIN_M)
	var apart: float = 0.0
	for i in path.size():
		apart = maxf(apart, absf(whole[i] - blocks.offsets[i]))
	assert_true(apart < 0.02, "%.3f m apart" % apart)


## Courses up to this length are driven in one test; longer ones get a test each,
## because a test may take a minute at most.
const LONG_M: float = 5000.0


func test_ai_finishes_every_track() -> void:
	for track: Dictionary in Catalog.tracks():
		if float(track["length_m"]) <= LONG_M:
			_drive_both(track)


func test_ai_finishes_b14_mainhardt() -> void:
	_drive_both(Catalog.track("b14_mainhardt"))


func test_ai_finishes_b14_sulzbach() -> void:
	_drive_both(Catalog.track("b14_sulzbach"))


func test_ai_finishes_b14_winnenden() -> void:
	_drive_both(Catalog.track("b14_winnenden"))


## Its stages are driven above; here the joints between them and the finish. The whole race:
## tests/tracks/race_long.gd.
func test_ai_finishes_b14_long() -> void:
	var track: Dictionary = Catalog.track("b14_long")
	for section: Dictionary in track["sections"].slice(1):
		_drive_one_lap(track, "axon", int(section["from"]) - 120, 1200.0)
	_drive_one_lap(track, "lumo", int((track["checkpoints"] as Array).back()) - 200)


func test_no_long_course_is_left_out() -> void:
	for track: Dictionary in Catalog.tracks():
		if float(track["length_m"]) > LONG_M:
			assert_true(has_method("test_ai_finishes_" + str(track["id"])), str(track["id"]))


func _drive_both(track: Dictionary) -> void:
	for car_id: String in ["lumo", "axon"]:
		_drive_one_lap(track, car_id)


func test_after_the_finish_a_car_rolls_to_rest_on_the_road() -> void:
	var track: Dictionary = Catalog.track("harbor_night")
	var path: TrackPath = TrackPath.from_track(track)
	var car: Dictionary = Catalog.car("axon")
	car["model"] = ""
	var vehicle: Node3D = (load("res://src/race/placeholder/placeholder_vehicle.gd") as GDScript).new()
	vehicle.manual = true
	vehicle.ground_provider = func(at: Vector3) -> float: return path.sample(path.project(at)["s"]).y
	vehicle.setup(car, Color.RED)
	add_node(vehicle)
	var racer := Racer.new()
	racer.vehicle = vehicle
	var pose: Transform3D = AiDriver.pose_on_track(path, 20.0)
	vehicle.reset_to(pose)
	var rules := RaceRules.new(track, path, "circuit", 1)
	rules.add(racer, pose.origin)
	var driver := AiDriver.new(RacingLine.new(path), vehicle, car, AiPersona.make({}, "hard"), 0.0, 3)
	for i in 120:
		driver.drive(STEP, racer)
		vehicle.step(STEP)
		rules.advance(STEP, [vehicle.global_position])
	assert_true(vehicle.speed_kmh > 80.0, "at speed: %.0f" % vehicle.speed_kmh)
	var from: float = path.project(vehicle.global_position)["s"]
	driver.roll_out(racer, 120.0, 2.4)
	for i in 450:
		driver.drive(STEP, racer)
		vehicle.step(STEP)
		var at: Dictionary = path.project(vehicle.global_position)
		assert_true(absf(at["lateral"]) <= path.width * 0.5, "left the road: %.1f" % at["lateral"])
	assert_true(absf(vehicle.speed_kmh) < 8.0, "still rolling: %.0f km/h" % vehicle.speed_kmh)
	var rolled: float = fposmod(float(path.project(vehicle.global_position)["s"]) - from, path.length)
	assert_true(rolled > 40.0 and rolled < 160.0, "came to rest after %.0f m" % rolled)


## `from`: index on the line to start at instead of the grid; `metres`: how far instead of the finish.
func _drive_one_lap(track: Dictionary, car_id: String, from: int = -1, metres: float = INF) -> void:
	var path: TrackPath = TrackPath.from_track(track)
	var mode: String = "sprint" if not path.closed else "circuit"
	var rules := RaceRules.new(track, path, mode, 1)
	var car: Dictionary = Catalog.car(car_id)
	car["model"] = ""  # the stand-in body is enough here
	var vehicle: Node3D = (load("res://src/race/placeholder/placeholder_vehicle.gd") as GDScript).new()
	vehicle.manual = true
	vehicle.ground_provider = func(at: Vector3) -> float: return path.sample(path.project(at)["s"]).y
	vehicle.setup(car, Color.RED)
	add_node(vehicle)
	var slot: Dictionary = track["start_grid"][0]
	var pose := Transform3D(Basis(Vector3.UP, deg_to_rad(float(slot["yaw_deg"]))),
			Vector3(slot["pos"][0], slot["pos"][1], slot["pos"][2]))
	if from >= 0:
		pose = AiDriver.pose_on_track(path, path.distance_of(from))
	vehicle.reset_to(pose)
	var racer := Racer.new()
	racer.vehicle = vehicle
	rules.add(racer, pose.origin)
	if metres < INF:
		rules.finish_distance = racer.progress + metres
	var driver := AiDriver.new(RacingLine.new(path), vehicle, car, AiPersona.make({}, "medium"), 0.0, 7)
	var widest: float = 0.0
	var limit: float = rules.finish_distance / 18.0
	var worst: String = ""
	while not racer.finished and rules.time < limit:
		driver.drive(STEP, racer)
		vehicle.step(STEP)
		rules.advance(STEP, [vehicle.global_position])
		if absf(racer.lateral) > widest:
			widest = absf(racer.lateral)
			worst = "at s=%.0f, %.0f km/h" % [racer.s, vehicle.speed_kmh]
	var name: String = "%s/%s" % [track["id"], car_id]
	assert_true(racer.finished, "%s not finished, %.0f of %.0f m" % [name, racer.progress, rules.finish_distance])
	assert_eq(driver.resets, 0, name)
	assert_true(widest <= path.width * 0.5, "%s left the road: %.1f m" % [name, widest])
	print("      %s: %.1f s, max offset %.1f m %s" % [name, rules.time, widest, worst])
