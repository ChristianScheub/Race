class_name FarModel
extends RefCounted
## Distance stages of a rival car, by visibility range so that no code runs per frame: the full model
## up to a distance that grows with the quality level, beyond it a body without interior, engine and underbody (<id>_mid.glb), beyond
## SHELL_DISTANCE a plain shell (<id>_shell.glb), which alone casts the shadow at every distance.
## The stages are made by tools/blender/cars/stages.py.

## Per quality level (low .. ultra): end of the full model, start of the shell, and how readily the
## full model uses its coarser mesh versions.
const DISTANCE: Array[float] = [9.0, 9.0, 20.0, 45.0]
const SHELL_DISTANCE: Array[float] = [35.0, 35.0, 45.0, 90.0]
const LOD_BIAS: Array[float] = [0.25, 0.25, 0.5, 1.0]
## A stage stays until the next one is this far past its border, so nothing flickers.
const MARGIN: float = 1.0
## The light model draws the number plate with the headlight material, which
## glows. A plain plate keeps it dull.
const PLATE := Color(0.62, 0.64, 0.66)


static func path_for(car: Dictionary, stage: String = "far") -> String:
	var model: String = str(car.get("model", ""))
	return model.get_basename() + "_%s.glb" % stage if not model.is_empty() else ""


## Does nothing if the car has no model or no light copies. Returns the shell.
static func attach(vehicle: Node, car: Dictionary, mid_path: String = "", level: int = -1) -> Node3D:
	level = clampi(level if level >= 0 else int(Graphics.quality), 0, DISTANCE.size() - 1)
	var full: float = DISTANCE[level]
	var far: float = SHELL_DISTANCE[level]
	if mid_path.is_empty():
		mid_path = path_for(car, "mid")
	var shell_path: String = path_for(car, "shell")
	if not vehicle is Vehicle or not CarVisual.uses_model(car) or not ResourceLoader.exists(mid_path) \
			or not ResourceLoader.exists(shell_path):
		return null
	var visuals: VehicleVisuals = (vehicle as Vehicle).get_visuals()
	var body: Node = null if visuals == null else visuals.find_child("Body", true, false)
	if body == null:
		return null
	var near: Node = body.get_parent()
	var tail: Material = _override_of(near, "light_rear")
	for node: Node in near.find_children("*", "GeometryInstance3D", true, false):
		var instance := node as GeometryInstance3D
		instance.visibility_range_end = full
		instance.visibility_range_end_margin = MARGIN
		instance.lod_bias = LOD_BIAS[level]
		instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mid: Node3D = _stage(mid_path, visuals, tail, full, far, false)
	var shell: Node3D = _stage(shell_path, visuals, tail, far, 0.0, true)
	var shadow: Node3D = _stage(shell_path, visuals, tail, 0.0, 0.0, true)
	for node: Node in shadow.find_children("*", "GeometryInstance3D", true, false):
		(node as GeometryInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
	visuals.add_child(mid)
	visuals.add_child(shell)
	visuals.add_child(shadow)
	return shell


## One copy of the car, drawn between `from` and `to` metres (0 = no limit), in this car's colours.
static func _stage(path: String, visuals: VehicleVisuals, tail: Material, from: float, to: float,
		plain: bool) -> Node3D:
	var copy: Node3D = Models.load_scene(path).instantiate()
	for node: Node in copy.find_children("*", "MeshInstance3D", true, false):
		var instance := node as MeshInstance3D
		instance.visibility_range_begin = from
		instance.visibility_range_begin_margin = MARGIN if from > 0.0 else 0.0
		instance.visibility_range_end = to
		instance.visibility_range_end_margin = MARGIN if to > 0.0 else 0.0
		instance.layers = VehicleVisuals.CAR_LAYER
		instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if plain:
			instance.set_meta("plate", true)
		for surface in instance.mesh.get_surface_count():
			var material: Material = instance.mesh.surface_get_material(surface)
			if material == null:
				continue
			# The very materials of the near model: same colour, same brake lights.
			if material.resource_name == "paint":
				instance.set_surface_override_material(surface, visuals.paint)
			elif material.resource_name == "light_rear" and tail != null:
				instance.set_surface_override_material(surface, tail)
			elif plain and material.resource_name == "light_front" and material is BaseMaterial3D:
				var plate := material.duplicate() as BaseMaterial3D
				plate.albedo_color = PLATE
				instance.set_surface_override_material(surface, plate)
	return copy


## The material that stands in for the surfaces of this name, if any was set.
static func _override_of(model: Node, material_name: String) -> Material:
	for node: Node in model.find_children("*", "MeshInstance3D", true, false):
		var instance := node as MeshInstance3D
		for surface in instance.mesh.get_surface_count():
			var material: Material = instance.mesh.surface_get_material(surface)
			if material != null and material.resource_name == material_name:
				return instance.get_surface_override_material(surface)
	return null
