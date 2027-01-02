extends TestCase
## Origin shifting on long tracks: the same drive with and without a shift in the middle must give
## the same path, and nothing that is drawn may jump.

const FRAMES: int = 150
const SHIFT_AT: int = 60
const STEP := Vector3(-WorldShift.STEP_M, 0.0, WorldShift.STEP_M)


## Drives from the same place at 50 m/s for FRAMES physics frames; shifts once on request.
func _drive(with_shift: bool) -> Dictionary:
	seed(11)
	var race: Node = (load("res://scenes/race/race.tscn") as PackedScene).instantiate()
	race.set("config", {"track_id": "b14_long", "car_id": "lumo", "color": "#c8102e", "mode": "time_trial",
			"autopilot": true})
	tree.root.add_child(race)
	await wait_physics_frames(2)
	race.set("countdown", 0.0)
	var path: TrackPath = race.get("path")
	var player: Racer = race.get("player")
	var car: Vehicle = player.vehicle
	var camera: Camera3D = race.get("camera")
	car.controls_enabled = true
	player.index = path.segment_at(700.0)
	player.s = 700.0
	car.place_moving(AiDriver.pose_on_track(path, 700.0), 50.0)
	var log: Dictionary = {"path": [], "speed": [], "springs": [], "glide": 0.0, "camera": [], "shifts": 0}
	# By physics frame, not by drawn frame: a busy machine puts several into one.
	var tick := func() -> void:
		if (log["path"] as Array).size() == SHIFT_AT and with_shift:
			var vehicles: Array[Node3D] = [car]
			(race.get("_shift") as WorldShift).move_by(STEP, vehicles)
		log["path"].append(car.global_position + path.origin)
		log["speed"].append(car.linear_velocity)
		for wheel: Vehicle.Wheel in car.wheels:
			log["springs"].append(wheel.compression)
	tree.physics_frame.connect(tick)
	var last_drawn := Vector3.INF
	while (log["path"] as Array).size() < FRAMES:
		await tree.process_frame
		# What is drawn lies between the last two physics frames, before and after a shift alike.
		var drawn: Vector3 = car.get_global_transform_interpolated().origin
		var on: Vector3 = Geometry3D.get_closest_point_to_segment(drawn, car._pose_before.origin, car._pose_now.origin)
		log["glide"] = maxf(log["glide"], drawn.distance_to(on))
		# The camera still stands where it was for the frame before.
		if last_drawn != Vector3.INF:
			log["camera"].append([camera.global_position + path.origin - last_drawn, Time.get_ticks_usec()])
		last_drawn = drawn + path.origin
	tree.physics_frame.disconnect(tick)
	log["shifts"] = (race.get("_shift") as WorldShift).count
	tree.root.remove_child(race)
	race.queue_free()
	await wait_frames(2)
	return log


func test_same_drive_with_and_without_a_shift() -> void:
	var plain: Dictionary = await _drive(false)
	var moved: Dictionary = await _drive(true)
	assert_eq(plain["shifts"], 0)
	assert_true(int(moved["shifts"]) >= 1)
	var apart: float = 0.0
	var speed: float = 0.0
	var springs: float = 0.0
	for i in FRAMES:
		apart = maxf(apart, (plain["path"][i] as Vector3).distance_to(moved["path"][i]))
		speed = maxf(speed, (plain["speed"][i] as Vector3).distance_to(moved["speed"][i]))
	for i in (plain["springs"] as Array).size():
		springs = maxf(springs, absf(plain["springs"][i] - moved["springs"][i]))
	print("      shift: path %.2f mm, velocity %.4f m/s, springs %.3f mm, drawn beside its path %.3f mm" % [
			apart * 1000.0, speed, springs * 1000.0, moved["glide"] * 1000.0])
	assert_true((plain["path"][0] as Vector3).distance_to(plain["path"][-1]) > 80.0, "the car drove")
	assert_true(apart < 0.005, "path differs by %.1f mm" % (apart * 1000.0))
	assert_true(speed < 0.05, "velocity differs by %.3f m/s" % speed)
	assert_true(springs < 0.002, "springs differ by %.2f mm" % (springs * 1000.0))
	assert_true(moved["glide"] < 0.003, "the car is drawn %.1f mm beside its path" % (moved["glide"] * 1000.0))
	# Seen from the car the camera never moves faster than a few metres per second.
	var jump: float = 0.0
	var seen: Array = moved["camera"]
	for i in range(5, seen.size()):  # the first ones still see the car brought here
		var step: float = (seen[i][0] as Vector3).distance_to(seen[i - 1][0])
		jump = maxf(jump, step - 6.0 * (int(seen[i][1]) - int(seen[i - 1][1])) / 1e6)
	assert_true(jump < 0.15, "the camera jumps %.2f m against the car" % jump)


func test_the_shaders_patterns_fit_the_step() -> void:
	var shader: String = FileAccess.get_file_as_string("res://assets/tracks/_open_road/shaders/tiled.gdshaderinc")
	assert_true(shader.contains("WORLD_STEP = %.1f;" % WorldShift.STEP_M))


## Every generated road, not only the long one: the map's origin may be 30 km away.
func test_each_generated_road_starts_near_the_origin() -> void:
	for id: String in ["b14_long", "b14_mainhardt", "b14_winnenden"]:
		var race: Node = (load("res://scenes/race/race.tscn") as PackedScene).instantiate()
		race.set("config", {"track_id": id, "car_id": "lumo", "color": "#c8102e", "mode": "sprint", "opponents": 1})
		tree.root.add_child(race)
		await wait_physics_frames(20)
		var car: Vehicle = (race.get("player") as Racer).vehicle
		assert_true(car.global_position.length() < 1700.0, "%s: %s" % [id, car.global_position])
		assert_true(car.is_grounded(), id + " stands on the road")
		# The plants stand on the same ground as the road.
		await wait_frames(3)
		var kit: Node3D = tree.get_first_node_in_group("kit_manager")
		var lamps_or_plants: int = kit.get("_cells").size()
		assert_true(lamps_or_plants > 20, "%s: %d cells of plants" % [id, lamps_or_plants])
		assert_true(kit.get("_draws").size() > 0, id + " draws plants")
		tree.root.remove_child(race)
		race.queue_free()
		await wait_frames(2)


## After a long race that shifted, a track of the old kind lies where it always did.
func test_a_shift_leaves_nothing_behind_for_the_next_race() -> void:
	await _drive(true)
	var race: Node = (load("res://scenes/race/race.tscn") as PackedScene).instantiate()
	race.set("config", {"track_id": "harbor_night", "car_id": "lumo", "color": "#c8102e", "mode": "circuit", "opponents": 1})
	add_node(race)
	await wait_physics_frames(20)
	assert_eq((race.get("path") as TrackPath).origin, Vector3.ZERO)
	var grid: Array = Catalog.track("harbor_night")["start_grid"][1]["pos"]
	var car: Vehicle = (race.get("player") as Racer).vehicle
	assert_true(car.global_position.distance_to(Vector3(grid[0], grid[1], grid[2])) < 1.0, str(car.global_position))
	assert_true(car.is_grounded())


func test_everything_with_a_position_moves_along() -> void:
	var race: Node = (load("res://scenes/race/race.tscn") as PackedScene).instantiate()
	race.set("config", {"track_id": "b14_long", "car_id": "lumo", "color": "#c8102e", "mode": "sprint",
			"opponents": 2})
	add_node(race)
	await wait_physics_frames(3)
	var vehicles: Array[Node3D] = []
	for racer: Racer in (race.get("rules") as RaceRules).racers:
		vehicles.append(racer.vehicle)
	# A skid mark behind the first car.
	var effects: CarEffects = (vehicles[0] as Vehicle)._effects
	effects._quads.append(PackedVector3Array([Vector3.ZERO, Vector3.RIGHT, Vector3(1, 0, 1), Vector3.BACK]))
	effects._rebuild_marks()
	# All visible and solid nodes of the race, except those that hang below another one.
	var before: Dictionary = {}
	for node: Node in race.find_children("*", "Node3D", true, false):
		before[node] = (node as Node3D).global_position
	(race.get("_shift") as WorldShift).move_by(STEP, vehicles)
	await wait_frames(2)  # the kit follows in its next frame
	var wrong: PackedStringArray = []
	for node: Node in before:
		if not is_instance_valid(node) or not node.is_inside_tree():
			continue
		var gone: Vector3 = (before[node] as Vector3) - (node as Node3D).global_position
		if gone.distance_to(STEP) > 1.5:
			wrong.append("%s %s" % [race.get_path_to(node), gone])
	assert_eq(wrong, PackedStringArray(), "stayed behind")
	assert_true((effects._quads[0][0] + STEP).length() < 0.01, "skid marks")
	assert_true((race.get("_controls").get("_track") as PackedVector3Array)[0].distance_to(
			(race.get("path") as TrackPath).points[0]) < 0.001, "steering help")
	var space: PhysicsDirectSpaceState3D = tree.root.world_3d.direct_space_state
	for vehicle: Node3D in vehicles:
		var at: Vector3 = vehicle.global_position
		var query := PhysicsRayQueryParameters3D.create(at + Vector3.UP * 2.0, at + Vector3.DOWN * 2.0)
		query.exclude = vehicles.map(func(v: Node3D) -> RID: return (v as RigidBody3D).get_rid())
		assert_false(space.intersect_ray(query).is_empty(), "road below the car")
