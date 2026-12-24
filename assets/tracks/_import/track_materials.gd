@tool
extends RefCounted
## Materials of the photo-look tracks, keyed by the surface names used in Blender.

const SHADERS := "res://assets/tracks/_import/shaders/"


static func build(folder: String) -> Dictionary:
	var world: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(folder + "/lights.json"))
	var lightmap: Texture2D = load(folder + "/lightmap.png")
	var origin := Vector2(world["origin"][0], world["origin"][1])
	var size := Vector2(world["size"][0], world["size"][1])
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
