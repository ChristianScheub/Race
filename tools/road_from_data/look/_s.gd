extends SceneTree
func _initialize() -> void:
	_run.call_deferred()
func _run() -> void:
	var Kit: GDScript = load("res://assets/tracks/_open_road/kit.gd")
	var world := Node3D.new()
	root.add_child(world)
	Kit.call("apply_lighting", world, "day")
	var ground := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(80, 80)
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.25, 0.3, 0.18)
	plane.material = m
	ground.mesh = plane
	world.add_child(ground)
	var items: Array = []
	var x := -6.6
	for v: String in ["regulatory--maximum-speed-limit-50--g1", "regulatory--priority-road--g4", "regulatory--yield--g1",
			"regulatory--stop--g1", "warning--traffic-signals--g1", "regulatory--keep-right--g1", "information--bus-stop--g1",
			"complementary--distance--g1"]:
		items.append({"kind": "sign_round", "position": Vector3(x, 0, 0), "yaw": 0.0, "text": v})
		x += 1.25
	items.append({"kind": "sign_town", "position": Vector3(3.4, 0, 0), "yaw": 0.0, "text": "Sulzbach\nan der Murr"})
	items.append({"kind": "sign_way", "position": Vector3(5.6, 0, 0), "yaw": 0.0, "text": "Backnang\nOppenweiler"})
	items.append({"kind": "sign", "position": Vector3(7.8, 0, 0), "yaw": 150.0, "text": "regulatory--no-parking"})
	var holder := Node3D.new()
	world.add_child(holder)
	Kit.call("add_instances", holder, items)
	var camera := Camera3D.new()
	camera.fov = 42
	world.add_child(camera)
	camera.look_at_from_position(Vector3(0.6, 2.4, 11.5), Vector3(0.6, 1.5, 0))
	camera.make_current()
	for i in 8:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(OS.get_cmdline_user_args()[0])
	quit()
