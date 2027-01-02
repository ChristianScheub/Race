extends SceneTree
## Driver views, a card picture or a panorama of the track (needs a display or Xvfb).
##   godot --path . --script res://tools/road_from_data/godot_pack/views.gd -- <track id> <folder> sheet|card|pano [s ...]

var _track: Dictionary
var _world: Node3D
var _camera := Camera3D.new()


func _initialize() -> void:
	_run.call_deferred()


func _at(s: float) -> Vector3:
	var line: Array = _track["centerline"]
	var i: int = clampi(int(s / 5.0), 0, line.size() - 2)
	var a := Vector3(line[i][0], line[i][1], line[i][2])
	var b := Vector3(line[i + 1][0], line[i + 1][1], line[i + 1][2])
	return a.lerp(b, clampf(s / 5.0 - i, 0.0, 1.0))


func _shot(path: String) -> void:
	for i: int in 16:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(path)


func _run() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	_track = JSON.parse_string(FileAccess.get_file_as_string("res://data/tracks/%s.json" % args[0]))
	var folder: String = args[1]
	var mode: String = args[2]
	DirAccess.make_dir_recursive_absolute(folder)
	_world = (load(_track["model"]) as PackedScene).instantiate()
	root.add_child(_world)
	var env: String = (_track["model"] as String).get_basename() + "_env.tscn"
	root.add_child((load(env) as PackedScene).instantiate())
	root.add_child(_camera)
	_camera.far = 2500.0
	_camera.make_current()
	var spots: Array = []
	for i: int in range(3, args.size()):
		spots.append(float(args[i]))
	if spots.is_empty():
		var total: float = (_track["centerline"] as Array).size() * 5.0
		for i: int in 24:
			spots.append(40.0 + i * (total - 120.0) / 24.0)
	var number: int = 0
	for s: float in spots:
		var here: Vector3 = _at(s)
		var ahead: Vector3 = (_at(s + 30.0) - here).normalized()
		_world.call("show_around", here)
		if mode == "pano":
			var faces: Array = [ahead, ahead.cross(Vector3.UP).normalized(), -ahead, -ahead.cross(Vector3.UP).normalized(),
					Vector3.UP, Vector3.DOWN]
			_camera.fov = 90.0
			for f: int in 6:
				var flat := Vector3(ahead.x, 0.0, ahead.z).normalized()
				var forward: Vector3 = [flat, flat.cross(Vector3.UP), -flat, -flat.cross(Vector3.UP), Vector3.UP,
						Vector3.DOWN][f]
				var up: Vector3 = Vector3.UP if f < 4 else (-flat if f == 4 else flat)
				_camera.look_at_from_position(here + Vector3.UP * 1.6, here + Vector3.UP * 1.6 + forward, up)
				await _shot(folder.path_join("face%d.png" % f))
		else:
			_camera.fov = 65.0 if mode == "sheet" else 55.0
			var eye: Vector3 = here + Vector3.UP * 2.1 - ahead * 4.0
			if mode == "card":
				eye = here + Vector3.UP * 7.0 - ahead * 14.0
			_camera.look_at_from_position(eye, here + ahead * 25.0 + Vector3.UP * 0.8)
			await _shot(folder.path_join("view%02d.png" % number))
		number += 1
	print("VIEWS done")
	quit(0)
