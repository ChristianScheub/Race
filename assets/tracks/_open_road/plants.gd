extends RefCounted
## Plants of the kit. L1: simple shapes, replaced by scanned-leaf models in L2.

const Geo := preload("geo.gd")


static func handles(kind: String) -> bool:
	return kind in ["tree_broad", "tree_conifer", "bush", "hedge", "grass"]


static func variants(_kind: String) -> int:
	return 1


static func lod_ranges(kind: String) -> Array:
	return [[0.0, 120.0]] if kind == "grass" else [[0.0, 0.0]]


static func mesh(kind: String, _lod: int, _variant: int) -> Mesh:
	var g := Geo.new()
	var green := Color(0.06, 0.10, 0.03)
	match kind:
		"tree_broad":
			g.tube(Vector3.ZERO, Vector3(0, 5, 0), 0.25, 0.15, 6, Color(0.1, 0.07, 0.05))
			g.box(Vector3(0, 8, 0), Vector3(6, 7, 6), green)
		"tree_conifer":
			g.tube(Vector3(0, 1, 0), Vector3(0, 14, 0), 2.5, 0.05, 8, green.darkened(0.3))
		"bush":
			g.box(Vector3(0, 1, 0), Vector3(2.2, 2, 2.2), green)
		"hedge":
			g.box(Vector3(0, 0.7, 0), Vector3(0.8, 1.4, 2.0), green)
		"grass":
			g.box(Vector3(0, 0.08, 0), Vector3(1.0, 0.16, 1.0), green.lightened(0.15))
	var m := StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	m.roughness = 0.9
	return g.commit(ArrayMesh.new(), m)
