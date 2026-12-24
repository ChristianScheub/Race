class_name TestDrive
extends Node3D
## "Probefahrt": one car on one track with the player's controls, until the
## menus and races exist. Uses harbor_night when it is there, otherwise the
## built-in test loop.

const VEHICLE := preload("res://scenes/vehicle/vehicle.tscn")
const PLAYER_INPUT := preload("res://scenes/vehicle/player_input.tscn")
const CHASE_CAMERA := preload("res://scenes/vehicle/chase_camera.tscn")

var track_id: String = "harbor_night"
var car_id: String = ""

var vehicle: Vehicle
var input: PlayerInput
var camera: ChaseCamera
var centerline := PackedVector3Array()

var _start := Transform3D.IDENTITY
var _speed := Label.new()
var _reported_throttle: bool = false
var _reported_moving: bool = false


func _ready() -> void:
	var night: bool = _build_track()
	var cars: Array[Dictionary] = GameData.list_cars()
	var car: Dictionary = {}
	if not car_id.is_empty():
		car = GameData.get_car(car_id)
	elif not cars.is_empty():
		car = cars[0]
	vehicle = VEHICLE.instantiate()
	vehicle.setup(car, Color(str(car.get("default_color", "#c8102e"))))
	add_child(vehicle)
	vehicle.reset_to(_start)
	if night:
		vehicle.get_visuals().set_headlights(true)
	input = PLAYER_INPUT.instantiate()
	input.vehicle = vehicle
	add_child(input)
	input.set_track(centerline)
	camera = CHASE_CAMERA.instantiate()
	camera.target = vehicle
	add_child(camera)
	camera.current = true
	_build_overlay()
	Graphics.apply(self)


func _process(_delta: float) -> void:
	_speed.text = "%3d km/h" % int(round(vehicle.speed_kmh))
	# Markers for the emulator smoke test (tools/ci/emulator_smoke.sh).
	if not _reported_throttle and vehicle.throttle_input > 0.5:
		_reported_throttle = true
		print("RACE_DRIVE_THROTTLE fps=%.1f" % Engine.get_frames_per_second())
	if not _reported_moving and vehicle.speed_kmh > 8.0:
		_reported_moving = true
		print("RACE_DRIVE_OK fps=%.1f" % Engine.get_frames_per_second())


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause"):
		leave()


func reset_car() -> void:
	var nearest: int = 0
	for i in centerline.size():
		if centerline[i].distance_squared_to(vehicle.global_position) \
				< centerline[nearest].distance_squared_to(vehicle.global_position):
			nearest = i
	var next: Vector3 = centerline[(nearest + 1) % centerline.size()]
	var direction: Vector3 = (next - centerline[nearest]).normalized()
	vehicle.reset_to(Transform3D(Basis.looking_at(direction), centerline[nearest] + Vector3(0, 0.1, 0)))


func leave() -> void:
	get_tree().change_scene_to_file("res://src/core/boot.tscn")


## Returns true at night.
func _build_track() -> bool:
	for track: Dictionary in GameData.list_tracks():
		if track["id"] != track_id or not ResourceLoader.exists(track["model"]):
			continue
		add_child(Models.load_scene(track["model"]).instantiate())
		var environment: String = "res://assets/tracks/%s/%s_env.tscn" % [track_id, track_id]
		if ResourceLoader.exists(environment):
			add_child((load(environment) as PackedScene).instantiate())
		for point: Array in track["centerline"]:
			centerline.append(Vector3(point[0], point[1], point[2]))
		var grid: Dictionary = track["start_grid"][0]
		var at: Array = grid["pos"]
		_start = Transform3D(Basis(Vector3.UP, deg_to_rad(grid["yaw_deg"])), Vector3(at[0], at[1], at[2]))
		return track.get("environment", "") == "night"
	var test_track := TestTrack.new()
	add_child(test_track)
	centerline = test_track.centerline
	_start = test_track.start_transform()
	return false


func _build_overlay() -> void:
	var layer := CanvasLayer.new()
	layer.layer = 6
	add_child(layer)
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layer.add_child(root)
	_speed.add_theme_font_size_override("font_size", 64)
	_speed.add_theme_constant_override("outline_size", 10)
	_speed.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.65))
	_speed.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT)
	_speed.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_speed.position += Vector2(-48.0, 24.0)
	root.add_child(_speed)
	var buttons := HBoxContainer.new()
	buttons.position = Vector2(36.0, 28.0)
	buttons.add_theme_constant_override("separation", 20)
	root.add_child(buttons)
	for entry: Array in [["Zurück", leave], ["Zurücksetzen", reset_car]]:
		var button := Button.new()
		button.text = entry[0]
		button.custom_minimum_size = Vector2(180.0, 96.0)
		button.add_theme_font_size_override("font_size", 28)
		button.focus_mode = Control.FOCUS_NONE
		button.pressed.connect(entry[1])
		buttons.add_child(button)
