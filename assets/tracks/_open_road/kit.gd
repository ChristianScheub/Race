extends RefCounted
## Look kit for roads generated from open data. The track generator decides what
## stands where, this kit decides how it looks. Use it with
## `const Kit := preload("res://assets/tracks/_open_road/kit.gd")`.
##
## Conventions (see README.md next to this file):
##  - instance position = point on the ground at the foot of the object;
##  - yaw in degrees like rotation_degrees.y, 0 = the object's heading is -Z:
##      sign: one post; item.text holds the values of the map data, top to bottom, one per line, at
##        most 3 ("regulatory--maximum-speed-limit-50--g1"); no picture for a value = not shown;
##        sign_town, sign_town_end, sign_way (direction plate): lettered with item.text;
##      signs, traffic_light: heading = driving direction of the traffic they
##        address (their face points back towards that traffic);
##      lamp: heading = from the pole towards the road (the arm reaches there);
##      guard_rail, fence, hedge: segment centred on the position, running along
##        the heading (lengths: guard_rail 4 m, fence 2 m, hedge 2 m);
##      petrol_station: heading = from the forecourt towards the road (footprint 20 x 17 m);
##        item.text "shop" adds a shop behind the pumps;
##      curve_board: heading = driving direction of the traffic addressed; item.text "right", "left",
##        "right-row" or "left-row" (the way the bend goes; a row of four for the end of a T-junction);
##      mark_arrow, mark_stop, mark_yield, mark_hatch, island: origin on the road, heading = driving
##        direction; mark_arrow: item.text "0".."4" = straight, left, right, straight+right, +left;
##      sign_way: item.text "left|Name 6", "right|Name" or "ahead|Name" per line, one plate each;
##      car_parked: heading = where the car's front points; power_pole: line direction;
##  - scale 1 = natural size: tree_broad 12 m, tree_conifer 14 m, bush 2 m,
##    grass a 1.2 m patch;
##  - tint multiplies the base colour (white = neutral; car_parked: the paint).

const Plants := preload("plants.gd")
const Props := preload("props.gd")
const Surfaces := preload("surfaces.gd")
const Lighting := preload("lighting.gd")
const Night := preload("night.gd")
const Batch := preload("batch.gd")
const Manager := preload("manager.gd")

const SLOTS: PackedStringArray = ["road", "sideroad", "pavement", "kerb", "ground",
		"plaster", "stone", "brick", "timber", "cladding", "roof_tile", "roof_flat",
		"glass", "frame", "door", "metal", "concrete"]
const KINDS: PackedStringArray = ["tree_broad", "tree_conifer", "bush", "hedge", "grass",
		"lamp", "traffic_light", "sign", "sign_plate", "sign_way_plate", "sign_round", "sign_triangle", "sign_rect", "sign_town",
		"sign_town_end", "sign_way",
		"guard_rail", "fence", "car_parked", "bin", "power_pole", "delineator", "petrol_station",
		"mark_arrow", "mark_stop", "mark_yield", "mark_hatch", "island", "curve_board"]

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


## Places instances. A node below `parent` holds them and the kit draws all of them together,
## choosing LODs and shadows by distance and quality level; free `parent` to remove them.
## Each instance: {kind: String, position: Vector3 (local to parent), yaw: float (degrees),
## scale: float, tint: Color, pitch: float (optional, degrees, positive = the heading end higher;
## for guard rails, fences and hedges on slopes), text: String (optional, sign_town)}.
static func add_instances(parent: Node3D, instances: Array, _chunk: float = 0.0) -> void:
	var batch := Batch.new()
	batch.name = "KitBatch"
	# a post with several signs becomes one instance per plate
	var plates: Array = []
	for item: Dictionary in instances:
		if item["kind"] in Props.VALUE_SIGNS or item["kind"] == "sign_way":
			plates.append_array(Props.plates_of(item))
		else:
			plates.append(item)
			if item["kind"] == "petrol_station":
				plates.append(_customer(item))
	for item: Dictionary in plates:
		var kind: String = item["kind"]
		var at: Vector3 = item["position"]
		var size: float = float(item.get("scale", 1.0))
		var pick: int = posmod(hash(Vector3i((at * 10.0).round())), variants(kind))
		# which arrow is painted and which sign stands where is the generator's choice
		if item.has("variant"):
			pick = posmod(int(item["variant"]), variants(kind))
		elif kind == "petrol_station":
			# colour from the place; the shop only on request (item.text "shop")
			pick = pick % 2 + (2 if str(item.get("text", "")) == "shop" else 0)
		elif kind == "curve_board":
			pick = maxi(Props.CURVE_BOARDS.find(str(item.get("text", "right"))), 0)
		elif kind == "mark_arrow":
			pick = clampi(int(str(item.get("text", "0"))), 0, variants(kind) - 1)
		# one kind of garden fence along a plot, not a mix of all of them
		if kind == "fence":
			pick = posmod(hash(Vector2i((Vector2(at.x, at.z) / 40.0).floor())), variants(kind))
		# small grass is the mown verge
		if kind == "grass" and size < 0.85:
			pick = 0
		# the many-stemmed tree is a young one: scaled up its stems look like bare poles
		if kind == "tree_broad" and pick == 2 and size > 0.65:
			pick = posmod(hash(Vector3i(at.round())), 2)
		var basis := Basis(Vector3.UP, deg_to_rad(float(item.get("yaw", 0.0))))
		basis *= Basis(Vector3.RIGHT, deg_to_rad(float(item.get("pitch", 0.0))))
		basis = basis.scaled_local(Vector3.ONE * size)
		batch.items.append([kind, pick, Transform3D(basis, at), item.get("tint", Color.WHITE),
				Props.LAMP_HEAD if kind == "lamp" else (Props.Station.LAMP_HEAD if kind == "petrol_station" else null)])
		if Props.PLATES.has(kind) and item.has("text"):
			parent.add_child(Props.plate_label(kind, item["text"], Transform3D(basis, at),
					pick if kind.begins_with("sign_way") else -1))
		if kind == "petrol_station":
			for label: Label3D in Props.station_lettering(Transform3D(basis, at)):
				parent.add_child(label)
	parent.add_child(batch)


## A car at one of the pumps, so that no station stands deserted.
static func _customer(station: Dictionary) -> Dictionary:
	var turn := Basis(Vector3.UP, deg_to_rad(float(station.get("yaw", 0.0))))
	var at: Vector3 = station["position"]
	var paints: Array[Color] = [Color(0.3, 0.31, 0.33), Color(0.02, 0.05, 0.13), Color(0.2, 0.015, 0.015),
			Color(0.55, 0.55, 0.55)]
	return {"kind": "car_parked", "position": at + turn * Vector3(1.6, 0.05, -1.4), "yaw": station.get("yaw", 0.0) + 90.0,
			"tint": paints[posmod(hash(Vector3i(at.round())), paints.size())]}


## 0 low .. 3 ultra. Without a call the kit follows the Graphics autoload and its relief steps.
## `root` is any node of the scene that shows the kit.
static func set_quality(root: Node, level: int) -> void:
	var manager := Manager.of(root)
	manager.set("forced", level)
	manager.set("level", level)


## Adds sky, sun, fog and grading below track_root. preset: "day" (broken cloud, some sun),
## "day_overcast" or "night_rain".
static func apply_lighting(track_root: Node3D, preset: String) -> void:
	for slot: String in SLOTS:
		Surfaces.set_preset(material(slot), preset)
	var wet := 1.0 if preset == "night_rain" else 0.0
	for plant: ShaderMaterial in [Plants.leaf_material(), Plants.bark_material()]:
		plant.set_shader_parameter("wetness", wet)
	Plants.impostor_material().set_shader_parameter("fill", 1.0 - wet)
	Props.set_preset(preset)
	var holder: Node3D = Lighting.apply(track_root, preset)
	if preset == "night_rain":
		var night := Night.new()
		for slot: String in ["road", "sideroad"]:
			night.road_materials.append(material(slot) as ShaderMaterial)
		holder.add_child(night)


## Rain drops on the camera lens in the night preset; a setting, so that players can switch it off.
static func set_lens_drops(track_root: Node3D, on: bool) -> void:
	var drops := track_root.find_child("KitLens", true, false) as CanvasLayer
	if drops != null:
		drops.visible = on
