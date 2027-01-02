extends Node3D
## The environment scene of the track: sky and sun come from the kit.


func _ready() -> void:
	var path: String = "res://assets/tracks/_open_road/kit.gd"
	if not ResourceLoader.exists(path):
		path = "res://assets/tracks/b14_sulzbach/standin_kit.gd"
	(load(path) as GDScript).apply_lighting(self, "day")
