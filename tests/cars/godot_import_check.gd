extends SceneTree
## Checks how Godot imports the car models (contract nodes, orientation, materials).
## Run inside a project that contains assets/cars/ and data/cars/:
##   godot --headless --path <project> --script <this file>

const WHEELS: Dictionary = {
	"Wheel_FL": Vector2(-1.0, -1.0), "Wheel_FR": Vector2(1.0, -1.0),
	"Wheel_RL": Vector2(-1.0, 1.0), "Wheel_RR": Vector2(1.0, 1.0),
}
const REQUIRED: Array[String] = [
	"paint", "glass", "trim", "tire", "rim", "light_front", "light_rear",
]

var _failures: int = 0


func _init() -> void:
	for file: String in DirAccess.get_files_at("res://data/cars"):
		if file.ends_with(".json"):
			_check_car(file.get_basename())
	print("FAILURES: %d" % _failures)
	quit(1 if _failures > 0 else 0)


func _expect(ok: bool, message: String) -> void:
	if not ok:
		_failures += 1
		printerr("FAIL " + message)


func _check_car(id: String) -> void:
	var text: String = FileAccess.get_file_as_string("res://data/cars/%s.json" % id)
	var data: Dictionary = JSON.parse_string(text)
	var scene: PackedScene = load(data["model"])
	var car: Node3D = scene.instantiate()
	var materials: Dictionary = {}
	for part: String in ["Body"] + WHEELS.keys():
		var node := car.find_child(part, true, false) as MeshInstance3D
		_expect(node != null, "%s: node %s missing" % [id, part])
		if node == null:
			continue
		for surface in node.mesh.get_surface_count():
			var material := node.mesh.surface_get_material(surface) as BaseMaterial3D
			materials[material.resource_name] = material
		if WHEELS.has(part):
			var side: Vector2 = WHEELS[part]
			var hub: Vector3 = node.position
			_expect(signf(hub.x) == side.x and signf(hub.z) == side.y,
					"%s: %s is at %s (front must be -Z, right +X)" % [id, part, hub])
			var box: AABB = node.mesh.get_aabb()
			_expect(absf(box.get_center().y) < 0.01 and absf(box.get_center().z) < 0.01,
					"%s: %s origin is not the hub" % [id, part])
			_expect(absf(hub.y + box.position.y) < 0.01, "%s: %s not on the ground" % [id, part])
	for name: String in REQUIRED:
		_expect(materials.has(name), "%s: material %s missing" % [id, name])
	# headlamps must face -Z, tail lamps +Z
	var body := car.find_child("Body", true, false) as MeshInstance3D
	for surface in body.mesh.get_surface_count():
		var material := body.mesh.surface_get_material(surface) as BaseMaterial3D
		if not material.resource_name.begins_with("light_"):
			continue
		var vertices: PackedVector3Array = body.mesh.surface_get_arrays(surface)[Mesh.ARRAY_VERTEX]
		var mean := Vector3.ZERO
		for v in vertices:
			mean += v
		mean /= vertices.size()
		var front: bool = material.resource_name == "light_front"
		_expect((mean.z < 0.0) == front, "%s: %s at z %.2f" % [id, material.resource_name, mean.z])
	for name: String in ["paint", "glass", "light_front", "light_rear", "tire"]:
		var m: BaseMaterial3D = materials.get(name)
		if m == null:
			continue
		print("%s %-11s metallic=%.2f rough=%.2f clearcoat=%s(%.2f/%.2f) normal=%s ao=%s filter=%d transparency=%d alpha=%.2f emission=%s x%.1f" % [
			id, name, m.metallic, m.roughness, m.clearcoat_enabled, m.clearcoat,
			m.clearcoat_roughness, m.normal_enabled, m.ao_enabled, m.texture_filter,
			m.transparency, m.albedo_color.a, m.emission_enabled, m.emission_energy_multiplier])
	car.free()
