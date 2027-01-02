extends SceneTree
## Loads every track from the exported game (not from the project) and looks for ground under the
## start grid and along the whole road. Run by check_export.sh.

const STEP: int = 10
## Generated roads load their ground while the car drives. For each place it gets this long.
const WAIT_S: float = 20.0


func _initialize() -> void:
	var failed: int = 0
	var only: PackedStringArray = OS.get_cmdline_user_args()
	for file: String in DirAccess.get_files_at("res://data/tracks"):
		if file.get_extension() != "json" or (not only.is_empty() and not file.get_basename() in only):
			continue
		var track: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/tracks/" + file))
		var good: bool = false
		if track.has("stages") or str(track.get("kit", "")) == "open_road":
			good = await _check_streamed(track)
		else:
			good = await _check(track)
		if not good:
			failed += 1
	quit(1 if failed > 0 else 0)


func _check(track: Dictionary) -> bool:
	var scene := load(str(track["model"])) as PackedScene
	if scene == null:
		print("FAIL %s: the model does not load" % track["id"])
		return false
	var world := scene.instantiate() as Node3D
	root.add_child(world)
	await physics_frame
	await physics_frame
	var space: PhysicsDirectSpaceState3D = root.get_world_3d().direct_space_state
	var places: Array = []
	for slot: Dictionary in track["start_grid"]:
		places.append(slot["pos"])
	var line: Array = track["centerline"]
	# the very first and last point lie exactly on the edge of the built ground
	for i: int in range(1, line.size() - 1, STEP):
		places.append(line[i])
	var holes: int = 0
	var first: Variant = null
	for place: Array in places:
		var at := Vector3(place[0], place[1], place[2])
		var ray := PhysicsRayQueryParameters3D.create(at + Vector3.UP * 2.0, at + Vector3.DOWN * 2.0)
		if space.intersect_ray(ray).is_empty():
			holes += 1
			if first == null:
				first = at
	var visible_start: bool = not world.has_method("loaded_chunks") or not (world.call("loaded_chunks") as Array).is_empty()
	var good: bool = holes == 0 and visible_start
	print("%s %s: %d of %d places without ground%s%s" % ["ok  " if good else "FAIL", track["id"], holes,
			places.size(), "" if first == null else ", first at %s" % first,
			"" if visible_start else ", nothing to see at the start"])
	world.free()
	return good


## Generated roads load along the way: a car that moves along the road must find ground everywhere.
func _check_streamed(track: Dictionary) -> bool:
	if track.has("stages"):
		var problem: String = load("res://src/race/long_track.gd").call("compose", track, func(id: String) -> Dictionary:
			return JSON.parse_string(FileAccess.get_file_as_string("res://data/tracks/%s.json" % id)))
		if not problem.is_empty():
			print("FAIL %s: %s" % [track["id"], problem])
			return false
	var line: Array = track["centerline"]
	var start: Array = track["start_grid"][0]["pos"]
	var world := (load(str(track["model"])) as PackedScene).instantiate() as Node3D
	world.call("prepare", track, Vector3(start[0], start[1], start[2]))
	root.add_child(world)
	Engine.physics_ticks_per_second = 600
	await physics_frame
	await physics_frame
	var visible_start: bool = not (world.call("loaded_chunks") as Array).is_empty()
	var space: PhysicsDirectSpaceState3D = root.get_world_3d().direct_space_state
	var holes: int = 0
	var first: Variant = null
	var count: int = 0
	var most: int = 0
	for i: int in range(1, line.size() - 1, STEP):
		var at := Vector3(line[i][0], line[i][1], line[i][2])
		world.call("set_cars", PackedVector3Array([at]))
		var ray := PhysicsRayQueryParameters3D.create(at + Vector3.UP * 2.0, at + Vector3.DOWN * 2.0)
		var until: int = Time.get_ticks_msec() + int(WAIT_S * 1000.0)
		count += 1
		while space.intersect_ray(ray).is_empty() and Time.get_ticks_msec() < until:
			await physics_frame
		most = maxi(most, world.call("sections_loaded"))
		if space.intersect_ray(ray).is_empty():
			holes += 1
			first = at if first == null else first
	var good: bool = holes == 0 and visible_start
	print("%s %s: %d of %d places without ground%s%s, at most %d of %d sections loaded" % ["ok  " if good else "FAIL",
			track["id"], holes, count, "" if first == null else ", first at %s" % first,
			"" if visible_start else ", nothing to see at the start", most, (world.get("sections") as Array).size()])
	world.free()
	return good
