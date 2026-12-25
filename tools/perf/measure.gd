extends SceneTree
## Render counts and pictures of a race at fixed places along a track, so that
## two states of the game can be compared.
##   godot --path . --rendering-method mobile --resolution 2404x1080 --fixed-fps 30 \
##       --script res://tools/perf/measure.gd -- [--track=alpine_pass] [--levels=medium]
##       [--at=0.02,0.3,0.55,0.75,0.9] [--out=/abs/dir] [--breakdown]
## Frame times of a software renderer say nothing about phones; the counts and
## the pictures do transfer.

const LEVELS: PackedStringArray = ["low", "medium", "high", "ultra"]
const CARS: PackedStringArray = ["axon", "lumo", "tarva", "strix", "korvid", "zephra"]

var _track: String = "alpine_pass"
var _levels: PackedStringArray = ["medium"]
var _places: PackedFloat64Array = [0.02, 0.3, 0.55, 0.75, 0.9]
var _out: String = ""
var _breakdown: bool = false


func _initialize() -> void:
	for arg: String in OS.get_cmdline_user_args():
		var value: String = arg.get_slice("=", 1)
		match arg.get_slice("=", 0):
			"--track": _track = value
			"--levels": _levels = value.split(",")
			"--at": _places = Array(value.split(",")).map(func(v: String) -> float: return float(v))
			"--out": _out = value
			"--breakdown": _breakdown = true
	_run.call_deferred()


func _run() -> void:
	var profile: Node = root.get_node("Profile")
	profile.save_path = "user://perf_profile.json"
	profile.reset()
	profile.owned = [CARS[0]]
	profile.selected_car = CARS[0]
	var graphics: Node = root.get_node("Graphics")
	for level: String in _levels:
		var index: int = LEVELS.find(level)
		profile.set_setting("quality", level)
		graphics.set_quality(index)
		var race: Node = (load("res://scenes/race/race.tscn") as PackedScene).instantiate()
		race.set("config", {"track_id": _track, "car_id": CARS[0], "mode": "circuit",
				"laps": 1, "opponents": 5, "difficulty": "medium", "color": "#c8102e",
				"autopilot": true})
		root.add_child(race)
		await _settle(20)
		for place: float in _places:
			_line_up(race, place)
			await _settle(40)
			_report(level, place, "all")
			if not _out.is_empty():
				root.get_texture().get_image().save_png("%s/%s_%s_%03d.png" %
						[_out, _track, level, roundi(place * 100.0)])
			if _breakdown:
				await _take_apart(race, level, place)
		root.remove_child(race)
		race.queue_free()
		await process_frame
	DirAccess.remove_absolute("user://perf_profile.json")
	quit()


## Lets the race run without drawing (a software renderer is slow), then draws
## a few pictures, so that probe and shadows are up to date.
func _settle(count: int) -> void:
	var started: int = Time.get_ticks_msec()
	RenderingServer.render_loop_enabled = false
	for i in count:
		await process_frame
	RenderingServer.render_loop_enabled = true
	for i in 8:
		await process_frame
	await RenderingServer.frame_post_draw
	print("settled %d frames in %d ms" % [count, Time.get_ticks_msec() - started])


## The whole field at `place` (share of the length), the player last, and at rest.
func _line_up(race: Node, place: float) -> void:
	var path: TrackPath = race.get("path")
	var rules: RaceRules = race.get("rules")
	var at: float = path.length * place
	var rivals: int = 0
	for racer: Racer in rules.racers:
		var s: float = at
		var side: float = 0.0
		if not racer.is_player:
			racer.driver = null
			rivals += 1
			s = at + 6.0 + 5.0 * rivals
			side = 2.5 if rivals % 2 == 0 else -2.5
		else:
			racer.driver = null
		var pose: Transform3D = AiDriver.pose_on_track(path, s)
		pose.origin += path.right(s) * side
		racer.vehicle.call("reset_to", pose)
		racer.vehicle.call("set_input", 0.0, 1.0, 0.0, false, false)
	var camera: Node = race.get("camera")
	camera.set("target", camera.get("target"))


func _report(level: String, place: float, what: String) -> void:
	var viewport: RID = root.get_viewport_rid()
	var parts: PackedStringArray = []
	for type: int in [RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE,
			RenderingServer.VIEWPORT_RENDER_INFO_TYPE_SHADOW]:
		parts.append("%s draws %d objects %d triangles %d" % [
				["view", "shadow"][type],
				RenderingServer.viewport_get_render_info(viewport, type,
						RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME),
				RenderingServer.viewport_get_render_info(viewport, type,
						RenderingServer.VIEWPORT_RENDER_INFO_OBJECTS_IN_FRAME),
				RenderingServer.viewport_get_render_info(viewport, type,
						RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME)])
	print("PERF %s %s at %d%% %s: total draws %d triangles %d | %s | textures %d MB buffers %d MB" % [
			_track, level, roundi(place * 100.0), what,
			RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
			RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME),
			" | ".join(parts),
			RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TEXTURE_MEM_USED) / 1000000,
			RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_BUFFER_MEM_USED) / 1000000])


## The same picture with one group switched off at a time.
func _take_apart(race: Node, level: String, place: float) -> void:
	var rules: RaceRules = race.get("rules")
	var cars: Array = []
	var rivals: Array = []
	for racer: Racer in rules.racers:
		cars.append(racer.vehicle)
		if not racer.is_player:
			rivals.append(racer.vehicle)
	var suns: Array = race.find_children("*", "DirectionalLight3D", true, false).filter(
			func(light: Node) -> bool: return (light as DirectionalLight3D).shadow_enabled)
	var groups: Dictionary = {
		"without shadows": suns,
		"without rivals": rivals,
		"without cars": cars,
		"without probe": race.find_children("*", "ReflectionProbe", true, false),
	}
	for label: String in groups:
		var nodes: Array = groups[label]
		var kept: Array = []
		for node: Node in nodes:
			if node is DirectionalLight3D:
				kept.append((node as DirectionalLight3D).shadow_enabled)
				(node as DirectionalLight3D).shadow_enabled = false
			else:
				kept.append((node as Node3D).visible)
				(node as Node3D).visible = false
		await _settle(0)
		_report(level, place, label)
		for i in nodes.size():
			if nodes[i] is DirectionalLight3D:
				(nodes[i] as DirectionalLight3D).shadow_enabled = kept[i]
			else:
				(nodes[i] as Node3D).visible = kept[i]
