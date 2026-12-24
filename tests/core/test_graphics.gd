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
