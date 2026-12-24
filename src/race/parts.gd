class_name Parts
extends RefCounted
## Vehicle, camera and input of the driving package if they exist, else the
## stand-ins of this package.

const VEHICLE: String = "res://scenes/vehicle/vehicle.tscn"
const CAMERA: String = "res://scenes/vehicle/chase_camera.tscn"
const INPUT: String = "res://scenes/vehicle/player_input.tscn"


static func vehicle() -> Node3D:
	if ResourceLoader.exists(VEHICLE):
		return (load(VEHICLE) as PackedScene).instantiate()
	return (load("res://src/race/placeholder/placeholder_vehicle.gd") as GDScript).new()


static func camera() -> Node3D:
	if ResourceLoader.exists(CAMERA):
		return (load(CAMERA) as PackedScene).instantiate()
	return (load("res://src/race/placeholder/placeholder_camera.gd") as GDScript).new()


static func player_input() -> Node:
	if ResourceLoader.exists(INPUT):
		return (load(INPUT) as PackedScene).instantiate()
	return (load("res://src/race/placeholder/placeholder_input.gd") as GDScript).new()


## Whether the input scene in use offers a setting.
static func input_has(property: String) -> bool:
	var node: Node = player_input()
	var found: bool = property in node
	node.free()
	return found


## Sets a property only if the other package offers it.
static func put(node: Object, property: String, value: Variant) -> void:
	if property in node:
		node.set(property, value)
