extends TestCase
## Roads above and below the race road, and light in tunnels. No stage has them yet: a deck and a
## tunnel are added to the long track here.


func _race(track_change: Callable = Callable()) -> Node:
	var data: Dictionary = tree.root.get_node("GameData").get("_tracks")["b14_long"]
	if track_change.is_valid():
		track_change.call(data)
	var race: Node = (load("res://scenes/race/race.tscn") as PackedScene).instantiate()
	race.set("config", {"track_id": "b14_long", "car_id": "lumo", "color": "#c8102e", "mode": "sprint", "opponents": 1,
			"autopilot": true})
	add_node(race)
	await wait_physics_frames(3)
	return race


func after_each() -> void:
	(tree.root.get_node("GameData").get("_tracks")["b14_long"] as Dictionary).erase("tunnels")


func _deck(race: Node, s: float, height: float) -> void:
	var path: TrackPath = race.get("path")
	var deck := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(40.0, 0.8, 40.0)
	shape.shape = box
	deck.add_child(shape)
	deck.position = path.sample(s) + Vector3.UP * (height + 0.4)
	race.add_child(deck)


func test_a_rival_comes_back_below_a_bridge_not_on_it() -> void:
	var race: Node = await _race()
	var rules: RaceRules = race.get("rules")
	var path: TrackPath = race.get("path")
	var rival: Racer = rules.racers[0]
	_deck(race, 300.0, 4.6)
	await wait_physics_frames(2)
	rival.far.start()
	rival.far.s = 300.0
	assert_true(rival.far.stop([] as Array[Node3D]), "there is room")
	assert_true(absf(rival.vehicle.global_position.y - path.sample(300.0).y) < 0.5, "on the race road")


func test_a_car_on_the_road_below_is_put_back() -> void:
	var race: Node = await _race()
	race.set("countdown", -0.5)
	var rules: RaceRules = race.get("rules")
	var path: TrackPath = race.get("path")
	# a road 5 m below the race road, beside which the cars have fallen
	for racer: Racer in rules.racers:
		racer.vehicle.set("controls_enabled", true)
		racer.vehicle.set("gravity_scale", 0.0)
		racer.vehicle.global_position -= Vector3.UP * 5.0
	await wait_physics_frames(2)
	var rival: Racer = rules.racers[0]
	assert_eq(rival.driver.resets, 1, "the rival")
	assert_true(absf(rival.vehicle.global_position.y - path.sample(rival.s).y) < 1.0)
	var player: Racer = race.get("player")
	await wait_physics_frames(170)
	assert_true(absf(player.vehicle.global_position.y - path.sample(player.s).y) < 2.0, "the player")


func test_a_line_that_crosses_itself_keeps_its_level() -> void:
	# along x at height 0, a loop, and back along z 6 m higher through the same place
	var line := PackedVector3Array()
	for i in 41:
		line.append(Vector3(-100.0 + i * 5.0, 0.0, 0.0))
	for i in range(1, 30):
		var turn: float = i / 30.0 * PI * 1.5
		line.append(Vector3(100.0 + sin(turn) * 100.0, i * 0.2, -100.0 + cos(turn) * 100.0))
	for i in 41:
		line.append(Vector3(0.0, 6.0, -100.0 + i * 5.0))
	var path := TrackPath.new(line, false, 11.0)
	var below: Dictionary = path.project(Vector3(0.5, 0.3, 0.5))
	var above: Dictionary = path.project(Vector3(0.5, 6.3, 0.5))
	assert_true(below["index"] < 41, "below")
	assert_true(above["index"] > 60, "above")
	assert_eq(path.project(Vector3(0.5, 0.3, 0.5), below["index"])["index"], below["index"])


func test_light_and_rain_in_a_tunnel() -> void:
	var race: Node = await _race(func(data: Dictionary) -> void:
		data["tunnels"] = [{"from": 60, "to": 120}])
	var path: TrackPath = race.get("path")
	var tunnels: Tunnels = race.get_node("Tunnels")
	var middle: float = path.distance_of(90)
	assert_almost(tunnels.depth_at(path.distance_of(60) - 1.0), 0.0)
	assert_almost(tunnels.depth_at(path.distance_of(60) + 7.5), 0.5, 0.01)
	assert_almost(tunnels.depth_at(middle), 1.0)
	var lamps: PackedVector3Array = tunnels.lamps_near(middle, 4)
	assert_eq(lamps.size(), 4)
	for lamp: Vector3 in lamps:
		assert_almost(path.project(lamp)["distance"], Tunnels.HEIGHT_M - 0.5, 0.1)
	assert_eq(tunnels.lamps_near(path.distance_of(400), 4).size(), 0)
	var environment: Environment = (race.find_children("*", "WorldEnvironment", true, false)[0] as WorldEnvironment).environment
	var outside: float = environment.ambient_light_energy
	var player: Racer = race.get("player")
	(race.get("camera") as Node).process_mode = Node.PROCESS_MODE_DISABLED
	for stop: Array in [[middle, outside * Tunnels.LEFT], [path.distance_of(150), outside]]:
		player.index = path.segment_at(stop[0])
		(race.get("camera") as Node3D).global_position = path.sample(stop[0]) + Vector3.UP * 2.0
		await wait_frames(3)
		assert_almost(environment.ambient_light_energy, stop[1], 0.01)


func test_tunnels_of_the_stages_move_with_the_joined_line() -> void:
	var all: Array = [{"from": 50, "to": 80}, {"from": 190, "to": 215}, {"from": 230, "to": 240}]
	LongTrack._add_tunnels(all, [{"from": 0, "to": 15, "height_m": 5.0}, {"from": 30, "to": 40}], 200)
	assert_eq(all.map(func(t: Dictionary) -> Array: return [t["from"], t["to"]]), [[50, 80], [190, 215], [230, 240]])


func test_drift_medals_grow_with_the_road() -> void:
	assert_eq(RaceSetup.drift_targets(1), [9000, 5000, 2000])
	assert_eq(RaceSetup.drift_targets(3), [27000, 15000, 6000])
	assert_eq(RaceSetup.drift_targets(1, 32743.0), [29500, 16500, 6500])
	assert_eq(Career.medal_for({}, {"mode": "drift", "score": 10000, "targets": RaceSetup.drift_targets(1, 32743.0)}), 1)
	assert_eq(Career.medal_for({}, {"mode": "drift", "score": 10000, "targets": []}), 3)
