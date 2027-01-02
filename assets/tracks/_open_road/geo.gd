extends RefCounted
## Small mesh builder for the kit's own props and plants. Metres, Y up, front = -Z.
## Vertex colour: rgb = base colour, a = baked ambient occlusion. UV in metres.

var _verts := PackedVector3Array()
var _normals := PackedVector3Array()
var _colors := PackedColorArray()
var _uvs := PackedVector2Array()
var _uv2s := PackedVector2Array()
var _tangents := PackedFloat32Array()


func is_empty() -> bool:
	return _verts.is_empty()


func vertex(p: Vector3, n: Vector3, uv: Vector2, colour: Color, uv2: Vector2 = Vector2.ZERO) -> void:
	_verts.append(p)
	_normals.append(n)
	_uvs.append(uv)
	_colors.append(colour)
	_uv2s.append(uv2)


## A vertex of a normal-mapped card; do not mix with vertex() in one surface.
func leaf_vertex(p: Vector3, n: Vector3, tangent: Vector3, uv: Vector2, colour: Color,
		uv2: Vector2) -> void:
	vertex(p, n, uv, colour, uv2)
	_tangents.append_array([tangent.x, tangent.y, tangent.z, 1.0])


## Corners a, b, c, d counter-clockwise as seen from the front.
func quad(a: Vector3, b: Vector3, c: Vector3, d: Vector3, colour: Color,
		uv: Array = [], normal: Vector3 = Vector3.ZERO) -> void:
	var n := normal if normal != Vector3.ZERO else (b - a).cross(d - a).normalized()
	if uv.is_empty():
		var w := a.distance_to(b)
		var h := a.distance_to(d)
		uv = [Vector2(0, h), Vector2(w, h), Vector2(w, 0), Vector2(0, 0)]
	var p := [a, b, c, d]
	# Godot's front faces are clockwise
	for i: int in [0, 2, 1, 0, 3, 2]:
		vertex(p[i], n, uv[i], colour)


func box(centre: Vector3, size: Vector3, colour: Color, basis := Basis.IDENTITY) -> void:
	var h := size * 0.5
	for axis: int in 3:
		for sign_of: float in [-1.0, 1.0]:
			var n := Vector3.ZERO
			n[axis] = sign_of
			var up := Vector3.UP if axis != 1 else Vector3.BACK * sign_of
			var right := up.cross(n)
			var c := n * h[axis]
			var r := right * absf(right.dot(h))
			var u := up * absf(up.dot(h))
			quad(centre + basis * (c - r - u), centre + basis * (c + r - u),
					centre + basis * (c + r + u), centre + basis * (c - r + u), colour)


## Tapered tube from `from` to `to` with smooth normals and bark-like UVs (metres).
func tube(from: Vector3, to: Vector3, r0: float, r1: float, sides: int, colour: Color,
		v0: float = 0.0, caps: bool = false) -> void:
	var axis := (to - from).normalized()
	var side := axis.cross(Vector3.RIGHT if absf(axis.x) < 0.9 else Vector3.BACK).normalized()
	var other := axis.cross(side)
	var length := from.distance_to(to)
	for i: int in sides:
		var pts: Array[Vector3] = []
		var ns: Array[Vector3] = []
		var us: Array[float] = []
		for k: int in [i, i + 1]:
			var a := TAU * k / sides
			var d := side * cos(a) + other * sin(a)
			ns.append(d)
			pts.append(from + d * r0)
			pts.append(to + d * r1)
			us.append(float(k) / sides * TAU * r0)
		var idx := [[0, 0, 0], [3, 1, 1], [2, 1, 0], [0, 0, 0], [1, 0, 1], [3, 1, 1]]
		for t: Array in idx:
			vertex(pts[t[0]], ns[t[1]], Vector2(us[t[1]], v0 + length * t[2]), colour)
	if caps:
		for i: int in sides:
			var a0 := TAU * i / sides
			var a1 := TAU * (i + 1) / sides
			var d0 := side * cos(a0) + other * sin(a0)
			var d1 := side * cos(a1) + other * sin(a1)
			for p: Vector3 in [to, to + d1 * r1, to + d0 * r1]:
				vertex(p, axis, Vector2.ZERO, colour)


## Adds the collected triangles as a surface of `mesh` and starts empty again.
func commit(mesh: ArrayMesh, material: Material) -> ArrayMesh:
	if _verts.is_empty():
		return mesh
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = _verts
	arrays[Mesh.ARRAY_NORMAL] = _normals
	arrays[Mesh.ARRAY_COLOR] = _colors
	arrays[Mesh.ARRAY_TEX_UV] = _uvs
	arrays[Mesh.ARRAY_TEX_UV2] = _uv2s
	if _tangents.size() == _verts.size() * 4:
		arrays[Mesh.ARRAY_TANGENT] = _tangents
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.surface_set_material(mesh.get_surface_count() - 1, material)
	_verts = PackedVector3Array()
	_normals = PackedVector3Array()
	_colors = PackedColorArray()
	_uvs = PackedVector2Array()
	_uv2s = PackedVector2Array()
	_tangents = PackedFloat32Array()
	return mesh
