extends SceneTree
## Renders preview pictures of the imported tracks with the mobile renderer.
## Run through preview.sh. Arguments: <output dir> <track id>...

var _camera: Camera3D


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var out := args[0]
	root.size = Vector2i(1280, 720)
	root.msaa_3d = Viewport.MSAA_2X
	for id: String in args.slice(1):
		await _render_track(id, out)
	quit()


func _render_track(id: String, out: String) -> void:
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/tracks/%s.json" % id))
	var holder := Node3D.new()
	root.add_child(holder)
	holder.add_child((load(data["model"]) as PackedScene).instantiate())
	var env := (load("res://assets/tracks/%s/%s_env.tscn" % [id, id]) as PackedScene).instantiate()
	holder.add_child(env)
	_camera = Camera3D.new()
	_camera.far = 3000.0
	_camera.fov = 68.0
	holder.add_child(_camera)
	_camera.current = true

	var line := PackedVector3Array()
	for p: Array in data["centerline"]:
		line.append(Vector3(p[0], p[1], p[2]))
	var count := line.size()

	# driver's eye: the start grid, then points spread over the track
	var grid: Dictionary = data["start_grid"][3]
	var yaw := deg_to_rad(float(grid["yaw_deg"]))
	var pos := Vector3(grid["pos"][0], grid["pos"][1], grid["pos"][2])
	var forward := Vector3(-sin(yaw), 0, -cos(yaw))
	_camera.look_at_from_position(pos - forward * 4.0 + Vector3(0, 2.2, 0), pos + forward * 20.0 + Vector3(0, 1.0, 0))
	await _shot("%s/%s_start.jpg" % [out, id])
	var spots: Array = {"harbor_night": [0.13, 0.47, 0.72], "alpine_pass": [0.19, 0.44, 0.7],
			"desert_loop": [0.2, 0.52, 0.8]}[id]
	for n: int in spots.size():
		var i := int(float(spots[n]) * count)
		var here := line[i]
		var ahead := line[(i + 7) % count]
		var direction := (line[(i + 1) % count] - here).normalized()
		_camera.look_at_from_position(here - direction * 3.0 + Vector3(0, 2.0, 0), ahead + Vector3(0, 0.6, 0))
		await _shot("%s/%s_drive%d.jpg" % [out, id, n + 1])

	# map view from straight above
	var box := AABB(line[0], Vector3.ZERO)
	for p: Vector3 in line:
		box = box.expand(p)
	var centre := box.get_center()
	var world := env.get_node("WorldEnvironment") as WorldEnvironment
	var environment := world.environment.duplicate() as Environment
	environment.fog_enabled = false
	environment.ambient_light_energy *= 1.6
	world.environment = environment
	var sun := env.get_node("Sun") as DirectionalLight3D
	sun.directional_shadow_max_distance = 2500.0
	_camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	var tall := box.size.z > box.size.x
	var long_side := maxf(box.size.x, box.size.z) + 160.0
	var short_side := minf(box.size.x, box.size.z) + 160.0
	_camera.size = maxf(short_side, long_side * 9.0 / 16.0)
	_camera.look_at_from_position(centre + Vector3(0, 900, 0), centre, Vector3.RIGHT if tall else Vector3.FORWARD)
	await _shot("%s/%s_top.jpg" % [out, id])
	holder.queue_free()
	await process_frame


func _shot(path: String) -> void:
	for i: int in 8:
		await process_frame
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	image.save_jpg(path, 0.85)
	print("%s  draw calls %d, primitives %d" % [path,
			RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
			RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)])
