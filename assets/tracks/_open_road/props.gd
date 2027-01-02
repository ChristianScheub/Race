extends RefCounted
## Street furniture of the kit. L1: simple shapes.

const Geo := preload("geo.gd")

## Where the light sits, relative to a lamp's foot (heading -Z = towards the road).
const LAMP_HEAD := Vector3(0.0, 7.9, -1.3)


static func variants(_kind: String) -> int:
	return 1


static func lod_ranges(_kind: String) -> Array:
	return [[0.0, 0.0]]


## Footprint (x, z) of the soft contact shadow, zero = none.
static func contact_size(kind: String) -> Vector2:
	match kind:
		"car_parked":
			return Vector2(2.4, 5.0)
		"bin":
			return Vector2(1.1, 1.1)
		"bush":
			return Vector2(2.8, 2.8)
		"tree_broad":
			return Vector2(5.0, 5.0)
		"tree_conifer":
			return Vector2(4.0, 4.0)
		"hedge":
			return Vector2(1.6, 2.4)
	return Vector2.ZERO


static func contact_mesh() -> Mesh:
	var plane := PlaneMesh.new()
	plane.size = Vector2.ONE
	var shader := Shader.new()
	shader.code = """shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_back, shadows_disabled, fog_disabled;
void fragment() {
	vec2 d = abs(UV - 0.5) * 2.0;
	float r = length(max(d - 0.35, 0.0)) / 0.65;
	ALBEDO = vec3(0.0);
	ALPHA = 0.55 * (1.0 - smoothstep(0.0, 1.0, r));
}"""
	var m := ShaderMaterial.new()
	m.shader = shader
	m.render_priority = -1
	plane.material = m
	return plane


static func town_label(text: String, at: Transform3D) -> Label3D:
	var label := Label3D.new()
	label.text = text
	label.font_size = 96
	label.pixel_size = 0.0028
	label.modulate = Color(0.02, 0.02, 0.02)
	label.outline_size = 0
	label.transform = at * Transform3D(Basis.IDENTITY, Vector3(0.0, 1.75, 0.04))
	label.visibility_range_end = 80.0
	return label


static func mesh(kind: String, _lod: int, _variant: int) -> Mesh:
	var g := Geo.new()
	var steel := Color(0.25, 0.26, 0.27)
	match kind:
		"lamp":
			g.tube(Vector3.ZERO, Vector3(0, 8, 0), 0.09, 0.06, 6, steel)
			g.box(Vector3(0, 8, -0.7), Vector3(0.1, 0.1, 1.4), steel)
			g.box(Vector3(0, 7.95, -1.3), Vector3(0.28, 0.12, 0.55), steel)
		"traffic_light":
			g.tube(Vector3.ZERO, Vector3(0, 5.4, 0), 0.1, 0.08, 6, steel)
			g.box(Vector3(-1.75, 5.4, 0), Vector3(3.5, 0.1, 0.1), steel)
			for x: float in [0.0, -3.4]:
				g.box(Vector3(x, 3.4 if x == 0.0 else 5.4, 0.12), Vector3(0.3, 0.9, 0.24), Color(0.02, 0.02, 0.02))
		"sign_round", "sign_triangle", "sign_rect", "sign_town":
			g.tube(Vector3.ZERO, Vector3(0, 2.0, 0), 0.04, 0.04, 6, steel)
			var size := Vector3(0.65, 0.65, 0.04) if kind != "sign_town" else Vector3(1.4, 0.9, 0.04)
			var colour := Color(0.7, 0.7, 0.7) if kind != "sign_town" else Color(0.75, 0.52, 0.02)
			g.box(Vector3(0, 2.2 if kind != "sign_town" else 1.75, 0), size, colour)
		"guard_rail":
			for z: float in [-1.0, 1.0]:
				g.box(Vector3(0, 0.35, z), Vector3(0.08, 0.7, 0.12), steel)
			g.box(Vector3(-0.08, 0.6, 0), Vector3(0.06, 0.3, 4.0), Color(0.35, 0.36, 0.37))
		"fence":
			var wood := Color(0.18, 0.12, 0.07)
			g.box(Vector3(0, 0.55, -1.0), Vector3(0.12, 1.1, 0.12), wood)
			for y: float in [0.55, 0.95]:
				g.box(Vector3(0, y, 0), Vector3(0.07, 0.1, 2.0), wood)
		"car_parked":
			g.box(Vector3(0, 0.62, 0), Vector3(1.8, 0.62, 4.4), Color.WHITE)
			g.box(Vector3(0, 1.15, 0.25), Vector3(1.65, 0.48, 2.3), Color(0.05, 0.06, 0.07))
		"bin":
			g.box(Vector3(0, 0.55, 0), Vector3(0.6, 1.1, 0.7), Color(0.04, 0.05, 0.05))
		"power_pole":
			g.tube(Vector3.ZERO, Vector3(0, 9, 0), 0.16, 0.11, 7, Color(0.09, 0.06, 0.04), 0.0, true)
			g.box(Vector3(0, 8.6, 0), Vector3(1.6, 0.1, 0.1), Color(0.09, 0.06, 0.04))
	var m := StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	m.roughness = 0.6
	return g.commit(ArrayMesh.new(), m)
