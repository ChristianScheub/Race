extends SceneTree
## Drives a camera along the whole track at every quality level with a magenta background and
## counts the magenta pixels below the horizon. "near" counts from three degrees down, where ground
## must be (a real hole); "far" from one degree down, which also catches falling land behind a crest.
## Run like preview.gd: godot -s res://holes.gd -- <output dir> <track id> [step percent]

const LOD_THRESHOLD := {"low": 4.0, "medium": 2.0, "high": 1.0, "ultra": 0.5}
const SIZE := Vector2i(640, 360)


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var out := args[0]
	var id := args[1]
	var step := float(args[2]) if args.size() > 2 else 2.0
	DirAccess.make_dir_recursive_absolute(out)
	root.size = SIZE
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/tracks/%s.json" % id))
	var line := PackedVector3Array()
	for p: Array in data["centerline"]:
		line.append(Vector3(p[0], p[1], p[2]))
	var closed: bool = data["type"] == "circuit"
	var along := PackedFloat32Array([0.0])
	for i: int in range(1, line.size() + (1 if closed else 0)):
		along.append(along[-1] + line[i - 1].distance_to(line[i % line.size()]))
	var length := along[-1]

	root.add_child((load(data["model"]) as PackedScene).instantiate())
	var environment := (load("res://assets/tracks/%s/%s_env.tscn" % [id, id]) as PackedScene).instantiate()
	root.add_child(environment)
	var camera := Camera3D.new()
	camera.far = 2500.0
	camera.keep_aspect = Camera3D.KEEP_WIDTH
	camera.fov = 65.0
	root.add_child(camera)
	camera.current = true

	var at := func(s: float) -> Vector3:
		s = fposmod(s, length) if closed else clampf(s, 0.0, length)
		var i := clampi(along.bsearch(s) - 1, 0, along.size() - 2)
		var span := maxf(along[i + 1] - along[i], 0.001)
		return line[i % line.size()].lerp(line[(i + 1) % line.size()], (s - along[i]) / span)

	var report: Array[String] = []
	for quality: String in LOD_THRESHOLD:
		environment.set("quality", "high" if quality == "ultra" else quality)
		root.mesh_lod_threshold = LOD_THRESHOLD[quality]
		var world := (environment.get_node("WorldEnvironment") as WorldEnvironment)
		var flat := Environment.new()
		flat.background_mode = Environment.BG_COLOR
		flat.background_color = Color(1, 0, 1)
		flat.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		flat.ambient_light_color = Color(0.6, 0.6, 0.6)
		world.environment = flat
		var worst := 0.0
		var far_places := 0
		var found := 0
		var percent := 0.0
		var course := float(data["length_m"])
		var start := 0.0 if closed else 70.0
		while percent <= (99.0 if closed else 110.0):
			var s := start + percent / 100.0 * (length if closed else course)
			var here: Vector3 = at.call(s)
			var ahead: Vector3 = (at.call(s + 6.0) - here).normalized()
			var back: Vector3 = (here - at.call(s - 6.0)).normalized() if ahead.length() < 0.5 else ahead
			var eye := here - back * 7.4 + Vector3.UP * 2.15
			camera.look_at_from_position(eye, here + back * 6.0 + Vector3.UP * 0.75)
			for i: int in 2:
				await process_frame
			await RenderingServer.frame_post_draw
			var image := root.get_texture().get_image()
			image.convert(Image.FORMAT_RGB8)
			var level := eye + Vector3(back.x, 0.0, back.z).normalized() * 5000.0
			var horizon := int(camera.unproject_position(level).y) + 9  # one degree below
			var bytes := image.get_data()
			var holes := 0
			var far := 0
			for y: int in range(clampi(horizon, 0, SIZE.y), SIZE.y):
				for x: int in SIZE.x:
					var o := (y * SIZE.x + x) * 3
					if bytes[o] > 200 and bytes[o + 1] < 70 and bytes[o + 2] > 200:
						far += 1
						if y >= horizon + 18:
							holes += 1
			if far > 12:
				far_places += 1
			if holes > 12:
				found += 1
				image.save_jpg("%s/%s_%s_p%03d.jpg" % [out, id, quality, int(percent)], 0.8)
				report.append("%s %s p%03d: %d pixels" % [id, quality, int(percent), holes])
			worst = maxf(worst, holes)
			percent += step
		print("HOLES %s %s: near %d places (worst %d px), far %d places" % [id, quality, found, int(worst), far_places])
	for entry: String in report:
		print(entry)
	quit()
