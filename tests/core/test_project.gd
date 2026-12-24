extends TestCase


func test_autoloads_exist() -> void:
	assert_true(tree.root.has_node("GameData"))
	assert_true(tree.root.has_node("Profile"))


func test_input_actions_have_bindings() -> void:
	for action: String in ["accelerate", "brake", "steer_left", "steer_right",
			"handbrake", "nitro", "pause"]:
		assert_true(InputMap.has_action(action), action + " missing")
		if InputMap.has_action(action):
			assert_true(InputMap.action_get_events(action).size() > 0, action + " unbound")


func test_platform_settings() -> void:
	# Forward+ on phones too: the Mobile renderer of 4.7.2 can deadlock (godot#123060).
	assert_eq(ProjectSettings.get_setting("rendering/renderer/rendering_method"), "forward_plus")
	assert_eq(ProjectSettings.get_setting("rendering/renderer/rendering_method.mobile"), "forward_plus")
	assert_eq(ProjectSettings.get_setting("physics/3d/physics_engine"), "Jolt Physics")
	assert_eq(ProjectSettings.get_setting("display/window/handheld/orientation"),
			DisplayServer.SCREEN_SENSOR_LANDSCAPE)
	assert_true(ProjectSettings.get_setting("input_devices/sensors/enable_accelerometer"))


func test_start_scene_runs() -> void:
	var path: String = ProjectSettings.get_setting("application/run/main_scene")
	var scene: Node = add_node((load(path) as PackedScene).instantiate())
	await wait_frames(5)
	assert_true(scene.is_inside_tree())
