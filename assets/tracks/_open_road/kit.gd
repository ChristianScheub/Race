extends RefCounted
## Look kit for roads generated from open data. The track generator decides what
## stands where, this kit decides how it looks. Use it with
## `const Kit := preload("res://assets/tracks/_open_road/kit.gd")`.
##
## Conventions (see README.md next to this file):
##  - instance position = point on the ground at the foot of the object;
##  - yaw in degrees like rotation_degrees.y, 0 = the object's heading is -Z:
##      signs, traffic_light: heading = driving direction of the traffic they
##        address (their face points back towards that traffic);
##      lamp: heading = from the pole towards the road (the arm reaches there);
##      guard_rail, fence, hedge: segment centred on the position, running along
##        the heading (lengths: guard_rail 4 m, fence 2 m, hedge 2 m);
##      car_parked: heading = where the car's front points; power_pole: line direction;
##  - scale 1 = natural size: tree_broad 12 m, tree_conifer 14 m, bush 2 m,
##    grass a 1.2 m patch;
##  - tint multiplies the base colour (white = neutral; car_parked: the paint).

const Plants := preload("plants.gd")
const Props := preload("props.gd")
const Surfaces := preload("surfaces.gd")
const Lighting := preload("lighting.gd")
const Night := preload("night.gd")

const SLOTS: PackedStringArray = ["road", "sideroad", "pavement", "kerb", "ground",
		"plaster", "stone", "brick", "timber", "cladding", "roof_tile", "roof_flat",
		"glass", "frame", "door", "metal", "concrete"]
const KINDS: PackedStringArray = ["tree_broad", "tree_conifer", "bush", "hedge", "grass",
		"lamp", "traffic_light", "sign_round", "sign_triangle", "sign_rect", "sign_town",
		"guard_rail", "fence", "car_parked", "bin", "power_pole"]

static var _materials: Dictionary = {}
static var _meshes: Dictionary = {}


static func material(slot: String) -> Material:
	if not _materials.has(slot):
		_materials[slot] = Surfaces.make(slot)
	return _materials[slot]


## Number of different models of a kind (species, sign faces, ...).
static func variants(kind: String) -> int:
	return Plants.variants(kind) if Plants.handles(kind) else Props.variants(kind)


## Distances in metres at which each LOD of a kind is shown: [[from, to], ...].
## to = 0 means unlimited.
static func lod_ranges(kind: String) -> Array:
	return Plants.lod_ranges(kind) if Plants.handles(kind) else Props.lod_ranges(kind)


## Mesh of a kind with its materials set. lod is clamped to what exists.
static func mesh(kind: String, lod: int, variant: int = 0) -> Mesh:
	assert(kind in KINDS, "unknown kind " + kind)
	lod = clampi(lod, 0, lod_ranges(kind).size() - 1)
	variant = posmod(variant, variants(kind))
	var key := "%s_%d_%d" % [kind, variant, lod]
	if not _meshes.has(key):
		_meshes[key] = Plants.mesh(kind, lod, variant) if Plants.handles(kind) \
				else Props.mesh(kind, lod, variant)
	return _meshes[key]


## Places instances efficiently: one MultiMesh per kind, variant, LOD and square
## of `chunk` metres, with visibility ranges, shadows and contact shading set.
## Each instance: {kind: String, position: Vector3, yaw: float (degrees),
## scale: float, tint: Color, text: String (optional, sign_town)}.
## Lamp positions are remembered on `parent` for the night preset.
static func add_instances(parent: Node3D, instances: Array, chunk: float = 24.0) -> void:
	var groups: Dictionary = {}
	var lamps: PackedVector3Array = parent.get_meta("kit_lamps", PackedVector3Array())
	var blobs: Dictionary = {}
	for item: Dictionary in instances:
		var kind: String = item["kind"]
		var at: Vector3 = item["position"]
		var yaw: float = deg_to_rad(float(item.get("yaw", 0.0)))
		var size: float = float(item.get("scale", 1.0))
		var pick: int = hash(Vector3i((at * 10.0).round())) % variants(kind)
		if kind == "grass" and size < 0.75:
			pick = 0
		var basis := Basis(Vector3.UP, yaw).scaled(Vector3.ONE * size)
		var cell := Vector2i(floori(at.x / chunk), floori(at.z / chunk))
		var key := [kind, posmod(pick, variants(kind)), cell]
		if not groups.has(key):
			groups[key] = []
		groups[key].append([Transform3D(basis, at), item.get("tint", Color.WHITE)])
		if kind == "lamp":
			var head: Vector3 = at + basis * Props.LAMP_HEAD
			lamps.append(head)
		var foot: Vector2 = Props.contact_size(kind)
		if foot != Vector2.ZERO:
			if not blobs.has(cell):
				blobs[cell] = []
			blobs[cell].append(Transform3D(
					Basis(Vector3.UP, yaw).scaled(Vector3(foot.x * size, 1.0, foot.y * size)),
					at + Vector3.UP * 0.02))
		if kind == "sign_town" and item.has("text"):
			parent.add_child(Props.town_label(item["text"], Transform3D(basis, at)))
	parent.set_meta("kit_lamps", lamps)
	for key: Array in groups:
		var kind: String = key[0]
		var ranges: Array = lod_ranges(kind)
		for lod: int in ranges.size():
			var node := _multimesh(mesh(kind, lod, key[1]), groups[key])
			node.visibility_range_begin = ranges[lod][0]
			node.visibility_range_end = ranges[lod][1]
			node.visibility_range_begin_margin = 2.0 if ranges[lod][0] > 0.0 else 0.0
			node.visibility_range_end_margin = 2.0 if ranges[lod][1] > 0.0 else 0.0
			if (Plants.handles(kind) and lod > 0) or kind == "grass":
				node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			node.name = "kit_%s_%d_%d_%d_%d" % [kind, key[1], lod, key[2].x, key[2].y]
			parent.add_child(node)
	var blob_mesh: Mesh = Props.contact_mesh()
	for cell: Vector2i in blobs:
		var list: Array = []
		for t: Transform3D in blobs[cell]:
			list.append([t, Color.WHITE])
		var node := _multimesh(blob_mesh, list)
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		node.visibility_range_end = 90.0
		parent.add_child(node)


static func _multimesh(source: Mesh, list: Array) -> MultiMeshInstance3D:
	var multi := MultiMesh.new()
	multi.transform_format = MultiMesh.TRANSFORM_3D
	multi.use_colors = true
	multi.mesh = source
	multi.instance_count = list.size()
	var centre := Vector3.ZERO
	for entry: Array in list:
		centre += (entry[0] as Transform3D).origin
	centre /= list.size()
	for i: int in list.size():
		var t: Transform3D = list[i][0]
		t.origin -= centre
		multi.set_instance_transform(i, t)
		multi.set_instance_color(i, list[i][1])
	var node := MultiMeshInstance3D.new()
	node.multimesh = multi
	node.position = centre
	return node


## Adds sky, sun, fog and grading below track_root. preset: "day" or "night_rain". Call it after
## the instances are placed, so that the night knows where the lamps are.
static func apply_lighting(track_root: Node3D, preset: String) -> void:
	for slot: String in SLOTS:
		Surfaces.set_preset(material(slot), preset)
	var wet := 1.0 if preset == "night_rain" else 0.0
	for plant: ShaderMaterial in [Plants.leaf_material(), Plants.bark_material()]:
		plant.set_shader_parameter("wetness", wet)
	Props.set_preset(preset)
	var holder: Node3D = Lighting.apply(track_root, preset)
	if preset == "night_rain":
		var night := Night.new()
		night.lamps = _lamps_below(track_root)
		for slot: String in ["road", "sideroad"]:
			night.road_materials.append(material(slot) as ShaderMaterial)
		holder.add_child(night)


## Rain drops on the camera lens in the night preset; a setting, so that players can switch it off.
static func set_lens_drops(track_root: Node3D, on: bool) -> void:
	var drops := track_root.find_child("KitLens", true, false) as CanvasLayer
	if drops != null:
		drops.visible = on


static func _lamps_below(node: Node) -> PackedVector3Array:
	var all: PackedVector3Array = node.get_meta("kit_lamps", PackedVector3Array())
	for child: Node in node.get_children():
		all.append_array(_lamps_below(child))
	return all
