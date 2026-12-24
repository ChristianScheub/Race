extends SceneTree
## Assembles the photoreal harbor section (Forward+) and photographs it.
## Arguments: <build dir> <hdri file> <output prefix>

var dir: String
var textures: Dictionary = {}
var materials: Dictionary = {}


func _initialize() -> void:
	_run.call_deferred()


func tex(name: String, ext: String = "jpg") -> ImageTexture:
	if not textures.has(name):
		var image := Image.load_from_file("%s/textures/%s.%s" % [dir, name, ext])
		image.generate_mipmaps(name.ends_with("normal"))
		textures[name] = ImageTexture.create_from_image(image)
	return textures[name]


func pbr(albedo: String, rough: float, metal: float = 0.0, normal: String = "", scale: float = 1.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_texture = tex(albedo)
	m.roughness = rough
	m.metallic = metal
	m.uv1_scale = Vector3(scale, scale, 1)
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	if normal != "":
		m.normal_enabled = true
		m.normal_texture = tex(normal)
	return m


func glow(colour: Color, energy: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = Color.BLACK
	m.emission_enabled = true
	m.emission = colour
	m.emission_energy_multiplier = energy
	return m


func road_material(marked: bool) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	var shader := Shader.new()
	shader.code = FileAccess.get_file_as_string("%s/road.gdshader" % dir)
	m.shader = shader
	m.set_shader_parameter("albedo_map", tex("asphalt_albedo"))
	m.set_shader_parameter("normal_map", tex("asphalt_normal"))
	m.set_shader_parameter("noise_map", tex("noise"))
	m.set_shader_parameter("rough_map", tex("asphalt_rough"))
	m.set_shader_parameter("markings", 1.0 if marked else 0.0)
	return m


func build_materials() -> void:
	materials["road"] = road_material(true)
	var apron := pbr("concrete_albedo", 1.0, 0.0, "concrete_normal", 0.5)
	apron.roughness_texture = tex("concrete_rough")
	apron.albedo_color = Color(0.45, 0.46, 0.5)
	apron.roughness = 0.45
	materials["apron"] = apron
	var concrete := pbr("concrete_albedo", 0.8, 0.0, "concrete_normal", 1.0)
	concrete.roughness_texture = tex("concrete_rough")
	materials["concrete"] = concrete
	var iron := pbr("iron_albedo", 0.7, 0.6, "iron_normal")
	iron.roughness_texture = tex("iron_rough")
	iron.albedo_color = Color(0.7, 0.72, 0.75)
	materials["iron"] = iron
	for i: int in 6:
		var m := pbr("container%d_albedo" % i, 1.0, 0.25)
		m.roughness_texture = tex("container%d_rough" % i)
		materials["container%d" % i] = m
	for n: String in ["yellowsteel", "darksteel"]:
		var m := pbr(n + "_albedo", 1.0, 0.35)
		m.roughness_texture = tex(n + "_rough")
		materials[n] = m
	materials["steel"] = pbr("steel_albedo", 0.34, 0.85, "steel_normal")
	var fence := StandardMaterial3D.new()
	fence.albedo_texture = tex("chainlink", "png")
	fence.albedo_color = Color(0.5, 0.52, 0.56)
	fence.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS
	fence.cull_mode = BaseMaterial3D.CULL_DISABLED
	fence.metallic = 0.6
	fence.roughness = 0.45
	materials["chainlink"] = fence
	var water := StandardMaterial3D.new()
	water.albedo_color = Color(0.015, 0.035, 0.055)
	water.roughness = 0.07
	water.metallic_specular = 0.6
	water.normal_enabled = true
	var ripples := NoiseTexture2D.new()
	ripples.seamless = true
	ripples.as_normal_map = true
	ripples.bump_strength = 1.2
	ripples.noise = FastNoiseLite.new()
	water.normal_texture = ripples
	water.uv1_scale = Vector3(40, 40, 1)
	materials["water"] = water
	var facade := pbr("facade_albedo", 0.35, 0.1)
	facade.emission_enabled = true
	facade.emission_texture = tex("facade_emit")
	facade.emission = Color.BLACK
	facade.emission_energy_multiplier = 3.5
	materials["facade"] = facade
	for n: String in ["sign_start", "sign_kaiju", "sign_neon", "sign_volt"]:
		var m := pbr(n, 0.3)
		m.emission_enabled = true
		m.emission_texture = tex(n)
		m.emission = Color.BLACK
		m.emission_energy_multiplier = 1.5
		materials[n] = m
	materials["lamp_glass"] = glow(Color(1.0, 0.72, 0.42), 14.0)
	materials["white_light"] = glow(Color(0.85, 0.92, 1.0), 9.0)
	materials["red_light"] = glow(Color(1.0, 0.08, 0.04), 8.0)


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	dir = args[0]
	root.size = Vector2i(1920, 1080)
	root.msaa_3d = Viewport.MSAA_4X
	root.use_taa = false
	root.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA
	RenderingServer.directional_soft_shadow_filter_set_quality(RenderingServer.SHADOW_QUALITY_SOFT_HIGH)
	RenderingServer.positional_soft_shadow_filter_set_quality(RenderingServer.SHADOW_QUALITY_SOFT_HIGH)
	RenderingServer.environment_set_ssr_roughness_quality(RenderingServer.ENV_SSR_ROUGHNESS_QUALITY_HIGH)
	build_materials()

	var document := GLTFDocument.new()
	var state := GLTFState.new()
	if document.append_from_file("%s/slice.glb" % dir, state) != OK:
		push_error("cannot read slice.glb")
		quit(1)
		return
	var model: Node = document.generate_scene(state)
	root.add_child(model)
	var missing: Dictionary = {}
	for node: Node in model.find_children("*", "MeshInstance3D", true, false):
		var instance := node as MeshInstance3D
		for i: int in instance.mesh.get_surface_count():
			var name := instance.mesh.surface_get_material(i).resource_name
			if materials.has(name):
				instance.set_surface_override_material(i, materials[name])
			else:
				missing[name] = true  # Poly Haven scans keep their own materials
	if not missing.is_empty():
		print("scanned materials: ", missing.size())

	for raw: Dictionary in JSON.parse_string(FileAccess.get_file_as_string("%s/lights.json" % dir)):
		var light: Light3D
		if raw["type"] == "spot":
			var spot := SpotLight3D.new()
			spot.spot_range = raw["range"]
			spot.spot_angle = raw["angle"]
			spot.spot_angle_attenuation = 0.8
			spot.rotation_degrees.x = -90
			spot.shadow_enabled = raw["shadow"]
			light = spot
		else:
			var omni := OmniLight3D.new()
			omni.omni_range = raw["range"]
			light = omni
		light.light_color = Color(raw["color"])
		light.light_energy = raw["energy"]
		light.light_size = 0.15
		light.light_volumetric_fog_energy = 1.6 if raw["type"] == "spot" else 0.6
		light.position = Vector3(raw["pos"][0], raw["pos"][1], raw["pos"][2])
		root.add_child(light)

	var panorama := Image.load_from_file(args[1])
	var sky_material := ShaderMaterial.new()
	sky_material.shader = Shader.new()
	sky_material.shader.code = FileAccess.get_file_as_string("%s/sky.gdshader" % dir)
	sky_material.set_shader_parameter("panorama", ImageTexture.create_from_image(panorama))
	sky_material.set_shader_parameter("yaw", float(OS.get_environment("SKY_YAW")))
	sky_material.set_shader_parameter("energy", float(OS.get_environment("SKY_ENERGY")))
	var sky := Sky.new()
	sky.sky_material = sky_material
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_color = Color(0.2, 0.27, 0.42)
	env.ambient_light_energy = 0.9
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = 1.5
	env.ssr_enabled = OS.get_environment("NOSSR") == ""
	env.ssr_max_steps = 128
	env.ssr_fade_in = 0.1
	env.ssao_enabled = true
	env.ssao_radius = 1.4
	env.ssao_intensity = 2.5
	env.glow_enabled = true
	env.glow_intensity = 0.7
	env.glow_bloom = 0.04
	env.glow_hdr_threshold = 1.2
	env.volumetric_fog_enabled = true
	env.volumetric_fog_density = 0.005
	env.volumetric_fog_albedo = Color(0.75, 0.8, 0.9)
	env.volumetric_fog_length = 160.0
	env.volumetric_fog_ambient_inject = 0.1
	env.volumetric_fog_sky_affect = 0.0
	env.fog_enabled = true
	env.fog_light_color = Color(0.055, 0.065, 0.11)
	env.fog_density = 0.0014
	env.fog_sky_affect = 0.0
	env.adjustment_enabled = true
	env.adjustment_contrast = 1.08
	env.adjustment_saturation = 1.08
	var world := WorldEnvironment.new()
	world.environment = env
	root.add_child(world)

	var moon := DirectionalLight3D.new()
	moon.light_color = Color(0.55, 0.68, 1.0)
	moon.light_energy = 0.25
	moon.rotation_degrees = Vector3(-38, -55, 0)
	moon.shadow_enabled = true
	moon.light_volumetric_fog_energy = 0.3
	root.add_child(moon)

	var layer := CanvasLayer.new()
	var rect := ColorRect.new()
	rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	var grade := ShaderMaterial.new()
	grade.shader = Shader.new()
	grade.shader.code = FileAccess.get_file_as_string("%s/grade.gdshader" % dir)
	rect.material = grade
	layer.add_child(rect)
	root.add_child(layer)

	var camera := Camera3D.new()
	camera.far = 2500.0
	root.add_child(camera)
	camera.current = true
	var lens := CameraAttributesPractical.new()
	lens.dof_blur_far_enabled = true
	lens.dof_blur_far_distance = 180.0
	lens.dof_blur_far_transition = 120.0
	lens.dof_blur_amount = 0.012
	camera.attributes = lens

	var views: Array = [
		["hero", Vector3(2.6, 1.35, 6.0), Vector3(-0.6, 1.9, -30.0), 46.0],
		["low", Vector3(-3.2, 0.75, -38.0), Vector3(2.0, 1.6, -80.0), 40.0],
		["quay", Vector3(-4.0, 2.4, -122.0), Vector3(-1.0, 2.2, -170.0), 52.0],
		["water", Vector3(-3.5, 3.2, -46.0), Vector3(-20.0, 0.6, -80.0), 56.0],
	]
	var only := OS.get_environment("VIEWS")
	for view: Array in views:
		if only != "" and not only.contains(view[0]):
			continue
		camera.fov = view[3]
		camera.look_at_from_position(view[1], view[2])
		for i: int in 24:
			await process_frame
		await RenderingServer.frame_post_draw
		var image := root.get_texture().get_image()
		image.save_jpg("%s_%s.jpg" % [args[2], view[0]], 0.9)
		print("%s draw calls %d primitives %d" % [view[0],
				RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
				RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)])
	quit()
