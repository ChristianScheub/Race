extends DirectionalLight3D
## Shadow quality of the kit's sun by level: none, short, normal, far.


func _process(_delta: float) -> void:
	var manager := get_tree().get_first_node_in_group("kit_manager")
	var level: int = manager.get("level") if manager != null else 2
	if has_meta("level") and get_meta("level") == level:
		return
	set_meta("level", level)
	shadow_enabled = level > 0
	directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL if level < 2 \
			else DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	directional_shadow_max_distance = [0.0, 35.0, 55.0, 110.0][level]
	for slot: String in ["glass"]:
		var glass := load("res://assets/tracks/_open_road/kit.gd").call("material", slot) as ShaderMaterial
		glass.set_shader_parameter("interiors", 1.0 if level > 0 else 0.0)
