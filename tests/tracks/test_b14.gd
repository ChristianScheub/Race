extends TestCase
## The streamed B14 track: data, start, corridor and chunk loading. Its geometry over the
## whole length is checked by tools/road_from_data/check_track.py, a full race by race_b14.gd.

const ID: String = "b14_sulzbach"


func _data() -> Dictionary:
	return JSON.parse_string(FileAccess.get_file_as_string("res://data/tracks/%s.json" % ID))


func _point(p: Array) -> Vector3:
	return Vector3(p[0], p[1], p[2])


func _load_track() -> Node3D:
	var scene := (load(_data()["model"]) as PackedScene).instantiate() as Node3D
	add_node(scene)
	await wait_physics_frames(3)
	return scene


func test_data_matches_contract() -> void:
	var data := _data()
	assert_eq(data["id"], ID)
	assert_eq(data["type"], "sprint")
	assert_eq(data["environment"], "day")
	assert_eq((data["start_grid"] as Array).size(), 8)
	var line: Array = data["centerline"]
	for i: int in line.size() - 1:
		var gap := _point(line[i]).distance_to(_point(line[i + 1]))
		assert_true(gap > 4.0 and gap < 6.0, "spacing %d" % i)
	var checkpoints: Array = data["checkpoints"]
	assert_true(float(data["length_m"]) > 9500.0, "about 10 km")
	var behind: float = (line.size() - 1 - int(checkpoints.back())) * 5.0
	assert_true(behind >= 300.0, "run-out %.0f m" % behind)


func test_it_is_offered_in_quick_race_but_not_in_the_campaign() -> void:
	var ids: Array = Catalog.tracks().map(func(t: Dictionary) -> String: return t["id"])
	assert_true(ID in ids)
	for chapter: Dictionary in Campaign.chapters():
		for event: Dictionary in chapter["events"]:
			assert_true(event["track_id"] != ID, str(event.get("id", "")))


func test_start_grid_is_free_and_on_the_road() -> void:
	await _load_track()
	var space := tree.root.world_3d.direct_space_state
	for slot: Dictionary in _data()["start_grid"]:
		var down := PhysicsRayQueryParameters3D.create(_point(slot["pos"]) + Vector3.UP * 2.0,
				_point(slot["pos"]) + Vector3.DOWN * 2.0)
		assert_false(space.intersect_ray(down).is_empty(), "road below the grid place")
		var car := BoxShape3D.new()
		car.size = Vector3(2.2, 1.0, 4.8)
		var query := PhysicsShapeQueryParameters3D.new()
		query.shape = car
		query.transform = Transform3D(Basis(Vector3.UP, deg_to_rad(float(slot["yaw_deg"]))),
				_point(slot["pos"]) + Vector3.UP * 0.75)
		assert_eq(space.intersect_shape(query).size(), 0, "grid place blocked")


func test_road_and_barriers_along_the_whole_course() -> void:
	await _load_track()
	var space := tree.root.world_3d.direct_space_state
	var line: Array = _data()["centerline"]
	var misses := 0
	var holes := 0
	for i: int in line.size() - 1:
		var here := _point(line[i]).lerp(_point(line[i + 1]), 0.5)
		var query := PhysicsRayQueryParameters3D.create(here + Vector3.UP * 3.0, here + Vector3.DOWN * 3.0)
		var hit := space.intersect_ray(query)
		if hit.is_empty() or absf((hit["position"] as Vector3).y - here.y) > 0.15:
			misses += 1
		var right := (_point(line[i + 1]) - _point(line[i])).cross(Vector3.UP).normalized()
		for side: float in [-1.0, 1.0]:
			var eye := here + Vector3.UP * 0.5
			if space.intersect_ray(PhysicsRayQueryParameters3D.create(eye, eye + right * side * 12.0)).is_empty():
				holes += 1
	assert_eq(misses, 0, "centerline points without road")
	assert_eq(holes, 0, "barrier holes")


func test_chunks_follow_the_camera() -> void:
	var track := await _load_track()
	var start: Array = track.call("loaded_chunks")
	assert_true(not start.is_empty(), "the start is there")
	var first: int = start.min()
	assert_true(start.size() < 10, "only what is near: %d" % start.size())
	var line: Array = _data()["centerline"]
	var camera := Camera3D.new()
	camera.position = _point(line[line.size() - 5]) + Vector3.UP * 3.0
	add_node(camera)
	camera.make_current()
	for i: int in 600:
		await tree.process_frame
		var now: Array = track.call("loaded_chunks")
		if not first in now and now.size() >= 2:
			break
		OS.delay_msec(5)
	var end: Array = track.call("loaded_chunks")
	assert_false(first in end, "the start is freed")
	assert_true(end.size() >= 2, "the finish is loaded")


func test_environment_scene_lights_the_track() -> void:
	var scene := (load("res://assets/tracks/%s/%s_env.tscn" % [ID, ID]) as PackedScene).instantiate()
	add_node(scene)
	await wait_physics_frames(1)
	assert_true(scene.find_children("*", "WorldEnvironment", true, false).size() == 1)
	assert_true(scene.find_children("*", "DirectionalLight3D", true, false).size() >= 1)
