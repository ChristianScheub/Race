extends SceneTree
## Screenshots out of a real race: the chase camera behind the player's car.
## Usage: xvfb-run -a -s "-screen 0 1600x900x24" godot --path . --rendering-method mobile \
##   --audio-driver Dummy --resolution 1600x900 --script res://tools/road_from_data/look/race_view.gd \
##   --fixed-fps 60 -- <track id> <out dir> <day|night> <s in metres>...
## Environment: OPPONENTS = cars on the grid beside the player's (default 0).


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var race: Node3D = (load("res://scenes/race/race.tscn") as PackedScene).instantiate()
	race.set("config", {"track_id": args[0], "night": args[2] == "night", "mode": "sprint",
			"opponents": int(OS.get_environment("OPPONENTS")), "autopilot": false})
	root.add_child(race)
	var number := 0
	for spot: String in args.slice(3):
		var player: RefCounted = race.get("player")
		var pose: Transform3D = (player.get("vehicle") as Node3D).global_transform
		if spot != "start":  # "start": the real grid, nothing is moved
			pose = AiDriver.pose_on_track(race.get("path"), float(spot))
			player.get("vehicle").call("reset_to", pose)
			# any opponents drive just ahead, left and right, so that their lamps are in the picture
			var path: TrackPath = race.get("path")
			var ahead := 0
			for racer: RefCounted in race.get("rules").get("racers"):
				if racer != player:
					var other: Transform3D = AiDriver.pose_on_track(path, float(spot) + 11.0 + ahead * 9.0)
					other.origin += other.basis.x * (2.4 if ahead % 2 == 0 else -2.4)
					racer.get("vehicle").call("reset_to", other)
					ahead += 1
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
		await _count("all", spot)
		# what the field and the player's car cost: hide them one after the other
		for racer: RefCounted in race.get("rules").get("racers"):
			if racer != player:
				(racer.get("vehicle") as Node3D).visible = false
		await _count("without rivals", spot)
		(player.get("vehicle") as Node3D).visible = false
		await _count("scenery only", spot)
		(player.get("vehicle") as Node3D).visible = true
		number += 1
	quit()


func _count(what: String, spot: String) -> void:
	for i: int in 2:
		await process_frame
	await RenderingServer.frame_post_draw
	var rid := root.get_viewport_rid()
	var shadow := RenderingServer.VIEWPORT_RENDER_INFO_TYPE_SHADOW
	var visible := RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE
	var triangles := RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME
	print("STAT s=%s %s: visible_tris %d shadow_tris %d draw_calls %d" % [spot, what,
			RenderingServer.viewport_get_render_info(rid, visible, triangles),
			RenderingServer.viewport_get_render_info(rid, shadow, triangles),
			RenderingServer.viewport_get_render_info(rid, visible, RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME)])
