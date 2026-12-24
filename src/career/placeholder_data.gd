class_name PlaceholderData
extends RefCounted
## Stand-ins until the cars and tracks packages deliver. Same keys as the files
## below data/, see docs/ARCHITEKTUR.md.


static func cars() -> Array[Dictionary]:
	return [
		_car("lumo", "Lumo S", "C", 1150, 215, 6.9, 0.55, 0.55, 0.40, 2.55, 0.32, 0, "#c8102e"),
		_car("tarva", "Tarva GT", "C", 1280, 235, 6.0, 0.62, 0.60, 0.45, 2.62, 0.33, 16000, "#1d4ed8"),
		_car("strix", "Strix RS", "B", 1350, 265, 4.8, 0.72, 0.70, 0.55, 2.60, 0.34, 42000, "#f59e0b"),
		_car("korvid", "Korvid V8", "B", 1580, 285, 4.3, 0.66, 0.68, 0.65, 2.80, 0.35, 58000, "#111418"),
		_car("zephra", "Zephra X", "A", 1320, 325, 3.2, 0.84, 0.82, 0.75, 2.68, 0.35, 96000, "#e8e8ea"),
		_car("axon", "Axon One", "A", 1500, 345, 2.7, 0.90, 0.90, 0.85, 2.71, 0.37, 130000, "#d40000"),
	]


static func _car(id: String, name: String, car_class: String, mass: float, top: float,
		accel: float, handling: float, braking: float, nitro: float, wheelbase: float,
		wheel_radius: float, price: int, color: String) -> Dictionary:
	return {
		"id": id, "name": name, "class": car_class,
		"model": "res://assets/cars/%s/%s.glb" % [id, id],
		"mass_kg": mass, "top_speed_kmh": top, "accel_0_100_s": accel,
		"handling": handling, "braking": braking, "nitro": nitro,
		"wheelbase_m": wheelbase, "track_width_m": 1.6, "wheel_radius_m": wheel_radius,
		"price": price, "default_color": color,
	}


static func track(id: String) -> Dictionary:
	match id:
		"alpine_pass":
			return _track(id, "Alpenpass", "sprint", "day", 11.0, _sprint_line())
		"desert_loop":
			return _track(id, "Wüstenring", "circuit", "sunset", 15.0, _loop_line(330.0, 210.0, 0.16, 3))
		_:
			return _track("harbor_night", "Hafen bei Nacht", "circuit", "night", 14.0,
					_loop_line(260.0, 170.0, 0.22, 4))


static func _track(id: String, name: String, type: String, environment: String,
		width: float, line: PackedVector3Array) -> Dictionary:
	var centerline: Array = []
	var length: float = 0.0
	for i in line.size():
		centerline.append([line[i].x, line[i].y, line[i].z])
		if i > 0:
			length += line[i].distance_to(line[i - 1])
	var checkpoints: Array = []
	var first: int = 16 if type == "sprint" else 0
	for i in range(first, line.size() - 8, 40):
		checkpoints.append(i)
	if type == "sprint":
		checkpoints.append(line.size() - 8)
	else:
		length += line[0].distance_to(line[line.size() - 1])
	var grid: Array = []
	var start: int = first
	var forward: Vector3 = (line[start + 1] - line[start]).normalized()
	var right: Vector3 = forward.cross(Vector3.UP).normalized()
	for slot in 8:
		var pos: Vector3 = line[start] - forward * (8.0 + slot * 5.0) \
				+ right * (-2.6 if slot % 2 == 0 else 2.6) + Vector3.UP * 0.2
		grid.append({"pos": [pos.x, pos.y, pos.z],
				"yaw_deg": rad_to_deg(atan2(-forward.x, -forward.z))})
	return {
		"id": id, "name": name, "type": type, "environment": environment,
		"model": "res://assets/tracks/%s/%s.glb" % [id, id],
		"length_m": roundf(length), "road_width_m": width, "centerline": centerline,
		"checkpoints": checkpoints, "start_grid": grid,
	}


## Closed loop: a wobbled ellipse, resampled to about 5 m.
static func _loop_line(radius_x: float, radius_z: float, wobble: float, lobes: int) -> PackedVector3Array:
	var dense := PackedVector3Array()
	for i in 720:
		var a: float = TAU * i / 720.0
		var r: float = 1.0 + wobble * sin(a * lobes) * 0.55
		dense.append(Vector3(cos(a) * radius_x * r, 0.0, -sin(a) * radius_z * r))
	return _resample(dense, 5.0)


static func _sprint_line() -> PackedVector3Array:
	var dense := PackedVector3Array()
	for i in 1600:
		var t: float = i / 1599.0
		dense.append(Vector3(sin(t * TAU * 3.0) * 90.0, t * 40.0, 500.0 - t * 1900.0))
	return _resample(dense, 5.0)


static func _resample(dense: PackedVector3Array, step: float) -> PackedVector3Array:
	var result := PackedVector3Array([dense[0]])
	var travelled: float = 0.0
	for i in range(1, dense.size()):
		travelled += dense[i].distance_to(dense[i - 1])
		if travelled >= step:
			result.append(dense[i])
			travelled = 0.0
	return result
