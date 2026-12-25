extends TestCase
## Loads each track the way the game does and checks it with real physics queries.
## The geometric checks on the .glb live in tools/blender/tracks/validate.py.

const IDS: Array[String] = ["harbor_night", "alpine_pass", "desert_loop"]


func _data(id: String) -> Dictionary:
	return JSON.parse_string(FileAccess.get_file_as_string("res://data/tracks/%s.json" % id))


func _point(p: Array) -> Vector3:
	return Vector3(p[0], p[1], p[2])


func _load_track(id: String) -> Node3D:
	var scene := (load(_data(id)["model"]) as PackedScene).instantiate() as Node3D
	add_node(scene)
	await wait_physics_frames(3)
	return scene


func test_data_matches_contract() -> void:
	for id: String in IDS:
		var data := _data(id)
		assert_eq(data["id"], id)
		assert_true(data["type"] in ["circuit", "sprint"], id)
		assert_true(data["environment"] in ["night", "day", "sunset"], id)
		assert_true(ResourceLoader.exists(data["model"]), id + " model")
		assert_eq((data["start_grid"] as Array).size(), 8, id + " grid")
		var line: Array = data["centerline"]
		for i: int in line.size() - 1:
			var gap := _point(line[i]).distance_to(_point(line[i + 1]))
			assert_true(gap > 4.0 and gap < 6.0, "%s spacing %d" % [id, i])


func test_road_is_drivable_along_the_centerline() -> void:
	for id: String in IDS:
		var track := await _load_track(id)
		var space := tree.root.world_3d.direct_space_state
		var misses := 0
		for raw: Array in _data(id)["centerline"]:
			var point := _point(raw)
			var query := PhysicsRayQueryParameters3D.create(point + Vector3.UP * 3.0, point + Vector3.DOWN * 3.0)
			var hit := space.intersect_ray(query)
			if hit.is_empty() or absf((hit["position"] as Vector3).y - point.y) > 0.15:
				misses += 1
		assert_eq(misses, 0, id + " centerline points without road")
		track.free()


func test_start_grid_is_free() -> void:
	for id: String in IDS:
		var track := await _load_track(id)
		var space := tree.root.world_3d.direct_space_state
		for slot: Dictionary in _data(id)["start_grid"]:
			var car := BoxShape3D.new()
			car.size = Vector3(2.2, 1.4, 4.8)
			var query := PhysicsShapeQueryParameters3D.new()
			query.shape = car
			var basis := Basis(Vector3.UP, deg_to_rad(float(slot["yaw_deg"])))
			query.transform = Transform3D(basis, _point(slot["pos"]) + Vector3.UP * 0.75)
			assert_eq(space.intersect_shape(query).size(), 0, id + " grid place blocked")
		track.free()


func test_barriers_close_both_sides() -> void:
	for id: String in IDS:
		var track := await _load_track(id)
		var space := tree.root.world_3d.direct_space_state
		var data := _data(id)
		var line: Array = data["centerline"]
		var reach: float = float(data["road_width_m"]) / 2.0 + 7.0
		var holes := 0
		for i: int in line.size() - 1:
			var here := _point(line[i]).lerp(_point(line[i + 1]), 0.5) + Vector3.UP * 0.5
			var right := (_point(line[i + 1]) - _point(line[i])).cross(Vector3.UP).normalized()
			for side: float in [-1.0, 1.0]:
				var query := PhysicsRayQueryParameters3D.create(here, here + right * side * reach)
				if space.intersect_ray(query).is_empty():
					holes += 1
		assert_eq(holes, 0, id + " barrier holes")
		track.free()


func test_repeated_props_are_batched() -> void:
	for id: String in IDS:
		var track := await _load_track(id)
		var batches := track.find_children("*", "MultiMeshInstance3D", false, false)
		assert_true(batches.size() > 0, id + " has batches")
		var empty := 0
		for node: Node in batches:
			var multi := (node as MultiMeshInstance3D).multimesh
			if multi.buffer.size() != multi.instance_count * 12 or multi.custom_aabb.size == Vector3.ZERO:
				empty += 1
		assert_eq(empty, 0, id + " empty batches")
		track.free()


func test_environment_scenes_load() -> void:
	for id: String in IDS:
		var scene := (load("res://assets/tracks/%s/%s_env.tscn" % [id, id]) as PackedScene).instantiate()
		add_node(scene)
		var world := scene.get_node("WorldEnvironment") as WorldEnvironment
		assert_true(world.environment.sky != null, id + " sky")
		assert_true(scene.get_node("Sun") is DirectionalLight3D, id + " sun")


func test_quality_steps_switch_the_lamps() -> void:
	for id: String in IDS:
		var scene := (load("res://assets/tracks/%s/%s_env.tscn" % [id, id]) as PackedScene).instantiate()
		add_node(scene)
		var lamps := scene.get_node("Lamps") as Node3D
		assert_true(lamps.visible, id + " high")
		scene.set("quality", "low")
		assert_false(lamps.visible, id + " low")


## A sprint must let the field roll out: road and data go on well past the finish.
func test_sprints_have_a_run_out_behind_the_finish() -> void:
	for id: String in IDS:
		var data: Dictionary = _data(id)
		if data["type"] != "sprint":
			continue
		var line: Array = data["centerline"]
		var finish: int = int((data["checkpoints"] as Array).back())
		var behind := 0.0
		for i: int in range(finish, line.size() - 1):
			behind += Vector3(line[i][0], line[i][1], line[i][2]).distance_to(Vector3(line[i + 1][0], line[i + 1][1], line[i + 1][2]))
		assert_true(behind >= 300.0, "%s run-out %.0f m" % [id, behind])
