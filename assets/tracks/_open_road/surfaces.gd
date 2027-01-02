extends RefCounted
## Materials per mesh slot. L1: simple; replaced by textured shaders later.


static func make(slot: String) -> Material:
	var m := StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	m.roughness = 0.85
	if slot == "glass":
		m.roughness = 0.05
		m.metallic = 0.6
	elif slot == "metal":
		m.metallic = 0.8
		m.roughness = 0.4
	return m


static func set_preset(_material: Material, _preset: String) -> void:
	pass
