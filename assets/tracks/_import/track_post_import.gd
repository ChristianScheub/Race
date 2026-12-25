@tool
extends EditorScenePostImport
## Runs when Godot imports a track .glb:
##  * surfaces get their materials by name (textures and shaders lie beside the model),
##  * repeated props become MultiMeshInstance3D grouped into cells,
##  * far things get view distances, the road collision mesh is hidden.

const CELL := 150.0
## Metres up to which instanced props are drawn; kinds not listed are always drawn.
const PROP_DISTANCE: Dictionary = {"Jersey": 170.0, "Barrel": 130.0, "Drum": 130.0, "Crate": 130.0, "Tyre": 130.0, "Tuft": 90.0, "Meadow": 85.0, "Fern": 90.0, "BushA": 170.0, "BushB": 170.0, "Stones": 140.0, "Boulder": 320.0, "Shrub": 200.0, "Mast": 600.0, "Flag0": 300.0, "Flag1": 300.0}
const BOX_SWITCH := 190.0
## On the alpine pass everything further away than this is left to the sky photo, so that higher
## parts of the climbing road do not stand in the horizon as cut-off strips of land.
const PHOTO_FROM := 260.0
const MATERIALS := preload("res://assets/tracks/_import/track_materials.gd")


func _post_import(scene: Node) -> Object:
	var folder := get_source_file().get_base_dir()
	var materials: Dictionary = MATERIALS.build(folder)
	var groups: Dictionary = {}
	for node: Node in scene.find_children("*", "MeshInstance3D", true, false):
		var instance := node as MeshInstance3D
		var mesh := instance.mesh
		for i: int in mesh.get_surface_count():
			var found := mesh.surface_get_material(i)
			if found != null and materials.has(found.resource_name):
				mesh.surface_set_material(i, materials[found.resource_name])
		var label := String(instance.name)
		if label == "Road":
			instance.visible = false  # collision only; the Roadvis_* pieces are what is drawn
		if label.begins_with("BoxesFar"):
			instance.visibility_range_begin = BOX_SWITCH
		elif label.begins_with("Boxes"):
			instance.visibility_range_end = BOX_SWITCH
		elif label.begins_with("Fence"):
			instance.visibility_range_end = 220.0
		for prefix: String in ["Tower", "BoxesFar", "Water", "Fence", "Signs", "Roadvis", "Ground", "Flags", "Kerb"]:
			if label.begins_with(prefix):
				instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		# Prefab copies are named <Prefab>_0000; everything else stays as it is.
		var parts := label.rsplit("_", true, 1)
		if parts.size() != 2 or parts[1].length() < 4 or not parts[1].is_valid_int():
			continue
		if instance.get_parent() != scene or instance.get_child_count() > 0:
			continue
		var at := instance.transform.origin
		var key := "%s_%d_%d" % [parts[0], floori(at.x / CELL), floori(at.z / CELL)]
		if not groups.has(key):
			groups[key] = []
		groups[key].append(instance)

	var batches: Array[Node] = []
	var batched: Array = []
	for key: String in groups:
		var members: Array = groups[key]
		var first := members[0] as MeshInstance3D
		var multi := MultiMesh.new()
		multi.transform_format = MultiMesh.TRANSFORM_3D
		multi.mesh = first.mesh
		multi.instance_count = members.size()
		# Write the buffer directly: set_instance_transform() stores nothing when the
		# editor imports headless (as in CI), which would leave every batch empty.
		var buffer := PackedFloat32Array()
		var bounds := AABB()
		for i: int in members.size():
			var xf := (members[i] as MeshInstance3D).transform
			var b := xf.basis
			buffer.append_array(PackedFloat32Array([
					b.x.x, b.y.x, b.z.x, xf.origin.x,
					b.x.y, b.y.y, b.z.y, xf.origin.y,
					b.x.z, b.y.z, b.z.z, xf.origin.z]))
			var box := xf * first.mesh.get_aabb()
			bounds = box if i == 0 else bounds.merge(box)
		multi.buffer = buffer
		multi.custom_aabb = bounds
		var batch := MultiMeshInstance3D.new()
		batch.name = "Batch_" + key
		batch.multimesh = multi
		var kind := key.get_slice("_", 0)
		if PROP_DISTANCE.has(kind):
			# measured to the centre of the batch, so allow for half a cell on top
			batch.visibility_range_end = float(PROP_DISTANCE[kind]) + CELL * 0.5
			batch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		batches.append(batch)
		batched.append_array(members)
	# Remove from the last child backwards: every removal renumbers the children behind it,
	# which takes minutes with tens of thousands of grass copies removed front to back.
	batched.sort_custom(func(x: Node, y: Node) -> bool: return x.get_index() > y.get_index())
	for member: Node in batched:
		scene.remove_child(member)
		member.free()
	for batch: Node in batches:
		scene.add_child(batch)
		batch.owner = scene
	if folder.ends_with("alpine_pass"):
		for node: Node in scene.find_children("*", "GeometryInstance3D", true, false):
			var drawn := node as GeometryInstance3D
			if drawn.visibility_range_end <= 0.0 or drawn.visibility_range_end > PHOTO_FROM:
				drawn.visibility_range_end = PHOTO_FROM
	return scene
