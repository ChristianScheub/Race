extends Node3D
## Lighting of a track with three quality steps. The race can set `quality` at any time.
##  high   - realtime lamp highlights on the wet road, moon shadows, glow
##           (with the Forward+ renderer also screen-space reflections and occlusion)
##  medium - baked light only, glow
##  low    - baked light only

@export_enum("low", "medium", "high") var quality: String = "high":
	set(value):
		quality = value
		if is_node_ready():
			_apply()


func _ready() -> void:
	_lift_night_for_compatibility()
	_apply()
	var graphics := get_node_or_null("/root/Graphics")
	if graphics != null and graphics.has_signal("quality_changed"):
		graphics.connect("quality_changed", _apply_reflections)
	_apply_reflections.call_deferred()


## Tells road and water of this track how much to mirror (Graphics.reflection_level()).
func _apply_reflections() -> void:
	var graphics := get_node_or_null("/root/Graphics")
	var level := 2
	if graphics != null and graphics.has_method("reflection_level"):
		level = graphics.call("reflection_level")
	var parent := get_parent()
	if parent == null:
		return
	# the forest on the far slopes is left out on the lowest level
	for node: Node in parent.find_children("Batch_Woods*", "MultiMeshInstance3D", true, false):
		(node as MultiMeshInstance3D).visible = level > 0
	for node: Node in parent.find_children("*", "MeshInstance3D", true, false):
		var mesh := (node as MeshInstance3D).mesh
		for i: int in mesh.get_surface_count():
			var material := mesh.surface_get_material(i) as ShaderMaterial
			if material != null:
				material.set_shader_parameter("reflections", level)


## The OpenGL fallback renders the dim night sky and its ambient light almost black and lets the
## contrast adjustment crush what is left, so the night track is exposed brighter there.
func _lift_night_for_compatibility() -> void:
	if RenderingServer.get_current_rendering_method() != "gl_compatibility":
		return
	var holder := $WorldEnvironment as WorldEnvironment
	var sky := holder.environment.sky.sky_material as PanoramaSkyMaterial
	if sky == null or sky.energy_multiplier > 0.5:
		return  # a day track
	# copies, so that the loaded scene resources stay as they are
	var environment := holder.environment.duplicate(true) as Environment
	var brighter := sky.duplicate() as PanoramaSkyMaterial
	brighter.energy_multiplier *= 3.6
	environment.sky.sky_material = brighter
	environment.ambient_light_energy *= 3.6
	environment.tonemap_exposure *= 1.08
	environment.adjustment_enabled = false
	holder.environment = environment


func _apply() -> void:
	var high := quality == "high"
	($Lamps as Node3D).visible = high
	($Sun as DirectionalLight3D).shadow_enabled = high
	var environment := ($WorldEnvironment as WorldEnvironment).environment
	environment.glow_enabled = quality != "low"
	var forward_plus := RenderingServer.get_current_rendering_method() == "forward_plus"
	environment.ssr_enabled = high and forward_plus
	environment.ssao_enabled = high and forward_plus
