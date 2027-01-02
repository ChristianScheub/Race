extends TestCase


func test_quality_changes_the_environment_and_back() -> void:
	var graphics: Node = tree.root.get_node("Graphics")
	var before: int = graphics.quality
	var world := WorldEnvironment.new()
	world.environment = Environment.new()
	world.environment.glow_enabled = true
	add_node(world)
	graphics.set_quality(0)
	assert_false(world.environment.glow_enabled)
	graphics.set_quality(2)
	assert_true(world.environment.glow_enabled)
	graphics.set_quality(before)


func test_black_picture_detection() -> void:
	var graphics: GDScript = load("res://src/core/graphics.gd")
	var image := Image.create_empty(64, 64, false, Image.FORMAT_RGB8)
	assert_true(graphics._picture_is_black(image))
	image.fill_rect(Rect2i(0, 0, 32, 64), Color.GRAY)
	assert_false(graphics._picture_is_black(image))


func test_native_resolution_and_clean_edges_from_medium_on() -> void:
	var graphics: Node = tree.root.get_node("Graphics")
	var before: int = graphics.quality
	var viewport := SubViewport.new()
	add_node(viewport)
	for level: int in [1, 2, 3]:
		graphics.quality = level
		graphics.apply_viewport(viewport)
		assert_almost(viewport.scaling_3d_scale, 1.0)
		assert_true(viewport.msaa_3d >= Viewport.MSAA_2X)
		assert_true(viewport.mesh_lod_threshold <= 1.0)
		assert_eq(viewport.anisotropic_filtering_level, Viewport.ANISOTROPY_16X)
	graphics.quality = before


func test_a_slow_device_gives_up_msaa_first_then_resolution() -> void:
	var graphics: GDScript = load("res://src/core/graphics.gd")
	assert_eq(graphics.next_relief(0, 16.7), -1)
	assert_eq(graphics.next_relief(-4, 16.7), -4)
	assert_almost(graphics.scale_at(0.8, -4), 1.0)
	assert_almost(graphics.scale_at(0.8, -2), 0.9)
	assert_almost(graphics.scale_at(0.8, 3), 0.76)
	assert_eq(graphics.next_relief(2, 18.0), 2)
	assert_eq(graphics.next_relief(2, 25.0), 3)
	assert_eq(graphics.next_relief(2, 50.0), 4)
	assert_eq(graphics.next_relief(9, 60.0), 9)
	assert_eq(graphics.next_relief(3, 16.7), 2)
	assert_eq(graphics.msaa_for("mobile", 1, 0), Viewport.MSAA_4X)
	assert_eq(graphics.msaa_for("mobile", 1, 1), Viewport.MSAA_2X)
	assert_eq(graphics.msaa_for("forward_plus", 1, 1), Viewport.MSAA_DISABLED)
	assert_eq(graphics.msaa_for("forward_plus", 2, 1), Viewport.MSAA_2X)
	assert_almost(graphics.scale_for(2), 1.0)
	assert_almost(graphics.scale_for(3), 0.95)
	assert_almost(graphics.scale_for(9), 0.65)


func test_relief_stops_flipping_back_and_forth() -> void:
	var graphics: Node = tree.root.get_node("Graphics")
	var before: int = graphics.quality
	graphics.set_quality(1)
	for frame_ms: float in [25.0, 25.0, 16.7, 25.0]:
		graphics._adapt(frame_ms)
	assert_eq(graphics.relief, 2)
	assert_false(graphics.probe_may_move())
	graphics._adapt(16.7)
	assert_eq(graphics.relief, 2, "after two turns it only goes down")
	graphics.set_quality(before)
	assert_eq(graphics.relief, 0)


func test_frame_counter_and_sharp_textures() -> void:
	var graphics: Node = tree.root.get_node("Graphics")
	graphics.set_show_fps(true, false)
	assert_true(graphics.show_fps)
	await tree.process_frame
	var line := graphics.find_child("FpsLine", true, false) as Label
	var view: Vector2 = line.get_viewport().get_visible_rect().size
	assert_true(line.position.y > view.y * 0.9, "the frame counter stays out of the top row")
	graphics.set_show_fps(false, false)
	var mesh := MeshInstance3D.new()
	var box := BoxMesh.new()
	box.material = StandardMaterial3D.new()
	mesh.mesh = box
	add_node(mesh)
	graphics.apply(mesh)
	assert_eq((box.material as BaseMaterial3D).texture_filter,
			BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC)


func test_colour_grade_mutes_and_keeps_the_scene_settings() -> void:
	var authored := Environment.new()
	authored.adjustment_enabled = true
	authored.adjustment_saturation = 1.2
	authored.adjustment_contrast = 1.12
	var copy: Environment = authored.duplicate()
	ColorGrade.apply(copy, authored, "day")
	assert_almost(copy.adjustment_saturation, 1.2 * ColorGrade.SATURATION)
	assert_almost(copy.adjustment_contrast, 1.12)
	assert_true(copy.adjustment_color_correction != null)
	assert_almost(authored.adjustment_saturation, 1.2)


func test_mood_and_flare_follow_the_sun() -> void:
	var sun := DirectionalLight3D.new()
	sun.light_energy = 0.4
	assert_eq(ColorGrade.mood_of(sun), "night")
	sun.light_energy = 1.3
	sun.light_color = Color(1.0, 0.95, 0.9)
	assert_eq(ColorGrade.mood_of(sun), "day")
	sun.light_color = Color(1.0, 0.7, 0.45)
	assert_eq(ColorGrade.mood_of(sun), "sunset")
	sun.free()
	assert_almost(LensFlare.sun_weight(12.0, 1.2), 1.0)
	assert_almost(LensFlare.sun_weight(60.0, 1.2), 0.0)
	assert_almost(LensFlare.sun_weight(12.0, 0.3), 0.0)


func test_ambient_occlusion_from_high_until_the_device_struggles() -> void:
	var graphics: GDScript = load("res://src/core/graphics.gd")
	assert_false(graphics.ambient_occlusion("forward_plus", 1, 0))
	assert_true(graphics.ambient_occlusion("forward_plus", 2, 0))
	assert_false(graphics.ambient_occlusion("forward_plus", 2, 1))
	assert_false(graphics.ambient_occlusion("gl_compatibility", 3, 0))


func test_brighter_day_sky_does_not_add_up() -> void:
	var graphics: Node = tree.root.get_node("Graphics")
	var material := ShaderMaterial.new()
	material.shader = load("res://assets/tracks/_import/shaders/panorama_sky.gdshader")
	material.set_shader_parameter("energy", 0.5)
	var authored := Environment.new()
	authored.sky = Sky.new()
	authored.sky.sky_material = material
	var world := WorldEnvironment.new()
	world.environment = authored
	add_node(world)
	graphics.apply_environment(world)
	graphics.apply_environment(world)
	var shown := world.environment.sky.sky_material as ShaderMaterial
	assert_almost(shown.get_shader_parameter("energy"), 0.7)
	assert_almost(material.get_shader_parameter("energy"), 0.5)


func test_screen_effects_only_on_ultra() -> void:
	var graphics: GDScript = load("res://src/core/graphics.gd")
	assert_false(graphics.screen_effects("forward_plus", 2))
	assert_true(graphics.screen_effects("forward_plus", 3))
	assert_false(graphics.screen_effects("gl_compatibility", 3))


func test_phones_cap_the_resolution_at_1080_lines() -> void:
	var graphics: GDScript = load("res://src/core/graphics.gd")
	assert_almost(graphics.native_scale(1080.0), 1.0)
	assert_almost(graphics.native_scale(720.0), 1.0)
	assert_almost(graphics.native_scale(1344.0), 1080.0 / 1344.0)


func test_reflections_get_cheaper_before_they_go() -> void:
	var graphics: Node = tree.root.get_node("Graphics")
	var before: int = graphics.quality
	graphics.set_quality(2)
	assert_eq(graphics.reflection_level(), 2)
	graphics.relief = 2
	assert_eq(graphics.reflection_level(), 1)
	graphics.relief = 5
	assert_eq(graphics.reflection_level(), 0)
	graphics.set_quality(1)
	assert_eq(graphics.reflection_level(), 1)
	graphics.set_quality(before)


func test_evening_sun_on_the_alpine_pass_only_and_stable_when_applied_twice() -> void:
	var graphics: Node = tree.root.get_node("Graphics")
	var scene: Node = (load("res://assets/tracks/alpine_pass/alpine_pass_env.tscn") as PackedScene).instantiate()
	add_node(scene)
	var world: WorldEnvironment = scene.find_children("*", "WorldEnvironment", true, false)[0]
	var sun: DirectionalLight3D = scene.find_children("*", "DirectionalLight3D", true, false)[0]
	assert_true(EveningLight.applies(world))
	graphics.apply_environment(world)
	var first: Environment = world.environment
	var direction: Vector3 = sun.transform.basis.z
	graphics.apply_environment(world)
	assert_almost(rad_to_deg(asin(sun.transform.basis.z.y)), EveningLight.SUN_ELEVATION_DEG, 0.1)
	assert_true(direction.is_equal_approx(sun.transform.basis.z))
	assert_almost(world.environment.tonemap_exposure, first.tonemap_exposure)
	assert_almost(world.environment.fog_density, first.fog_density)
	assert_almost(world.environment.sky.sky_material.get_shader_parameter("energy"),
			first.sky.sky_material.get_shader_parameter("energy"))
	var plain := WorldEnvironment.new()
	add_node(plain)
	assert_false(EveningLight.applies(plain))

