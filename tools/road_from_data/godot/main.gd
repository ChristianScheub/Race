extends Node
## Builds the exported scene at run time, takes the screenshots, prints the budget, quits.

var dir: String
var out: String
var scene: Dictionary
var cache: Dictionary = {}
var tex_bytes: float = 0.0


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	dir = args[0]
	out = args[1]
	scene = JSON.parse_string(FileAccess.get_file_as_string(dir + "/scene.json"))
	var mats := {}
	for name: String in scene["materials"]:
		mats[name] = _material(scene["materials"][name])
	var view := SubViewport.new()
	view.msaa_3d = Viewport.MSAA_4X
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	view.positional_shadow_atlas_size = 2048
	add_child(view)
	var root := Node3D.new()
	view.add_child(root)
	var world := MeshInstance3D.new()
	world.mesh = _mesh(scene["world"], mats)
	root.add_child(world)
	for name: String in scene["instances"]:
		_plants(root, _mesh(scene["protos"][name], mats), FileAccess.get_file_as_bytes(dir + "/" + scene["instances"][name]).to_float32_array())
	_light(root)
	var camera := Camera3D.new()
	camera.keep_aspect = Camera3D.KEEP_WIDTH
	camera.far = 3000.0
	root.add_child(camera)
	camera.current = true
	# driver view as in the game's chase camera: 65 degrees, 7.4 m behind, 2.15 m up
	var d: Dictionary = scene["driver"]
	var car := _vec(d["car"])
	var heading := _vec(d["heading"]).normalized()
	var model: Node3D = null
	if d["glb"] != "":
		var doc := GLTFDocument.new()
		var state := GLTFState.new()
		if doc.append_from_file(d["glb"], state) == OK:
			model = doc.generate_scene(state)
			root.add_child(model)
			model.look_at_from_position(car, car + heading, Vector3.UP)
	view.size = Vector2i(2160, 1080)
	camera.fov = 65.0
	camera.look_at_from_position(car - heading * 7.4 + Vector3.UP * 2.15, car + heading * 6.0 + Vector3.UP * 0.75)
	await _shot(view, "driver_raw.png")
	if scene.has("photo"):
		var p: Dictionary = scene["photo"]
		if model:
			model.visible = false
		view.size = Vector2i(int(p["size"][0]), int(p["size"][1]))
		camera.fov = rad_to_deg(2.0 * atan(float(p["half"])))
		camera.global_transform = Transform3D(Basis(_vec(p["right"]).normalized(), _vec(p["up"]).normalized(), _vec(p["back"]).normalized()).orthonormalized(), _vec(p["pos"]))
		await _shot(view, "photo_raw.png")
	print("STAT texture_memory_uncompressed_mb ", snappedf(tex_bytes / 1048576.0, 0.1))
	get_tree().quit()


func _shot(view: SubViewport, file: String) -> void:
	# software rendering is slow: draw only the few frames needed
	RenderingServer.render_loop_enabled = true
	for i in 3:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	view.get_texture().get_image().save_png(out + "/" + file)
	print("STAT %s primitives_in_frame %d draw_calls %d video_mem_mb %.0f" % [file,
		view.get_render_info(Viewport.RENDER_INFO_TYPE_VISIBLE, Viewport.RENDER_INFO_PRIMITIVES_IN_FRAME),
		view.get_render_info(Viewport.RENDER_INFO_TYPE_VISIBLE, Viewport.RENDER_INFO_DRAW_CALLS_IN_FRAME),
		RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) / 1048576.0])
	print("STAT %s shadow_primitives %d" % [file, view.get_render_info(Viewport.RENDER_INFO_TYPE_SHADOW, Viewport.RENDER_INFO_PRIMITIVES_IN_FRAME)])


func _vec(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])


func _texture(path: String) -> ImageTexture:
	if not cache.has(path):
		var image := Image.load_from_file(path)
		image.generate_mipmaps()
		tex_bytes += image.get_data().size()
		cache[path] = ImageTexture.create_from_image(image)
	return cache[path]


func _material(m: Dictionary) -> Material:
	var mat := ShaderMaterial.new()
	var mode: String = m.get("mode", "surface")
	if mode == "road":
		mat.shader = load("res://road.gdshader")
		for key: String in [["albedo_map", "albedo"], ["normal_map", "normal"], ["rough_map", "rough"], ["noise_map", "noise"]].map(func(k: Array) -> String: return k[0] + ":" + k[1]):
			var pair := key.split(":")
			mat.set_shader_parameter(pair[0], _texture(m[pair[1]]))
		mat.set_shader_parameter("wetness", 0.0)
		mat.set_shader_parameter("road_half", float(m["half"]))
		return mat
	mat.shader = load("res://%s.gdshader" % mode)
	if mode == "glass":
		return mat
	if mode == "ground":
		mat.set_shader_parameter("grass_map", _texture(m["grass"]))
		mat.set_shader_parameter("grass_n", _texture(m["grass_n"]))
		mat.set_shader_parameter("paved_map", _texture(m["paved"]))
		return mat
	if m.has("albedo"):
		mat.set_shader_parameter("albedo_map", _texture(m["albedo"]))
		if m.has("colorize"):
			var small := Image.load_from_file(m["albedo"])
			small.resize(1, 1, Image.INTERPOLATE_LANCZOS)
			var c := small.get_pixel(0, 0).srgb_to_linear()
			mat.set_shader_parameter("mean_lum", maxf(0.3 * c.r + 0.55 * c.g + 0.15 * c.b, 0.05))
	if m.has("tint"):
		mat.set_shader_parameter("tint", Color(String(m["tint"])))
	if mode == "surface":
		if m.has("normal"):
			mat.set_shader_parameter("normal_map", _texture(m["normal"]))
		if m.has("rough"):
			mat.set_shader_parameter("rough_map", _texture(m["rough"]))
		for key: String in ["tile", "colorize", "roughness", "metallic"]:
			if m.has(key):
				mat.set_shader_parameter(key, float(m[key]))
		if m.has("rough"):
			mat.set_shader_parameter("roughness", 1.0)
	return mat


func _mesh(parts: Array, mats: Dictionary) -> ArrayMesh:
	var mesh := ArrayMesh.new()
	for part: Array in parts:
		var f := FileAccess.get_file_as_bytes(dir + "/" + String(part[1])).to_float32_array()
		var n := f.size() / 12
		var pos := PackedVector3Array(); pos.resize(n)
		var nrm := PackedVector3Array(); nrm.resize(n)
		var uv := PackedVector2Array(); uv.resize(n)
		var col := PackedColorArray(); col.resize(n)
		for i in n:
			var k := i * 12
			pos[i] = Vector3(f[k], f[k + 1], f[k + 2])
			nrm[i] = Vector3(f[k + 3], f[k + 4], f[k + 5])
			uv[i] = Vector2(f[k + 6], f[k + 7])
			col[i] = Color(f[k + 8], f[k + 9], f[k + 10], f[k + 11])
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = pos
		arrays[Mesh.ARRAY_NORMAL] = nrm
		arrays[Mesh.ARRAY_TEX_UV] = uv
		arrays[Mesh.ARRAY_COLOR] = col
		var st := SurfaceTool.new()
		var raw := ArrayMesh.new()
		raw.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		st.create_from(raw, 0)
		st.generate_tangents()
		st.commit(mesh)
		mesh.surface_set_material(mesh.get_surface_count() - 1, mats[part[0]])
	return mesh


func _plants(root: Node3D, mesh: ArrayMesh, data: PackedFloat32Array) -> void:
	# one MultiMesh per 30 m cell so that culling works
	var cells: Dictionary = {}
	for i in data.size() / 10:
		var key := Vector2i(floori(data[i * 10] / 30.0), floori(data[i * 10 + 2] / 30.0))
		if not cells.has(key):
			cells[key] = []
		cells[key].append(i * 10)
	for key: Vector2i in cells:
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_colors = true
		mm.mesh = mesh
		mm.instance_count = cells[key].size()
		var n := 0
		for k: int in cells[key]:
			var basis := Basis(Vector3.UP, data[k + 3]) * Basis.from_scale(Vector3(data[k + 4], data[k + 5], data[k + 6]))
			mm.set_instance_transform(n, Transform3D(basis, Vector3(data[k], data[k + 1], data[k + 2])))
			mm.set_instance_color(n, Color(data[k + 7], data[k + 8], data[k + 9]))
			n += 1
		var node := MultiMeshInstance3D.new()
		node.multimesh = mm
		root.add_child(node)


func _light(root: Node3D) -> void:
	var hdr := Image.load_from_file(String(scene["sky"]))
	var small := hdr.duplicate() as Image
	small.resize(360, 180, Image.INTERPOLATE_BILINEAR)
	var best := Vector2i.ZERO
	var peak := 0.0
	for y in 90:
		for x in 360:
			var v := small.get_pixel(x, y).get_luminance()
			if v > peak:
				peak = v
				best = Vector2i(x, y)
	hdr.generate_mipmaps()
	tex_bytes += hdr.get_data().size()
	var azimuth := deg_to_rad(float(scene.get("sun_azimuth", 148.0)))
	var photo_az := (float(best.x) / 360.0 - 0.5) * TAU
	var elevation := clampf((0.5 - float(best.y) / 180.0) * PI, deg_to_rad(24.0), deg_to_rad(55.0))
	var sun_dir := Vector3(sin(azimuth) * cos(elevation), sin(elevation), -cos(azimuth) * cos(elevation))
	var sky_mat := ShaderMaterial.new()
	sky_mat.shader = load("res://sky.gdshader")
	sky_mat.set_shader_parameter("photo", ImageTexture.create_from_image(hdr))
	sky_mat.set_shader_parameter("turn", azimuth - photo_az)
	var sky := Sky.new()
	sky.sky_material = sky_mat
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.95
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = 1.0
	env.tonemap_white = 4.0
	env.ssao_enabled = true
	env.ssao_radius = 1.2
	env.ssao_intensity = 2.2
	env.fog_enabled = true
	env.fog_light_color = Color(0.66, 0.73, 0.82)
	env.fog_density = 0.0006
	env.fog_sky_affect = 0.0
	env.adjustment_enabled = true
	env.adjustment_saturation = 1.06
	var holder := WorldEnvironment.new()
	holder.environment = env
	root.add_child(holder)
	var sun := DirectionalLight3D.new()
	sun.light_color = Color(1.0, 0.93, 0.82)
	sun.light_energy = 2.0
	sun.light_angular_distance = 0.5
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = 80.0
	sun.shadow_bias = 0.04
	sun.shadow_normal_bias = 1.2
	root.add_child(sun)
	sun.look_at_from_position(sun_dir * 100.0, Vector3.ZERO)
