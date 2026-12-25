extends DriveTest


func test_rests_on_its_wheels() -> void:
	flat_ground()
	var car: Vehicle = await spawn(FAST_CAR)
	await drive(car, 2.0, 0.0, 0.0, 0.0)
	assert_almost(car.global_position.y, 0.0, 0.03, "ride height")
	assert_true(car.speed_kmh < 0.5, "creeps at %f km/h" % car.speed_kmh)
	assert_true(car.global_basis.y.y > 0.999, "not level")


func test_acceleration_matches_car_data() -> void:
	flat_ground()
	for data: Dictionary in [SLOW_CAR, FAST_CAR]:
		var car: Vehicle = await spawn(data)
		var seconds: float = await accelerate_to(car, 100.0)
		var wanted: float = data["accel_0_100_s"]
		print("      %s: 0-100 in %.2f s (data %.2f s)" % [data["id"], seconds, wanted])
		assert_almost(seconds, wanted, wanted * 0.1, data["id"])
		car.queue_free()
		await wait_physics_frames(2)


func test_top_speed_matches_car_data() -> void:
	flat_ground()
	for data: Dictionary in [SLOW_CAR, FAST_CAR]:
		var car: Vehicle = await spawn(data)
		await drive(car, 45.0, 1.0, 0.0, 0.0)
		var wanted: float = data["top_speed_kmh"]
		print("      %s: top speed %.1f km/h (data %.0f)" % [data["id"], car.speed_kmh, wanted])
		assert_almost(car.speed_kmh, wanted, wanted * 0.03, data["id"])
		assert_true(absf(car.global_position.x) < 2.0, "drifts off a straight line by %f m" % car.global_position.x)
		car.queue_free()
		await wait_physics_frames(2)


func test_positive_steer_turns_right() -> void:
	flat_ground()
	var car: Vehicle = await spawn(SLOW_CAR)
	await accelerate_to(car, 50.0)
	await drive(car, 1.0, 0.3, 0.0, 0.5)
	assert_true(car.global_position.x > 1.0, "x = %f" % car.global_position.x)
	assert_true((-car.global_basis.z).x > 0.2, "nose does not point right")


func test_full_lock_stays_controllable() -> void:
	flat_ground()
	for data: Dictionary in [SLOW_CAR, FAST_CAR]:
		for kmh: float in [60.0, 130.0, 210.0]:
			var car: Vehicle = await spawn(data)
			await launch(car, kmh)
			var worst_slip: float = 0.0
			var lowest_up: float = 1.0
			var turned: float = 0.0
			var last: Vector3 = -car.global_basis.z
			for i in 150:
				await drive(car, DT, 0.6, 0.0, 1.0)
				worst_slip = maxf(worst_slip, car.slip_angle_deg)
				lowest_up = minf(lowest_up, car.global_basis.y.y)
				var now: Vector3 = -car.global_basis.z
				turned += rad_to_deg(last.angle_to(now))
				last = now
			var label: String = "%s at %d km/h" % [data["id"], kmh]
			assert_true(worst_slip < 14.0, "%s slides: %.1f deg" % [label, worst_slip])
			assert_true(lowest_up > 0.97, "%s rolls: %.3f" % [label, lowest_up])
			assert_true(turned > 15.0, "%s barely turns: %.1f deg" % [label, turned])
			car.queue_free()
			await wait_physics_frames(2)


func test_handbrake_drifts_and_recovers() -> void:
	flat_ground()
	var car: Vehicle = await spawn(FAST_CAR)
	await launch(car, 110.0)
	var worst: float = 0.0
	for i in 60:
		await drive(car, DT, 0.7, 0.0, 1.0, true)
		worst = maxf(worst, car.slip_angle_deg)
	print("      handbrake slip angle: %.1f deg" % worst)
	assert_true(worst > 15.0, "no drift: %.1f deg" % worst)
	assert_true(worst < 75.0, "spins out: %.1f deg" % worst)
	await drive(car, 2.0, 0.5, 0.0, 0.0)
	assert_true(car.slip_angle_deg < 6.0, "does not catch itself: %.1f deg" % car.slip_angle_deg)


func test_brakes_then_reverses() -> void:
	flat_ground()
	var car: Vehicle = await spawn(SLOW_CAR)
	await launch(car, 100.0)
	var start: Vector3 = car.global_position
	var steps: int = 0
	while car.forward_speed() > 0.5 and steps < 600:
		await drive(car, DT, 0.0, 1.0, 0.0)
		steps += 1
	var distance: float = start.distance_to(car.global_position)
	print("      100-0 km/h in %.1f m" % distance)
	assert_true(distance > 20.0 and distance < 55.0, "braking distance %f" % distance)
	await drive(car, 2.0, 0.0, 1.0, 0.0)
	assert_true(car.forward_speed() < -3.0, "does not reverse: %f" % car.forward_speed())
	assert_true(car.forward_speed() > -10.5, "reverses too fast")


func test_nitro_boosts_and_drains() -> void:
	flat_ground()
	var car: Vehicle = await spawn(SLOW_CAR)
	await launch(car, 120.0)
	var before: float = car.speed_kmh
	await drive(car, 1.5, 1.0, 0.0, 0.0)
	var normal: float = car.speed_kmh - before
	car.reset_to(Transform3D.IDENTITY)
	await launch(car, 120.0)
	car.nitro_charge = 1.0
	before = car.speed_kmh
	await drive(car, 1.5, 1.0, 0.0, 0.0, false, true)
	assert_true(car.speed_kmh - before > normal + 8.0, "boost %f vs %f" % [car.speed_kmh - before, normal])
	assert_true(car.nitro_charge < 0.7, "not drained: %f" % car.nitro_charge)


func test_controls_disabled_holds_the_car() -> void:
	flat_ground()
	var car: Vehicle = await spawn(SLOW_CAR)
	car.controls_enabled = false
	await drive(car, 2.0, 1.0, 0.0, 1.0, false, true)
	assert_true(car.speed_kmh < 1.0, "moved at %f km/h" % car.speed_kmh)


func test_wall_stops_a_fast_car_and_reports_impact() -> void:
	flat_ground()
	var wall := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(30.0, 3.0, 0.4)
	shape.shape = box
	wall.add_child(shape)
	wall.position = Vector3(0, 1.0, -40.0)
	add_node(wall)
	var car: Vehicle = await spawn(FAST_CAR)
	var impacts: Array[float] = []
	car.collided.connect(func(impact: float) -> void: impacts.append(impact))
	await launch(car, 300.0)
	await drive(car, 1.5, 1.0, 0.0, 0.0)
	assert_true(car.global_position.z > -40.0, "tunnelled through: z = %f" % car.global_position.z)
	assert_true(not impacts.is_empty() and impacts.max() > 5.0, "impacts: %s" % str(impacts))


func test_reset_to_places_and_stops() -> void:
	flat_ground()
	var car: Vehicle = await spawn(SLOW_CAR)
	await launch(car, 80.0)
	var where := Transform3D(Basis(Vector3.UP, PI * 0.5), Vector3(10, 0.05, 10))
	car.reset_to(where)
	await wait_physics_frames(2)
	assert_true(car.global_position.distance_to(where.origin) < 0.5)
	assert_true(car.speed_kmh < 3.0)


## Barrier hits at all angles, sides and speeds must never put a car on its roof.
func test_barrier_hits_keep_the_car_on_its_wheels() -> void:
	flat_ground()
	var wall := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(0.4, 0.9, 600.0)
	shape.shape = box
	wall.add_child(shape)
	wall.position = Vector3(8.0, 0.45, -250.0)
	add_node(wall)
	var car: Vehicle = await spawn(FAST_CAR)
	var lowest: float = 1.0
	for angle: float in [8.0, 25.0, 50.0, 85.0]:
		for kmh: float in [70.0, 160.0, 300.0]:
			car.reset_to(Transform3D(Basis(Vector3.UP, deg_to_rad(-angle)), Vector3(2.0, 0.05, 0.0)))
			car.linear_velocity = -car.global_basis.z * kmh / 3.6
			for i in 90:
				await drive(car, DT, 1.0, 0.0, 1.0, i % 40 > 25)
				lowest = minf(lowest, car.global_basis.y.y)
	print("      lowest up after barrier hits: %.2f" % lowest)
	assert_true(lowest > 0.7, "car tips over: up.y = %.2f" % lowest)


func test_car_on_its_roof_gets_back_up() -> void:
	flat_ground()
	var car: Vehicle = await spawn(SLOW_CAR)
	car.reset_to(Transform3D(Basis(Vector3.FORWARD, PI), Vector3(0, 1.4, 0)))
	await drive(car, 4.0, 0.0, 0.0, 0.0)
	assert_true(car.global_basis.y.y > 0.95, "still up.y = %.2f" % car.global_basis.y.y)


## Turns hard at speed; returns [largest slip angle, degrees turned].
func _corner(extra: Dictionary, brake: float, handbrake: bool) -> Array[float]:
	var car: Vehicle = await spawn(SLOW_CAR.merged(extra, true))
	await launch(car, 120.0)
	var slip: float = 0.0
	var turned: float = 0.0
	var last: Vector3 = -car.global_basis.z
	for i in 60:
		await drive(car, DT, 0.0 if brake > 0.0 else 0.8, brake, 1.0, handbrake)
		slip = maxf(slip, car.slip_angle_deg)
		turned += rad_to_deg(last.angle_to(-car.global_basis.z))
		last = -car.global_basis.z
	car.queue_free()
	await wait_physics_frames(2)
	return [slip, turned]


func test_grip_drift_slider_changes_how_loose_the_rear_is() -> void:
	flat_ground()
	var grip: Array[float] = await _corner({"grip_drift": -1.0}, 0.0, false)
	var loose: Array[float] = await _corner({"grip_drift": 1.0}, 0.0, false)
	print("      full lock slip: grip %.1f, drift %.1f deg" % [grip[0], loose[0]])
	assert_true(loose[0] > grip[0] + 2.0, "no difference")
	assert_true(loose[0] < 35.0, "uncontrollable: %f" % loose[0])


func test_brake_balance_changes_turn_in_and_stopping() -> void:
	flat_ground()
	var front: Array[float] = await _corner({"brake_balance": -1.0}, 0.6, false)
	var rear: Array[float] = await _corner({"brake_balance": 1.0}, 0.6, false)
	print("      braking turn: front bias %.0f deg, rear bias %.0f deg" % [front[1], rear[1]])
	assert_true(rear[1] > front[1] + 3.0, "no difference")
	var middle: DriveSpecs = DriveSpecs.from_car_data(SLOW_CAR)
	var biased: DriveSpecs = DriveSpecs.from_car_data(SLOW_CAR.merged({"brake_balance": 1.0}))
	assert_true(biased.brake_decel < middle.brake_decel)


func test_contact_shadow_lies_on_the_road_however_the_body_leans() -> void:
	var normal := Vector3(0.1, 1.0, 0.05).normalized()
	var point := Vector3(3.0, 2.0, -7.0)
	var car := Transform3D(Basis.from_euler(Vector3(0.2, 1.3, -0.15)), point + normal * 0.4)
	var pose: Transform3D = VehicleVisuals.ground_pose(car, point, normal)
	for corner: Vector3 in [Vector3(-1.6, 0.025, -3.0), Vector3(1.6, 0.025, 3.0)]:
		assert_almost(normal.dot(pose * corner - point), 0.025, 0.001)
	assert_almost(pose.basis.determinant(), 1.0, 0.001)


func test_contact_shadow_shows_beyond_the_body() -> void:
	var body := Vector2(2.1, 4.4)
	assert_true(VehicleVisuals.shadow_alpha(body, 0.0, 0.0) > 0.7)
	assert_true(VehicleVisuals.shadow_alpha(body, 1.05, 0.0) > 0.35, "still dark at the side")
	assert_true(VehicleVisuals.shadow_alpha(body, 0.0, 2.2) > 0.35, "and at the rear")
	assert_almost(VehicleVisuals.shadow_alpha(body, 1.6, 0.0), 0.0)

