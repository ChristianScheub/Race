extends SceneTree
## Screenshots out of a real race: the chase camera behind the player's car.
## Usage: xvfb-run -a -s "-screen 0 1600x900x24" godot --path . --rendering-method mobile \
##   --audio-driver Dummy --resolution 1600x900 --script res://tools/road_from_data/look/race_view.gd \
##   --fixed-fps 60 -- <track id> <out dir> <day|night> <s in metres>...


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var race: Node3D = (load("res://scenes/race/race.tscn") as PackedScene).instantiate()
	race.set("config", {"track_id": args[0], "night": args[2] == "night", "mode": "sprint",
			"opponents": 0, "autopilot": false})
	root.add_child(race)
	var number := 0
	for spot: String in args.slice(3):
		var player: RefCounted = race.get("player")
		var pose: Transform3D = AiDriver.pose_on_track(race.get("path"), float(spot))
		player.get("vehicle").call("reset_to", pose)
		for node: Node in race.find_children("*", "Node3D", true, false):
			if node.has_method("show_around"):
				node.call("show_around", pose.origin)
		# undrawn while the race settles: without a GPU every drawn frame costs seconds
		RenderingServer.render_loop_enabled = false
		for i: int in 40:
			await process_frame
		RenderingServer.render_loop_enabled = true
		for i: int in 5:
			await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("%s/race%02d.png" % [args[1], number])
		var rid := root.get_viewport_rid()
		print("STAT s=%s draw_calls %d visible_tris %d" % [spot,
				RenderingServer.viewport_get_render_info(rid, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME),
				RenderingServer.viewport_get_render_info(rid, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME)])
		number += 1
	quit()
