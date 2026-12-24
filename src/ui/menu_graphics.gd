class_name MenuGraphics
extends RefCounted
## The quality levels of the settings screen. The work is done by the "Graphics"
## autoload of the driving package; the values here apply until it exists.

const LEVELS: PackedStringArray = ["low", "medium", "high", "ultra"]
const NAMES: Dictionary = {"low": "Niedrig", "medium": "Mittel", "high": "Hoch", "ultra": "Ultra"}
const VALUES: Dictionary = {
	"low": {"scale": 0.67, "msaa": Viewport.MSAA_DISABLED, "shadow": 1024, "lod": 4.0, "glow": false},
	"medium": {"scale": 0.77, "msaa": Viewport.MSAA_2X, "shadow": 2048, "lod": 2.0, "glow": true},
	"high": {"scale": 1.0, "msaa": Viewport.MSAA_2X, "shadow": 4096, "lod": 1.0, "glow": true},
	"ultra": {"scale": 1.0, "msaa": Viewport.MSAA_4X, "shadow": 4096, "lod": 0.5, "glow": true},
}


## The level in effect: the player's choice, else what suits the device.
static func resolve(node: Node, level: String) -> String:
	if LEVELS.has(level):
		return level
	var service: Node = node.get_node_or_null("/root/Graphics")
	if service != null:
		return LEVELS[clampi(int(service.get("quality")), 0, LEVELS.size() - 1)]
	return "medium" if OS.has_feature("mobile") else "high"


static func apply(node: Node, wanted_level: String) -> void:
	var level: String = resolve(node, wanted_level)
	var service: Node = node.get_node_or_null("/root/Graphics")
	if service != null:
		var index: int = LEVELS.find(level)
		if LEVELS.has(wanted_level) and int(service.get("quality")) != index:
			service.call("set_quality", index)
		service.call("apply", node)
		# Left alone until the player chooses a level.
		if not LEVELS.has(wanted_level):
			return
		var wanted: bool = node.get_node("/root/Profile").setting("motion_blur")
		if service.get("motion_blur") != wanted:
			service.call("set_motion_blur", wanted)
		return
	var values: Dictionary = VALUES[level]
	var viewport: Viewport = node.get_viewport()
	viewport.scaling_3d_scale = values["scale"]
	viewport.msaa_3d = values["msaa"]
	viewport.mesh_lod_threshold = values["lod"]
	RenderingServer.directional_shadow_atlas_set_size(values["shadow"], true)
	for holder: Node in node.find_children("*", "WorldEnvironment", true, false):
		var environment: Environment = (holder as WorldEnvironment).environment
		if environment == null:
			continue
		if not environment.has_meta("glow"):
			environment.set_meta("glow", environment.glow_enabled)
		environment.glow_enabled = values["glow"] and environment.get_meta("glow")
