extends "res://assets/tracks/b14_sulzbach/streamed_track.gd"
## The world of a long race: sections in driving order, of which only those near a car are in memory.
## Around every car that drives with physics lies collision, the picture follows the camera as on a
## single stage. The race moves this node when it shifts the world back to the origin; everything in
## here counts in track coordinates and does not notice.

const Section := preload("res://assets/tracks/b14_long/section.gd")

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
## Room for the chunk numbers of each section.
const NUMBERS: int = 1000

## How often something had to be loaded at once after the start. Should stay 0.
var hurried: int = 0

var _sections: Array[Section] = []
## Where cars need ground (track coordinates).
var _cars := PackedVector3Array()
## Where rivals will soon turn into real cars: wanted, but never urgent.
var _coming := PackedVector3Array()
var _started: bool = false
## Chunks waiting for their plants: {"node", "task", "items" (filled by the worker), "next"}
var _furnishing: Array[Dictionary] = []
var _ticks: int = 0
var _look: float = 0.0


## Call before the node enters the tree. `track` is the composed data (see LongTrack).
func prepare(track: Dictionary, start: Vector3) -> void:
	start_at = start
	_cars = [start]
	var line: Array = track["centerline"]
	var parts: Array = track["sections"]
	for k: int in parts.size():
		var end: int = int(parts[k + 1]["from"]) if k + 1 < parts.size() else line.size()
		var points := PackedVector2Array()
		for i: int in range(int(parts[k]["from"]), end, 20):
			points.append(Vector2(line[i][0], line[i][2]))
		points.append(Vector2(line[end - 1][0], line[end - 1][2]))
		_sections.append(Section.new(parts[k]["folder"], points))


func _ready() -> void:
	var graphics: Node = get_node_or_null("/root/Graphics")
	if graphics != null:
		level = int(graphics.get("quality"))
		graphics.connect("quality_changed", func() -> void: set_level(int(graphics.get("quality"))))
	for k: int in _sections.size():
		if _sections[k].distance_to(start_at) < GROUND_M + LEVELS[level]["load"]:
			_load_now(k)
	_lay_ground(1000)
	show_around(start_at)
	_started = true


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
	if _ticks % 6 == 0:
		_lay_ground(1)


func _process(delta: float) -> void:
	if not _furnish_a_bit():
		super(delta)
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


## While driving, the list of a chunk's plants is unpacked in the background.
func _furnish(node: Node3D) -> void:
	if not _started:
		super(node)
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
	_add_chunks(section.chunks, k * NUMBERS)
	section.horizon.name = "Horizon%d" % k
	_dress_horizon(section.horizon)
	add_child(section.horizon)


func _forget(k: int) -> void:
	for i: int in _chunks.keys():
		if i / NUMBERS == k:
			if _live.has(i):
				if _live[i] == null:
					ResourceLoader.load_threaded_get(_chunks[i]["path"])
				else:
					(_live[i] as Node).queue_free()
				_live.erase(i)
			_chunks.erase(i)
	_sections[k].free_all()


## Adds and removes collision, at most `budget` pieces except where a car is about to need one.
func _lay_ground(budget: int) -> void:
	for section: Section in _sections:
		for piece: Dictionary in section.pieces:
			var near: float = INF
			for car: Vector3 in _cars:
				near = minf(near, Section.piece_distance(piece, car))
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
