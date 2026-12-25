extends TestCase


func test_strong_gpu_detection_is_cautious() -> void:
	var graphics: GDScript = load("res://src/core/graphics.gd")
	for adapter: String in ["Adreno (TM) 740", "Adreno (TM) 830", "Immortalis-G720", "Mali-G715"]:
		assert_true(graphics.is_strong_gpu(adapter, "Android", 8_000_000_000), adapter)
	for adapter: String in ["Adreno (TM) 618", "Mali-G57", "Mali-G68", "SwiftShader Device (Subzero)", "llvmpipe"]:
		assert_false(graphics.is_strong_gpu(adapter, "Android", 8_000_000_000), adapter)
	assert_true(graphics.is_strong_gpu("Apple A16 GPU", "iOS", 6_000_000_000))
	assert_false(graphics.is_strong_gpu("Apple A13 GPU", "iOS", 4_000_000_000))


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
	assert_eq(graphics.next_relief(0, 16.7), 0)
	assert_eq(graphics.next_relief(2, 30.0), 2)
	assert_eq(graphics.next_relief(2, 45.0), 3)
	assert_eq(graphics.next_relief(6, 60.0), 6)
	assert_eq(graphics.next_relief(3, 17.0), 2)
	assert_eq(graphics.msaa_for("forward_plus", 1, 0), Viewport.MSAA_2X)
	assert_eq(graphics.msaa_for("forward_plus", 1, 1), Viewport.MSAA_DISABLED)
	assert_eq(graphics.msaa_for("forward_plus", 2, 1), Viewport.MSAA_2X)
	assert_almost(graphics.scale_for(2), 1.0)
	assert_almost(graphics.scale_for(3), 0.95)
	assert_almost(graphics.scale_for(6), 0.8)


func test_relief_stops_flipping_back_and_forth() -> void:
	var graphics: Node = tree.root.get_node("Graphics")
	var before: int = graphics.quality
	graphics.set_quality(1)
	for frame_ms: float in [50.0, 50.0, 17.0, 50.0]:
		graphics._adapt(frame_ms)
	assert_eq(graphics.relief, 2)
	assert_false(graphics.probe_may_move())
	graphics._adapt(17.0)
	assert_eq(graphics.relief, 2, "after two turns it only goes down")
	graphics.set_quality(before)
	assert_eq(graphics.relief, 0)


func test_frame_counter_and_sharp_textures() -> void:
	var graphics: Node = tree.root.get_node("Graphics")
	graphics.set_show_fps(true, false)
	assert_true(graphics.show_fps)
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


func test_mobile_renderer_is_never_chosen() -> void:
	var graphics: GDScript = load("res://src/core/graphics.gd")
	assert_false("mobile" in graphics.RENDERERS)
	assert_true(graphics.override_selects_mobile(
			"[rendering]\n\nrenderer/rendering_method.mobile=\"mobile\"\n"))
	assert_false(graphics.override_selects_mobile(
			"[rendering]\n\nrenderer/rendering_method=\"gl_compatibility\"\n"))


func test_ambient_occlusion_from_high_until_the_device_struggles() -> void:
	var graphics: GDScript = load("res://src/core/graphics.gd")
	assert_false(graphics.ambient_occlusion("forward_plus", 1, 0))
	assert_true(graphics.ambient_occlusion("forward_plus", 2, 0))
	assert_false(graphics.ambient_occlusion("forward_plus", 2, 1))
	assert_false(graphics.ambient_occlusion("gl_compatibility", 3, 0))


func test_fallback_to_mobile_switches_to_opengl_once() -> void:
	var graphics: GDScript = load("res://src/core/graphics.gd")
	assert_true(graphics.needs_opengl("mobile", ""))
	assert_false(graphics.needs_opengl("forward_plus", ""))
	assert_false(graphics.needs_opengl("gl_compatibility", ""))
	assert_false(graphics.needs_opengl("mobile",
			"[rendering]\n\nrenderer/rendering_method=\"gl_compatibility\"\n"))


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
