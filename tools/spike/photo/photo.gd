extends SceneTree
## The photo test in the engine.
##   godot --path . --rendering-method forward_plus --resolution 2400x1080 \
##       --script res://tools/spike/photo/photo.gd -- max
##   ... -- phone
## "phone" is Forward+ too, with the values the game uses on a normal phone
## (quality "medium"): the Mobile renderer hangs with the car models in 4.7.2.

const HERE: String = "res://tools/spike/photo/"

var _scene: Dictionary
var _phone: bool = false


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	_phone = args.size() > 0 and args[0] == "phone"
	_scene = JSON.parse_string(FileAccess.get_file_as_string(HERE + "scene.json"))
	_window()
	var panorama: ImageTexture = _panorama("4k" if _phone else "8k")
	_environment(panorama)
	_road(panorama)
	_car()
	_camera()
	# Time for the sky radiance, TAA and the screen space effects to settle.
	for i in (8 if _phone else 40):
		await process_frame
	await RenderingServer.frame_post_draw
	var out: String = OS.get_environment("OUT")
	if out.is_empty():
		out = ProjectSettings.globalize_path(HERE + "cache/godot_%s.png" % ("phone" if _phone else "max"))
	root.get_texture().get_image().save_png(out)
	print("saved ", out)
	quit()


func _window() -> void:
	root.content_scale_mode = Window.CONTENT_SCALE_MODE_DISABLED
	root.size = Vector2i(int(_scene["size"][0]), int(_scene["size"][1]))
	root.msaa_3d = Viewport.MSAA_2X if _phone else Viewport.MSAA_4X
	root.use_taa = not _phone
	root.use_debanding = true
	if not _phone:
		RenderingServer.environment_set_ssao_quality(RenderingServer.ENV_SSAO_QUALITY_ULTRA, false, 1.0, 4, 50.0, 300.0)
		RenderingServer.environment_set_ssil_quality(RenderingServer.ENV_SSIL_QUALITY_ULTRA, false, 1.0, 4, 50.0, 300.0)


func _image(path: String) -> Image:
	var image: Image = Image.load_from_file(ProjectSettings.globalize_path(HERE + path))
	assert(image != null, "missing %s: run fetch.sh" % path)
	return image


func _texture(path: String) -> ImageTexture:
	var image: Image = _image(path)
	image.generate_mipmaps()
	return ImageTexture.create_from_image(image)


func _panorama(size: String) -> ImageTexture:
	var image: Image = _image("cache/%s_%s.hdr" % [_scene["hdri"], size])
	image.convert(Image.FORMAT_RGBE9995)
	return ImageTexture.create_from_image(image)


func _environment(panorama: ImageTexture) -> void:
	var material := ShaderMaterial.new()
	material.shader = load(HERE + "sky.gdshader")
	material.set_shader_parameter("panorama", panorama)
	material.set_shader_parameter("yaw", _scene["hdri_yaw"])
	material.set_shader_parameter("photo_height", _scene["hdri_height_m"])
	material.set_shader_parameter("dome_radius", _scene["dome_radius_m"])
	var sky := Sky.new()
	sky.sky_material = material
	sky.radiance_size = Sky.RADIANCE_SIZE_256 if _phone else Sky.RADIANCE_SIZE_1024
	sky.process_mode = Sky.PROCESS_MODE_QUALITY

	var environment := Environment.new()
	environment.background_mode = Environment.BG_SKY
	environment.sky = sky
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	environment.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	environment.tonemap_mode = Environment.TONE_MAPPER_AGX
	environment.tonemap_exposure = pow(2.0, float(_scene["exposure_ev"]))
	environment.tonemap_agx_contrast = 1.45
	environment.glow_enabled = true
	environment.glow_intensity = 0.25
	environment.glow_bloom = 0.0
	environment.glow_hdr_threshold = 1.6
	if not _phone:
		environment.ssao_enabled = true
		environment.ssao_radius = 0.7
		environment.ssao_intensity = 2.2
		environment.ssil_enabled = true
		environment.ssr_enabled = true
		environment.ssr_max_steps = 128
	var holder := WorldEnvironment.new()
	holder.environment = environment
	root.add_child(holder)


func _road(panorama: ImageTexture) -> void:
	var scan: Image = _image("cache/asphalt_diff.jpg")
	var small: Image = scan.duplicate()
	small.resize(64, 64, Image.INTERPOLATE_BILINEAR)
	var mean := Vector3.ZERO
	for y in 64:
		for x in 64:
			var pixel: Color = small.get_pixel(x, y).srgb_to_linear()
			mean += Vector3(pixel.r, pixel.g, pixel.b)
	mean /= 64.0 * 64.0
	scan.generate_mipmaps()
	var normal: Image = _image("cache/asphalt_nor_gl.jpg")
	normal.generate_mipmaps(true)

	var material := ShaderMaterial.new()
	material.shader = load(HERE + "road.gdshader")
	var irradiance: Array = _scene["irradiance_over_pi"]
	for entry: Array in [
			["panorama", panorama], ["scan", ImageTexture.create_from_image(scan)],
			["scan_normal", ImageTexture.create_from_image(normal)],
			["scan_rough", _texture("cache/asphalt_rough.jpg")], ["ground_light", _texture("ground_light.png")],
			["yaw", _scene["hdri_yaw"]], ["photo_height", _scene["hdri_height_m"]],
			["irradiance", Vector3(irradiance[0], irradiance[1], irradiance[2])], ["scan_mean", mean],
			["tile_m", _scene["asphalt_tile_m"]], ["detail", _scene["asphalt_detail"]], ["bake_m", 10.0],
			["fade_m", Vector2(6.0, 16.0)],
			["light_match", float(OS.get_environment("MATCH")) if OS.has_environment("MATCH") else 1.0]]:
		material.set_shader_parameter(entry[0], entry[1])
	var plane := PlaneMesh.new()
	plane.size = Vector2(36, 36)
	var road := MeshInstance3D.new()
	road.mesh = plane
	road.material_override = material
	road.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(road)


func _car() -> void:
	var spec: Dictionary = _scene["car"]
	var path: String = "res://assets/cars/%s/%s.glb" % [spec["id"], spec["id"]]
	var car: Node3D = (load(path) as PackedScene).instantiate()
	car.rotation.y = deg_to_rad(spec["heading_deg"])
	root.add_child(car)
	var srgb: Array = spec["paint_srgb"]
	for node: Node in car.find_children("*", "MeshInstance3D", true, false):
		var instance := node as MeshInstance3D
		instance.lod_bias = 16.0
		for surface in instance.mesh.get_surface_count():
			var source := instance.mesh.surface_get_material(surface) as StandardMaterial3D
			if source == null or source.resource_name != "paint":
				continue
			var paint := source.duplicate() as StandardMaterial3D
			paint.albedo_texture = null
			paint.albedo_color = Color(srgb[0], srgb[1], srgb[2])
			paint.metallic = 0.55
			paint.roughness = 0.28
			paint.clearcoat_enabled = true
			paint.clearcoat = 1.0
			paint.clearcoat_roughness = 0.03
			instance.set_surface_override_material(surface, paint)


func _camera() -> void:
	var spec: Dictionary = _scene["camera"]
	var camera := Camera3D.new()
	camera.position = Vector3(spec["position"][0], spec["position"][1], spec["position"][2])
	camera.rotation = Vector3(deg_to_rad(spec["pitch_deg"]), deg_to_rad(spec["yaw_deg"]), 0.0)
	camera.fov = spec["vfov_deg"]
	camera.keep_aspect = Camera3D.KEEP_HEIGHT
	root.add_child(camera)
	camera.make_current()
