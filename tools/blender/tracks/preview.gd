extends SceneTree
## Photographs a track with whatever renderer the project is started with.
## Arguments: <output prefix> <quality> <track id> [view ...]

## per track, name: [distance along the track in m, lateral, height, look-ahead in m, lateral there, field of view]
const VIEW_SETS: Dictionary = {
	"harbor_night": {
		"start": [-30.0, 1.5, 2.0, 40.0, 0.0, 55.0],
		"quay": [78.0, -2.0, 2.3, 45.0, -3.0, 58.0],
		"curve": [430.0, 1.0, 2.0, 38.0, 0.0, 62.0],
		"water": [8.0, -3.5, 3.4, 34.0, -24.0, 62.0],
		"gate": [660.0, -1.5, 2.0, 45.0, 0.0, 58.0],
		"bridge": [1420.0, 1.5, 2.0, 40.0, 0.0, 58.0],
	},
	"desert_loop": {
		"start": [-30.0, 1.5, 2.0, 40.0, 0.0, 58.0],
		"sweeper": [470.0, 0.0, 2.0, 50.0, 0.0, 62.0],
		"gate": [990.0, 1.0, 2.0, 55.0, 0.0, 62.0],
		"canyon": [1550.0, 0.0, 2.0, 50.0, 0.0, 62.0],
		"back": [2300.0, -1.0, 2.4, 55.0, 0.0, 65.0],
	},
	"alpine_pass": {
		"start": [42.0, 1.0, 2.0, 40.0, 0.0, 58.0],
		"forest": [470.0, 0.0, 2.0, 45.0, 0.0, 62.0],
		"gallery": [900.0, 1.0, 2.0, 40.0, 0.0, 62.0],
		"cable": [1470.0, -1.0, 4.0, 115.0, 0.0, 78.0],
		"cliff": [2230.0, 0.0, 2.0, 45.0, 0.0, 62.0],
		"high": [1900.0, 1.0, 7.0, 60.0, 0.0, 65.0],
		"valley": [2115.0, 30.0, 4.0, -85.0, 3.0, 70.0],
		"village": [70.0, 2.0, 2.4, 40.0, -10.0, 55.0],
		"corner": [212.0, 1.5, 2.1, 42.0, -1.0, 62.0],
		# the game's follow camera behind a car on the grid (src/camera/chase_camera.gd)
		"chase": [34.0, 2.4, 2.15, 13.4, 2.4, 65.0],
	},
}


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var id := args[2]
	var views: Dictionary = VIEW_SETS[id]
	var res := (OS.get_environment("RES") if OS.has_environment("RES") else "1920x1080").split("x")
	root.size = Vector2i(int(res[0]), int(res[1]))
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/tracks/%s.json" % id))
	var line := PackedVector3Array()
	for p: Array in data["centerline"]:
		line.append(Vector3(p[0], p[1], p[2]))
	var length := 0.0
	var closed: bool = data["type"] == "circuit"
	var links := line.size() if closed else line.size() - 1
	for i: int in links:
		length += line[i].distance_to(line[(i + 1) % line.size()])
	var step := length / links

	root.add_child((load(data["model"]) as PackedScene).instantiate())
	var environment := (load("res://assets/tracks/%s/%s_env.tscn" % [id, id]) as PackedScene).instantiate()
	environment.set("quality", args[1])
	root.add_child(environment)
	var camera := Camera3D.new()
	camera.far = 2500.0
	root.add_child(camera)
	camera.current = true

	var point := func(s: float, lateral: float) -> Vector3:
		var f := fposmod(s, length) / step
		var i := int(f) % line.size()
		var a := line[i]
		var b := line[(i + 1) % line.size()]
		return a.lerp(b, f - floorf(f)) + (b - a).normalized().cross(Vector3.UP) * lateral

	var names: Array = args.slice(3) if args.size() > 3 else views.keys() + ["top"]
	for view: String in names:
		if view == "top":
			await _top(camera, environment, line, args)
			continue
		var v: Array
		if view.begins_with("p") and view.substr(1).is_valid_int():
			# follow camera with the car at that share of the race (percent, may pass 100)
			var at := 70.0 + float(view.substr(1)) / 100.0 * float(data["length_m"])
			v = [at - 7.4, 2.4, 2.15, 13.4, 2.4, 65.0]
		else:
			v = views[view]
		camera.keep_aspect = Camera3D.KEEP_HEIGHT
		if view == "chase" or view.begins_with("p"):
			_car(point.call(v[0] + 7.4, v[1]), point.call(v[0] + 11.0, v[1]))
			camera.keep_aspect = Camera3D.KEEP_WIDTH  # as in the game: 65 degrees across
		camera.fov = v[5]
		var eye: Vector3 = point.call(v[0], v[1]) + Vector3(0, v[2], 0)
		var target: Vector3 = point.call(v[0] + v[3], v[4]) + Vector3(0, 0.75 if view == "chase" or view.begins_with("p") else 1.4, 0)
		camera.look_at_from_position(eye, target)
		for i: int in 10:
			await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_jpg("%s_%s.jpg" % [args[0], view], 0.9)
		print("%s %s %s: draw calls %d, primitives %d" % [RenderingServer.get_current_rendering_method(), args[1], view,
				RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
				RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)])
	quit()


## Map view from straight above, without fog and with more fill light.
func _top(camera: Camera3D, environment: Node, line: PackedVector3Array, args: PackedStringArray) -> void:
	var box := AABB(line[0], Vector3.ZERO)
	for p: Vector3 in line:
		box = box.expand(p)
	var world := environment.get_node("WorldEnvironment") as WorldEnvironment
	var bright := world.environment.duplicate() as Environment
	bright.fog_enabled = false
	bright.ambient_light_energy = 3.0
	world.environment = bright
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.size = maxf(box.size.x + 160.0, (box.size.z + 160.0) * 9.0 / 16.0)
	var centre := box.get_center()
	camera.look_at_from_position(centre + Vector3(0, 900, 0), centre, Vector3.RIGHT)
	for i: int in 10:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_jpg("%s_top.jpg" % args[0], 0.9)


func _car(at: Vector3, ahead: Vector3) -> void:
	if not ResourceLoader.exists("res://assets/cars/axon/axon.glb"):
		return
	if root.has_node("Car"):
		root.get_node("Car").free()
	var car := (load("res://assets/cars/axon/axon.glb") as PackedScene).instantiate() as Node3D
	car.name = "Car"
	root.add_child(car)
	car.look_at_from_position(at, ahead)
	for node: Node in car.find_children("*", "MeshInstance3D", true, false):
		var instance := node as MeshInstance3D
		for i: int in instance.mesh.get_surface_count():
			var material := instance.mesh.surface_get_material(i) as BaseMaterial3D
			if material != null and material.resource_name == "paint":
				var paint := material.duplicate() as BaseMaterial3D
				paint.albedo_color = Color(0.5, 0.015, 0.02)
				paint.clearcoat_enabled = true
				paint.clearcoat_roughness = 0.05
				instance.set_surface_override_material(i, paint)
