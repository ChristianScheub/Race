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


## Road paint, worn like the lines of the road shader: the asphalt shows through where tyres ran.
static func _paint() -> ShaderMaterial:
	if not _materials.has("paint"):
		var shader := Shader.new()
		shader.code = """shader_type spatial;
render_mode depth_draw_never;
uniform sampler2D wear_map : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float wetness = 0.0;
#include "res://assets/tracks/_open_road/shaders/tiled.gdshaderinc"
varying vec3 world;
void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}
void fragment() {
	vec4 fine = texture(wear_map, tiled(world.xz, 1.3));
	vec4 wide = texture(wear_map, tiled(world.xz, 7.0) + 0.4);
	float worn = smoothstep(0.08, 0.5, fine.a * 0.5 + fine.g * 0.28 + wide.g * 0.3);
	ALBEDO = vec3(0.52, 0.52, 0.49) * (0.75 + 0.25 * fine.b) * (0.85 + 0.3 * wide.b) * mix(1.0, 0.7, wetness);
	ALPHA = mix(0.5, 0.96, worn);
	ROUGHNESS = mix(0.68, 0.22, wetness);
}"""
		var m := ShaderMaterial.new()
		m.shader = shader
		m.set_shader_parameter("wear_map", load("res://assets/tracks/_open_road/tex/wear.png"))
		_materials["paint"] = m
	return _materials["paint"]


static func set_preset(night: bool) -> void:
	if _materials.has("paint"):
		(_materials["paint"] as ShaderMaterial).set_shader_parameter("wetness", 1.0 if night else 0.0)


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


## German direction arrow, 7.5 m long so that it reads from the car: broad shaft, long heads, the
## turning branch in a smooth curve.
static func _arrow(g: Geo, variant: int) -> void:
	var straight := variant in [0, 3, 4]
	var turns: Array = {0: [], 1: [-1.0], 2: [1.0], 3: [1.0], 4: [-1.0]}[variant]
	var half := 0.17
	var fork := 1.4 if straight else 0.4
	if straight:
		_fill(g, _box2d(-half, -1.4, half, 3.75), LIFT)
		_fill(g, PackedVector2Array([Vector2(-0.52, -1.4), Vector2(0.0, -3.75), Vector2(0.52, -1.4)]), LIFT)
	else:
		_fill(g, _box2d(-half, fork, half, 3.75), LIFT)
	for side: float in turns:
		# a quadratic curve from the shaft out to the side
		var p0 := Vector2(0.0, fork)
		var p1 := Vector2(0.0, fork - 1.25)
		var p2 := Vector2(0.72 * side, fork - 1.85)
		var left := PackedVector2Array()
		var right := PackedVector2Array()
		for i: int in 11:
			var t := i / 10.0
			var at := p0.lerp(p1, t).lerp(p1.lerp(p2, t), t)
			var along := (p1 - p0).lerp(p2 - p1, t).normalized()
			var across := Vector2(-along.y, along.x) * half
			left.append(at + across)
			right.append(at - across)
		for i: int in 10:
			_fill(g, PackedVector2Array([left[i], left[i + 1], right[i + 1], right[i]]), LIFT + 0.001)
		var ahead := (p2 - p1).normalized()
		var wide := Vector2(-ahead.y, ahead.x) * 0.62
		_fill(g, PackedVector2Array([p2 + wide, p2 + ahead * 1.35, p2 - wide]), LIFT + 0.001)


static func mesh(kind: String, variant: int) -> Mesh:
	var result := ArrayMesh.new()
	var g := Geo.new()
	var paint := _paint()
	match kind:
		"mark_arrow":
			_arrow(g, variant)
		"mark_stop":
			_fill(g, _box2d(-1.75, -0.3, 1.75, 0.3), LIFT)
		"mark_yield":
			for i: int in 4:
				var x := -1.31 + i * 0.875
				_fill(g, PackedVector2Array([Vector2(x - 0.3, -0.4), Vector2(x + 0.3, -0.4), Vector2(x, 0.4)]), LIFT)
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
			var top := 0.17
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
			g.commit(result, _flat("island_kerb", Color(0.62, 0.62, 0.59), 0.85))
			_fill(g, ring, top)
			g.commit(result, _flat("island_top", Color(0.24, 0.23, 0.215), 0.9))
			return result
	g.commit(result, paint)
	return result
