extends Node3D
## The environment scene of the track: sky and sun come from the kit.


func _ready() -> void:
	var path: String = "res://assets/tracks/_open_road/kit.gd"
	if not ResourceLoader.exists(path):
		path = "res://assets/tracks/b14_sulzbach/standin_kit.gd"
	(load(path) as GDScript).apply_lighting(self, "day")
	var graphics: Node = get_node_or_null("/root/Graphics")
	if graphics != null:
		graphics.connect("quality_changed", func() -> void: _shadows(int(graphics.get("quality"))))
		_shadows.call_deferred(int(graphics.get("quality")))


## No sun shadows on "low" (the phone budget of that level has none).
func _shadows(level: int) -> void:
	for sun: Node in find_children("*", "DirectionalLight3D", true, false):
		(sun as DirectionalLight3D).shadow_enabled = level > 0
