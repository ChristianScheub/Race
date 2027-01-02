extends SceneTree
## Renders a generated track with the kit at every quality level, prints what each view costs.
## Usage: godot --path . --rendering-method mobile --script res://tools/road_from_data/look/track_views.gd
##            -- <track id> <out dir> <day|night_rain> <levels, e.g. 2,3> <spot>...
## A spot is "s" (metres along the route, driver view) or "s:side:ahead:up:turn" for a close look
## (metres right of the line, metres ahead of s, eye height, heading change in degrees).

var Kit: GDScript = load("res://assets/tracks/_open_road/kit.gd")

var _line: Array


func _initialize() -> void:
	_run.call_deferred()


func _at(s: float) -> Vector3:
	var i := clampi(int(s / 5.0), 0, _line.size() - 2)
	var a := Vector3(_line[i][0], _line[i][1], _line[i][2])
	var b := Vector3(_line[i + 1][0], _line[i + 1][1], _line[i + 1][2])
	return a.lerp(b, clampf(s / 5.0 - i, 0.0, 1.0))


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var track: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/tracks/%s.json" % args[0]))
	_line = track["centerline"]
	root.msaa_3d = Viewport.MSAA_4X
	RenderingServer.directional_shadow_atlas_set_size(4096, true)
	RenderingServer.directional_soft_shadow_filter_set_quality(RenderingServer.SHADOW_QUALITY_SOFT_MEDIUM)
	var world: Node3D = (load(track["model"]) as PackedScene).instantiate()
	root.add_child(world)
	var env := Node3D.new()
	root.add_child(env)
	Kit.call("apply_lighting", env, args[2])
	var camera := Camera3D.new()
	camera.far = 900.0
	root.add_child(camera)
	camera.make_current()
	var number := 0
	for spot: String in args.slice(4):
		var parts := spot.split(":")
		var s := float(parts[0])
		var here := _at(s)
		var ahead := (_at(s + 20.0) - here).normalized()
		var right := ahead.cross(Vector3.UP).normalized()
		world.call("show_around", here)
		var eye := here + Vector3.UP * 2.1 - ahead * 4.0
		var aim := here + ahead * 25.0 + Vector3.UP * 0.8
		camera.fov = 65.0
		if parts.size() > 1:
			eye = here + right * float(parts[1]) + ahead * float(parts[2]) + Vector3.UP * float(parts[3])
			aim = eye + ahead.rotated(Vector3.UP, deg_to_rad(float(parts[4]))) * 10.0 + Vector3.DOWN * 1.2
			camera.fov = 60.0
		camera.look_at_from_position(eye, aim)
		for level: String in args[3].split(","):
			if Kit.get_script_method_list().any(func(m: Dictionary) -> bool: return m["name"] == "set_quality"):
				Kit.call("set_quality", world, int(level))
			# plants, signs and rails follow a few frames after their chunk: wait for all of them, undrawn
			RenderingServer.render_loop_enabled = false
			for i: int in 3000:
				await process_frame
				if i > 5 and (world.get("_furnishing") as Array).is_empty():
					break
			RenderingServer.render_loop_enabled = true
			for i: int in 3:
				await process_frame
			await RenderingServer.frame_post_draw
			root.get_texture().get_image().save_png("%s/view%02d_q%s.png" % [args[1], number, level])
			var rid := root.get_viewport_rid()
			var visible := RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE
			print("STAT s=%s q=%s visible_tris %d shadow_tris %d draw_calls %d texture_mb %.0f video_mb %.0f" % [spot, level,
					RenderingServer.viewport_get_render_info(rid, visible, RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME),
					RenderingServer.viewport_get_render_info(rid, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_SHADOW, RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME),
					RenderingServer.viewport_get_render_info(rid, visible, RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME),
					RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TEXTURE_MEM_USED) / 1048576.0,
					RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) / 1048576.0])
		number += 1
	quit()
