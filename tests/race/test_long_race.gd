extends TestCase
## The long race: composed data, sections coming and going, rivals with and without physics, split
## times, and driving on after the app was closed. A whole race is driven by tests/tracks/race_long.gd.

const ID: String = "b14_long"


func before_each() -> void:
	SavedRace.path = "user://test_long_race.json"
	SavedRace.clear()


func after_each() -> void:
	SavedRace.clear()
	SavedRace.path = "user://long_race.json"
	FarDrive.real_m = 600.0
	FarDrive.far_m = 750.0


func _race(opponents: int, resume: Dictionary = {}) -> Node:
	var race: Node = (load("res://scenes/race/race.tscn") as PackedScene).instantiate()
	var config: Dictionary = {"track_id": ID, "car_id": "lumo", "color": "#c8102e", "mode": "sprint",
			"opponents": opponents, "difficulty": "medium", "autopilot": true}
	if not resume.is_empty():
		config["resume"] = resume
	race.set("config", config)
	add_node(race)
	await wait_physics_frames(2)
	return race


func _start(race: Node) -> void:
	race.set("countdown", -0.5)
	for racer: Racer in (race.get("rules") as RaceRules).racers:
		racer.vehicle.set("controls_enabled", true)


func _put(race: Node, racer: Racer, progress: float, speed: float, lateral: float = 0.0) -> void:
	var path: TrackPath = race.get("path")
	racer.s = (race.get("rules") as RaceRules).start_s + progress
	racer.index = path.segment_at(racer.s)
	racer.progress = progress
	var pose: Transform3D = AiDriver.pose_on_track(path, racer.s)
	pose.origin += path.right(racer.s) * lateral - Vector3.UP * 0.4
	racer.vehicle.call("place_moving", pose, speed)


func test_stages_are_joined_without_a_gap_or_a_kink() -> void:
	var track: Dictionary = Catalog.track(ID)
	var path: TrackPath = TrackPath.from_track(track)
	for i in path.size() - 1:
		var step: float = path.points[i].distance_to(path.points[i + 1])
		if step < 2.5 or step > 8.0:
			fail("step of %.1f m at point %d" % [step, i])
	for section: Dictionary in track["sections"]:
		var at: int = int(section["from"])
		if at > 0:
			var turn: float = (path.points[at] - path.points[at - 1]).angle_to(path.points[at + 2] - path.points[at + 1])
			assert_true(rad_to_deg(turn) < 6.0, "%s: kink of %.1f degrees" % [section["folder"], rad_to_deg(turn)])
	var stages: Array = track["stages"]
	var first: Dictionary = Catalog.track(stages[0]["id"])
	assert_eq(track["start_grid"], first["start_grid"])
	var last: Array = Catalog.track(stages[-1]["id"])["centerline"]
	assert_eq((track["centerline"] as Array).back(), last.back(), "ends like the last stage")
	assert_true(float(track["length_m"]) > 30000.0)
	var before: float = 0.0
	for split: Dictionary in RaceRules.new(track, path, "sprint", 1).splits:
		assert_true(split["distance"] > before, str(split["name"]))
		before = split["distance"]


func test_a_stage_that_does_not_fit_is_reported() -> void:
	var stages: Dictionary = {"a": Catalog.track("b14_mainhardt"), "b": Catalog.track("b14_winnenden")}
	var entry: Dictionary = {"stages": [{"id": "a"}, {"id": "b"}]}
	assert_true(LongTrack.compose(entry, func(id: String) -> Dictionary: return stages[id]).contains("does not touch"))


func test_sections_come_and_go_with_the_cars() -> void:
	var track: Dictionary = Catalog.track(ID)
	var path: TrackPath = TrackPath.from_track(track)
	var world: Node3D = (load(track["model"]) as PackedScene).instantiate()
	world.call("prepare", track, path.sample(200.0))
	add_node(world)
	var camera := Camera3D.new()
	add_node(camera)
	camera.make_current()
	assert_eq(world.call("sections_loaded"), 1, "at the start")
	assert_true(world.call("has_ground", path.sample(200.0)))
	assert_false(world.call("has_ground", path.sample(3000.0)))
	# Just before the border both are there, in the middle of the second one only that one.
	var border: float = path.distance_of(int(track["sections"][1]["from"]))
	for stop: Array in [[border - 200.0, [0, 1]], [border + 5000.0, [1]]]:
		var at: Vector3 = path.sample(stop[0])
		camera.position = at + Vector3.UP * 2.0
		world.call("set_cars", PackedVector3Array([at]))
		for i in 900:
			await tree.physics_frame
			if _ready_sections(world) == stop[1] and world.call("has_ground", at):
				break
		assert_eq(_ready_sections(world), stop[1], "at %.0f m" % stop[0])
		assert_true(world.call("has_ground", at), "ground at %.0f m" % stop[0])
		assert_true(int(world.call("pieces_loaded")) < 8, "%d pieces" % world.call("pieces_loaded"))


## Single stages use the same world: in a race only what is near is there, without one everything.
func test_a_single_stage_loads_only_what_is_near() -> void:
	var race: Node = (load("res://scenes/race/race.tscn") as PackedScene).instantiate()
	race.set("config", {"track_id": "b14_sulzbach", "car_id": "lumo", "color": "#c8102e", "mode": "sprint", "opponents": 7})
	add_node(race)
	await wait_physics_frames(10)
	var world: Node = race.get("_sections")
	assert_eq((world.get("sections") as Array).size(), 3, "the stage and its neighbours")
	assert_true(int(world.call("sections_loaded")) < 3)
	assert_true(int(world.call("pieces_loaded")) < 8, "%d pieces" % world.call("pieces_loaded"))
	for racer: Racer in (race.get("rules") as RaceRules).racers:
		assert_true(racer.far == null, "every rival stays a real car")
		assert_true(world.call("has_ground", racer.vehicle.global_position), racer.name)
	var whole: Node3D = (load(Catalog.track("b14_sulzbach")["model"]) as PackedScene).instantiate()
	add_node(whole)
	assert_eq(whole.call("sections_loaded"), 3)
	assert_true(int(whole.call("pieces_loaded")) > 100, "%d pieces" % whole.call("pieces_loaded"))


## The camera must not stand somewhere else in the first frame: the world would drop the start area.
func test_the_start_area_stays_from_the_first_frame_on() -> void:
	for id: String in [ID, "b14_sulzbach"]:
		var race: Node = (load("res://scenes/race/race.tscn") as PackedScene).instantiate()
		race.set("config", {"track_id": id, "car_id": "lumo", "color": "#c8102e", "mode": "sprint", "opponents": 1})
		tree.root.add_child(race)
		var world: Node = race.get("_sections")
		var first: Array = world.call("loaded_chunks")
		assert_true(first.size() > 1, id)
		for i in 30:
			await wait_frames(1)
			for number: int in first:
				if not number in world.call("loaded_chunks"):
					fail("%s: chunk %d dropped in frame %d" % [id, number, i])
		tree.root.remove_child(race)  # its camera would stay the active one
		race.queue_free()
		await wait_frames(2)


## The finish was moved in front of an unfinished tunnel; the gate has to stand there, on both tracks.
func test_the_gate_stands_at_the_finish() -> void:
	for id: String in [ID, "b14_winnenden"]:
		var race: Node = (load("res://scenes/race/race.tscn") as PackedScene).instantiate()
		race.set("config", {"track_id": id, "car_id": "lumo", "color": "#c8102e", "mode": "sprint", "opponents": 0})
		tree.root.add_child(race)
		await wait_frames(2)
		var path: TrackPath = race.get("path")
		var rules: RaceRules = race.get("rules")
		var gate: Node3D = race.find_child("FinishGate", true, false)
		assert_true(gate != null, id)
		if gate != null:
			assert_true(gate.global_position.distance_to(path.sample(rules.start_s + rules.finish_distance)) < 0.05, id)
		assert_true(path.length - rules.start_s - rules.finish_distance > 950.0, "the road goes on behind it")
		tree.root.remove_child(race)
		race.queue_free()
		await wait_frames(2)


func _ready_sections(world: Node) -> Array:
	var ready: Array = []
	for k: int in (world.get("_sections") as Array).size():
		if int(world.get("_sections")[k].get("state")) == 3:
			ready.append(k)
	return ready


func test_a_far_rival_drives_on_without_physics_and_comes_back() -> void:
	FarDrive.far_m = 120.0
	FarDrive.real_m = 90.0
	var race: Node = await _race(2)
	_start(race)
	var rules: RaceRules = race.get("rules")
	var player: Racer = race.get("player")
	_put(race, player, 300.0, 30.0)
	_put(race, rules.racers[0], 400.0, 30.0)
	_put(race, rules.racers[1], 408.0, 30.0)
	var rival: Racer = rules.racers[0]
	var was_far: bool = false
	var back: bool = false
	var last: float = rival.progress
	for i in 900:
		# The player first stands, then comes closer quickly.
		if not was_far:
			player.driver.boost = 0.1
		await tree.physics_frame
		assert_true(absf(rival.progress - last) < 2.0, "moved %.1f m at once" % (rival.progress - last))
		last = rival.progress
		if rival.far.on and not was_far:
			was_far = true
			assert_false(rival.vehicle.visible)
			await wait_physics_frames(20)
			last = rival.progress
			assert_true(rival.far.speed > 10.0, "drives on")
			_put(race, player, rival.progress - 60.0, 30.0)
			player.driver.boost = 1.0
		elif was_far and not rival.far.on and not rules.racers[1].far.on:
			back = true
			break
	assert_true(was_far, "turned into a far car")
	assert_true(back, "and back")
	await wait_physics_frames(10)
	var car: Vehicle = rival.vehicle
	assert_true(car.visible and car.is_grounded(), "stands on the road")
	assert_true(car.speed_kmh > 40.0, "%.0f km/h" % car.speed_kmh)
	assert_true(car.global_position.distance_to(rules.racers[1].vehicle.global_position) > 2.0, "the rivals do not overlap")
	assert_eq(rival.driver.resets, 0)


func test_split_times_at_the_towns() -> void:
	var race: Node = await _race(1)
	_start(race)
	var rules: RaceRules = race.get("rules")
	var player: Racer = race.get("player")
	var town: float = rules.splits[0]["distance"]
	_put(race, rules.racers[0], town - 30.0, 30.0, 2.0)
	_put(race, player, town - 60.0, 30.0, -2.0)
	rules.time = 50.0
	for i in 240:
		await tree.physics_frame
		if player.splits.size() == 1:
			break
	assert_eq(player.splits.size(), 1)
	assert_true(rules.split_gap(player, 0) > 0.3 and rules.split_gap(player, 0) < 3.0, "%.2f s" % rules.split_gap(player, 0))
	assert_almost(rules.split_gap(rules.racers[0], 0), 0.0)
	var message: String = race.get("hud").get("_view").message
	assert_true(message.begins_with(str(rules.splits[0]["name"]).to_upper()), message)


func test_the_race_goes_on_after_the_app_was_closed() -> void:
	var race: Node = await _race(3)
	_start(race)
	var rules: RaceRules = race.get("rules")
	var player: Racer = race.get("player")
	rules.time = 400.0
	_put(race, player, 15000.0, 40.0, 1.5)
	_put(race, rules.racers[0], 15030.0, 42.0, -2.0)
	_put(race, rules.racers[1], 17500.0, 45.0)
	rules.racers[2].finished = true
	rules.racers[2].finish_time = 390.0
	_put(race, rules.racers[2], rules.finish_distance + 100.0, 0.0)
	player.splits = PackedFloat32Array([50.0, 170.0, 350.0])
	player.vehicle.set("nitro_charge", 0.4)
	race.call("notification", Node.NOTIFICATION_APPLICATION_PAUSED)
	tree.paused = false
	tree.root.remove_child(race)
	await wait_frames(2)

	var saved: Dictionary = SavedRace.read()
	assert_false(saved.is_empty(), "written")
	assert_almost(SavedRace.share(saved), 15000.0 / rules.finish_distance, 0.001)
	var next: Node = await _race(3, saved)
	var again: RaceRules = next.get("rules")
	var me: Racer = next.get("player")
	assert_almost(again.time, 400.0, 0.1)
	assert_almost(me.progress, 15000.0, 1.0)
	assert_eq(me.splits.size(), 3)
	assert_true(again.racers[2].finished and again.place_of(again.racers[2]) == 1, "the winner stays the winner")
	assert_true(again.racers[1].far.on, "2.5 km ahead: no physics")
	assert_false(again.racers[0].far.on)
	assert_almost(float(me.vehicle.get("nitro_charge")), 0.4, 0.02)
	next.set("countdown", 0.001)
	await wait_physics_frames(3)
	assert_true(me.vehicle.speed_kmh > 120.0, "rolling start: %.0f km/h" % me.vehicle.speed_kmh)
	await wait_physics_frames(60)
	assert_true(me.progress > 15025.0 and me.progress < 15060.0, "drives on: %.0f" % me.progress)
	assert_true(again.racers[1].progress > 17530.0, "the far one too: %.0f" % again.racers[1].progress)
	assert_true((me.vehicle as Vehicle).is_grounded())


## Gold is a little slower than a good driver of the computer, and far faster than a share of top speed.
func test_time_trial_targets_fit_the_road() -> void:
	var track: Dictionary = Catalog.track(ID)
	var path: TrackPath = TrackPath.from_track(track)
	var rules := RaceRules.new(track, path, "time_trial", 1)
	var script: GDScript = load("res://src/race/race.gd")
	var targets: Array = script.call("long_targets", RacingLine.new(path), Catalog.car("strix"), rules.start_s, rules.finish_distance)
	var pace: float = rules.finish_distance / float(targets[0]) * 3.6
	assert_true(pace > 160.0 and pace < 200.0, "gold at %.0f km/h" % pace)
	assert_true(targets[0] < targets[1] and targets[1] < targets[2])


## Night and rain: the lamps, their light and the mirror images on the road move with the world.
func test_night_lamps_stay_over_the_road_after_a_shift() -> void:
	var race: Node = (load("res://scenes/race/race.tscn") as PackedScene).instantiate()
	race.set("config", {"track_id": ID, "car_id": "lumo", "color": "#c8102e", "mode": "sprint", "opponents": 1, "night": true,
			"resume": {"time": 430.0, "distance": RaceRules.new(Catalog.track(ID), TrackPath.from_track(Catalog.track(ID)), "sprint", 1)
			.finish_distance, "racers": [_standing(17950.0, false), _standing(17940.0, true)]}})
	add_node(race)
	await wait_frames(40)
	var path: TrackPath = race.get("path")
	var kit: Node3D = tree.get_first_node_in_group("kit_manager")
	var before: PackedVector3Array = kit.call("lamps")
	assert_true(before.size() > 5, "%d lamps in the village" % before.size())
	var step := Vector3(WorldShift.STEP_M, 0.0, -WorldShift.STEP_M)
	(race.get("_shift") as WorldShift).move_by(step, race.call("_vehicles"))
	await wait_frames(3)
	var near: int = 0
	for lamp: Vector3 in kit.call("lamps"):
		if path.project(lamp)["distance"] < 25.0:
			near += 1
	assert_true(near > 5, "%d lamps beside the road" % near)
	var lit: int = 0
	for light: Node in race.find_children("*", "SpotLight3D", true, false):
		var lamp := light as SpotLight3D
		if lamp.visible and not lamp.is_in_group("kit_headlights") and lamp.is_visible_in_tree():
			lit += 1
			assert_true(path.project(lamp.global_position)["distance"] < 25.0, "light at %s" % lamp.global_position)
	assert_true(lit > 0, "street lamps are lit")


func _standing(progress: float, is_player: bool) -> Dictionary:
	return {"is_player": is_player, "s": progress + 170.0, "progress": progress, "lateral": 0.0, "splits": [], "finished": false,
			"finish_time": 0.0, "nitro": 1.0, "speed": 0.0, "pace": 1.0}


func test_a_save_of_another_version_is_dropped() -> void:
	var file: FileAccess = FileAccess.open(SavedRace.path, FileAccess.WRITE)
	file.store_string('{"version": 0}')
	file.close()
	assert_eq(SavedRace.read(), {})
	assert_false(FileAccess.file_exists(SavedRace.path))
