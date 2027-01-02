extends SceneTree
## Which surface slots lie beside the route at s, with their vertex colour and UV2: the first thing
## to check before blaming a shader or the generator.
## Usage: godot --headless --path . --script res://tools/road_from_data/look/probe.gd -- <s> [from] [to]
## from / to: metres right of the centre line (default 2 and 20; negative = left).


func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var s := float(args[0])
	var lo := float(args[1]) if args.size() > 1 else 2.0
	var hi := float(args[2]) if args.size() > 2 else 20.0
	var base: Node3D = (load("res://assets/tracks/b14_sulzbach/base.scn") as PackedScene).instantiate()
	var track: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/tracks/b14_sulzbach.json"))
	var line: Array = track["centerline"]
	var i := clampi(int(s / 5.0), 0, line.size() - 5)
	var here := Vector3(line[i][0], line[i][1], line[i][2])
	var ahead := (Vector3(line[i + 4][0], line[i + 4][1], line[i + 4][2]) - here).normalized()
	var right := ahead.cross(Vector3.UP).normalized()
	var found := {}
	for chunk: Dictionary in base.get_meta("chunks"):
		if (chunk["origin"] as Vector3).distance_to(here) > 400.0:
			continue
		var node: Node3D = (load(chunk["path"]) as PackedScene).instantiate()
		for child: Node in node.get_children():
			var mesh := (child as MeshInstance3D).mesh as ArrayMesh
			for k: int in mesh.get_surface_count():
				var arrays := mesh.surface_get_arrays(k)
				var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
				var colours: PackedColorArray = arrays[Mesh.ARRAY_COLOR]
				var uv2: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV2]
				for j: int in points.size():
					var p: Vector3 = points[j] + chunk["origin"] - here
					var x := p.dot(right)
					if absf(p.dot(ahead)) > 6.0 or x < lo or x > hi:
						continue
					var c := colours[j]
					found["%s %07.1f" % [mesh.surface_get_name(k), snappedf(x, 0.5) + 500.0]] = \
							"%-10s x=%5.1f y=%5.2f colour %.2f %.2f %.2f ao %.2f uv2 %.1f %.1f" % [
							mesh.surface_get_name(k), snappedf(x, 0.5), p.y, c.r, c.g, c.b, c.a, uv2[j].x, uv2[j].y]
		node.free()
	var keys := found.keys()
	keys.sort()
	for key: String in keys:
		print(found[key])
	quit()
