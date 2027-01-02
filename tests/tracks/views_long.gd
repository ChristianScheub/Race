extends SceneTree
## Pictures and costs of the long track at fixed places, as the chase camera sees them, for every
## quality level. Needs a (software) GPU:
##   xvfb-run -a godot --path . --rendering-method mobile --resolution 960x540
##       --script res://tests/tracks/views_long.gd -- <out dir> <levels, e.g. 0,2> <metres along the line>...

var Kit: GDScript = load("res://assets/tracks/_open_road/kit.gd")


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	var track: Dictionary = root.get_node("GameData").call("get_track", "b14_long")
	var path: TrackPath = TrackPath.from_track(track)
	var spot: Vector3 = path.sample(float(args[2]))
	path.move_origin(Vector3(snappedf(spot.x, 256.0), 0.0, snappedf(spot.z, 256.0)))
	RenderingServer.global_shader_parameter_set("world_origin", path.origin)
	var world: Node3D = (load(track["model"]) as PackedScene).instantiate()
	world.call("prepare", track, spot)
	world.position = -path.origin
	root.add_child(world)
	var sky := Node3D.new()
	root.add_child(sky)
	Kit.call("apply_lighting", sky, "day")
	var camera := Camera3D.new()
	camera.far = 2500.0
	camera.fov = 65.0
	camera.keep_aspect = Camera3D.KEEP_WIDTH
	root.add_child(camera)
	camera.make_current()
	for place: String in args.slice(2):
		var s: float = float(place)
		var here: Vector3 = path.sample(s)
		var ahead: Vector3 = path.direction(s)
		world.call("set_cars", PackedVector3Array([here]))
		camera.look_at_from_position(here - ahead * 7.4 + Vector3.UP * 2.15, here + ahead * 6.0 + Vector3.UP * 0.75)
		for level: String in args[1].split(","):
			world.call("set_level", int(level))
			Kit.call("set_quality", world, int(level))
			RenderingServer.render_loop_enabled = false  # nothing to see while it loads
			# everything around in place: neighbouring section, chunks, and the kit's portions
			for i: int in 120:
				await process_frame
				OS.delay_msec(4)
			RenderingServer.render_loop_enabled = true
			for i: int in 3:
				await process_frame
			await RenderingServer.frame_post_draw
			root.get_texture().get_image().save_jpg("%s/s%s_q%s.jpg" % [args[0], place, level], 0.9)
			var rid: RID = root.get_viewport_rid()
			var info := func(type: int, what: int) -> int: return RenderingServer.viewport_get_render_info(rid, type, what)
			var visible: int = RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE
			print("STAT s=%s level=%s visible_tris=%d shadow_tris=%d draw_calls=%d sections=%d chunks=%d video_mb=%.0f" % [
					place, level, info.call(visible, RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME),
					info.call(RenderingServer.VIEWPORT_RENDER_INFO_TYPE_SHADOW, RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME),
					info.call(visible, RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME),
					world.call("sections_loaded"), (world.call("loaded_chunks") as Array).size(),
					RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) / 1048576.0])
	quit()
