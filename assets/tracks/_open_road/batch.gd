extends Node3D
## The instances one call of Kit.add_instances placed below a node, packed per 24 m cell into
## MultiMesh buffers in the manager's space. The manager draws them; freeing the parent removes them.
## No world position is kept for good: when the origin is shifted, the manager moves along.

const Manager := preload("manager.gd")

var items: Array = []
## Vector2i cell -> {group: Array [kind, variant, half] -> PackedFloat32Array}
var cells: Dictionary = {}
var lamps := PackedVector3Array()
## Where this node stood, seen from the manager, when it was packed.
var packed_at := Vector3.ZERO
var packed := false

var _manager: Node3D


func _enter_tree() -> void:
	_manager = Manager.of(self)
	_manager.call("sync")
	if not items.is_empty():
		_pack()
	_manager.add(self)


func _exit_tree() -> void:
	if is_instance_valid(_manager):
		_manager.remove(self)
	_manager = null


func _pack() -> void:
	var base := global_transform
	base.origin -= _manager.call("origin")
	packed_at = base.origin
	packed = true
	for item: Array in items:
		var kind: String = item[0]
		var place: Transform3D = base * (item[2] as Transform3D)
		var cell := Vector2i(floori(place.origin.x / Manager.CELL), floori(place.origin.z / Manager.CELL))
		if not cells.has(cell):
			cells[cell] = {}
		# every second one by chance: low quality leaves that half out
		var group := [kind, item[1], hash(Vector3i((place.origin * 7.0).round())) & 1]
		var buffer: PackedFloat32Array = cells[cell].get(group, PackedFloat32Array())
		var b := place.basis
		var tint: Color = item[3]
		buffer.append_array([b.x.x, b.y.x, b.z.x, place.origin.x, b.x.y, b.y.y, b.z.y, place.origin.y,
				b.x.z, b.y.z, b.z.z, place.origin.z, tint.r, tint.g, tint.b, tint.a])
		cells[cell][group] = buffer
		if item[4] != null:
			lamps.append(place * (item[4] as Vector3))
	items = []
