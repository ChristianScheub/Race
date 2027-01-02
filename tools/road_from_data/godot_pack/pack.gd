extends SceneTree
## Turns the generator's binaries into compressed Godot scenes.
##   godot --headless --path . --script res://tools/road_from_data/godot_pack/pack.gd -- <build dir> <res:// output dir>
## No materials are stored: every surface is named after its slot, the game assigns the kit material.

const STRIDE: int = 14


func _initialize() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	var source: String = args[0]
	var target: String = args[1]
	var index: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(source.path_join("index.json")))
	var folder: String = target.path_join("chunks")
	DirAccess.make_dir_recursive_absolute(folder)
	for old: String in DirAccess.get_files_at(folder):
		DirAccess.remove_absolute(folder.path_join(old))
	var base := Node3D.new()
	base.name = "Base"
	var road := StaticBody3D.new()
	road.name = "Road"
	_own(base, base, road)
	var chunks: Array = []
	for chunk: Dictionary in index["chunks"]:
		var id: int = int(chunk["id"])
		var bytes: PackedByteArray = FileAccess.get_file_as_bytes(source.path_join("chunks/%03d.bin" % id))
		var origin := Vector3(chunk["origin"][0], chunk["origin"][1], chunk["origin"][2])
		var path: String = folder.path_join("%03d.scn" % id)
		_save(_chunk(chunk, bytes), path)
		chunks.append({"path": path, "origin": origin, "s0": chunk["s0"], "s1": chunk["s1"]})
		if chunk["collision"] != null:
			var info: Dictionary = chunk["collision"]
			var floats: PackedFloat32Array = bytes.slice(int(info["off"]),
					int(info["off"]) + int(info["vertices"]) * 12).to_float32_array()
			var faces := PackedVector3Array()
			faces.resize(int(info["vertices"]))
			for i: int in faces.size():
				faces[i] = Vector3(floats[i * 3], floats[i * 3 + 1], floats[i * 3 + 2]) + origin
			var shape := ConcavePolygonShape3D.new()
			shape.backface_collision = true
			shape.set_faces(faces)
			var collision := CollisionShape3D.new()
			collision.name = "Road%03d" % id
			collision.shape = shape
			_own(base, road, collision)
	var walls := StaticBody3D.new()
	walls.name = "Barrier"
	_own(base, base, walls)
	var number: int = 0
	for wall: Array in index["walls"]:
		var a := Vector3(wall[0], wall[1], wall[2])
		var b := Vector3(wall[3], wall[4], wall[5])
		var along: Vector3 = b - a
		var box := BoxShape3D.new()
		box.size = Vector3(float(wall[6]) * 2.0, 5.0, along.length() + 0.4)
		var shape := CollisionShape3D.new()
		shape.name = "Wall%d" % number
		shape.shape = box
		shape.transform = Transform3D(Basis.looking_at(along.normalized(), Vector3.UP), (a + b) * 0.5 + Vector3.UP * 2.0)
		_own(base, walls, shape)
		number += 1
	base.set_meta("chunks", chunks)
	_save(_chunk(index["horizon"], FileAccess.get_file_as_bytes(source.path_join("chunks/horizon.bin"))),
			target.path_join("horizon.scn"))
	_save(base, target.path_join("base.scn"))
	print("PACKED %d chunks, %d barrier boxes" % [chunks.size(), number])
	quit(0)


func _own(root_node: Node, parent: Node, child: Node) -> void:
	parent.add_child(child)
	child.owner = root_node


func _save(node: Node, path: String) -> void:
	var scene := PackedScene.new()
	scene.pack(node)
	var error: Error = ResourceSaver.save(scene, path, ResourceSaver.FLAG_COMPRESS)
	if error != OK:
		push_error("cannot save %s: %s" % [path, error_string(error)])
		quit(1)
	node.free()


func _chunk(chunk: Dictionary, bytes: PackedByteArray) -> Node3D:
	var root_node := Node3D.new()
	root_node.name = "Chunk"
	var cells: Dictionary = {}
	var meshes: Dictionary = {}
	for name: String in chunk["nodes"]:
		var mesh := ArrayMesh.new()
		for surface: Dictionary in chunk["nodes"][name]:
			_surface(mesh, surface, bytes)
		meshes[name] = mesh
		# all levels of detail of one house cell share one box, so that their ranges fit together
		var cell: String = name.get_slice("_", 1) if name.begins_with("near_") or name.begins_with("mid_") \
				or name.begins_with("far_") else ""
		if not cell.is_empty():
			cells[cell] = (cells[cell] as AABB).merge(mesh.get_aabb()) if cells.has(cell) else mesh.get_aabb()
	for name: String in meshes:
		var instance := MeshInstance3D.new()
		instance.name = name
		instance.mesh = meshes[name]
		var prefix: String = name.get_slice("_", 0)
		match prefix:
			"near":
				_range(instance, 0.0, 95.0)
				instance.custom_aabb = cells[name.get_slice("_", 1)]
			"mid":
				_range(instance, 95.0, 250.0)
				instance.custom_aabb = cells[name.get_slice("_", 1)]
			"far":
				_range(instance, 250.0, 700.0)
				instance.custom_aabb = cells[name.get_slice("_", 1)]
			"dist":
				_range(instance, 0.0, 650.0)
			"props":
				_range(instance, 0.0, 260.0)
			"road":
				_range(instance, 0.0, 800.0)
			"ground":
				_range(instance, 0.0, 550.0)
		if name == "ground_far":
			_range(instance, 0.0, 750.0)
		if prefix in ["mid", "far", "dist", "ground", "horizon"]:
			instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_own(root_node, root_node, instance)
	var instances: Array = []
	for group: Dictionary in chunk["instances"]:
		var floats: PackedFloat32Array = bytes.slice(int(group["off"]),
				int(group["off"]) + int(group["count"]) * 36).to_float32_array()
		instances.append([group["kind"], floats, group.get("texts", [])])
	root_node.set_meta("instances", instances)
	return root_node


func _range(instance: GeometryInstance3D, from: float, to: float) -> void:
	instance.visibility_range_begin = from
	instance.visibility_range_end = to


func _surface(mesh: ArrayMesh, surface: Dictionary, bytes: PackedByteArray) -> void:
	var count: int = int(surface["vertices"])
	if int(surface["indices"]) == 0:
		return
	var f: PackedFloat32Array = bytes.slice(int(surface["v_off"]),
			int(surface["v_off"]) + count * STRIDE * 4).to_float32_array()
	var positions := PackedVector3Array()
	var normals := PackedVector3Array()
	var uvs := PackedVector2Array()
	var uvs2 := PackedVector2Array()
	var colors := PackedColorArray()
	positions.resize(count)
	normals.resize(count)
	uvs.resize(count)
	uvs2.resize(count)
	colors.resize(count)
	for i: int in count:
		var o: int = i * STRIDE
		positions[i] = Vector3(f[o], f[o + 1], f[o + 2])
		normals[i] = Vector3(f[o + 3], f[o + 4], f[o + 5])
		uvs[i] = Vector2(f[o + 6], f[o + 7])
		uvs2[i] = Vector2(f[o + 8], f[o + 9])
		colors[i] = Color(f[o + 10], f[o + 11], f[o + 12], f[o + 13])
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = positions
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_TEX_UV2] = uvs2
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_INDEX] = bytes.slice(int(surface["i_off"]),
			int(surface["i_off"]) + int(surface["indices"]) * 4).to_int32_array()
	var tool := SurfaceTool.new()
	tool.create_from_arrays(arrays)
	tool.generate_tangents()
	var slot: String = surface["slot"]
	# The road keeps full precision: its UVs count metres along ten kilometres.
	var flags: int = 0 if slot in ["road", "sideroad"] else Mesh.ARRAY_FLAG_COMPRESS_ATTRIBUTES
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, tool.commit_to_arrays(), [], {}, flags)
	mesh.surface_set_name(mesh.get_surface_count() - 1, slot)
