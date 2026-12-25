class_name FarModel
extends RefCounted
## Swaps a rival's car for its light model (assets/cars/<id>/<id>_far.glb, no
## interior, a few materials) once it is far enough away that the difference
## does not show. Not for the player's car.

## Camera distance of the swap, metres. The mobile renderer cannot cross-fade,
## so the margin only keeps a car at the border from flickering.
const DISTANCE: float = 45.0
const MARGIN: float = 2.0
## The light model draws the number plate with the headlight material, which
## reads as a white bar. The plate of the full model is mostly dark with orange.
const PLATE: Color = Color("#5a4636")


static func path_for(car: Dictionary) -> String:
	return str(car.get("model", "")).get_basename() + "_far.glb"


## Does nothing if the car has no model or no light copy.
static func attach(vehicle: Node, car: Dictionary, path: String = "") -> Node3D:
	if path.is_empty():
		path = path_for(car)
	if not vehicle is Vehicle or not CarVisual.uses_model(car) or not ResourceLoader.exists(path):
		return null
	var visuals: VehicleVisuals = (vehicle as Vehicle).get_visuals()
	var body: Node = null if visuals == null else visuals.find_child("Body", true, false)
	if body == null:
		return null
	var near: Node = body.get_parent()
	var tail: Material = _override_of(near, "light_rear")
	var far: Node3D = Models.load_scene(path).instantiate()
	for node: Node in near.find_children("*", "GeometryInstance3D", true, false):
		var instance := node as GeometryInstance3D
		instance.visibility_range_end = DISTANCE
		instance.visibility_range_end_margin = MARGIN
	for node: Node in far.find_children("*", "MeshInstance3D", true, false):
		var instance := node as MeshInstance3D
		instance.visibility_range_begin = DISTANCE
		instance.visibility_range_begin_margin = MARGIN
		instance.layers = VehicleVisuals.CAR_LAYER
		for surface in instance.mesh.get_surface_count():
			var material: Material = instance.mesh.surface_get_material(surface)
			if material == null:
				continue
			# The very materials of the near model: same colour, same brake lights.
			if material.resource_name == "paint":
				instance.set_surface_override_material(surface, visuals.paint)
			elif material.resource_name == "light_rear" and tail != null:
				instance.set_surface_override_material(surface, tail)
			elif material.resource_name == "light_front" and material is BaseMaterial3D:
				var plate := material.duplicate() as BaseMaterial3D
				plate.albedo_color = PLATE
				instance.set_surface_override_material(surface, plate)
	visuals.add_child(far)
	return far


## The material that stands in for the surfaces of this name, if any was set.
static func _override_of(model: Node, material_name: String) -> Material:
	for node: Node in model.find_children("*", "MeshInstance3D", true, false):
		var instance := node as MeshInstance3D
		for surface in instance.mesh.get_surface_count():
			var material: Material = instance.mesh.surface_get_material(surface)
			if material != null and material.resource_name == material_name:
				return instance.get_surface_override_material(surface)
	return null
