extends Node3D
## A long track built from open data (tools/road_from_data): the collision of the
## whole course stays loaded, the picture comes in 250 m chunks around the camera.
##
## Materials and plant / furniture meshes come from the open road kit when it is
## there, else from the plain stand-in beside this file.

const KIT_PATH: String = "res://assets/tracks/_open_road/kit.gd"
const STANDIN_PATH: String = "res://assets/tracks/b14_sulzbach/standin_kit.gd"
## Per level of Graphics (low, medium, high, ultra): how far chunks are loaded, where the three
## house details end, how far the ground and road are drawn, how far instances reach and which
## share of the dense ones is placed.
const LEVELS: Array[Dictionary] = [
	{"load": 350.0, "near": 40.0, "mid": 140.0, "far": 350.0, "ground": 300.0, "road": 400.0, "reach": 0.6,
			"grass": 3, "bush": 2},
	{"load": 450.0, "near": 70.0, "mid": 200.0, "far": 500.0, "ground": 450.0, "road": 600.0, "reach": 0.8,
			"grass": 2, "bush": 1},
	{"load": 550.0, "near": 95.0, "mid": 250.0, "far": 650.0, "ground": 550.0, "road": 800.0, "reach": 1.0,
			"grass": 1, "bush": 1},
	{"load": 750.0, "near": 140.0, "mid": 380.0, "far": 850.0, "ground": 700.0, "road": 900.0, "reach": 1.4,
			"grass": 1, "bush": 1},
]
## Chunks are freed this much further away than they are loaded.
const KEEP_M: float = 150.0
## Where an instance kind ends at the latest on "high", even if the kit would draw it forever.
const FAR_END_M: Dictionary = {"tree_broad": 320.0, "tree_conifer": 320.0, "bush": 110.0, "hedge": 150.0,
		"grass": 60.0, "guard_rail": 220.0, "fence": 120.0, "car_parked": 170.0, "bin": 80.0, "delineator": 120.0}
const DEFAULT_END_M: float = 200.0

var quality: String = "high"

## 0 low .. 3 ultra
var level: int = 2

var _kit: GDScript
var _chunks: Array = []
## Chunk index -> node, or null while it loads in the background.
var _live: Dictionary = {}
var _timer: float = 0.0


func _ready() -> void:
	_kit = load(KIT_PATH if ResourceLoader.exists(KIT_PATH) else STANDIN_PATH) as GDScript
	var graphics: Node = get_node_or_null("/root/Graphics")
	if graphics != null:
		level = int(graphics.get("quality"))
		graphics.connect("quality_changed", func() -> void: set_level(int(graphics.get("quality"))))
	_tell_kit()
	var base: Node3D = (load(_folder().path_join("base.scn")) as PackedScene).instantiate()
	add_child(base)
	_chunks = base.get_meta("chunks")
	# The picture at the start line is there before the first frame.
	var at: Vector3 = _chunks[0]["origin"]
	show_around(at)


func _folder() -> String:
	return (get_script() as Script).resource_path.get_base_dir()


func _apply() -> void:
	pass


## Changes the picture level: the loaded chunks are built again.
func set_level(value: int) -> void:
	value = clampi(value, 0, LEVELS.size() - 1)
	if value == level:
		return
	level = value
	_tell_kit()
	var camera: Camera3D = get_viewport().get_camera_3d()
	for i: int in _live.keys():
		if _live[i] != null:
			(_live[i] as Node).free()
			_live.erase(i)
	show_around(camera.global_position if camera != null else _chunks[0]["origin"])


func _tell_kit() -> void:
	var script: Object = _kit
	if script.has_method("set_quality"):
		script.call("set_quality", level)


func _process(delta: float) -> void:
	_timer -= delta
	var camera: Camera3D = get_viewport().get_camera_3d()
	if camera == null:
		return
	_collect()
	if _timer > 0.0:
		return
	_timer = 0.25
	var at: Vector3 = camera.global_position
	for i: int in _chunks.size():
		var near: float = _distance(i, at)
		if near < LEVELS[level]["load"] and not _live.has(i):
			ResourceLoader.load_threaded_request(_chunks[i]["path"])
			_live[i] = null
		elif near > LEVELS[level]["load"] + KEEP_M and _live.get(i) != null:
			(_live[i] as Node).queue_free()
			_live.erase(i)


## Loads every chunk near `position` at once (start of a race, tests, checks).
func show_around(position: Vector3, radius: float = -1.0) -> void:
	if radius < 0.0:
		radius = LEVELS[level]["load"]
	for i: int in _chunks.size():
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
	var b: Vector3 = _chunks[mini(i + 1, _chunks.size() - 1)]["origin"]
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
			mesh.surface_set_material(s, _kit.material(mesh.surface_get_name(s)))
		_set_range(instance, str(child.name), settings)
	var kinds: Dictionary = {}
	for group: Array in node.get_meta("instances"):
		if not str(group[0]) in _kit.KINDS:
			continue
		if not kinds.has(group[0]):
			kinds[group[0]] = []
		_unpack(kinds[group[0]], group[0], group[1], group[2])
	add_child(node)
	# one call per kind, so that each node's far end is known
	for kind: String in kinds:
		var items: Array = kinds[kind]
		var share: int = settings.get(kind, 1)
		if share > 1:
			var thinned: Array = []
			for n: int in range(0, items.size(), share):
				thinned.append(items[n])
			items = thinned
		var before: int = node.get_child_count()
		# larger squares, fewer draw calls
		_kit.add_instances(node, items, 48.0)
		var end: float = float(FAR_END_M.get(kind, DEFAULT_END_M)) * float(settings["reach"])
		for n: int in range(before, node.get_child_count()):
			var added := node.get_child(n) as GeometryInstance3D
			if added != null and (added.visibility_range_end == 0.0 or added.visibility_range_end > end):
				added.visibility_range_end = end
	_live[i] = node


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
			to = 260.0 * float(settings["reach"])
		"road":
			to = settings["road"]
			# a flat road shadows nothing, and its triangles are many
			instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		"ground":
			to = settings["road"] if name == "ground_far" else settings["ground"]
	instance.visibility_range_begin = from
	instance.visibility_range_end = to


## `data`: x y z yaw scale r g b per instance, relative to the chunk.
func _unpack(items: Array, kind: String, data: PackedFloat32Array, texts: Array) -> void:
	for i: int in data.size() / 8:
		var k: int = i * 8
		var item: Dictionary = {"kind": kind, "position": Vector3(data[k], data[k + 1], data[k + 2]),
				"yaw": rad_to_deg(data[k + 3]), "scale": data[k + 4], "tint": Color(data[k + 5], data[k + 6], data[k + 7])}
		if i < texts.size() and not str(texts[i]).is_empty():
			item["text"] = texts[i]
		items.append(item)
