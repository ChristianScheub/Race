extends Node3D
## The environment scene of the track: sky, sun and shadows by quality level come from the kit.

const Kit := preload("res://assets/tracks/_open_road/kit.gd")


func _ready() -> void:
	Kit.apply_lighting(self, "day")
