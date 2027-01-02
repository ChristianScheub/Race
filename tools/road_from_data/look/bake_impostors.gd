extends SceneTree
## Renders every plant model of the kit from eight sides into the impostor atlas
## (albedo and normals, twice the final size; finish.py shrinks it).
## Run with a display: see build.sh.

const Plants := preload("res://assets/tracks/_open_road/plants.gd")
const CELL := 512

var _out: String


func _initialize() -> void:
	_out = OS.get_cmdline_user_args()[0]
	_run.call_deferred()


func _override(foliage: bool, normals: bool) -> ShaderMaterial:
	var code := "shader_type spatial;\nrender_mode unshaded, cull_disabled;\n"
	code += "uniform sampler2D albedo_map : source_color, filter_linear_mipmap, repeat_enable;\n"
	code += "vec3 decode(vec3 c) { return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(0.04045, c)); }\n"
	code += "void fragment() {\n"
	if foliage:
		code += "vec4 t = texture(albedo_map, UV);\nif (t.a < 0.45) discard;\n"
		code += "vec3 colour = t.rgb * COLOR.rgb * mix(0.45, 1.0, COLOR.a);\n"
		code += "vec3 n = normalize(FRONT_FACING ? NORMAL : -NORMAL);\n"
	else:
		code += "vec3 colour = texture(albedo_map, UV * vec2(1.1, 0.75)).rgb * COLOR.rgb * mix(0.4, 1.0, COLOR.a);\n"
		code += "vec3 n = normalize(NORMAL);\n"
	code += "ALBEDO = decode(n * 0.5 + 0.5);\n}" if normals else "ALBEDO = colour;\n}"
	var shader := Shader.new()
	shader.code = code
	var material := ShaderMaterial.new()
	material.shader = shader
	material.set_shader_parameter("albedo_map", load(Plants.FOLIAGE if foliage
			else "res://assets/tracks/_open_road/tex/bark_albedo.jpg"))
	return material


func _run() -> void:
	var view := SubViewport.new()
	view.size = Vector2i(CELL, CELL)
	view.transparent_bg = true
	view.own_world_3d = true
	view.msaa_3d = Viewport.MSAA_DISABLED
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(view)
	var camera := Camera3D.new()
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	view.add_child(camera)
	var model := MeshInstance3D.new()
	view.add_child(model)
	var rows := Plants.IMPOSTORS.size()
	var atlases: Array[Image] = []
	for i: int in 2:
		atlases.append(Image.create_empty(CELL * 8, CELL * rows, false, Image.FORMAT_RGBA8))
	var materials := {}
	for foliage: bool in [false, true]:
		for normals: bool in [false, true]:
			materials[[foliage, normals]] = _override(foliage, normals)
	for row: int in rows:
		var mesh := Plants.plant(Plants.IMPOSTORS[row], 0) as ArrayMesh
		model.mesh = mesh
		var size: float = Plants.IMPOSTOR_SIZE[row]
		camera.size = size
		camera.position = Vector3(0.0, size * 0.5, 40.0)
		var box := mesh.get_aabb()
		print("%s: %.1f m high, %.1f wide, %d triangles" % [Plants.IMPOSTORS[row], box.end.y,
				maxf(box.size.x, box.size.z), mesh.get_faces().size() / 3])
		for k: int in Plants.IMPOSTOR_VIEWS:
			model.rotation_degrees.y = -45.0 * k
			for pass_index: int in 2:
				for s: int in mesh.get_surface_count():
					var foliage := mesh.surface_get_material(s) == Plants.leaf_material()
					model.set_surface_override_material(s, materials[[foliage, pass_index == 1]])
				for f: int in 2:
					await process_frame
				await RenderingServer.frame_post_draw
				var shot := view.get_texture().get_image()
				shot.convert(Image.FORMAT_RGBA8)
				atlases[pass_index].blit_rect(shot, Rect2i(0, 0, CELL, CELL), Vector2i(k * CELL, row * CELL))
	atlases[0].save_png(_out + "/impostor_albedo_raw.png")
	atlases[1].save_png(_out + "/impostor_normal_raw.png")
	quit()
