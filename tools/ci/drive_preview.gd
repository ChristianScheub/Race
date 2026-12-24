extends SceneTree
## Drives the test drive scene on autopilot and saves pictures of typical
## moments (UX bar, section 13). Run under Xvfb with --fixed-fps 30.
##   godot --path . --fixed-fps 30 --script res://tools/ci/drive_preview.gd -- <out dir> [track] [car]

var _drive: Node
var _out: String


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	_out = args[0] if args.size() > 0 else "build/preview"
	DirAccess.make_dir_recursive_absolute(_out)
	var scene: PackedScene = load("res://scenes/vehicle/test_drive.tscn")
	_drive = scene.instantiate()
	if args.size() > 1:
		_drive.track_id = args[1]
	if args.size() > 2:
		_drive.car_id = args[2]
	_drive.show_overlay = false
	root.add_child(_drive)
	var vehicle: Node = _drive.vehicle
	var pilot: Node = _drive.input
	pilot.set_physics_process(false)
	pilot.steering_assist = 1.0
	pilot.controls_visible = true
	pilot.get_child(0).visible = true

	print("scene ready")
	await _pilot(vehicle, pilot, 0.6, 0.0)
	print("settled")
	await _shot("start")
	await _until(vehicle, pilot, 50.0)
	await _shot("050kmh")
	await _until(vehicle, pilot, 220.0, 6.0)
	await _shot("fast")
	vehicle.nitro_charge = 1.0
	await _pilot(vehicle, pilot, 1.2, 1.0, 0.0, false, true)
	await _shot("nitro")
	await _pilot(vehicle, pilot, 1.6, 0.0, 0.0, false, false, 1.0)
	await _pilot(vehicle, pilot, 1.1, 0.8, 0.8, true)
	await _shot("drift")
	quit()


func _until(vehicle: Node, pilot: Node, kmh: float, limit: float = 12.0) -> void:
	var time: float = 0.0
	while vehicle.speed_kmh < kmh and time < limit:
		await _pilot(vehicle, pilot, 0.1, 1.0)
		time += 0.1


func _pilot(vehicle: Node, pilot: Node, seconds: float, throttle: float,
		steer: float = 0.0, handbrake: bool = false, nitro: bool = false, brake: float = 0.0) -> void:
	for i in int(seconds * 60.0):
		var line: float = pilot.assisted_steer(0.0) if steer == 0.0 else steer
		vehicle.set_input(throttle, brake, line, handbrake, nitro)
		await physics_frame


func _shot(label: String) -> void:
	await RenderingServer.frame_post_draw
	var path: String = _out.path_join(label + ".png")
	root.get_texture().get_image().save_png(path)
	print("saved %s at %d km/h, slip %.0f" % [path, _drive.vehicle.speed_kmh, _drive.vehicle.slip_angle_deg])
