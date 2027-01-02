extends RefCounted
## Road paint and small traffic islands. Origin on the road surface, -Z = driving direction.
## mark_arrow variants: 0 straight, 1 left, 2 right, 3 straight and right, 4 straight and left.
## mark_stop: solid line across a 3.5 m lane. mark_yield: row of small triangles across 3.5 m.
## mark_hatch: hatched wedge, 2.4 m wide, 12 m long, its point ahead.
## island: raised triangle with kerb, 2.4 m wide at the back, 7 m long, point ahead.

const Geo := preload("geo.gd")
## Height of the paint above the road: enough not to flicker at a distance.
const LIFT := 0.012

static var _materials: Dictionary = {}


static func _flat(name: String, colour: Color, rough: float) -> StandardMaterial3D:
	if not _materials.has(name):
		var m := StandardMaterial3D.new()
		m.albedo_color = colour
		m.roughness = rough
		_materials[name] = m
	return _materials[name]


static func set_preset(night: bool) -> void:
	if _materials.has("paint"):
		(_materials["paint"] as StandardMaterial3D).roughness = 0.25 if night else 0.75


## A flat polygon on the road, points in (x, z).
static func _fill(g: Geo, points: PackedVector2Array, y: float) -> void:
	var tris := Geometry2D.triangulate_polygon(points)
	for i: int in range(0, tris.size(), 3):
		var a := points[tris[i]]
		var b := points[tris[i + 1]]
		var c := points[tris[i + 2]]
		# Godot's front faces are clockwise seen from above
		if (b - a).cross(c - a) < 0.0:
			var swap := b
			b = c
			c = swap
		for p: Vector2 in [a, b, c]:
			g.vertex(Vector3(p.x, y, p.y), Vector3.UP, p, Color.WHITE)


static func _box2d(x0: float, z0: float, x1: float, z1: float) -> PackedVector2Array:
	return PackedVector2Array([Vector2(x0, z0), Vector2(x1, z0), Vector2(x1, z1), Vector2(x0, z1)])


## Arrow about 5 m long, stretched as real ones are so that it reads from the car.
static func _arrow(g: Geo, variant: int) -> void:
	var straight := variant in [0, 3, 4]
	var turns: Array = {0: [], 1: [-1.0], 2: [1.0], 3: [1.0], 4: [-1.0]}[variant]
	var head_z := -2.5
	if straight:
		_fill(g, _box2d(-0.09, -1.2, 0.09, 2.5), LIFT)
		_fill(g, PackedVector2Array([Vector2(-0.34, -1.2), Vector2(0.0, head_z), Vector2(0.34, -1.2)]), LIFT)
	else:
		_fill(g, _box2d(-0.09, 0.2, 0.09, 2.5), LIFT)
	for side: float in turns:
		var z := 0.9 if straight else 0.2
		_fill(g, PackedVector2Array([Vector2(-0.09 * side, z), Vector2(0.4 * side, z - 0.75), Vector2(0.62 * side, z - 0.75),
				Vector2(0.09 * side, z + 0.05), Vector2(0.09 * side, z + 0.55)]), LIFT + 0.001)
		_fill(g, PackedVector2Array([Vector2(0.28 * side, z - 1.15), Vector2(1.15 * side, z - 1.05),
				Vector2(0.72 * side, z - 0.35)]), LIFT + 0.001)


static func mesh(kind: String, variant: int) -> Mesh:
	var result := ArrayMesh.new()
	var g := Geo.new()
	var paint := _flat("paint", Color(0.55, 0.55, 0.52), 0.75)
	match kind:
		"mark_arrow":
			_arrow(g, variant)
		"mark_stop":
			_fill(g, _box2d(-1.75, -0.25, 1.75, 0.25), LIFT)
		"mark_yield":
			for i: int in 5:
				var x := -1.4 + i * 0.7
				_fill(g, PackedVector2Array([Vector2(x - 0.25, -0.3), Vector2(x + 0.25, -0.3), Vector2(x, 0.3)]), LIFT)
		"mark_hatch":
			# outline and slanting bars of a wedge that widens towards the driver
			var tip := Vector2(0.0, -6.0)
			for s: float in [-1.0, 1.0]:
				_fill(g, PackedVector2Array([tip, Vector2(s * 1.2, 6.0), Vector2(s * 1.08, 6.0)]), LIFT)
			for i: int in 7:
				var z := -2.6 + i * 1.3
				var half := 1.2 * (z + 6.0) / 12.0 - 0.06
				_fill(g, PackedVector2Array([Vector2(-half, z + 0.7), Vector2(half, z - 0.3), Vector2(half, z + 0.1),
						Vector2(-half, z + 1.1)]), LIFT)
		"island":
			var ring := PackedVector2Array([Vector2(-1.2, 3.5), Vector2(-0.18, -3.5), Vector2(0.18, -3.5), Vector2(1.2, 3.5)])
			var top := 0.13
			for i: int in ring.size():
				var a := ring[i]
				var b := ring[(i + 1) % ring.size()]
				var out := Vector3(b.y - a.y, 0.0, a.x - b.x).normalized()
				if out.dot(Vector3((a.x + b.x) * 0.5, 0.0, (a.y + b.y) * 0.5)) < 0.0:
					out = -out
				var low_a := Vector3(a.x, -0.05, a.y)
				var low_b := Vector3(b.x, -0.05, b.y)
				var high_a := Vector3(a.x, top, a.y)
				var high_b := Vector3(b.x, top, b.y)
				if (low_b - low_a).cross(high_a - low_a).dot(out) < 0.0:
					g.quad(low_a, low_b, high_b, high_a, Color.WHITE, [], out)
				else:
					g.quad(low_b, low_a, high_a, high_b, Color.WHITE, [], out)
			g.commit(result, _flat("island_kerb", Color(0.45, 0.45, 0.43), 0.85))
			_fill(g, ring, top)
			g.commit(result, _flat("island_top", Color(0.24, 0.23, 0.215), 0.9))
			return result
	g.commit(result, paint)
	return result
