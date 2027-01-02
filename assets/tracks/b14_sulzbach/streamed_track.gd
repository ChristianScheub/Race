extends Node3D
## A long track built from open data (tools/road_from_data): the collision of the
## whole course stays loaded, the picture comes in 250 m chunks around the camera.
## Materials, plants and furniture come from the open road kit, which also scales
## them with the quality level.

const Kit := preload("res://assets/tracks/_open_road/kit.gd")
## Per level of Graphics (low, medium, high, ultra): how far chunks are loaded, where the three
## house details end.
const LEVELS: Array[Dictionary] = [
	{"load": 350.0, "near": 40.0, "mid": 140.0, "far": 350.0},
	{"load": 450.0, "near": 70.0, "mid": 200.0, "far": 500.0},
	{"load": 550.0, "near": 95.0, "mid": 250.0, "far": 650.0},
	{"load": 750.0, "near": 140.0, "mid": 380.0, "far": 850.0},
]
## The generated sections that make up this world, in driving order. They share one coordinate
## origin, so that a race can cross from one into the next. Not a PackedStringArray: Godot 4.8 drops
## exported packed arrays from scenes when it exports the game, they come back empty on the phone.
@export var sections: Array[String] = []
## Chunks are freed this much further away than they are loaded.
const KEEP_M: float = 150.0

var quality: String = "high"

## Where the race starts (Godot coordinates): what is there is loaded before the first frame.
@export var start_at := Vector3.ZERO
## 0 low .. 3 ultra
var level: int = 2

## Number -> what the generator stored about a chunk. Positions are track coordinates, those of
## this node.
var _chunks: Dictionary = {}
## Chunk index -> node, or null while it loads in the background.
var _live: Dictionary = {}
var _timer: float = 0.0


func _ready() -> void:
	var graphics: Node = get_node_or_null("/root/Graphics")
	if graphics != null:
		level = int(graphics.get("quality"))
		graphics.connect("quality_changed", func() -> void: set_level(int(graphics.get("quality"))))
	assert(not sections.is_empty(), "a streamed track needs its sections")
	for folder: String in sections:
		_add_section(folder)
	# The picture at the start line is there before the first frame.
	show_around(start_at)


## Collision and horizon of one section stay loaded; its chunks join the list.
func _add_section(folder: String) -> void:
	var base: Node3D = (load(folder.path_join("base.scn")) as PackedScene).instantiate()
	add_child(base)
	_add_chunks(base.get_meta("chunks"), _chunks.size())
	var horizon: Node3D = (load(folder.path_join("horizon.scn")) as PackedScene).instantiate()
	horizon.name = "Horizon%d" % get_child_count()
	_dress_horizon(horizon)
	add_child(horizon)


func _add_chunks(list: Array, first: int) -> void:
	for i: int in list.size():
		var chunk: Dictionary = (list[i] as Dictionary).duplicate()
		chunk["next"] = list[mini(i + 1, list.size() - 1)]["origin"]
		_chunks[first + i] = chunk


func _dress_horizon(horizon: Node3D) -> void:
	for child: Node in horizon.get_children():
		var mesh: Mesh = (child as MeshInstance3D).mesh
		for s: int in mesh.get_surface_count():
			mesh.surface_set_material(s, Kit.material("ground"))


func _apply() -> void:
	pass


## Changes the picture level: the loaded chunks are built again.
func set_level(value: int) -> void:
	value = clampi(value, 0, LEVELS.size() - 1)
	if value == level:
		return
	level = value
	var camera: Camera3D = get_viewport().get_camera_3d()
	for i: int in _live.keys():
		if _live[i] != null:
			(_live[i] as Node).free()
			_live.erase(i)
	show_around(_seen_from(camera) if camera != null else start_at)


## Where the camera is, in track coordinates.
func _seen_from(camera: Camera3D) -> Vector3:
	return camera.global_position - global_position


func _process(delta: float) -> void:
	_timer -= delta
	var camera: Camera3D = get_viewport().get_camera_3d()
	if camera == null:
		return
	_collect()
	if _timer > 0.0:
		return
	_timer = 0.25
	var at: Vector3 = _seen_from(camera)
	var reach: float = LEVELS[level]["load"]
	for i: int in _chunks:
		var near: float = _distance(i, at)
		if near < reach and not _live.has(i):
			ResourceLoader.load_threaded_request(_chunks[i]["path"])
			_live[i] = null
		elif near > reach + KEEP_M and _live.get(i) != null:
			(_live[i] as Node).queue_free()
			_live.erase(i)


## Loads every chunk near `position` at once (start of a race, tests, checks).
func show_around(position: Vector3, radius: float = -1.0) -> void:
	if radius < 0.0:
		radius = LEVELS[level]["load"]
	for i: int in _chunks:
		if _distance(i, position) < radius and _live.get(i) == null:
			var scene: PackedScene
			if _live.has(i):
				scene = ResourceLoader.load_threaded_get(_chunks[i]["path"]) as PackedScene
			else:
				scene = load(_chunks[i]["path"]) as PackedScene
			_place(i, scene)


func loaded_chunks() -> Array:
	return _live.keys().filter(func(i: int) -> bool: return _live[i] != null)


## Distance on the ground to the chunk, from three points along it.
func _distance(i: int, position: Vector3) -> float:
	var a: Vector3 = _chunks[i]["origin"]
	var b: Vector3 = _chunks[i]["next"]
	var flat := Vector3(position.x, 0.0, position.z)
	var best: float = INF
	for t: float in [0.0, 0.5, 1.0]:
		var p: Vector3 = a.lerp(b, t)
		best = minf(best, flat.distance_to(Vector3(p.x, 0.0, p.z)))
	return best


func _collect() -> void:
	# One chunk per frame: building its instances takes a few milliseconds.
	for i: int in _live:
		if _live[i] == null and ResourceLoader.load_threaded_get_status(_chunks[i]["path"]) \
				== ResourceLoader.THREAD_LOAD_LOADED:
			_place(i, ResourceLoader.load_threaded_get(_chunks[i]["path"]) as PackedScene)
			return


func _place(i: int, scene: PackedScene) -> void:
	var node: Node3D = scene.instantiate()
	node.name = "Chunk%03d" % i
	node.position = _chunks[i]["origin"]
	var settings: Dictionary = LEVELS[level]
	for child: Node in node.get_children():
		var instance := child as MeshInstance3D
		var mesh: ArrayMesh = instance.mesh
		for s: int in mesh.get_surface_count():
			mesh.surface_set_material(s, Kit.material(mesh.surface_get_name(s)))
		_set_range(instance, str(child.name), settings)
		if str(child.name).begins_with("far_"):
			node.add_child(_shadow_caster(instance, settings))
	add_child(node)
	_furnish(node)
	_live[i] = node


## Plants, signs and furniture of a chunk.
func _furnish(node: Node3D) -> void:
	Kit.add_instances(node, _items_of(node.get_meta("instances")))


func _items_of(groups: Array) -> Array:
	var items: Array = []
	for group: Array in groups:
		if str(group[0]) in Kit.KINDS:  # what the kit cannot draw yet is left out
			_unpack(items, group[0], group[1], group[2])
	return items


## Houses near the road cast their shadow with the plainest mesh: a fraction of the triangles.
func _shadow_caster(far: MeshInstance3D, settings: Dictionary) -> MeshInstance3D:
	var caster := MeshInstance3D.new()
	caster.name = "shadow_" + str(far.name).get_slice("_", 1)
	caster.mesh = far.mesh
	caster.custom_aabb = far.custom_aabb
	caster.visibility_range_end = settings["mid"]
	caster.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
	return caster


## The distances of the road, ground and house meshes on this level.
func _set_range(instance: MeshInstance3D, name: String, settings: Dictionary) -> void:
	var from: float = 0.0
	var to: float = 0.0
	match name.get_slice("_", 0):
		"near":
			to = settings["near"]
		"mid":
			from = settings["near"]
			to = settings["mid"]
		"far":
			from = settings["mid"]
			to = settings["far"]
		"dist":
			to = settings["far"]
		"props":
			to = settings["mid"]
		"road":
			# never hidden by distance: loading chunks already limits that, and a range measured
			# from a large mesh's centre once hid all the ground beside the start
			# a flat road shadows nothing, and its triangles are many
			instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	instance.visibility_range_begin = from
	instance.visibility_range_end = to
	if name.begins_with("near_") or name.begins_with("mid_"):
		instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


## `data`: x y z yaw scale r g b pitch per instance, relative to the chunk.
func _unpack(items: Array, kind: String, data: PackedFloat32Array, texts: Array) -> void:
	for i: int in data.size() / 9:
		var k: int = i * 9
		var item: Dictionary = {"kind": kind, "position": Vector3(data[k], data[k + 1], data[k + 2]),
				"yaw": rad_to_deg(data[k + 3]), "scale": data[k + 4], "tint": Color(data[k + 5], data[k + 6], data[k + 7]),
				"pitch": rad_to_deg(data[k + 8])}
		if i < texts.size() and not str(texts[i]).is_empty():
			item["text"] = texts[i]
		items.append(item)
