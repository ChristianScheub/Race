extends TestCase
## Parts and sliders have a measurable effect on what the real vehicle computes.


func _specs(levels: Dictionary, setup: Dictionary = {}) -> DriveSpecs:
	return DriveSpecs.from_car_data(Upgrades.apply(Catalog.car("lumo"), levels, setup))


func test_every_part_changes_the_vehicle() -> void:
	var stock: DriveSpecs = _specs({})
	for part: String in Upgrades.PARTS:
		var tuned: DriveSpecs = _specs({part: 3})
		var changed: bool = false
		for key: String in ["mass", "top_speed", "base_accel", "brake_decel", "lateral_accel",
				"steer_rate", "nitro_accel", "nitro_top_factor"]:
			if absf(float(tuned.get(key)) - float(stock.get(key))) > 0.001:
				changed = true
		assert_true(changed, part + " has no effect")
	assert_true(_specs({"engine": 3}).top_speed > stock.top_speed * 1.05)
	assert_true(_specs({"brakes": 3}).brake_decel > stock.brake_decel)
	assert_true(_specs({"tires": 3}).lateral_accel > stock.lateral_accel)
	assert_true(_specs({"weight": 3}).mass < stock.mass * 0.92)


func test_every_slider_changes_the_vehicle() -> void:
	var stock: DriveSpecs = _specs({})
	var long_gears: DriveSpecs = _specs({}, {"gearing": 1.0})
	assert_true(long_gears.top_speed > stock.top_speed and long_gears.base_accel < stock.base_accel)
	var drift: DriveSpecs = _specs({}, {"grip_drift": 1.0})
	var grip: DriveSpecs = _specs({}, {"grip_drift": -1.0})
	assert_true(drift.lateral_accel < grip.lateral_accel)
	var rear: DriveSpecs = _specs({}, {"brake_balance": 1.0})
	assert_almost(rear.brake_balance, 1.0)
	assert_true(rear.brake_decel < stock.brake_decel)
