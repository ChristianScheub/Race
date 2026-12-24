extends SceneTree
## Screenshot of one car in Godot with sky reflections and a ground shadow.
##   godot --path <project> --script <this file> -- <car id> <out.png>
## The project needs assets/cars/ and res://sky.hdr.


func _init() -> void:
	_shoot.call_deferred()


func _shoot() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	var id: String = args[0]
	root.size = Vector2i(1280, 720)
	root.msaa_3d = Viewport.MSAA_4X
	root.scaling_3d_scale = 2.0

	var sky_material := PanoramaSkyMaterial.new()
	sky_material.panorama = load("res://sky.hdr")
	var sky := Sky.new()
	sky.sky_material = sky_material
	sky.radiance_size = Sky.RADIANCE_SIZE_512
	var environment := Environment.new()
	environment.background_mode = Environment.BG_SKY
	environment.sky = sky
	environment.tonemap_mode = Environment.TONE_MAPPER_ACES
	environment.tonemap_exposure = 0.85
	environment.glow_enabled = true
	environment.glow_intensity = 0.3
	environment.glow_bloom = 0.0
	environment.glow_hdr_threshold = 2.5
	var world := WorldEnvironment.new()
	world.environment = environment
	root.add_child(world)

	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-38.0, 35.0, 0.0)
	sun.light_energy = 0.8
	sun.light_color = Color(1.0, 0.86, 0.72)
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 30.0
	root.add_child(sun)

	var ground := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(2000.0, 2000.0)
	var asphalt := StandardMaterial3D.new()
	asphalt.albedo_color = Color(0.07, 0.07, 0.075)
	asphalt.roughness = 0.55
	plane.material = asphalt
	ground.mesh = plane
	root.add_child(ground)

	root.add_child(_contact_shadow())

	var car: Node3D = (load("res://assets/cars/%s/%s.glb" % [id, id]) as PackedScene).instantiate()
	root.add_child(car)
	if OS.get_environment("NOCOAT") == "":
		_apply_game_paint(car)
	if OS.get_environment("NOSHADOW") != "":
		sun.shadow_enabled = false
	if OS.get_environment("NOLOD") != "":
		root.mesh_lod_threshold = 0.0
	if OS.get_environment("NONORMAL") != "":
		_drop_paint_normal(car)

	var camera := Camera3D.new()
	camera.fov = 26.0
	root.add_child(camera)
	var views: Dictionary = {"front": Vector3(4.4, 1.5, -5.9), "rear": Vector3(-4.1, 1.8, 6.1)}
	for view: String in views:
		camera.position = views[view]
		camera.look_at(Vector3(0.0, 0.55, 0.0))
		for i in 12:
			await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(args[1].replace(".png", "_%s.png" % view))
	quit()


## What the driving package has to set: Godot does not import glTF clearcoat.
func _apply_game_paint(car: Node) -> void:
	for material: BaseMaterial3D in _materials(car, ["paint", "trim_gloss"]):
		material.clearcoat_enabled = true
		material.clearcoat = 1.0
		material.clearcoat_roughness = 0.05


func _drop_paint_normal(car: Node) -> void:
	for material: BaseMaterial3D in _materials(car, ["paint"]):
		material.normal_enabled = false


func _materials(car: Node, names: Array) -> Array[BaseMaterial3D]:
	var found: Array[BaseMaterial3D] = []
	for node: MeshInstance3D in car.find_children("*", "MeshInstance3D", true, false):
		for surface in node.mesh.get_surface_count():
			var material := node.mesh.surface_get_material(surface) as BaseMaterial3D
			if material != null and material.resource_name in names:
				found.append(material)
	return found


## Soft blob under the car (stand-in for the contact shadow of the game).
func _contact_shadow() -> MeshInstance3D:
	var gradient := Gradient.new()
	gradient.offsets = PackedFloat32Array([0.0, 0.55, 1.0])
	gradient.colors = PackedColorArray([Color(0, 0, 0, 0.85), Color(0, 0, 0, 0.6), Color(0, 0, 0, 0)])
	var texture := GradientTexture2D.new()
	texture.gradient = gradient
	texture.fill = GradientTexture2D.FILL_RADIAL
	texture.fill_from = Vector2(0.5, 0.5)
	texture.fill_to = Vector2(1.0, 0.5)
	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.albedo_texture = texture
	var quad := PlaneMesh.new()
	quad.size = Vector2(2.9, 5.4)
	quad.material = material
	var instance := MeshInstance3D.new()
	instance.mesh = quad
	instance.position.y = 0.004
	return instance
