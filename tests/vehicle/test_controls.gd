extends DriveTest


func test_scenes_keep_the_contract() -> void:
	var player_input: PlayerInput = add_node((load("res://scenes/vehicle/player_input.tscn") as PackedScene).instantiate())
	for property: String in ["vehicle", "scheme", "auto_throttle", "steering_assist"]:
		assert_true(property in player_input, property)
	assert_true(player_input.has_method("set_track"))
	var camera: ChaseCamera = add_node((load("res://scenes/vehicle/chase_camera.tscn") as PackedScene).instantiate())
	assert_true("target" in camera)


func test_touch_layout_is_large_and_separate() -> void:
	var touch := TouchControls.new()
	add_node(touch)
	await wait_frames(2)
	var rects: Dictionary = touch.button_rects()
	for id: String in ["left", "right", "throttle", "brake", "nitro", "drift"]:
		assert_true(rects.has(id), id + " missing")
		if not rects.has(id):
			continue
		var rect: Rect2 = rects[id]
		assert_true(rect.size.x >= 96.0, "%s too small: %s" % [id, rect.size])
		assert_eq(touch.button_at(rect.get_center()), id)
		for other: String in rects:
			if other != id:
				var gap: float = rect.get_center().distance_to((rects[other] as Rect2).get_center()) \
						- rect.size.x * 0.5 - (rects[other] as Rect2).size.x * 0.5
				assert_true(gap >= 15.9, "%s and %s only %f apart" % [id, other, gap])


## Headless proof of the whole chain: finger on a button -> car input.
func test_touching_the_buttons_steers_and_drives() -> void:
	flat_ground()
	var car: Vehicle = await spawn(SLOW_CAR)
	var player_input := PlayerInput.new()
	player_input.vehicle = car
	player_input.steering_assist = 0.0
	add_node(player_input)
	await wait_frames(2)
	var touch: TouchControls = player_input.get_child(0)
	touch.visible = true
	var rects: Dictionary = touch.button_rects()
	for pair: Array in [[0, "right"], [1, "throttle"]]:
		var event := InputEventScreenTouch.new()
		event.index = pair[0]
		event.pressed = true
		event.position = (rects[pair[1]] as Rect2).get_center()
		touch._input(event)
	await wait_physics_frames(120)
	assert_true(car.steer_input > 0.5, "steer %f" % car.steer_input)
	assert_almost(car.throttle_input, 1.0)
	assert_true(car.speed_kmh > 8.0, "speed %f" % car.speed_kmh)


func test_car_lights_only_light_the_cars() -> void:
	var camera: ChaseCamera = add_node(ChaseCamera.new())
	await wait_frames(3)
	var lights: Array[Node] = camera.find_children("*", "DirectionalLight3D", true, false)
	assert_eq(lights.size(), 2)
	for light: DirectionalLight3D in lights:
		assert_eq(light.light_cull_mask, VehicleVisuals.CAR_LAYER)


## UX bar T10: the followed car fills 28 to 40 % of a wide phone screen,
## standing and at speed.
func test_followed_car_size_on_screen() -> void:
	flat_ground()
	var car: Vehicle = await spawn(FAST_CAR)
	var view := SubViewport.new()
	view.size = Vector2i(2400, 1080)
	view.world_3d = tree.root.world_3d
	add_node(view)
	var camera := ChaseCamera.new()
	camera.target = car
	view.add_child(camera)
	camera.current = true
	for speed: float in [0.0, 250.0]:
		car.speed_kmh = speed
		for i in 40:
			await wait_frames(1)
			car.speed_kmh = speed
		var half: float = (car.get_specs().track_width + 0.35) * 0.5
		var rear: float = car.get_specs().wheelbase * 0.5 + 0.75
		var left: float = camera.unproject_position(car.global_transform * Vector3(-half, 0.6, rear)).x
		var right: float = camera.unproject_position(car.global_transform * Vector3(half, 0.6, rear)).x
		var share: float = (right - left) / 2400.0
		print("      car width on screen at %d km/h: %.0f %%" % [speed, share * 100.0])
		assert_true(share > 0.28 and share < 0.40, "share %.2f at %d km/h" % [share, speed])


## Sliding backwards or spinning must not produce engine errors in the camera.
func test_camera_survives_opposite_and_tilted_motion() -> void:
	flat_ground()
	var car: Vehicle = await spawn(SLOW_CAR)
	var camera: ChaseCamera = add_node(ChaseCamera.new())
	camera.target = car
	await wait_frames(2)
	for i in 120:
		var yaw: float = i * 0.37
		car.reset_to(Transform3D(Basis(Vector3.UP, yaw) * Basis(Vector3.RIGHT, 0.2), Vector3(0, 0.1, 0)))
		# Faster than the threshold, almost exactly against the nose.
		car.linear_velocity = car.global_basis.z * 20.0 + Vector3(0.001 * (i % 3 - 1), 0, 0)
		car.speed_kmh = 72.0
		await wait_frames(1)
	assert_true(camera.global_position.is_finite())
	assert_true(camera.global_position.distance_to(car.global_position) < 12.0)


## Response of the buttons: a tap corrects a little, holding reaches full lock,
## letting go returns quickly.
func test_button_steering_responds_in_stages() -> void:
	var player_input := PlayerInput.new()
	add_node(player_input)
	var steer: float = 0.0
	for i in 6:  # 0.1 s
		steer = player_input.ramp_steer(steer, 1.0, DT)
	assert_true(steer > 0.3 and steer < 0.55, "tap: %f" % steer)
	for i in 30:  # 0.6 s in total
		steer = player_input.ramp_steer(steer, 1.0, DT)
	assert_almost(steer, 1.0, 0.01, "held")
	for i in 8:
		steer = player_input.ramp_steer(steer, 0.0, DT)
	assert_true(steer < 0.1, "released: %f" % steer)
	player_input.steering_sensitivity = 2.0
	var fast: float = 0.0
	for i in 6:
		fast = player_input.ramp_steer(fast, -1.0, DT)
	assert_true(fast < -0.45, "sensitive: %f" % fast)


func test_countersteer_help_steers_into_the_slide() -> void:
	flat_ground()
	var car: Vehicle = await spawn(SLOW_CAR)
	var player_input := PlayerInput.new()
	player_input.vehicle = car
	player_input.set_physics_process(false)
	add_node(player_input)
	for side: float in [1.0, -1.0]:
		car.linear_velocity = Vector3(5.0 * side, 0.0, -20.0)
		car.slip_angle_deg = 14.0
		var helped: float = player_input.countersteered(0.0)
		assert_true(helped * side > 0.15, "side %f: %f" % [side, helped])
	car.slip_angle_deg = 2.0
	assert_eq(player_input.countersteered(0.25), 0.25)


func test_touch_buttons_are_big_enough_and_movable() -> void:
	var touch := TouchControls.new()
	add_node(touch)
	await wait_frames(2)
	var before: Dictionary = touch.button_rects()
	for id: String in ["left", "right", "throttle", "brake", "nitro"]:
		assert_true((before[id] as Rect2).size.x >= 160.0, "%s: %s" % [id, before[id]])
	touch.inset = Vector2(40.0, 30.0)
	var after: Dictionary = touch.button_rects()
	assert_almost((after["left"] as Rect2).position.x - (before["left"] as Rect2).position.x, 40.0)
	assert_almost((before["throttle"] as Rect2).position.x - (after["throttle"] as Rect2).position.x, 40.0)
	assert_almost((before["throttle"] as Rect2).position.y - (after["throttle"] as Rect2).position.y, 30.0)


func test_touch_buttons_follow_a_moved_cut_out() -> void:
	var touch := TouchControls.new()
	add_node(touch)
	await wait_frames(2)
	var before: Rect2 = touch.button_rects()["left"]
	# As if the last layout had seen the cut-out somewhere else.
	touch._laid_out_area = Rect2(80.0, 0.0, 100.0, 100.0)
	touch._buttons["left"] = Vector3.ZERO
	touch._fingers[0] = "left"
	touch._process(1.0)
	assert_eq(touch.button_rects()["left"], before)
	assert_false(touch.is_down("left"))


func test_touch_controls_can_be_mirrored() -> void:
	var touch := TouchControls.new()
	add_node(touch)
	await wait_frames(2)
	touch.mirrored = true
	var rects: Dictionary = touch.button_rects()
	assert_true((rects["throttle"] as Rect2).get_center().x < (rects["left"] as Rect2).get_center().x)
	assert_true((rects["left"] as Rect2).get_center().x < (rects["right"] as Rect2).get_center().x)


func test_touch_supports_two_fingers_and_sliding() -> void:
	var touch := TouchControls.new()
	add_node(touch)
	await wait_frames(2)
	var rects: Dictionary = touch.button_rects()
	for pair: Array in [[0, "left"], [1, "throttle"]]:
		var event := InputEventScreenTouch.new()
		event.index = pair[0]
		event.pressed = true
		event.position = (rects[pair[1]] as Rect2).get_center()
		touch._input(event)
	assert_true(touch.is_down("left") and touch.is_down("throttle"))
	var drag := InputEventScreenDrag.new()
	drag.index = 0
	drag.position = (rects["right"] as Rect2).get_center()
	touch._input(drag)
	assert_true(touch.is_down("right") and not touch.is_down("left"))
	var release := InputEventScreenTouch.new()
	release.index = 0
	release.pressed = false
	touch._input(release)
	assert_false(touch.is_down("right"))
	assert_true(touch.is_down("throttle"))


func test_steering_assist_pulls_towards_the_track() -> void:
	flat_ground()
	var car: Vehicle = await spawn(SLOW_CAR)
	var player_input := PlayerInput.new()
	player_input.vehicle = car
	player_input.steering_assist = 1.0
	add_node(player_input)
	# A straight line three metres to the right of the car.
	var line := PackedVector3Array()
	for i in 80:
		line.append(Vector3(3.0, 0.0, 50.0 - i * 5.0))
	player_input.set_track(line)
	await launch(car, 70.0)
	assert_true(player_input.assisted_steer(0.0) > 0.05, "steers %f" % player_input.assisted_steer(0.0))
	player_input.steering_assist = 0.0
	assert_eq(player_input.assisted_steer(0.0), 0.0)


func test_auto_throttle_and_assist_drive_the_test_track() -> void:
	var track := TestTrack.new()
	add_node(track)
	var car: Vehicle = VEHICLE.instantiate()
	car.setup(SLOW_CAR, Color.RED)
	add_node(car)
	car.reset_to(track.start_transform())
	await drive(car, 1.0, 0.0, 0.0, 0.0)
	# A simple pilot on the steering assist maths: full assist, throttle by speed.
	var player_input := PlayerInput.new()
	player_input.vehicle = car
	player_input.steering_assist = 1.0
	add_node(player_input)
	player_input.set_track(track.centerline)
	player_input.set_physics_process(false)
	var worst: float = 0.0
	var travelled: float = 0.0
	var last: Vector3 = car.global_position
	for i in int(30.0 / DT):
		var throttle: float = 1.0 if car.speed_kmh < 75.0 else 0.0
		await drive(car, DT, throttle, 0.0, player_input.assisted_steer(0.0))
		travelled += last.distance_to(car.global_position)
		last = car.global_position
		if i % 30 == 0:
			var nearest: float = INF
			for point: Vector3 in track.centerline:
				nearest = minf(nearest, Vector2(point.x - last.x, point.z - last.z).length())
			worst = maxf(worst, nearest)
	print("      %.0f m on the test loop, at most %.1f m off the middle" % [travelled, worst])
	assert_true(travelled > 450.0, "only %f m" % travelled)
	assert_true(worst < TestTrack.ROAD_WIDTH * 0.5, "left the road by %f" % worst)


func test_side_blur_starts_only_at_high_speed() -> void:
	var camera: GDScript = load("res://src/camera/chase_camera.gd")
	assert_almost(camera.rush_for(150.0), 0.0)
	assert_true(camera.rush_for(190.0) > 0.0 and camera.rush_for(190.0) < 1.0)
	assert_almost(camera.rush_for(230.0), 1.0)


func test_tilt_reaches_full_lock_at_fifteen_degrees_and_is_finer_in_the_middle() -> void:
	assert_almost(PlayerInput.tilt_curve(15.0, PlayerInput.TILT_RANGE_DEG), 1.0)
	assert_almost(PlayerInput.tilt_curve(-20.0, PlayerInput.TILT_RANGE_DEG), -1.0)
	var half: float = PlayerInput.tilt_curve(7.5, PlayerInput.TILT_RANGE_DEG)
	assert_true(half > 0.3 and half < 0.5, "half tilt steers less than half: %.2f" % half)


func test_camera_never_ends_up_inside_the_car() -> void:
	var camera: GDScript = load("res://src/camera/chase_camera.gd")
	var car := Vector3(10.0, 0.5, -3.0)
	for flat: float in [0.0, 1.0, 3.0, 7.0]:
		var at: Vector3 = camera.keep_outside(car + Vector3(0.0, 1.2, flat), car)
		assert_true(at.distance_to(car) >= 4.49 or flat >= 4.5, "at %.0f m" % flat)
		assert_almost(at.z - car.z, flat)

