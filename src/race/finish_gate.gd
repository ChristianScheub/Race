class_name FinishGate
extends RefCounted
## A finish gate like the generator's: two posts, a beam with a chequered band and a painted line.

const CLEAR_M: float = 5.9
const SQUARE_M: float = 0.45


## Before the world is moved (see WorldShift), so that world and track coordinates are the same. Goes
## below the track node, which carries it along.
static func build(path: TrackPath, s: float) -> Node3D:
	var gate := Node3D.new()
	gate.name = "FinishGate"
	var ahead: Vector3 = path.direction(s)
	gate.transform = Transform3D(Basis.looking_at(Vector3(ahead.x, 0.0, ahead.z).normalized()), path.sample(s))
	var half: float = path.width * 0.5 + 1.9
	var steel: StandardMaterial3D = _paint(Color(0.3, 0.31, 0.33), 0.5)
	for side: float in [-1.0, 1.0]:
		gate.add_child(_box(Vector3(0.36, 7.5, 0.36), Vector3(side * half, CLEAR_M - 3.4, 0.0), steel))
	gate.add_child(_box(Vector3(half * 2.0 + 0.36, 0.7, 0.44), Vector3(0.0, CLEAR_M + 0.35, 0.0), steel))
	var white := PackedVector3Array()
	var black := PackedVector3Array()
	var columns: int = int(path.width / SQUARE_M)
	# a line on the road, tilted with it, and a band on the beam for who comes near
	var slope: float = ahead.y / maxf(Vector2(ahead.x, ahead.z).length(), 0.01)
	for column in columns:
		var x: float = (column - columns * 0.5) * SQUARE_M
		for row in 3:
			var z: float = (row - 1.5) * SQUARE_M
			_square(white if (column + row) % 2 == 0 else black, Vector3(x, 0.03 - z * slope, z),
					Vector3.RIGHT * SQUARE_M, Vector3(0.0, -slope, 1.0) * SQUARE_M)
		for row in 2:
			_square(white if (column + row) % 2 == 0 else black, Vector3(x, CLEAR_M + 0.58 - row * 0.3, 0.24),
					Vector3.RIGHT * SQUARE_M, Vector3.DOWN * 0.3)
	var mesh := ArrayMesh.new()
	for part: Array in [[white, Color(0.72, 0.72, 0.7)], [black, Color(0.03, 0.03, 0.035)]]:
		var tool := SurfaceTool.new()
		tool.begin(Mesh.PRIMITIVE_TRIANGLES)
		for point: Vector3 in part[0]:
			tool.add_vertex(point)
		tool.generate_normals()
		tool.set_material(_paint(part[1], 0.7))
		tool.commit(mesh)
	var squares := MeshInstance3D.new()
	squares.mesh = mesh
	squares.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	gate.add_child(squares)
	return gate


static func _square(to: PackedVector3Array, at: Vector3, right: Vector3, down: Vector3) -> void:
	to.append_array([at, at + right, at + right + down, at, at + right + down, at + down])


static func _paint(color: Color, roughness: float) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.albedo_color = color
	material.roughness = roughness
	return material


static func _box(size: Vector3, at: Vector3, material: Material) -> MeshInstance3D:
	var mesh := BoxMesh.new()
	mesh.size = size
	mesh.material = material
	var node := MeshInstance3D.new()
	node.mesh = mesh
	node.position = at
	return node
