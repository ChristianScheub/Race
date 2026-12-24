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


func test_resolution_only_drops_when_frames_are_slow() -> void:
	var graphics: GDScript = load("res://src/core/graphics.gd")
	assert_almost(graphics.next_scale(1.0, 16.7), 1.0)
	assert_almost(graphics.next_scale(1.0, 33.4), 1.0)
	assert_almost(graphics.next_scale(1.0, 45.0), 0.95)
	assert_almost(graphics.next_scale(0.8, 60.0), 0.8)
	assert_almost(graphics.next_scale(0.8, 17.0), 0.85)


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


func test_mobile_renderer_is_never_chosen() -> void:
	var graphics: GDScript = load("res://src/core/graphics.gd")
	assert_false("mobile" in graphics.RENDERERS)
	assert_true(graphics.override_selects_mobile(
			"[rendering]\n\nrenderer/rendering_method.mobile=\"mobile\"\n"))
	assert_false(graphics.override_selects_mobile(
			"[rendering]\n\nrenderer/rendering_method=\"gl_compatibility\"\n"))


func test_screen_effects_only_on_ultra() -> void:
	var graphics: GDScript = load("res://src/core/graphics.gd")
	assert_false(graphics.screen_effects("forward_plus", 2))
	assert_true(graphics.screen_effects("forward_plus", 3))
	assert_false(graphics.screen_effects("gl_compatibility", 3))
