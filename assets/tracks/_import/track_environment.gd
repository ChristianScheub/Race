extends Node3D
## Lighting of a track with three quality steps. The race can set `quality` at any time.
##  high   - realtime lamp highlights on the wet road, moon shadows, glow
##           (with the Forward+ renderer also screen-space reflections and occlusion)
##  medium - baked light, glow; sun shadows only by day (default)
##  low    - baked light only
## The lamps are by far the most expensive part (they more than double the frame
## time on a weak GPU), so a game has to ask for "high".

@export_enum("low", "medium", "high") var quality: String = "medium":
	set(value):
		quality = value
		if is_node_ready():
			_apply()


func _ready() -> void:
	_apply()


func _apply() -> void:
	var high := quality == "high"
	($Lamps as Node3D).visible = high
	var sun := $Sun as DirectionalLight3D
	# without shadows a sunlit landscape falls flat; a moonlit one hardly changes
	sun.shadow_enabled = high or (quality == "medium" and sun.light_energy > 1.0)
	var environment := ($WorldEnvironment as WorldEnvironment).environment
	environment.glow_enabled = quality != "low"
	var forward_plus := RenderingServer.get_current_rendering_method() == "forward_plus"
	environment.ssr_enabled = high and forward_plus
	environment.ssao_enabled = high and forward_plus
