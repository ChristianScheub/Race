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
	_apply()


func _apply() -> void:
	var high := quality == "high"
	($Lamps as Node3D).visible = high
	($Sun as DirectionalLight3D).shadow_enabled = high
	var environment := ($WorldEnvironment as WorldEnvironment).environment
	environment.glow_enabled = quality != "low"
	var forward_plus := RenderingServer.get_current_rendering_method() == "forward_plus"
	environment.ssr_enabled = high and forward_plus
	environment.ssao_enabled = high and forward_plus
