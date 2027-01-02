extends Node3D
## Draws all instances of the kit with one MultiMesh per model and level of detail. Every few
## metres the cells around the camera are sorted into those by distance, so that the LOD is right
## whatever chunks the track loads in, and draw calls stay few. Quality levels scale distances,
## density and shadows.

const Props := preload("props.gd")
const CELL := 24.0
const GROUP := "kit_manager"

## Per quality level and kind: end of LOD 0, of LOD 1 (or of the model) and of the impostor.
const RANGES: Array[Dictionary] = [
	{"tree": [0.0, 42.0, 260.0], "bush": [0.0, 32.0, 95.0], "hedge": [14.0, 140.0],
			"grass": [14.0, 24.0], "car_parked": [16.0, 150.0], "far": 0.6},
	{"tree": [22.0, 62.0, 320.0], "bush": [20.0, 50.0, 140.0], "hedge": [28.0, 170.0],
			"grass": [20.0, 38.0], "car_parked": [28.0, 190.0], "far": 0.8},
	{"tree": [45.0, 105.0, 400.0], "bush": [40.0, 85.0, 220.0], "hedge": [40.0, 220.0],
			"grass": [30.0, 58.0], "car_parked": [45.0, 220.0], "far": 1.0},
	{"tree": [90.0, 180.0, 520.0], "bush": [55.0, 120.0, 320.0], "hedge": [75.0, 320.0],
			"grass": [48.0, 95.0], "car_parked": [90.0, 300.0], "far": 1.4},
]
## Reach of the coarse shadow casters per level.
const SHADOW_REACH: Array[float] = [0.0, 28.0, 34.0, 60.0]

var level: int = 2:
	set(value):
		level = clampi(value, 0, 3)
		_dirty = true
## Set by Kit.set_quality; -1 = follow the Graphics autoload.
var forced: int = -1

static var _current: Node3D

var _batches: Array[Node] = []
## Vector2i -> Array of the batch cell dictionaries lying there
var _cells: Dictionary = {}
var _draws: Dictionary = {}
var _dirty := true
var _last := Vector3(INF, 0.0, 0.0)
var _ahead := Vector3.ZERO


## The manager of the scene `node` belongs to, made on first use.
static func of(node: Node) -> Node3D:
	var tree := node.get_tree()
	# (a manager made this frame is not in the tree or in the group yet)
	if is_instance_valid(_current) and not _current.is_queued_for_deletion():
		return _current
	# beside the topmost ancestor below the window, so that it lives as long as the track
	var top := node
	while top.get_parent() != null and top.get_parent() != tree.root:
		top = top.get_parent()
	var made: Node3D = (load("res://assets/tracks/_open_road/manager.gd") as GDScript).new()
	made.name = "KitInstances"
	made.add_to_group(GROUP)
	_current = made
	top.add_child.call_deferred(made)
	return made


func _ready() -> void:
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	var graphics := get_node_or_null("/root/Graphics")
	if graphics != null:
		for signal_name: String in ["quality_changed", "relief_changed"]:
			if graphics.has_signal(signal_name):
				graphics.connect(signal_name, _follow)
	_follow()


func _follow() -> void:
	if forced >= 0:
		level = forced
		return
	var graphics := get_node_or_null("/root/Graphics")
	if graphics == null:
		level = 2
		return
	var given: int = graphics.get("relief")
	level = int(graphics.get("quality")) - (2 if given >= 6 else 1 if given >= 3 else 0)


## Where the manager's own space begins (zero until the world is shifted).
func origin() -> Vector3:
	return global_position if is_inside_tree() else position


## An origin shift moves the nodes the instances belong to: follow them. One batch tells it all.
func sync() -> void:
	for batch: Node3D in _batches:
		if batch.packed and batch.is_inside_tree():
			var moved: Vector3 = batch.global_position - origin() - batch.packed_at
			if moved.length_squared() > 0.01:
				position += moved
				_dirty = true
			return


func add(batch: Node) -> void:
	_batches.append(batch)
	for cell: Vector2i in batch.cells:
		if not _cells.has(cell):
			_cells[cell] = []
		_cells[cell].append(batch.cells[cell])
	_dirty = true


func remove(batch: Node) -> void:
	_batches.erase(batch)
	for cell: Vector2i in batch.cells:
		var list: Array = _cells.get(cell, [])
		for i: int in list.size():
			if is_same(list[i], batch.cells[cell]):
				list.remove_at(i)
				break
		if list.is_empty():
			_cells.erase(cell)
	_dirty = true


func lamps() -> PackedVector3Array:
	var all := PackedVector3Array()
	for batch: Node in _batches:
		all.append_array(batch.lamps)
	var shift := origin()
	if shift != Vector3.ZERO:
		for i: int in all.size():
			all[i] += shift
	return all


func _process(_delta: float) -> void:
	sync()
	var camera := get_viewport().get_camera_3d()
	if camera == null:
		return
	var at := camera.global_position - origin()
	var ahead := -camera.global_basis.z
	if _dirty or at.distance_squared_to(_last) > 25.0 or ahead.dot(_ahead) < 0.93:
		_dirty = false
		_last = at
		_ahead = ahead
		refresh(at, ahead)


## Refills the MultiMeshes for a camera at `at` looking along `ahead`.
func refresh(at: Vector3, ahead: Vector3) -> void:
	var ranges: Dictionary = RANGES[level]
	var shadow_reach := SHADOW_REACH[level]
	var flat := Vector2(ahead.x, ahead.z).normalized()
	var here := Vector2(at.x, at.z)
	var buffers: Dictionary = {}
	var reach: float = maxf(ranges["tree"][2], 320.0 * float(ranges["far"]))
	var span := ceili(reach / CELL)
	var middle := Vector2i(floori(at.x / CELL), floori(at.z / CELL))
	for i: int in range(-span, span + 1):
		for j: int in range(-span, span + 1):
			var cell := middle + Vector2i(i, j)
			if not _cells.has(cell):
				continue
			var offset := Vector2((cell.x + 0.5) * CELL, (cell.y + 0.5) * CELL) - here
			var distance := maxf(offset.length() - 9.0, 0.0)
			# nothing behind the camera is drawn, except close by, where it casts shadows
			var behind := offset.dot(flat) < -CELL * 0.75 and distance > 22.0
			for groups: Dictionary in _cells[cell]:
				for group: Array in groups:
					var kind: String = group[0]
					var lod := _lod(ranges, kind, distance)
					var casts := distance < shadow_reach
					if lod < 0 or (level == 0 and group[2] == 1 and (kind == "grass" or kind == "bush")):
						continue
					var data: PackedFloat32Array = groups[group]
					if not behind:
						_collect(buffers, [kind, group[1], lod, false], data)
					if casts and (kind.begins_with("tree") or kind == "bush" or kind == "hedge"
							or kind == "car_parked"):
						# the coarse model casts the shadow: a third of the triangles
						_collect(buffers, [kind, group[1], 1, true], data)
					var blob: Vector2 = Props.contact_size(kind)
					if blob != Vector2.ZERO and distance < 70.0 and not behind:
						_collect(buffers, ["blob", 0, 0, false], _blobs(data, blob))
	for key: Array in buffers:
		if not _draws.has(key):
			_draws[key] = _draw(key)
	for key: Array in _draws:
		var multimesh: MultiMesh = (_draws[key] as MultiMeshInstance3D).multimesh
		var data: PackedFloat32Array = buffers.get(key, PackedFloat32Array())
		multimesh.instance_count = data.size() / 16
		if not data.is_empty():
			multimesh.buffer = data
		(_draws[key] as MultiMeshInstance3D).visible = not data.is_empty()


static func _collect(buffers: Dictionary, key: Array, data: PackedFloat32Array) -> void:
	var have: PackedFloat32Array = buffers.get(key, PackedFloat32Array())
	have.append_array(data)
	buffers[key] = have


## Flat patches under the instances of `data`, of the size `foot` (metres).
static func _blobs(data: PackedFloat32Array, foot: Vector2) -> PackedFloat32Array:
	var result := data.duplicate()
	for k: int in range(0, result.size(), 16):
		var right := Vector3(result[k], result[k + 4], result[k + 8])
		var back := Vector3(result[k + 2], result[k + 6], result[k + 10])
		right *= foot.x
		back *= foot.y
		result[k] = right.x
		result[k + 4] = right.y
		result[k + 8] = right.z
		result[k + 2] = back.x
		result[k + 6] = back.y
		result[k + 10] = back.z
		result[k + 7] += 0.025
	return result


## -1 = not drawn at this distance.
func _lod(ranges: Dictionary, kind: String, distance: float) -> int:
	var key := "tree" if kind.begins_with("tree") else kind
	if ranges.has(key):
		var ends: Array = ranges[key]
		for i: int in ends.size():
			if distance < ends[i]:
				return i
		return -1
	var far: float = Kit.lod_ranges(kind)[-1][1]
	return 0 if far <= 0.0 or distance < far * float(ranges["far"]) else -1


var Kit: GDScript = load("res://assets/tracks/_open_road/kit.gd")


func _draw(key: Array) -> MultiMeshInstance3D:
	var multimesh := MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.use_colors = true
	var shadow: bool = key[3]
	multimesh.mesh = Props.contact_mesh() if key[0] == "blob" else Kit.mesh(key[0], key[2], key[1])
	var node := MultiMeshInstance3D.new()
	node.multimesh = multimesh
	node.name = "%s_%d_%d%s" % [key[0], key[1], key[2], "_shadow" if shadow else ""]
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY if shadow \
			else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# small things without a coarse stand-in cast their own
	if not shadow and key[0] == "guard_rail":
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	node.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	add_child(node)
	return node
