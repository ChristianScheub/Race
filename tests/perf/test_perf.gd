extends TestCase


func test_summary_of_even_frames() -> void:
	var frames := PackedFloat32Array()
	frames.resize(600)
	frames.fill(20.0)
	var result: Dictionary = PerfTest.summary(frames)
	assert_almost(result["fps"], 50.0, 0.01)
	assert_almost(result["low"], 50.0, 0.01)
	assert_eq(result["stutters"], 0)


func test_summary_takes_the_slowest_hundredth() -> void:
	var frames := PackedFloat32Array()
	frames.resize(200)
	frames.fill(10.0)
	frames[7] = 100.0
	frames[90] = 60.0
	var result: Dictionary = PerfTest.summary(frames)
	assert_almost(result["low"], 1000.0 / 80.0, 0.01)
	assert_eq(result["stutters"], 2)


func test_summary_of_nothing() -> void:
	assert_almost(PerfTest.summary(PackedFloat32Array())["fps"], 0.0)
