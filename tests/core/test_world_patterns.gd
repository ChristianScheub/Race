extends TestCase
## The road kit's shaders lay patterns out in world space. Long tracks move the world by whole steps
## of WORLD_STEP metres, and no pattern may jump then: each must repeat exactly within one step.

const DIR: String = "res://assets/tracks/_open_road/"
const WORLD_SHADERS: PackedStringArray = ["shaders/ground.gdshader", "shaders/road.gdshader",
		"shaders/foliage.gdshader", "shaders/impostor.gdshader", "shaders/glass.gdshader", "station.gd", "marks.gd"]


func _step() -> float:
	var found := RegEx.create_from_string("WORLD_STEP = ([0-9.]+);").search(
			FileAccess.get_file_as_string(DIR + "shaders/tiled.gdshaderinc"))
	return float(found.get_string(1))


func test_no_shader_scales_a_world_position_by_itself() -> void:
	var raw := RegEx.create_from_string("(\\bp|world(\\.xz)?|here\\.xz|origin\\.xz) / [0-9]")
	for file: String in WORLD_SHADERS:
		for found: RegExMatch in raw.search_all(FileAccess.get_file_as_string(DIR + file)):
			fail("%s: '%s' does not fit the world step, use tiled()" % [file, found.get_string()])
	assert_almost(_step(), 2048.0)
	# the shoulder gravel is shared by road and ground and repeats every 2 m
	assert_true(FileAccess.get_file_as_string(DIR + "shaders/gravel.gdshaderinc").contains("p / 2.0"))


func test_fitted_patterns_keep_their_size() -> void:
	var sizes := RegEx.create_from_string("tiled\\((?:p|world\\.xz), ([0-9.]+)\\)")
	var count: int = 0
	for file: String in WORLD_SHADERS:
		for found: RegExMatch in sizes.search_all(FileAccess.get_file_as_string(DIR + file)):
			var size: float = float(found.get_string(1))
			var fitted: float = _step() / roundf(_step() / size)
			assert_true(absf(fitted / size - 1.0) < 0.05, "%s: %.2f m becomes %.2f m" % [file, size, fitted])
			count += 1
	assert_true(count > 20, "%d patterns" % count)


## The parcels' numbering of ground.gdshader, one step further in x and in z.
func test_parcels_repeat() -> void:
	var number := func(p: Vector2) -> float:
		var q := Vector2(p.dot(Vector2(25, -10)), p.dot(Vector2(6, 15))) / _step()
		return fposmod(q.floor().dot(Vector2(-6, 25)), 435.0)
	for p: Vector2 in [Vector2(3, 5), Vector2(-700, 311), Vector2(1200, -999)]:
		for move: Vector2 in [Vector2(1, 0), Vector2(0, 1), Vector2(-3, 2)]:
			assert_almost(number.call(p + move * _step()), number.call(p))
