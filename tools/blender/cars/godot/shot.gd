extends SceneTree
## Screenshots of one car in Godot on an asphalt ground, 1920x1080.
##   godot --path <project> --script <this file> -- <car id> <out prefix> [#rrggbb]
## The project needs assets/cars/ and res://sky.hdr.

const VIEWS: Dictionary = {
	# name: camera position, look-at, vertical field of view
	"front": [Vector3(4.4, 1.5, -5.9), Vector3(0.0, 0.5, 0.0), 27.0],
	"chase": [Vector3(-1.1, 1.9, 5.5), Vector3(0.0, 0.6, -0.3), 34.0],
	"close": [Vector3(-2.3, 1.15, 3.9), Vector3(-0.2, 0.6, 1.7), 36.0],
}


func _init() -> void:
	_shoot.call_deferred()


func _shoot() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	var id: String = args[0]
	root.size = Vector2i(1920, 1080)
	root.msaa_3d = Viewport.MSAA_4X
	root.use_debanding = true

	var sky_material := PanoramaSkyMaterial.new()
	sky_material.panorama = load("res://sky.hdr")
	var sky := Sky.new()
	sky.sky_material = sky_material
	sky.radiance_size = Sky.RADIANCE_SIZE_512
	if RenderingServer.get_current_rendering_method() == "mobile":
		sky.radiance_size = Sky.RADIANCE_SIZE_256
	var environment := Environment.new()
	environment.background_mode = Environment.BG_SKY
	environment.sky = sky
	environment.tonemap_mode = Environment.TONE_MAPPER_ACES
	environment.tonemap_exposure = 0.85
	environment.glow_enabled = true
	environment.glow_intensity = 0.3
	environment.glow_bloom = 0.0
	environment.glow_hdr_threshold = 2.0
	var world := WorldEnvironment.new()
	world.environment = environment
	root.add_child(world)

	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-40.0, 40.0, 0.0)
	sun.light_energy = 0.9
	sun.light_color = Color(1.0, 0.88, 0.76)
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 30.0
	root.add_child(sun)

	root.add_child(_asphalt())
	root.add_child(_contact_shadow(id))

	var car: Node3D = (load("res://assets/cars/%s/%s.glb" % [id, id]) as PackedScene).instantiate()
	root.add_child(car)
	_apply_game_paint(car, args[2] if args.size() > 2 else "")

	var camera := Camera3D.new()
	root.add_child(camera)
	for view: String in VIEWS:
		camera.position = VIEWS[view][0]
		camera.look_at(VIEWS[view][1])
		camera.fov = VIEWS[view][2]
		for i in 10:
			await process_frame
		await RenderingServer.frame_post_draw
		print("view ", view)
		root.get_texture().get_image().save_png("%s_%s.png" % [args[1], view])
	quit()


## What the driving package has to set: Godot does not import glTF clearcoat.
func _apply_game_paint(car: Node, color: String) -> void:
	for node: MeshInstance3D in car.find_children("*", "MeshInstance3D", true, false):
		for surface in node.mesh.get_surface_count():
			var material := node.mesh.surface_get_material(surface) as BaseMaterial3D
			if material.resource_name != "paint":
				continue
			material.clearcoat_enabled = true
			material.clearcoat = 1.0
			material.clearcoat_roughness = 0.05
			if color != "":
				material.albedo_color = Color(color)


func _asphalt() -> MeshInstance3D:
	var noise := FastNoiseLite.new()
	noise.noise_type = FastNoiseLite.TYPE_CELLULAR
	noise.frequency = 0.18
	var ramp := Gradient.new()
	ramp.colors = PackedColorArray([Color(0.045, 0.045, 0.048), Color(0.11, 0.108, 0.105)])
	var grain := NoiseTexture2D.new()
	grain.width = 512
	grain.height = 512
	grain.seamless = true
	grain.noise = noise
	grain.color_ramp = ramp
	var bumps := NoiseTexture2D.new()
	bumps.width = 512
	bumps.height = 512
	bumps.seamless = true
	bumps.noise = noise
	bumps.as_normal_map = true
	bumps.bump_strength = 1.0
	var material := StandardMaterial3D.new()
	material.albedo_texture = grain
	material.normal_enabled = true
	material.normal_texture = bumps
	material.roughness = 0.8
	material.uv1_scale = Vector3(60.0, 60.0, 1.0)
	material.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	var plane := PlaneMesh.new()
	plane.size = Vector2(300.0, 300.0)
	plane.material = material
	var instance := MeshInstance3D.new()
	instance.mesh = plane
	return instance


func _contact_shadow(id: String) -> MeshInstance3D:
	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.albedo_texture = load("res://assets/cars/%s/%s_shadow.png" % [id, id])
	var quad := PlaneMesh.new()
	quad.size = Vector2(3.2, 6.0)
	quad.material = material
	var instance := MeshInstance3D.new()
	instance.mesh = quad
	instance.position.y = 0.006
	return instance
