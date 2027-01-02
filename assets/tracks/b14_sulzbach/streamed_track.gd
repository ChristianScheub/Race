extends Node3D
## The world of a race on roads built from open data (tools/road_from_data): one or more sections in
## driving order. In a race only what is near is in memory: the sections around the cars and the
## camera, collision around every car that drives with physics, the picture in 250 m chunks around the
## camera. Without prepare() (tools, checks of the geometry) the whole road is there from the start.
## Everything counts in track coordinates, those of this node; the race moves it when it shifts the
## world back to the origin. Materials, plants and furniture come from the open road kit.

const Kit := preload("res://assets/tracks/_open_road/kit.gd")
const Section := preload("res://assets/tracks/b14_sulzbach/section.gd")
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
## A section is read when a car or the camera is this close to its road; further than the camera sees.
const READ_M: float = 3000.0
const FORGET_M: float = 3600.0
## Collision lies at least this far around every car.
const GROUND_M: float = 350.0
const GROUND_KEEP_M: float = 500.0
## Closer than this nobody waits for the background any more.
const URGENT_M: float = 150.0
## So many plants and things are handed to the kit per frame while driving.
const PORTION: int = 220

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
## Set by prepare(): load and free along the way.
var _streams: bool = false
## How often something had to be loaded at once after the start. Should stay 0.
var hurried: int = 0

var _sections: Array[Section] = []
## Where cars need ground (track coordinates).
var _cars := PackedVector3Array()
## Where rivals will soon turn into real cars: wanted, but never urgent.
var _coming := PackedVector3Array()
var _started: bool = false
## Chunk numbers given out so far.
var _numbers: int = 0
## Chunks waiting for their plants: {"node", "task", "items" (filled by the worker), "next"}
var _furnishing: Array[Dictionary] = []
var _ticks: int = 0
var _look: float = 0.0


## Call before the node enters the tree. `start` (track coordinates): where the player begins. A long
## race brings its own list of sections.
func prepare(track: Dictionary, start: Vector3) -> void:
	_streams = true
	start_at = start
	_cars = [start]
	if track.has("sections"):
		sections.assign((track["sections"] as Array).map(func(s: Dictionary) -> String: return s["folder"]))


func _ready() -> void:
	var graphics: Node = get_node_or_null("/root/Graphics")
	if graphics != null:
		level = int(graphics.get("quality"))
		graphics.connect("quality_changed", func() -> void: set_level(int(graphics.get("quality"))))
	assert(not sections.is_empty(), "a streamed track needs its sections")
	for folder: String in sections:
		var section := Section.new(folder)
		_sections.append(section)
		if not _streams or section.distance_to(start_at) < GROUND_M + LEVELS[level]["load"]:
			_load_now(_sections.size() - 1)
	_lay_ground(1000000)
	# The picture at the start line is there before the first frame.
	show_around(start_at)
	_started = true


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
	if not _furnish_a_bit():
		_stream_chunks(delta)
	if _streams:
		_stream_sections(delta)


func _stream_chunks(delta: float) -> void:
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
			if kind == "petrol_station":
				item["variant"] = int(str(texts[i]))
		items.append(item)


func _exit_tree() -> void:
	for job: Dictionary in _furnishing:
		if not job["done"]:
			WorkerThreadPool.wait_for_task_completion(job["task"])
	_furnishing.clear()
	for section: Section in _sections:
		section.free_all()


## The race tells every physics frame where ground is needed (world positions): below the real cars,
## and where a rival will turn into one.
func set_cars(real: PackedVector3Array, coming := PackedVector3Array()) -> void:
	_cars = Transform3D(Basis.IDENTITY, -global_position) * real
	_coming = Transform3D(Basis.IDENTITY, -global_position) * coming


func sections_loaded() -> int:
	return _sections.filter(func(s: Section) -> bool: return s.state != Section.State.AWAY).size()


func pieces_loaded() -> int:
	var count: int = 0
	for section: Section in _sections:
		for piece: Dictionary in section.pieces:
			count += 1 if piece["body"] != null else 0
	return count


## Whether collision lies around this world position.
func has_ground(position: Vector3) -> bool:
	var at: Vector3 = position - global_position
	var found: bool = false
	for section: Section in _sections:
		for piece: Dictionary in section.pieces:
			if Section.piece_distance(piece, at) < 60.0:
				if piece["body"] == null:
					return false
				found = true
	return found


func _physics_process(_delta: float) -> void:
	# Ten times a second: a fast car needs a new piece every three seconds.
	_ticks += 1
	if _streams and _ticks % 6 == 0:
		_lay_ground(1)


func _stream_sections(delta: float) -> void:
	for k: int in _sections.size():
		if _sections[k].state in [Section.State.READING, Section.State.CUTTING] and _sections[k].poll():
			_open(k)
			return  # one per frame
	_look -= delta
	if _look > 0.0:
		return
	_look = 0.25
	var camera: Camera3D = get_viewport().get_camera_3d()
	var spots: PackedVector3Array = _cars.duplicate()
	if camera != null:
		spots.append(_seen_from(camera))
	for k: int in _sections.size():
		var section: Section = _sections[k]
		var near: float = INF
		for spot: Vector3 in spots:
			near = minf(near, section.distance_to(spot))
		var urgent: bool = near < URGENT_M
		for spot: Vector3 in _coming:
			near = minf(near, section.distance_to(spot))
		match section.state:
			Section.State.AWAY:
				if urgent:
					hurried += 1
					_load_now(k)
				elif near < READ_M:
					section.start_reading()
			Section.State.READY:
				if near > FORGET_M:
					_forget(k)
			_:
				if urgent:
					hurried += 1
					_load_now(k)


## Plants, signs and furniture of a chunk. While driving, the list of a chunk's plants is unpacked in the background.
func _furnish(node: Node3D) -> void:
	if not _started:
		Kit.add_instances(node, _items_of(node.get_meta("instances")))
		return
	var job: Dictionary = {"node": node, "items": [], "next": 0, "done": false}
	job["task"] = WorkerThreadPool.add_task(_unpack_job.bind(job, node.get_meta("instances")))
	_furnishing.append(job)


func _unpack_job(job: Dictionary, groups: Array) -> void:
	(job["items"] as Array).append_array(_items_of(groups))


## Hands one portion to the kit. True if it did something.
func _furnish_a_bit() -> bool:
	if _furnishing.is_empty():
		return false
	var job: Dictionary = _furnishing[0]
	if not job["done"]:
		if not WorkerThreadPool.is_task_completed(job["task"]):
			return false
		WorkerThreadPool.wait_for_task_completion(job["task"])
		job["done"] = true
	var items: Array = job["items"]
	var from: int = job["next"]
	job["next"] = from + PORTION
	if is_instance_valid(job["node"]) and not (job["node"] as Node).is_queued_for_deletion():
		Kit.add_instances(job["node"], items.slice(from, from + PORTION))
	else:
		job["next"] = items.size()
	if job["next"] >= items.size():
		_furnishing.pop_front()
	return true


func _load_now(k: int) -> void:
	var section: Section = _sections[k]
	if section.state == Section.State.AWAY:
		section.start_reading()
	while section.state != Section.State.READY:
		section.poll(true)
	_open(k)


func _open(k: int) -> void:
	var section: Section = _sections[k]
	if section.first < 0:
		section.first = _numbers
		_numbers += section.chunks.size()
	_add_chunks(section.chunks, section.first)
	section.horizon.name = "Horizon%d" % k
	_dress_horizon(section.horizon)
	add_child(section.horizon)


func _forget(k: int) -> void:
	var section: Section = _sections[k]
	for i: int in range(section.first, section.first + section.chunks.size()):
		if _live.has(i):
			if _live[i] == null:
				ResourceLoader.load_threaded_get(_chunks[i]["path"])
			else:
				(_live[i] as Node).queue_free()
			_live.erase(i)
		_chunks.erase(i)
	section.free_all()


## Adds and removes collision, at most `budget` pieces except where a car is about to need one.
func _lay_ground(budget: int) -> void:
	for section: Section in _sections:
		for piece: Dictionary in section.pieces:
			var near: float = INF
			for car: Vector3 in _cars:
				near = minf(near, Section.piece_distance(piece, car))
			if not _streams:
				near = 0.0
			var urgent: bool = near < URGENT_M
			for car: Vector3 in _coming:
				near = minf(near, Section.piece_distance(piece, car))
			if piece["body"] == null:
				if near < GROUND_M and (budget > 0 or urgent):
					if budget <= 0 and _started:
						hurried += 1
					budget -= 1
					section.build(piece, self)
			elif near > GROUND_KEEP_M:
				(piece["body"] as Node).queue_free()
				piece["body"] = null
