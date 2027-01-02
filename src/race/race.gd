extends Node3D
## One race, from the countdown to the result. Set `config` before add_child
## (see docs/ARCHITEKTUR.md "Rennen starten").

signal finished(result: Dictionary)
signal restart_requested
signal quit_requested

const COUNTDOWN_S: float = 3.0
const END_DELAY_S: float = 4.0
## Where finishers come to rest: the first one furthest on, the others behind,
## alternating sides of the road.
const ROLL_OUT_M: float = 120.0
const ROLL_STEP_M: float = 11.0
const AI_NAMES: PackedStringArray = ["Mara", "Jonas", "Kaito", "Lea", "Tarek", "Nika", "Vito"]
const AI_COLORS: PackedStringArray = ["#1d4ed8", "#f59e0b", "#0f766e", "#e8e8ea", "#7c3aed", "#111418", "#15803d"]

var config: Dictionary = {}
## The racing line if the app has already worked it out (see RaceLoader).
var prepared_line: RacingLine
var track: Dictionary = {}
var path: TrackPath
var rules: RaceRules
var player: Racer
var drift: DriftScorer
var countdown: float = COUNTDOWN_S
var ghost: Ghost
## Seconds behind (+) or ahead (-) of the ghost.
var ghost_delta: float = 0.0
var time_targets: Array = []
var wrong_way: bool = false
var camera: Node3D
var hud: CanvasLayer

var _recording: Ghost
var _ghost_car: Node3D
var _controls: Node
var _end_left: float = -1.0
var _result_sent: bool = false
var _wrong_s: float = 0.0
var _lost_s: float = 0.0
var _line: RacingLine
var _player_data: Dictionary = {}
var _finishers: int = 0
var _last_progress: float = 0.0
var _tick_ms: int = 0
var _shift: WorldShift
## The race to drive on (see SavedRace), empty for a new one.
var _resumed: Dictionary = {}
var _save_left: float = SavedRace.EVERY_S
## The world of a generated road, which loads along the way; else null.
var _sections: Node3D


func _ready() -> void:
	track = Catalog.track(str(config.get("track_id", "harbor_night")))
	config = RaceSetup.normalized(config, track)
	path = TrackPath.from_track(track)
	rules = RaceRules.new(track, path, config["mode"], config["laps"])
	rules.racer_finished.connect(_on_finished)
	rules.racer_eliminated.connect(_on_eliminated)
	rules.lap_completed.connect(_on_lap)
	rules.split_passed.connect(_on_split)
	_resumed = _usable_save()
	var start: Vector3 = _grid_position(0)
	if not _resumed.is_empty():
		start = path.sample(float(_saved_player()["s"]))
	var world: Node3D = TrackWorld.build(track, path, start)
	if str(track.get("finish_gate", "")) == "game":
		world.get_child(0).add_child(FinishGate.build(path, rules.start_s + rules.finish_distance))
	# Generated roads lie up to 30 km from the origin of their shared map.
	_shift = WorldShift.new(self, path, world.get_child(0).has_method("show_around"))
	_shift.begin(start)
	_shift.attach(world)
	add_child(world)
	if world.get_child(0).has_method("set_cars"):
		_sections = world.get_child(0) as Node3D
	TrackWorld.set_quality(world, MenuGraphics.resolve(self, str(Profile.setting("quality"))))
	if config["night"]:
		TrackWorld.set_night(world)
	_spawn_field()
	if not _resumed.is_empty():
		_put_back_field()
	_spawn_player_parts()
	if track.has("tunnels"):
		add_child(Tunnels.new(track, path, player, world, config["night"]))
	if config["night"]:
		for child: Node in get_children():
			if child.has_method("get_visuals"):
				TrackWorld.glow_headlamps(child.get_visuals())
	# Only the player's car lights the road: every further lamp costs the phone dearly.
	if config["night"] and player.vehicle.has_method("get_visuals"):
		player.vehicle.get_visuals().set_headlights(true)
		TrackWorld.widen_headlights(player.vehicle.get_visuals())
	if config["mode"] == "drift":
		drift = DriftScorer.new()
		if is_long():
			time_targets = RaceSetup.drift_targets(1, rules.finish_distance)
		player.vehicle.connect("collided", func(_impact: float) -> void: drift.collided())
	if config["mode"] == "time_trial":
		_setup_time_trial()
	if player.vehicle.has_signal("collided"):
		player.vehicle.connect("collided", _on_player_collided)
	hud = (load("res://scenes/ui/hud.tscn") as PackedScene).instantiate()
	hud.set("race", self)
	add_child(hud)
	hud.connect("restart_pressed", func() -> void: restart_requested.emit())
	hud.connect("quit_pressed", func() -> void: quit_requested.emit())
	MenuGraphics.apply(self, str(Profile.setting("quality")))
	# Log markers: they tell a hanging load from a merely slow device.
	print("RACE_LOADED track=%s quality=%s ms=%d" % [config["track_id"],
			MenuGraphics.resolve(self, str(Profile.setting("quality"))), Time.get_ticks_msec()])


## A race over several sections, of which only the near ones are in memory; far rivals run without
## physics.
func is_long() -> bool:
	return track.has("sections")


func _grid_position(number: int) -> Vector3:
	var at: Array = track["start_grid"][number]["pos"]
	return Vector3(at[0], at[1], at[2]) - path.origin


func _spawn_field() -> void:
	var own: Dictionary = Catalog.car(str(config["car_id"]))
	var opponents: int = config["opponents"]
	var rivals: Array[Dictionary] = Catalog.cars().filter(
			func(car: Dictionary) -> bool: return car["class"] == own["class"])
	if prepared_line != null and prepared_line.path.size() == path.size():
		_line = prepared_line
		_line.belongs_to(path)
	else:
		_line = RacingLine.new(path)
	var grid: Array = track["start_grid"]
	var cast: Dictionary = Campaign.drivers()
	var rivals_named: Array = config["rivals"]
	for i in opponents + 1:
		# The player starts last of the field.
		var is_player: bool = i == opponents
		var place: int = mini(i, grid.size() - 1)
		var slot: Dictionary = grid[place]
		var racer := Racer.new()
		racer.is_player = is_player
		var data: Dictionary
		var color: Color
		if is_player:
			racer.name = "Du"
			data = Profile.tuned(own)
			color = Color(str(config["color"]))
			player = racer
			_player_data = data
		else:
			# Named drivers of the story first, then unknown ones.
			var who: String = str(rivals_named[i]) if i < rivals_named.size() else ""
			racer.name = AI_NAMES[i % AI_NAMES.size()]
			# Opponents get as many upgrades as the player on harder settings.
			var levels: Dictionary = {}
			if config["difficulty"] != "easy":
				levels = Profile.upgrades_of(own["id"])
			data = Upgrades.apply(rivals[i % rivals.size()], levels)
			color = Color(AI_COLORS[i % AI_COLORS.size()])
			if cast.has(who):
				racer.driver_id = who
				racer.name = cast[who]["name"]
				color = Color(str(cast[who]["color"]))
			elif config["story"]:
				racer.name = "Fahrer %d" % (i + 1)
		racer.car_id = data["id"]
		var vehicle: Node3D = Parts.vehicle()
		vehicle.call("setup", data, color)
		var pose := Transform3D(Basis(Vector3.UP, deg_to_rad(float(slot["yaw_deg"]))), _grid_position(place))
		vehicle.transform = pose
		add_child(vehicle)
		vehicle.call("reset_to", pose)
		if is_player:
			CarLook.apply(vehicle, Profile.look_of(own["id"]), color)
			if RaceSetup.has_night(track):
				TrackWorld.lighten_player(vehicle, data)
		else:
			FarModel.attach(vehicle, data)
			if RaceSetup.has_night(track):
				TrackWorld.lighten_rival(vehicle)
		vehicle.set("controls_enabled", false)
		racer.vehicle = vehicle
		if not is_player:
			var persona: AiPersona = AiPersona.make(cast.get(racer.driver_id, {}), config["difficulty"])
			racer.driver = AiDriver.new(_line, vehicle, data, persona, randf_range(-1.6, 1.6))
			if is_long() and vehicle is Vehicle:
				racer.far = FarDrive.new(racer, path)
		elif config.get("autopilot", false):
			racer.driver = AiDriver.new(_line, vehicle, data, AiPersona.make({}, "hard"), 0.0)
		rules.add(racer, pose.origin)
	_last_progress = player.progress


func _spawn_player_parts() -> void:
	camera = Parts.camera()
	camera.set("target", player.vehicle)
	Parts.put(camera, "shake_enabled", Profile.setting("camera_shake"))
	Parts.put(camera, "motion_blur_enabled", Profile.setting("motion_blur"))
	add_child(camera)
	# It takes its place in its first frame; until then the world would load what is around 0, 0, 0.
	camera.global_position = player.vehicle.global_position + Vector3.UP * 3.0
	if config.get("autopilot", false):
		return
	_controls = Parts.player_input()
	_controls.set("vehicle", player.vehicle)
	for key: String in ["scheme", "auto_throttle", "steering_assist", "tilt_sensitivity",
			"controls_scale", "controls_opacity", "controls_mirrored", "steering_sensitivity",
			"countersteer_assist", "vibration"]:
		Parts.put(_controls, key, Profile.setting(key))
	# Names used by the input scene of the driving package.
	Parts.put(_controls, "button_scale", Profile.setting("controls_scale"))
	Parts.put(_controls, "button_opacity", Profile.setting("controls_opacity"))
	Parts.put(_controls, "controls_offset", Vector2(float(Profile.setting("controls_inset")),
			float(Profile.setting("controls_raise"))))
	Parts.put(_controls, "tilt_range_deg", PlayerInput.TILT_RANGE_DEG / float(Profile.setting("tilt_sensitivity")))
	add_child(_controls)
	_controls.call("set_track", path.points)
	# Takes the way the phone is held at the start as straight ahead.
	if Profile.setting("scheme") == "tilt" and _controls.has_method("calibrate_tilt"):
		_controls.call("calibrate_tilt")


## Medal times for a long track, from what a good driver of the computer manages there: a share of the
## top speed is far too easy where the road is mostly fast.
static func long_targets(line: RacingLine, car: Dictionary, start_s: float, metres: float) -> Array:
	var driver := AiDriver.new(line, null, car, AiPersona.make({}, "hard"), 0.0, 1)
	var speeds := PackedFloat32Array()
	for i in line.path.size():
		speeds.append(driver.target_speed(i))
	var time: float = line.time_over(speeds, DriveSpecs.from_car_data(car), start_s, metres)
	return [roundf(time * 1.03), roundf(time * 1.12), roundf(time * 1.3)]


func _setup_time_trial() -> void:
	var key: String = "%s:time_trial:%d" % [config["track_id"], config["laps"]]
	var car: Dictionary = Profile.tuned(Catalog.car(str(config["car_id"])))
	# Medal times follow from the distance and what the car can do.
	var pace: float = float(car["top_speed_kmh"]) / 3.6 * 0.6
	var base: float = rules.finish_distance / pace + 3.0
	time_targets = [roundf(base), roundf(base * 1.1), roundf(base * 1.25)]
	if is_long():
		time_targets = long_targets(_line, car, rules.start_s, rules.finish_distance)
	_recording = Ghost.new()
	var rival: String = config["ghost_driver"]
	if rival.is_empty():
		ghost = Ghost.load_from(Ghost.path_for(key))
	else:
		var skill: float = float(Campaign.drivers()[rival]["skill"]) \
				* float({"easy": 0.82, "medium": 0.9, "hard": 1.0}[config["difficulty"]])
		ghost = Ghost.from_line(RacingLine.new(path), car, skill, rules.finish_distance, rules.start_s)
	if ghost == null:
		return
	_ghost_car = CarVisual.build(car, Color(0.3, 0.85, 1.0))
	var glass := StandardMaterial3D.new()
	glass.albedo_color = Color(0.3, 0.85, 1.0, 0.28)
	glass.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	glass.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	for node: Node in _ghost_car.find_children("*", "MeshInstance3D", true, false):
		(node as MeshInstance3D).material_override = glass
		(node as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_ghost_car.transform = _ghost_pose(0.0)
	add_child(_ghost_car)


func _physics_process(delta: float) -> void:
	# Runs on below zero for a moment, that is how long "LOS!" stays.
	if countdown > -1.0:
		var waiting: bool = countdown > 0.0
		# By the clock: a slow device must not stretch three seconds into minutes.
		var now: int = Time.get_ticks_msec()
		var passed: float = (now - _tick_ms) / 1000.0 if _tick_ms > 0 else delta
		_tick_ms = now
		countdown -= clampf(passed, delta, 0.5)
		if waiting and countdown <= 0.0:
			for racer: Racer in rules.racers:
				racer.vehicle.set("controls_enabled", true)
			_resume_speed()
			print("RACE_GO ms=%d" % Time.get_ticks_msec())
		if countdown > 0.0:
			return
	_shift.update(player.vehicle, _vehicles())
	if _sections != null:
		_mind_ground_and_rivals()
	var positions: Array[Vector3] = []
	for racer: Racer in rules.racers:
		positions.append(racer.vehicle.global_position)
	if not rules.over:
		rules.advance(delta, positions)
		_drive_opponents(delta)
		_watch_player(delta)
		_save_left -= delta
		if _save_left <= 0.0 and not config.get("autopilot", false):
			save_for_later()
	if _end_left >= 0.0:
		_end_left -= delta
		if _end_left < 0.0:
			_send_result()


func _vehicles() -> Array[Node3D]:
	var vehicles: Array[Node3D] = []
	for racer: Racer in rules.racers:
		vehicles.append(racer.vehicle)
	return vehicles


## Generated roads, at the start of a physics frame: the ground below the cars, and on long tracks
## which rivals are real.
func _mind_ground_and_rivals() -> void:
	var here: Vector3 = player.vehicle.global_position
	var real: Array[Node3D] = []
	var ground := PackedVector3Array()
	var coming := PackedVector3Array()
	for racer: Racer in rules.racers:
		if racer.far == null or not racer.far.on:
			real.append(racer.vehicle)
			ground.append(racer.vehicle.global_position)
		elif racer.vehicle.global_position.distance_to(here) < FarDrive.far_m + 250.0:
			coming.append(racer.vehicle.global_position)
	_sections.call("set_cars", ground, coming)
	for racer: Racer in rules.racers:
		if racer.far == null:
			continue
		var away: float = racer.vehicle.global_position.distance_to(here)
		if racer.far.on and away < FarDrive.real_m:
			if _sections.call("has_ground", racer.vehicle.global_position) and racer.far.stop(real):
				real.append(racer.vehicle)
		elif not racer.far.on and away > FarDrive.far_m:
			racer.far.start()


## The world's origin has moved by `step`; cars and track are done.
func world_shifted(step: Vector3) -> void:
	_line.points = Transform3D(Basis.IDENTITY, -step) * _line.points
	if camera.has_method("shift_world"):
		camera.call("shift_world", step)
	else:
		camera.global_position -= step
	if _controls != null and _controls.has_method("move_track"):
		_controls.call("move_track", path.points)
	if _ghost_car != null:
		_ghost_car.global_position -= step
		_ghost_car.reset_physics_interpolation()


func _drive_opponents(delta: float) -> void:
	for racer: Racer in rules.racers:
		if racer.driver == null or not (racer.active() or racer.finished):
			continue
		# A light rubber band, but none in a duel on "hard".
		if racer.active() and not racer.is_player and not (config["duel"] and config["difficulty"] == "hard"):
			var gap: float = player.progress - racer.progress
			racer.driver.boost = 1.0 + clampf(gap / 1500.0, -0.05, 0.05)
			if is_long():
				# Over half an hour a small difference would empty the road.
				racer.driver.boost += clampf(gap / 15000.0, -0.1, 0.05)
		if racer.far != null and racer.far.on:
			racer.far.drive(delta)
		else:
			racer.driver.drive(delta, racer, rules)
			if _sections != null and racer.vehicle.global_position.y < path.sample(racer.s).y - _fallen_m():
				racer.driver.reset_on_track(racer)
			if racer.far != null:
				racer.far.learn(delta)


## So far below the line a car has left the road. On generated roads another road may pass 5 m below.
func _fallen_m() -> float:
	return 3.0 if _sections != null else 6.0


func _watch_player(delta: float) -> void:
	if not player.active():
		return
	var vehicle: Node3D = player.vehicle
	var speed: float = absf(float(vehicle.get("speed_kmh")))
	var forward: Vector3 = -vehicle.global_transform.basis.z
	_wrong_s = _wrong_s + delta if forward.dot(path.direction(player.s)) < -0.4 and speed > 15.0 else 0.0
	wrong_way = _wrong_s > 1.0
	# Fallen off or far outside: back onto the road.
	var off: bool = absf(player.lateral) > path.width * 0.5 + 10.0 \
			or vehicle.global_position.y < path.sample(player.s).y - _fallen_m() \
			or vehicle.global_transform.basis.y.y < 0.3 \
			or (speed < 4.0 and absf(player.lateral) > path.width * 0.5 - 0.5)
	_lost_s = _lost_s + delta if off else 0.0
	if _lost_s > 2.5:
		reset_player()
	if drift != null:
		drift.update(delta, float(vehicle.get("slip_angle_deg")), speed)
	if _recording != null:
		_recording.record(rules.time, vehicle.global_position + path.origin, vehicle.global_rotation.y)
		if ghost != null:
			_ghost_car.transform = _ghost_pose(rules.time)
			ghost_delta = rules.time - _ghost_time_at(vehicle.global_position + path.origin)


## Ghosts are kept in track coordinates.
func _ghost_pose(time: float) -> Transform3D:
	var pose: Transform3D = ghost.sample(time)
	pose.origin -= path.origin
	return pose


## When the ghost was at the place closest to `position`.
func _ghost_time_at(position: Vector3) -> float:
	var around: int = int(rules.time * Ghost.RATE)
	var best: float = INF
	var best_i: int = around
	for i in range(maxi(0, around - 200), mini(ghost.count(), around + 200)):
		var p := Vector3(ghost.samples[i * 4], ghost.samples[i * 4 + 1], ghost.samples[i * 4 + 2])
		var d: float = p.distance_squared_to(position)
		if d < best:
			best = d
			best_i = i
	return best_i / Ghost.RATE


func reset_player() -> void:
	_lost_s = 0.0
	player.vehicle.call("reset_to", AiDriver.pose_on_track(path, player.s))
	if drift != null:
		drift.collided()


func _on_player_collided(impact: float) -> void:
	if Profile.setting("vibration") and impact > 6.0:
		Input.vibrate_handheld(int(clampf(impact * 8.0, 30.0, 200.0)))


func _on_lap(racer: Racer, lap_time: float) -> void:
	if racer.is_player and not racer.finished and racer.lap <= rules.laps:
		if rules.mode != "elimination" and racer.lap == rules.laps and rules.laps > 1:
			hud.call("announce", "LETZTE RUNDE")
		else:
			hud.call("announce", "RUNDE  %s" % Hud.format_time(lap_time))


## The time at a town, and how far the first car is ahead.
func _on_split(racer: Racer, number: int) -> void:
	if not racer.is_player:
		return
	var text: String = "%s  %s" % [str(rules.splits[number]["name"]).to_upper(), Hud.format_time(racer.splits[number])]
	if rules.racers.size() > 1:
		var gap: float = rules.split_gap(racer, number)
		text += "  +" + Hud.format_time(gap) if gap > 0.0 else "  FÜHRUNG"
	hud.call("announce", text, 4.0)


func _on_eliminated(racer: Racer) -> void:
	racer.vehicle.set("controls_enabled", false)
	racer.vehicle.call("set_input", 0.0, 1.0, 0.0, false, false)
	if racer.is_player:
		hud.call("announce", "AUSGESCHIEDEN")
		_end()
	else:
		racer.vehicle.visible = false
		racer.vehicle.process_mode = Node.PROCESS_MODE_DISABLED
		hud.call("announce", "%s ist raus" % racer.name)


func _on_finished(racer: Racer) -> void:
	_roll_out(racer)
	if not racer.is_player:
		return
	hud.call("announce", "SIEG!" if rules.mode == "elimination" else "ZIEL!")
	_end()


## A finisher stops racing: no more nitro, no more bumping into others, and it
## follows the road until it stands.
func _roll_out(racer: Racer) -> void:
	if racer.driver == null:
		racer.driver = AiDriver.new(_line, racer.vehicle, _player_data, AiPersona.make({}, "medium"), 0.0)
	racer.driver.roll_out(racer, maxf(40.0, ROLL_OUT_M - ROLL_STEP_M * _finishers),
			2.4 if _finishers % 2 == 0 else -2.4)
	_finishers += 1
	var body := racer.vehicle as PhysicsBody3D
	if body == null:
		return
	for other: Racer in rules.racers:
		var them := other.vehicle as PhysicsBody3D
		if other != racer and them != null:
			body.add_collision_exception_with(them)


func _end() -> void:
	# The thumbs are done: the buttons go, and the input stops overruling.
	if _controls != null and is_instance_valid(_controls):
		_controls.process_mode = Node.PROCESS_MODE_DISABLED
		Parts.put(_controls, "controls_visible", false)
	if not player.finished:
		player.vehicle.set("controls_enabled", false)
		player.vehicle.call("set_input", 0.0, 0.6, 0.0, false, false)
	_end_left = END_DELAY_S


## Builds the result at the end. Cars still driving get an estimated time.
func _send_result() -> void:
	if _result_sent:
		return
	_result_sent = true
	rules.over = true
	if drift != null:
		drift.bank()
	var entries: Array = []
	var order: Array[Racer] = rules.standings()
	if rules.mode != "elimination":
		order.sort_custom(func(a: Racer, b: Racer) -> bool:
			return rules.estimated_time(a) < rules.estimated_time(b))
	for racer: Racer in order:
		entries.append({"name": racer.name, "car_id": racer.car_id, "is_player": racer.is_player,
				"driver": racer.driver_id, "eliminated": racer.eliminated > 0,
				"time": rules.estimated_time(racer) if racer.eliminated == 0 else 0.0})
	var distance: float = clampf(player.progress, 0.0, rules.finish_distance)
	var result: Dictionary = {
		"mode": config["mode"], "track_id": config["track_id"], "car_id": config["car_id"],
		"difficulty": config["difficulty"], "laps": config["laps"],
		"finished": player.finished, "place": order.find(player) + 1, "racers": entries,
		"time": player.finish_time if player.finished else rules.time, "best_lap": player.best_lap,
		"distance_m": distance, "score": drift.total if drift != null else 0,
		"targets": time_targets, "splits": _split_list(),
		"ghost_time": ghost.total_time if ghost != null else 0.0,
	}
	if _recording != null and player.finished and str(config["ghost_driver"]).is_empty():
		var key: String = "%s:time_trial:%d" % [config["track_id"], config["laps"]]
		if ghost == null or player.finish_time < ghost.total_time:
			_recording.total_time = player.finish_time
			_recording.save(Ghost.path_for(key))
	if is_long():
		SavedRace.clear()
	finished.emit(result)


## The player's split times: name, time and seconds behind the first car there.
func _split_list() -> Array:
	var list: Array = []
	for i in player.splits.size():
		list.append({"name": rules.splits[i]["name"], "time": player.splits[i], "gap": rules.split_gap(player, i)})
	return list


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_PAUSED and rules != null:
		save_for_later()


## Writes the running race down; only long races against others, and only while the player is in it.
func save_for_later() -> void:
	_save_left = SavedRace.EVERY_S
	if not is_long() or config["mode"] != "sprint" or countdown > 0.0 or not player.active() or rules.over:
		return
	var racers: Array = []
	for racer: Racer in rules.racers:
		var entry: Dictionary = {"is_player": racer.is_player, "s": racer.s, "progress": racer.progress,
				"lateral": racer.lateral, "splits": Array(racer.splits), "finished": racer.finished,
				"finish_time": racer.finish_time, "nitro": racer.vehicle.get("nitro_charge"),
				"speed": racer.vehicle.call("forward_speed")}
		if racer.far != null:
			if racer.far.on:
				entry["speed"] = racer.far.speed
			entry["pace"] = racer.far.pace()
		racers.append(entry)
	var request: Dictionary = config.duplicate()
	request.erase("resume")
	SavedRace.write({"config": request, "time": rules.time, "distance": rules.finish_distance, "racers": racers})


## The saved race from the request, if it still fits the track and the field.
func _usable_save() -> Dictionary:
	var saved: Dictionary = config.get("resume", {})
	if saved.is_empty() or not is_long() or absf(float(saved["distance"]) - rules.finish_distance) > 1.0 \
			or (saved["racers"] as Array).size() != int(config["opponents"]) + 1:
		return {}
	return saved


func _saved_player() -> Dictionary:
	return (_resumed["racers"] as Array).filter(func(r: Dictionary) -> bool: return r["is_player"])[0]


## Everyone back to where they were, standing until the countdown is over.
func _put_back_field() -> void:
	rules.time = _resumed["time"]
	var here: Vector3 = path.sample(float(_saved_player()["s"]))
	for i in rules.racers.size():
		var racer: Racer = rules.racers[i]
		var saved: Dictionary = _resumed["racers"][i]
		racer.s = saved["s"]
		racer.index = path.segment_at(racer.s)
		racer.lateral = saved["lateral"]
		racer.progress = saved["progress"]
		racer.splits = PackedFloat32Array(saved["splits"])
		racer.finished = saved["finished"]
		racer.finish_time = saved["finish_time"]
		if racer.finished:
			racer.best_lap = racer.finish_time
			_finishers += 1
			racer.driver.roll_out(racer, 0.0, racer.lateral)
		racer.vehicle.set("nitro_charge", float(saved["nitro"]))
		var pose: Transform3D = AiDriver.pose_on_track(path, racer.s)
		var limit: float = path.width * 0.5 - 1.6
		pose.origin += path.right(racer.s) * clampf(racer.lateral, -limit, limit)
		racer.vehicle.call("reset_to", pose)
		if racer.far != null:
			racer.far.trust(float(saved.get("pace", 1.0)))
			if racer.finished or pose.origin.distance_to(here) > FarDrive.real_m:
				racer.far.start()
				racer.far.speed = 0.0 if racer.finished else float(saved["speed"])
	_last_progress = player.progress


## A rolling start: at "LOS!" the cars have the speed they had.
func _resume_speed() -> void:
	if _resumed.is_empty():
		return
	for i in rules.racers.size():
		var racer: Racer = rules.racers[i]
		if racer.finished or (racer.far != null and racer.far.on):
			continue
		racer.vehicle.call("place_moving", racer.vehicle.global_transform, maxf(0.0, float(_resumed["racers"][i]["speed"])))
