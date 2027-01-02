extends RefCounted
## Materials per mesh slot.

const DIR := "res://assets/tracks/_open_road/"

static var _wear: Texture2D


static func _tex(name: String) -> Texture2D:
	return load(DIR + "tex/" + name)


static func _shader(name: String, values: Dictionary) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load(DIR + "shaders/" + name + ".gdshader")
	for key: String in values:
		m.set_shader_parameter(key, values[key])
	return m


## A built surface. `scan` names the texture pair, tile the size of one repetition in metres.
static func _surface(scan: String, tile: float, values: Dictionary = {}) -> ShaderMaterial:
	var all := {"albedo_map": _tex(scan + "_albedo.jpg"), "normal_map": _tex(scan + "_normal.jpg"),
			"wear_map": _tex("wear.png"), "tile": Vector2(tile, tile)}
	all.merge(values, true)
	return _shader("surface", all)


static func make(slot: String) -> Material:
	match slot:
		"road", "sideroad":
			return _shader("road", {"albedo_map": _tex("asphalt_albedo.jpg"),
					"normal_map": _tex("asphalt_normal.jpg"), "wear_map": _tex("wear.png"),
					"gravel_map": _tex("gravel_albedo.jpg"),
					"markings": 1.0 if slot == "road" else 0.0})
		"ground":
			return _shader("ground", {"grass_map": _tex("grass_albedo.jpg"),
					"grass_normal": _tex("grass_normal.jpg"), "soil_map": _tex("soil_albedo.jpg"),
					"gravel_map": _tex("gravel_albedo.jpg"), "wear_map": _tex("wear.png"),
					"paving_map": _tex("paving_albedo.jpg"), "asphalt_map": _tex("asphalt_albedo.jpg")})
		"glass":
			return _shader("glass", {"wear_map": _tex("wear.png")})
		"pavement":
			return _surface("paving", 1.8, {"streaks": 0.0, "dirt": 0.0, "blotches": 0.3, "roughness": 0.9,
					"saturation": 0.25, "banks": 1.0})
		"kerb":
			return _surface("concrete", 1.2, {"streaks": 0.0, "blotches": 0.08, "moss": 0.0, "joints": 1.0, "contrast": 0.4,
					"roughness": 0.92, "specular": 0.15})
		"plaster":
			return _surface("plaster", 1.6, {"dirt": 0.4, "streaks": 0.03, "blotches": 0.02, "contrast": 0.35, "saturation": 1.12, "repaint": 1.0,
					"normal_strength": 0.9})
		"stone":
			return _surface("stone", 0.85, {"moss": 0.06, "normal_strength": 0.9, "saturation": 0.4,
					"contrast": 0.7, "rendered": 0.75, "plaster_map": _tex("plaster_albedo.jpg")})
		"brick":
			return _surface("brick", 1.0, {"dirt": 0.5, "contrast": 0.8, "saturation": 0.85, "rendered": 0.7,
					"plaster_map": _tex("plaster_albedo.jpg")})
		"timber":
			return _surface("wood", 1.6, {"streaks": 0.15, "roughness": 0.75, "boards": 0.17, "normal_strength": 0.35})
		"cladding":
			# halls and sheds: smooth panels with upright joints
			return _surface("plaster", 2.0, {"joints": 1.1, "streaks": 0.05, "blotches": 0.03, "contrast": 0.25,
					"roughness": 0.6, "normal_strength": 0.2})
		"roof_tile":
			return _surface("roof", 2.2, {"moss": 0.4, "streaks": 0.2, "dirt": 0.0, "roughness": 0.78,
					"normal_strength": 1.8, "blotches": 0.16, "saturation": 1.0, "courses": 0.32})
		"roof_flat":
			return _surface("gravel", 2.0, {"streaks": 0.0, "dirt": 0.0, "moss": 0.2})
		"concrete":
			return _surface("concrete", 2.5, {"streaks": 0.12, "moss": 0.02, "blotches": 0.03, "contrast": 0.35,
					"normal_strength": 0.25})
		"frame":
			return _surface("plaster", 1.0, {"roughness": 0.45, "normal_strength": 0.15, "streaks": 0.05,
					"blotches": 0.03})
		"door":
			return _surface("plaster", 1.0, {"roughness": 0.38, "specular": 0.45, "streaks": 0.04,
					"blotches": 0.04, "normal_strength": 0.2})
		"light":  # lamps and lit plates in a tunnel: the colour is in the vertices
			var light := StandardMaterial3D.new()
			light.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
			light.vertex_color_use_as_albedo = true
			return light
		"metal":
			return _surface("concrete", 3.0, {"roughness": 0.42, "metallic": 0.75, "specular": 0.5,
					"normal_strength": 0.1, "streaks": 0.12, "blotches": 0.08})
	push_error("unknown slot " + slot)
	return StandardMaterial3D.new()


static func set_preset(material: Material, preset: String) -> void:
	var shader := material as ShaderMaterial
	if shader == null:
		return
	var night := preset == "night_rain"
	shader.set_shader_parameter("wetness", 1.0 if night else 0.0)
	shader.set_shader_parameter("daylight", 0.06 if night else 1.0)
	shader.set_shader_parameter("lit_share", 0.28 if night else 0.0)
