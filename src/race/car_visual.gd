class_name CarVisual
extends RefCounted
## The look of a car for menus, ghost and the placeholder vehicle: the glb of
## the cars package with the chosen paint, or a smooth stand-in body.


## Godot 4.7 can deadlock on a first start when the Mobile renderer compiles the
## shaders of the car models (godot#123060). So they are never used with that
## renderer, however it was chosen (project, fallback, override.cfg, settings).
## The project setting race/glb_car_models switches them off altogether.
static func uses_model(car: Dictionary,
		renderer: String = RenderingServer.get_current_rendering_method()) -> bool:
	return renderer != "mobile" \
			and bool(ProjectSettings.get_setting("race/glb_car_models", true)) \
			and ResourceLoader.exists(str(car.get("model", "")))


static func build(car: Dictionary, color: Color) -> Node3D:
	if uses_model(car):
		var path: String = str(car.get("model", ""))
		var model: Node3D = Models.load_scene(path).instantiate()
		paint(model, color)
		return model
	return _stand_in(car, color)


## Recolours every surface whose material is called "paint".
static func paint(model: Node3D, color: Color) -> void:
	for node: Node in model.find_children("*", "MeshInstance3D", true, false):
		var instance := node as MeshInstance3D
		for surface in instance.mesh.get_surface_count():
			var material: Material = instance.mesh.surface_get_material(surface)
			if material == null or material.resource_name != "paint":
				continue
			var copy := material.duplicate() as BaseMaterial3D
			# Godot drops the glTF clearcoat. Only on the paint: on trim it draws
			# light lines along the edges.
			copy.clearcoat_enabled = true
			copy.clearcoat = 1.0
			copy.clearcoat_roughness = 0.05
			copy.albedo_color = color
			# Very light paints burn out if they are as metallic as the mid tones.
			if color.get_luminance() > 0.6:
				copy.metallic = 0.35
				copy.roughness = maxf(copy.roughness, 0.3)
			instance.set_surface_override_material(surface, copy)


static func _material(color: Color, metallic: float, roughness: float, coat: bool = false) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.albedo_color = color
	material.metallic = metallic
	material.roughness = roughness
	material.clearcoat_enabled = coat
	material.clearcoat_roughness = 0.05
	return material


## A lofted body from a side profile: no model yet, but no boxes either.
static func _stand_in(car: Dictionary, color: Color) -> Node3D:
	var root := Node3D.new()
	var base: float = float(car.get("wheelbase_m", 2.6))
	var radius: float = float(car.get("wheel_radius_m", 0.33))
	var half: float = base * 0.5 + 0.85
	# z (front is -), lower edge, upper edge, half width
	var body: Array = [[-half, 0.32, 0.55, 0.62], [-half + 0.25, 0.22, 0.68, 0.85],
		[-base * 0.5, 0.22, 0.80, 0.93], [-0.45, 0.2, 0.90, 0.92], [0.6, 0.2, 0.93, 0.93],
		[base * 0.5, 0.24, 0.95, 0.96], [half - 0.2, 0.3, 0.92, 0.88], [half, 0.42, 0.80, 0.70]]
	var roof: Array = [[-0.75, 0.82, 0.86, 0.74], [-0.15, 0.85, 1.24, 0.64],
		[0.55, 0.85, 1.28, 0.62], [1.35, 0.88, 0.98, 0.70]]
	var body_mesh := MeshInstance3D.new()
	var lacquer: StandardMaterial3D = _material(color, 0.55, 0.28, true)
	# The name lets paint(), the garage looks and the paint shader find it.
	lacquer.resource_name = "paint"
	body_mesh.mesh = _loft(body, lacquer)
	body_mesh.name = "Body"
	root.add_child(body_mesh)
	var cabin := MeshInstance3D.new()
	cabin.mesh = _loft(roof, _material(Color(0.02, 0.025, 0.035), 0.9, 0.04, true))
	root.add_child(cabin)
	var tire := CylinderMesh.new()
	tire.top_radius = radius
	tire.bottom_radius = radius
	tire.height = 0.28
	tire.radial_segments = 48
	tire.material = _material(Color(0.015, 0.015, 0.017), 0.0, 0.85)
	var rim := CylinderMesh.new()
	rim.top_radius = radius * 0.66
	rim.bottom_radius = radius * 0.66
	rim.height = 0.29
	rim.radial_segments = 48
	rim.material = _material(Color(0.55, 0.57, 0.6), 1.0, 0.25)
	var names: PackedStringArray = ["Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"]
	for i in 4:
		var wheel := Node3D.new()
		wheel.name = names[i]
		wheel.position = Vector3(-0.83 if i % 2 == 0 else 0.83, radius, -base * 0.5 if i < 2 else base * 0.5)
		for mesh: CylinderMesh in [tire, rim]:
			var part := MeshInstance3D.new()
			part.mesh = mesh
			part.rotation_degrees.z = 90.0
			wheel.add_child(part)
		root.add_child(wheel)
	for side: float in [-0.55, 0.55]:
		var lamp := MeshInstance3D.new()
		var box := BoxMesh.new()
		box.size = Vector3(0.4, 0.07, 0.04)
		var red := _material(Color(0.8, 0.02, 0.01), 0.2, 0.2)
		red.emission_enabled = true
		red.emission = Color(1.0, 0.05, 0.02)
		red.emission_energy_multiplier = 1.5
		box.material = red
		lamp.mesh = box
		lamp.position = Vector3(side, 0.72, half)
		root.add_child(lamp)
	return root


## Joins rounded cross sections into one smooth surface.
static func _loft(sections: Array, material: Material) -> ArrayMesh:
	const RING: int = 24
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	tool.set_smooth_group(0)
	var rings: Array = []
	for section: Array in sections:
		var ring := PackedVector3Array()
		var middle: float = (section[1] + section[2]) * 0.5
		var height: float = (section[2] - section[1]) * 0.5
		for i in RING:
			var a: float = TAU * i / RING
			var x: float = signf(cos(a)) * pow(absf(cos(a)), 0.45) * section[3]
			var y: float = middle + signf(sin(a)) * pow(absf(sin(a)), 0.6) * height
			ring.append(Vector3(x, y, section[0]))
		rings.append(ring)
	for k in rings.size() - 1:
		for i in RING:
			var j: int = (i + 1) % RING
			for v: Vector3 in [rings[k][i], rings[k + 1][i], rings[k + 1][j], rings[k][i], rings[k + 1][j], rings[k][j]]:
				tool.add_vertex(v)
	for end: int in [0, rings.size() - 1]:
		var centre := Vector3(0.0, (sections[end][1] + sections[end][2]) * 0.5, sections[end][0])
		tool.set_smooth_group(-1)
		for i in RING:
			var j: int = (i + 1) % RING
			var a: Vector3 = rings[end][i]
			var b: Vector3 = rings[end][j]
			tool.add_vertex(centre)
			tool.add_vertex(a if end == 0 else b)
			tool.add_vertex(b if end == 0 else a)
	tool.generate_normals()
	tool.set_material(material)
	return tool.commit()
