extends RefCounted
## Plain materials and shapes for as long as the open road kit is not there.

const COLOURS: Dictionary = {"glass": Color(0.12, 0.15, 0.18)}

## Distances in metres at which the three levels of detail of an instance end.
const RANGES: Dictionary = {
	"tree_broad": [45.0, 130.0, 600.0], "tree_conifer": [45.0, 130.0, 600.0],
	"bush": [30.0, 80.0, 170.0], "hedge": [40.0, 110.0, 220.0], "grass": [35.0, 0.0, 0.0],
	"guard_rail": [60.0, 170.0, 320.0], "fence": [50.0, 140.0, 0.0], "car_parked": [45.0, 130.0, 260.0],
	"bin": [50.0, 110.0, 0.0],
}
const KINDS: PackedStringArray = ["tree_broad", "tree_conifer", "bush", "hedge", "grass", "lamp",
		"traffic_light", "sign_round", "sign_triangle", "sign_rect", "sign_town", "guard_rail", "fence",
		"car_parked", "bin", "power_pole", "delineator"]
const DEFAULT_RANGE: Array = [60.0, 150.0, 350.0]
const NO_SHADOW: PackedStringArray = ["grass", "guard_rail", "fence", "bin"]

static var _materials: Dictionary = {}
static var _meshes: Dictionary = {}


static func material(slot: String) -> Material:
	if not _materials.has(slot):
		var m := StandardMaterial3D.new()
		m.vertex_color_use_as_albedo = true
		m.roughness = 0.15 if slot == "glass" else 0.85
		m.metallic = 0.5 if slot in ["glass", "metal"] else 0.0
		_materials[slot] = m
	return _materials[slot]


static func mesh(kind: String, lod: int) -> Mesh:
	if lod > 0 and kind in ["grass", "bin"]:
		return null
	var key: String = "%s%d" % [kind, lod]
	if _meshes.has(key):
		return _meshes[key]
	var shape: PrimitiveMesh
	var lift: float = 0.0
	var colour := Color(0.3, 0.3, 0.3)
	match kind:
		"tree_broad", "bush":
			var ball := SphereMesh.new()
			ball.radius = 3.5 if kind == "tree_broad" else 0.8
			ball.height = 7.0 if kind == "tree_broad" else 1.4
			ball.radial_segments = 8 if lod == 0 else 5
			ball.rings = 4 if lod == 0 else 2
			shape = ball
			lift = 6.5 if kind == "tree_broad" else 0.7
			colour = Color(0.05, 0.1, 0.03)
		"tree_conifer":
			var cone := CylinderMesh.new()
			cone.top_radius = 0.0
			cone.bottom_radius = 2.5
			cone.height = 11.0
			cone.radial_segments = 8 if lod == 0 else 5
			cone.rings = 0
			shape = cone
			lift = 6.5
			colour = Color(0.025, 0.06, 0.03)
		_:
			var box := BoxMesh.new()
			var sizes: Dictionary = {"hedge": Vector3(0.8, 1.4, 2.0), "grass": Vector3(0.25, 0.25, 0.25),
					"guard_rail": Vector3(0.08, 0.3, 4.0), "fence": Vector3(0.06, 1.1, 2.5),
					"car_parked": Vector3(1.8, 1.3, 4.4), "lamp": Vector3(0.15, 6.0, 0.15),
					"traffic_light": Vector3(0.25, 3.5, 0.25), "bin": Vector3(0.6, 1.1, 0.7),
					"power_pole": Vector3(0.3, 9.0, 0.3)}
			box.size = sizes.get(kind, Vector3(0.7, 2.4, 0.08))
			shape = box
			lift = box.size.y * 0.5 + (0.45 if kind == "guard_rail" else 0.0)
			if kind == "hedge" or kind == "grass":
				colour = Color(0.05, 0.11, 0.03)
	var tool := SurfaceTool.new()
	var arrays: Array = shape.get_mesh_arrays()
	var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var colours := PackedColorArray()
	colours.resize(vertices.size())
	colours.fill(colour)
	for i: int in vertices.size():
		vertices[i].y += lift
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_COLOR] = colours
	var out := ArrayMesh.new()
	out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	out.surface_set_material(0, material("concrete"))
	_meshes[key] = out
	return out


## Same call as the kit: items are {kind, position, yaw (degrees), scale, tint}.
static func add_instances(parent: Node3D, items: Array, cell: float = 48.0) -> void:
	var groups: Dictionary = {}
	for item: Dictionary in items:
		var at: Vector3 = item["position"]
		var key: Array = [item["kind"], Vector2i(floori(at.x / cell), floori(at.z / cell))]
		if not groups.has(key):
			groups[key] = []
		groups[key].append(item)
	for key: Array in groups:
		var kind: String = key[0]
		var list: Array = groups[key]
		var centre := Vector3.ZERO
		for item: Dictionary in list:
			centre += item["position"]
		centre /= list.size()
		var ranges: Array = RANGES.get(kind, DEFAULT_RANGE)
		var from: float = 0.0
		for lod: int in 3:
			var to: float = ranges[lod]
			var shape: Mesh = mesh(kind, lod) if to > 0.0 else null
			if shape != null:
				var multi := MultiMesh.new()
				multi.transform_format = MultiMesh.TRANSFORM_3D
				multi.use_colors = true
				multi.mesh = shape
				multi.instance_count = list.size()
				for i: int in list.size():
					var item: Dictionary = list[i]
					var basis := Basis(Vector3.UP, deg_to_rad(float(item["yaw"]))).scaled(Vector3.ONE * float(item["scale"]))
					multi.set_instance_transform(i, Transform3D(basis, (item["position"] as Vector3) - centre))
					multi.set_instance_color(i, item["tint"])
				var instance := MultiMeshInstance3D.new()
				instance.multimesh = multi
				instance.position = centre
				instance.visibility_range_begin = from
				instance.visibility_range_end = to
				if lod > 0 or kind in NO_SHADOW:
					instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				parent.add_child(instance)
			from = to


static func apply_lighting(track_root: Node3D, _preset: String) -> void:
	var sky_material := ProceduralSkyMaterial.new()
	sky_material.sky_top_color = Color(0.24, 0.42, 0.68)
	sky_material.sky_horizon_color = Color(0.72, 0.79, 0.86)
	sky_material.ground_horizon_color = Color(0.45, 0.47, 0.45)
	var sky := Sky.new()
	sky.sky_material = sky_material
	var environment := Environment.new()
	environment.background_mode = Environment.BG_SKY
	environment.sky = sky
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	environment.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	environment.fog_enabled = true
	environment.fog_mode = Environment.FOG_MODE_DEPTH
	environment.fog_depth_begin = 150.0
	environment.fog_depth_end = 750.0
	environment.fog_light_color = Color(0.68, 0.75, 0.82)
	environment.fog_sky_affect = 0.0
	var holder := WorldEnvironment.new()
	holder.environment = environment
	track_root.add_child(holder)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-42.0, -55.0, 0.0)
	sun.light_color = Color(1.0, 0.95, 0.86)
	sun.light_energy = 1.3
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 90.0
	track_root.add_child(sun)
