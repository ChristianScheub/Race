extends Node3D
## Small start scene of the foundation package: a turntable with the first car
## (or a placeholder built from boxes) and the data counts. The menus package
## replaces it as main scene.

const TURN_SPEED: float = 0.5

var _turntable := Node3D.new()


func _ready() -> void:
	_build_stage()
	_build_car()
	_build_labels()
	# Marker for the emulator smoke test (tools/ci/emulator_smoke.sh).
	print("RACE_BOOT_OK cars=%d tracks=%d renderer=%s" % [
		GameData.list_cars().size(), GameData.list_tracks().size(),
		RenderingServer.get_current_rendering_method()])


func _process(delta: float) -> void:
	_turntable.rotate_y(TURN_SPEED * delta)


func _build_stage() -> void:
	var environment := Environment.new()
	var sky_material := ProceduralSkyMaterial.new()
	sky_material.sky_top_color = Color("#141a33")
	sky_material.sky_horizon_color = Color("#c0705a")
	sky_material.ground_horizon_color = Color("#4a3550")
	sky_material.ground_bottom_color = Color("#10131f")
	var sky := Sky.new()
	sky.sky_material = sky_material
	environment.background_mode = Environment.BG_SKY
	environment.sky = sky
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	environment.ambient_light_energy = 1.2
	environment.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	var world := WorldEnvironment.new()
	world.environment = environment
	add_child(world)

	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-45.0, -35.0, 0.0)
	sun.light_color = Color("#ffd2a1")
	sun.light_energy = 1.4
	sun.shadow_enabled = true
	add_child(sun)

	var camera := Camera3D.new()
	camera.position = Vector3(0.0, 2.6, 7.0)
	camera.rotation_degrees = Vector3(-15.0, 0.0, 0.0)
	camera.fov = 50.0
	add_child(camera)

	var disc := CylinderMesh.new()
	disc.top_radius = 3.2
	disc.bottom_radius = 3.2
	disc.height = 0.2
	disc.radial_segments = 64
	disc.material = _material(Color("#2a2f40"), 0.6, 0.25)
	_add_mesh(self, disc, Vector3(0.0, -0.1, 0.0))
	add_child(_turntable)


func _build_car() -> void:
	var cars: Array[Dictionary] = GameData.list_cars()
	if not cars.is_empty() and ResourceLoader.exists(cars[0]["model"]):
		var scene: PackedScene = Models.load_scene(cars[0]["model"])
		_turntable.add_child(scene.instantiate())
		return
	var paint: StandardMaterial3D = _material(Color("#c8102e"), 0.5, 0.2)
	paint.clearcoat_enabled = true
	_add_box(Vector3(1.8, 0.5, 4.0), Vector3(0.0, 0.6, 0.0), paint)
	_add_box(Vector3(1.5, 0.45, 1.8), Vector3(0.0, 1.05, 0.3), _material(Color("#0b1020"), 0.8, 0.05))
	var wheel := CylinderMesh.new()
	wheel.top_radius = 0.38
	wheel.bottom_radius = 0.38
	wheel.height = 0.3
	wheel.material = _material(Color("#0c0c0e"), 0.0, 0.8)
	for x: float in [-0.9, 0.9]:
		for z: float in [-1.3, 1.3]:
			_add_mesh(_turntable, wheel, Vector3(x, 0.38, z)).rotation_degrees.z = 90.0


func _build_labels() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	var box := VBoxContainer.new()
	box.position = Vector2(48.0, 32.0)
	layer.add_child(box)
	_add_label(box, "RACE", 72)
	_add_label(box, "Grundgerüst %s" % ProjectSettings.get_setting("application/config/version"), 28)
	_add_label(box, "Autos: %d · Strecken: %d" % [
		GameData.list_cars().size(), GameData.list_tracks().size()], 28)
	var drive := Button.new()
	drive.text = "Probefahrt"
	drive.custom_minimum_size = Vector2(320.0, 112.0)
	drive.add_theme_font_size_override("font_size", 40)
	drive.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT)
	drive.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	drive.grow_vertical = Control.GROW_DIRECTION_BEGIN
	drive.position -= Vector2(48.0, 40.0)
	drive.pressed.connect(func() -> void:
		get_tree().change_scene_to_file("res://scenes/vehicle/test_drive.tscn"))
	layer.add_child(drive)


func _add_label(parent: Control, text: String, size: int) -> void:
	var label := Label.new()
	label.text = text
	label.add_theme_font_size_override("font_size", size)
	parent.add_child(label)


func _material(color: Color, metallic: float, roughness: float) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.albedo_color = color
	material.metallic = metallic
	material.roughness = roughness
	return material


func _add_box(size: Vector3, where: Vector3, material: Material) -> void:
	var box := BoxMesh.new()
	box.size = size
	box.material = material
	_add_mesh(_turntable, box, where)


func _add_mesh(parent: Node3D, mesh: Mesh, where: Vector3) -> MeshInstance3D:
	var instance := MeshInstance3D.new()
	instance.mesh = mesh
	instance.position = where
	parent.add_child(instance)
	return instance
