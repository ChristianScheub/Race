@tool
extends RefCounted
## Materials of the photo-look tracks, keyed by the surface names used in Blender.

const SHADERS := "res://assets/tracks/_import/shaders/"


static func build(folder: String) -> Dictionary:
	# only night tracks have a baked light map; by day the sun does the work
	var lightmap: Texture2D = null
	var origin := Vector2.ZERO
	var size := Vector2.ONE
	if FileAccess.file_exists(folder + "/lights.json"):
		var world: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(folder + "/lights.json"))
		lightmap = load(folder + "/lightmap.png")
		origin = Vector2(world["origin"][0], world["origin"][1])
		size = Vector2(world["size"][0], world["size"][1])
	var tex := func(name: String) -> Texture2D:
		return load("%s/tex/%s" % [folder, name]) as Texture2D

	var make := func(shader: String, parameters: Dictionary) -> ShaderMaterial:
		var material := ShaderMaterial.new()
		material.shader = load(SHADERS + shader + ".gdshader")
		material.set_shader_parameter("lightmap", lightmap)
		material.set_shader_parameter("map_origin", origin)
		material.set_shader_parameter("map_size", size)
		for key: String in parameters:
			material.set_shader_parameter(key, parameters[key])
		return material

	var lit := func(albedo: String, normal: String, extra: Dictionary) -> ShaderMaterial:
		var parameters := {"albedo_map": tex.call(albedo)}
		if normal != "":
			parameters["normal_map"] = tex.call(normal)
		parameters.merge(extra)
		return make.call("lit", parameters)

	if not ResourceLoader.exists(folder + "/tex/containers_albedo.jpg"):
		return _mountains(tex, make, lit)
	var result: Dictionary = {
		"road": make.call("road", {"albedo_map": tex.call("asphalt_albedo.jpg"),
				"normal_map": tex.call("asphalt_normal.jpg"), "rough_map": tex.call("asphalt_rough.jpg"),
				"noise_map": tex.call("noise.jpg")}),
		"apron": lit.call("concrete_albedo.jpg", "concrete_normal.jpg",
				{"roughness": 0.55, "tint": Color(0.42, 0.44, 0.48), "uv_scale": 0.5}),
		"concrete": lit.call("concrete_albedo.jpg", "concrete_normal.jpg", {"roughness": 0.8}),
		"steel": lit.call("metal_albedo.jpg", "metal_normal.jpg", {"roughness": 0.42, "metallic": 0.55}),
		"containers": lit.call("containers_albedo.jpg", "", {"roughness": 0.6, "metallic": 0.2, "tint": Color(0.74, 0.74, 0.76)}),
		"signs": lit.call("signs_albedo.jpg", "", {"roughness": 0.35, "emission_map": tex.call("signs_albedo.jpg"),
				"emission_strength": 1.3}),
		"tarp": lit.call("signs_albedo.jpg", "", {"roughness": 0.75, "tint": Color(0.7, 0.7, 0.7)}),
		"facade": lit.call("facade_albedo.jpg", "", {"roughness": 0.3, "emission_map": tex.call("facade_emit.jpg"),
				"emission_strength": 2.6, "light_amount": 0.0}),
		"fence": lit.call("chainlink.png", "", {"roughness": 0.6, "metallic": 0.3, "cutout": 0.35,
				"tint": Color(0.36, 0.38, 0.42), "light_amount": 0.45}),
		"emit": make.call("emit", {}),
		"water": make.call("water", {"noise_map": tex.call("noise.jpg")}),
	}
	for model: String in ["concrete_road_barrier", "Barrel_01", "barrel_03", "wooden_crate_02", "old_tyre"]:
		result["scan_" + model] = lit.call(model + "_albedo.jpg", model + "_normal.jpg", {"roughness": 0.65})
	return result


static func _mountains(tex: Callable, make: Callable, lit: Callable) -> Dictionary:
	var result: Dictionary = {
		"road": make.call("road", {"albedo_map": tex.call("asphalt_albedo.jpg"),
				"normal_map": tex.call("asphalt_normal.jpg"), "rough_map": tex.call("asphalt_rough.jpg"),
				"noise_map": tex.call("noise.jpg"), "wetness": 0.0, "road_half": 5.5, "puddle_patches": 1.0,
				"centre_paint": Color(0.75, 0.55, 0.05)}),
		"terrain": make.call("terrain", {"grass_map": tex.call("grass_albedo.jpg"),
				"grass_normal": tex.call("grass_normal.jpg"), "rock_map": tex.call("rock_albedo.jpg"),
				"snow_map": tex.call("snow_albedo.jpg"), "noise_map": tex.call("noise.jpg"), "rock_normal": tex.call("rock_normal.jpg"), "rock_grey": 0.55}),
		"cliff": make.call("terrain", {"grass_map": tex.call("grass_albedo.jpg"),
				"grass_normal": tex.call("grass_normal.jpg"), "rock_map": tex.call("rock_albedo.jpg"),
				"snow_map": tex.call("snow_albedo.jpg"), "noise_map": tex.call("noise.jpg"), "rock_normal": tex.call("rock_normal.jpg"), "all_rock": 1.0,
				"rock_tint": Color(1.0, 1.03, 1.08), "rock_grey": 0.65}),
		"concrete": lit.call("concrete_albedo.jpg", "concrete_normal.jpg", {"roughness": 0.85}),
		"wood": lit.call("concrete_albedo.jpg", "concrete_normal.jpg", {"roughness": 0.8, "tint": Color(0.45, 0.27, 0.15)}),
		"steel": lit.call("metal_albedo.jpg", "metal_normal.jpg", {"roughness": 0.38, "metallic": 0.75}),
		"signs": lit.call("signs_albedo.jpg", "", {"roughness": 0.4}),
		"emit": make.call("emit", {}),
	}
	var folder: String = (result["road"] as ShaderMaterial).get_shader_parameter("albedo_map").resource_path.get_base_dir()
	if ResourceLoader.exists(folder + "/meadow.png"):
		# the dressed start area: kerbs, spectators, braking marks and baked occlusion
		result["kerb"] = lit.call("concrete_albedo.jpg", "concrete_normal.jpg",
				{"roughness": 0.6, "tint": Color(1.7, 1.7, 1.7)})
		# inside the avalanche gallery: a fill light, or it is a black hole on phones
		for pair: Array in [["tunnel", "concrete"], ["tunnelstone", "stone"]]:
			result[pair[0]] = lit.call(pair[1] + "_albedo.jpg", pair[1] + "_normal.jpg",
					{"roughness": 0.85, "emission_map": tex.call(pair[1] + "_albedo.jpg"), "emission_strength": 0.32})
		result["fence"] = lit.call("chainlink.png", "", {"roughness": 0.5, "metallic": 0.5, "cutout": 0.3,
				"tint": Color(0.34, 0.36, 0.38)})
		result["meadow"] = lit.call("meadow.png", "", {"roughness": 1.0, "cutout": 0.4, "foliage": 1.0,
				"tint": Color(0.5, 0.68, 0.36)})
		(result["road"] as ShaderMaterial).set_shader_parameter("braking", Vector2(188.0, 262.0))
	var occlusion := folder.get_base_dir() + "/occlusion.json"
	if FileAccess.file_exists(occlusion):
		var rect: Array = JSON.parse_string(FileAccess.get_file_as_string(occlusion))["rect"]
		for key: String in ["road", "terrain"]:
			var material := result[key] as ShaderMaterial
			material.set_shader_parameter("occlusion_map", tex.call("occlusion.png"))
			material.set_shader_parameter("occlusion_rect", Vector4(rect[0], rect[1], rect[2], rect[3]))
	for card: String in ["fir_a", "fir_b", "quiver", "shrub", "tuft", "leaf_a", "pine_a", "fern", "bush_a", "bush_b"]:
		if ResourceLoader.exists("%s/%s.png" % [folder, card]):
			result[card] = lit.call(card + ".png", "", {"roughness": 1.0, "cutout": 0.45, "foliage": 1.0,
					"tint": {"tuft": Color(0.45, 0.52, 0.34), "fir_b": Color(0.7, 0.76, 0.66), "leaf_a": Color(0.82, 0.8, 0.5),
							"pine_a": Color(0.72, 0.8, 0.7), "fern": Color(0.6, 0.68, 0.42),
							"bush_a": Color(0.55, 0.62, 0.42), "bush_b": Color(0.62, 0.66, 0.46)}.get(card, Color(0.85, 0.92, 0.72))})
	if ResourceLoader.exists(folder + "/grove.png"):
		result["grove"] = make.call("grove", {"albedo_map": tex.call("grove.png"), "tint": Color(0.82, 0.92, 0.74)})
	for model: String in ["rock_moss_set_01", "boulder_01", "namaqualand_boulder_02", "namaqualand_boulder_05",
			"concrete_road_barrier", "old_tyre"]:
		if ResourceLoader.exists("%s/%s_albedo.jpg" % [folder, model]):
			result["scan_" + model] = lit.call(model + "_albedo.jpg", model + "_normal.jpg", {"roughness": 0.85})
	for surface: String in ["planks", "plaster", "rooftile", "stone"]:
		if ResourceLoader.exists("%s/%s_albedo.jpg" % [folder, surface]):
			result[surface] = lit.call(surface + "_albedo.jpg", surface + "_normal.jpg", {"roughness": 0.85})
	if ResourceLoader.exists(folder + "/quiver.png"):
		# the desert: red sand instead of meadow, no snow, warm sandstone
		for key: String in ["terrain", "cliff"]:
			var ground := result[key] as ShaderMaterial
			ground.set_shader_parameter("ground_a", Color(0.82, 0.66, 0.55))
			ground.set_shader_parameter("ground_b", Color(1.05, 0.9, 0.72))
			ground.set_shader_parameter("rock_tint", Color(0.9, 0.76, 0.68))
			ground.set_shader_parameter("snow_line", 9000.0)
			ground.set_shader_parameter("desert", 1.0)
		(result["road"] as ShaderMaterial).set_shader_parameter("centre_paint", Color(0.8, 0.45, 0.05))
	return result
