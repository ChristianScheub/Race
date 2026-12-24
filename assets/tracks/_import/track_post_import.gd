@tool
extends EditorScenePostImport
## Runs when Godot imports a track .glb:
##  * light patches ("Glow" material) become additive and unshaded,
##  * repeated props become MultiMeshInstance3D, grouped into cells so culling still works.

const CELL := 160.0
const VERTEX_COLOURED: Array[String] = ["Verge", "Land", "Shoulder", "Props", "Glow"]
## How far away (metres) each kind of prop is still drawn; kinds not listed are always drawn.
const VIEW_DISTANCE: Dictionary = {
	"Grass": 110.0, "Tuft": 170.0, "DryA": 220.0, "DryB": 220.0, "Post": 260.0, "Bollard": 260.0,
	"Tyres": 300.0, "RockA": 380.0, "RockB": 380.0, "Cactus": 480.0, "PineA": 650.0, "PineB": 650.0,
	"PineC": 800.0, "Lamp": 600.0, "Palm": 700.0,
}
const NO_SHADOW_PREFIXES: Array[String] = ["Glow", "Terrain", "Water", "Peak", "Tower", "Mesa"]


func _post_import(scene: Node) -> Object:
	var groups: Dictionary = {}
	for node: Node in scene.find_children("*", "MeshInstance3D", true, false):
		var instance := node as MeshInstance3D
		_tune_materials(instance.mesh)
		for prefix: String in NO_SHADOW_PREFIXES:
			if instance.name.begins_with(prefix):
				instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		# Prefab copies are named <Prefab>_0000; everything else stays as it is.
		var parts := String(instance.name).rsplit("_", true, 1)
		if parts.size() != 2 or parts[1].length() != 4 or not parts[1].is_valid_int():
			continue
		if instance.get_parent() != scene or instance.get_child_count() > 0:
			continue
		var at := instance.transform.origin
		var key := "%s_%d_%d" % [parts[0], floori(at.x / CELL), floori(at.z / CELL)]
		if not groups.has(key):
			groups[key] = []
		groups[key].append(instance)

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
		batch.cast_shadow = first.cast_shadow
		var kind := key.get_slice("_", 0)
		if VIEW_DISTANCE.has(kind):
			# measured to the centre of the batch, so allow for half a cell on top
			batch.visibility_range_end = float(VIEW_DISTANCE[kind]) + CELL * 0.75
		scene.add_child(batch)
		batch.owner = scene
		for member: MeshInstance3D in members:
			scene.remove_child(member)
			member.free()
	return scene


func _tune_materials(mesh: Mesh) -> void:
	if mesh == null:
		return
	for surface: int in mesh.get_surface_count():
		var material := mesh.surface_get_material(surface) as BaseMaterial3D
		if material == null:
			continue
		if material.resource_name in VERTEX_COLOURED:
			material.vertex_color_use_as_albedo = true
		if material.resource_name == "Glow":
			material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
			material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			material.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
			material.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
			material.disable_receive_shadows = true
