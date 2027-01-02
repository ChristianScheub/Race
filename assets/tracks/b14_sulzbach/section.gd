extends RefCounted
## One generated section of a road. Its base and horizon files are read and cut up in the
## background; the collision then goes into the world in pieces of 250 m, one at a time.

enum State { AWAY, READING, CUTTING, READY }


var folder: String
## Every 100 m a point of the road line (x, z).
var line := PackedVector2Array()
var state: State = State.AWAY
var chunks: Array = []
## Number of its first chunk, kept when the section is dropped and read again.
var first: int = -1
## Per 250 m: origin, next (track coordinates), road (ConcavePolygonShape3D or null), walls (Array of
## [Transform3D, Shape3D]) relative to origin, and body, the StaticBody3D while it is in the world.
var pieces: Array[Dictionary] = []
var horizon: Node3D

var _task: int = -1


func _init(from_folder: String) -> void:
	folder = from_folder
	# The road line is that of the stage built from this section.
	var stage: Dictionary = JSON.parse_string(
			FileAccess.get_file_as_string("res://data/tracks/%s.json" % folder.get_file()))
	var points: Array = stage["centerline"]
	for i: int in range(0, points.size(), 20):
		line.append(Vector2(points[i][0], points[i][2]))
	line.append(Vector2(points[-1][0], points[-1][2]))


func distance_to(position: Vector3) -> float:
	var flat := Vector2(position.x, position.z)
	var best: float = INF
	for i: int in line.size() - 1:
		best = minf(best, flat.distance_squared_to(
				Geometry2D.get_closest_point_to_segment(flat, line[i], line[i + 1])))
	return sqrt(best)


func start_reading() -> void:
	state = State.READING
	for file: String in ["base.scn", "horizon.scn"]:
		ResourceLoader.load_threaded_request(folder.path_join(file))


## Moves on if the background work is done; true once, when the section has become ready.
func poll(wait: bool = false) -> bool:
	if state == State.READING:
		for file: String in ["base.scn", "horizon.scn"]:
			if not wait and ResourceLoader.load_threaded_get_status(folder.path_join(file)) \
					== ResourceLoader.THREAD_LOAD_IN_PROGRESS:
				return false
		var base := ResourceLoader.load_threaded_get(folder.path_join("base.scn")) as PackedScene
		var far := ResourceLoader.load_threaded_get(folder.path_join("horizon.scn")) as PackedScene
		state = State.CUTTING
		_task = WorkerThreadPool.add_task(_cut.bind(base, far), false, "cut " + folder)
	if state == State.CUTTING and (wait or WorkerThreadPool.is_task_completed(_task)):
		WorkerThreadPool.wait_for_task_completion(_task)
		_task = -1
		state = State.READY
		return true
	return false


## Forgets everything; the bodies and the horizon leave the world.
func free_all() -> void:
	if state == State.READING or state == State.CUTTING:
		poll(true)
		if state == State.CUTTING:
			poll(true)
	for piece: Dictionary in pieces:
		if piece.get("body") != null:
			(piece["body"] as Node).queue_free()
	pieces.clear()
	chunks.clear()
	if horizon != null:
		if horizon.is_inside_tree():
			horizon.queue_free()
		else:
			horizon.free()
		horizon = null
	state = State.AWAY


## Runs in a worker thread. The stored scene is one node per wall, 4000 of them; reading it without
## building them costs a fraction of the time and memory.
func _cut(base: PackedScene, far: PackedScene) -> void:
	var stored: SceneState = base.get_state()
	var roads: Dictionary = {}
	var walls: Array = []
	for node: int in stored.get_node_count():
		var shape: Shape3D = null
		var place := Transform3D.IDENTITY
		for p: int in stored.get_node_property_count(node):
			match stored.get_node_property_name(node, p):
				&"shape":
					shape = stored.get_node_property_value(node, p)
				&"transform":
					place = stored.get_node_property_value(node, p)
				&"metadata/chunks":
					chunks = stored.get_node_property_value(node, p)
		if shape is ConcavePolygonShape3D:
			roads[str(stored.get_node_name(node)).to_int()] = [shape, place.origin]
		elif shape != null:
			walls.append([place, shape])
	for i: int in chunks.size():
		var origin: Vector3 = chunks[i]["origin"]
		var road: ConcavePolygonShape3D = null
		var number: int = str(chunks[i]["path"]).get_file().to_int()
		if roads.has(number):
			# Around its own origin: contact points keep their precision however long the route is.
			road = ConcavePolygonShape3D.new()
			road.backface_collision = true
			road.set_faces(Transform3D(Basis.IDENTITY, (roads[number][1] as Vector3) - origin)
					* (roads[number][0] as ConcavePolygonShape3D).get_faces())
		pieces.append({"origin": origin, "next": chunks[mini(i + 1, chunks.size() - 1)]["origin"],
				"road": road, "walls": [], "body": null})
	for wall: Array in walls:
		var place: Transform3D = wall[0]
		var best: float = INF
		var mine: Dictionary = {}
		for piece: Dictionary in pieces:
			var middle: Vector3 = ((piece["origin"] as Vector3) + (piece["next"] as Vector3)) * 0.5
			var d: float = middle.distance_squared_to(place.origin)
			if d < best:
				best = d
				mine = piece
		place.origin -= mine["origin"]
		(mine["walls"] as Array).append([place, wall[1]])
	horizon = far.instantiate()


## Puts the collision of one piece into the world.
func build(piece: Dictionary, parent: Node3D) -> void:
	var body := StaticBody3D.new()
	body.name = "Collision"
	body.position = piece["origin"]
	if piece["road"] != null:
		var owner_id: int = body.create_shape_owner(body)
		body.shape_owner_add_shape(owner_id, piece["road"])
	for wall: Array in piece["walls"]:
		var owner_id: int = body.create_shape_owner(body)
		body.shape_owner_set_transform(owner_id, wall[0])
		body.shape_owner_add_shape(owner_id, wall[1])
	parent.add_child(body)
	piece["body"] = body


static func piece_distance(piece: Dictionary, position: Vector3) -> float:
	var a: Vector3 = piece["origin"]
	var b: Vector3 = piece["next"]
	var near: Vector2 = Geometry2D.get_closest_point_to_segment(Vector2(position.x, position.z),
			Vector2(a.x, a.z), Vector2(b.x, b.z))
	return near.distance_to(Vector2(position.x, position.z))
