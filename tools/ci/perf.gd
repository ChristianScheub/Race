extends SceneTree
## Draw calls and primitives of a race with six cars, per quality level.
##   godot --path . --fixed-fps 30 --script res://tools/ci/perf.gd -- [track] [car]
## Frame times of a software renderer say nothing about phones; the counts do
## transfer.


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	var track: String = args[0] if args.size() > 0 else "harbor_night"
	var car: String = args[1] if args.size() > 1 else "axon"
	var profile: Node = root.get_node("Profile")
	profile.save_path = "user://perf_profile.json"
	profile.reset()
	profile.owned = [car]
	profile.selected_car = car
	var app: Node = (load("res://scenes/ui/main.tscn") as PackedScene).instantiate()
	root.add_child(app)
	var graphics: Node = root.get_node("Graphics")
	for level: int in [0, 1, 2, 3]:
		profile.set_setting("quality", ["low", "medium", "high", "ultra"][level])
		graphics.set_quality(level)
		app.start_race({"track_id": track, "car_id": car, "mode": "circuit", "laps": 2,
				"opponents": 5, "difficulty": "medium", "color": "#c8102e"}, "")
		var draws: int = 0
		var primitives: int = 0
		for i in 150:
			await process_frame
			if i >= 60 and i % 10 == 0:
				draws = maxi(draws, RenderingServer.get_rendering_info(
						RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME))
				primitives = maxi(primitives, RenderingServer.get_rendering_info(
						RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME))
		print("PERF %s: draw calls %d, primitives %d, video memory %d MB" % [
				graphics.QUALITY_NAMES[level], draws, primitives,
				RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) / 1000000])
		app._close_race()
		await process_frame
	DirAccess.remove_absolute("user://perf_profile.json")
	quit()
