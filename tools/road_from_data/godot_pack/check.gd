extends SceneTree
## Ray casts and visibility counts on the packed track, called by check_track.py.
##   godot --headless --path . --script res://tools/road_from_data/godot_pack/check.gd -- <track id> <out.json>

const LANES: Array = [-5.1, -2.7, 0.0, 2.7, 5.1]
const FOV_DEG: float = 70.0
const ASPECT: float = 19.5 / 9.0
const SHADOW_M: float = 55.0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	var track: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/tracks/%s.json" % args[0]))
	var line := PackedVector3Array()
	for p: Array in track["centerline"]:
		line.append(Vector3(p[0], p[1], p[2]))
	var world: Node3D = (load(track["model"]) as PackedScene).instantiate()
	root.add_child(world)
	for i: int in 3:
		await physics_frame
	var space: PhysicsDirectSpaceState3D = root.world_3d.direct_space_state
	var report: Dictionary = {"misses": [], "steps": [], "blocked": [], "holes": [], "max_step_m": 0.0, "rays": 0}
	# every metre along five lanes: road there, no step, free height, walls on both sides
	# per lane: the last hit point and the gradient that led to it
	var previous: Array = []
	var grade: Array = []
	previous.resize(LANES.size())
	grade.resize(LANES.size())
	for i: int in line.size() - 1:
		var from_dir: Vector3 = (line[i + 1] - line[maxi(i - 1, 0)]).normalized()
		var to_dir: Vector3 = (line[mini(i + 2, line.size() - 1)] - line[i]).normalized()
		for part: int in 5:
			# the heading turns smoothly, so that a lane never jumps back at a bend
			var right: Vector3 = from_dir.slerp(to_dir, part / 5.0).cross(Vector3.UP).normalized()
			var here: Vector3 = line[i].lerp(line[i + 1], part / 5.0)
			var s: float = i * 5.0 + part
			if s < 1.0:
				continue  # the very edge of the world, behind the end wall's face
			for k: int in LANES.size():
				var from: Vector3 = here + right * float(LANES[k])
				var query := PhysicsRayQueryParameters3D.create(from + Vector3.UP * 2.0, from + Vector3.DOWN * 2.0)
				var hit: Dictionary = space.intersect_ray(query)
				report["rays"] += 1
				if hit.is_empty():
					report["misses"].append([s, LANES[k]])
					previous[k] = null
					grade[k] = null
					continue
				var point: Vector3 = hit["position"]
				var y: float = point.y
				if previous[k] != null:
					var run: float = Vector2(point.x - (previous[k] as Vector3).x, point.z - (previous[k] as Vector3).z).length()
					if run > 0.2:
						var dy: float = y - (previous[k] as Vector3).y
						if grade[k] != null:
							var step: float = absf(dy - float(grade[k]) * run)
							report["max_step_m"] = maxf(report["max_step_m"], step)
							if step > 0.06:
								report["steps"].append([s, LANES[k], step])
						grade[k] = dy / run
						previous[k] = point
				else:
					previous[k] = point
				var up := PhysicsRayQueryParameters3D.create(Vector3(from.x, y + 0.15, from.z), Vector3(from.x, y + 4.5, from.z))
				if not space.intersect_ray(up).is_empty():
					report["blocked"].append([s, LANES[k]])
			for side: float in [-1.0, 1.0]:
				var eye: Vector3 = here + Vector3.UP * 0.6
				var ray := PhysicsRayQueryParameters3D.create(eye, eye + right * side * 9.5)  # an extra lane is 3.5 m wide
				var wall: Dictionary = space.intersect_ray(ray)
				if wall.is_empty():
					report["holes"].append([s, side])
				elif (wall["position"] as Vector3 - eye).length() < 5.45:
					report["blocked"].append([s, side * (wall["position"] as Vector3 - eye).length(),
							str((wall["collider"] as Node).name)])
	for level: int in [2, 0]:
		var seen: Dictionary = await _visible(world, line, level)
		for key: String in seen:
			report[key + ("" if level == 2 else "_low")] = seen[key]
	for key: String in ["misses", "steps", "blocked", "holes"]:
		var list: Array = report[key]
		report[key + "_count"] = list.size()
		report[key] = list.slice(0, 12)
	FileAccess.open(args[1], FileAccess.WRITE).store_string(JSON.stringify(report, " "))
	quit(0)


func _triangles(mesh: Mesh) -> int:
	var total: int = 0
	var array_mesh := mesh as ArrayMesh
	for s: int in mesh.get_surface_count():
		if array_mesh != null:
			var indices: int = array_mesh.surface_get_array_index_len(s)
			total += (indices if indices > 0 else array_mesh.surface_get_array_len(s)) / 3
		else:
			total += (mesh.surface_get_arrays(s)[Mesh.ARRAY_INDEX] as PackedInt32Array).size() / 3
	return total


func _in_view(box: AABB, planes: Array) -> bool:
	for plane: Plane in planes:
		var inside: bool = false
		for i: int in 8:
			if not plane.is_point_over(box.get_endpoint(i)):
				inside = true
				break
		if not inside:
			return false
	return true


## Triangles, draw calls and instances a driver sees every 100 m, by visibility range and view cone.
func _visible(world: Node3D, line: PackedVector3Array, level: int) -> Dictionary:
	for child: Node in world.get_children():
		if child.name.begins_with("Chunk"):
			child.free()
	world.set("_live", {})
	world.set("level", level)
	var load_m: float = world.get("LEVELS")[level]["load"]
	await process_frame
	await process_frame
	world.call("show_around", Vector3.ZERO, 1e9)
	# the kit draws all instances through one manager; it is asked for each sample position
	var manager: Node = null
	for i: int in 4:
		await process_frame
		manager = get_first_node_in_group("kit_manager")
	manager.set("forced", level)
	manager.set("level", level)
	manager.set_process(false)
	var items: Array = []
	var cache: Dictionary = {}
	var per_chunk: Array = []
	for chunk: Node in world.get_children():
		if not chunk.name.begins_with("Chunk"):
			continue
		var total: Dictionary = {"chunk": str(chunk.name), "triangles": 0, "instances": 0, "bytes": 0}
		for node: Node in chunk.get_children():
			var instance := node as GeometryInstance3D
			if not (node is MeshInstance3D or node is MultiMeshInstance3D):
				continue
			var mesh: Mesh
			var count: int = 1
			var box: AABB
			if instance is MultiMeshInstance3D:
				var multi: MultiMesh = (instance as MultiMeshInstance3D).multimesh
				mesh = multi.mesh
				count = multi.instance_count
				box = instance.global_transform * multi.get_aabb()
			else:
				mesh = (instance as MeshInstance3D).mesh
				box = instance.global_transform * (instance.get_aabb() if instance.custom_aabb.size == Vector3.ZERO
						else instance.custom_aabb)
			if not cache.has(mesh):
				cache[mesh] = _triangles(mesh)
				# own meshes: about 32 bytes a vertex and 4 an index
				if instance is MeshInstance3D:
					for s: int in mesh.get_surface_count():
						total["bytes"] += (mesh as ArrayMesh).surface_get_array_len(s) * 32 \
								+ (mesh as ArrayMesh).surface_get_array_index_len(s) * 4
			if instance is MultiMeshInstance3D:
				total["bytes"] += count * 64
			var triangles: int = cache[mesh] * count
			if instance.visibility_range_begin == 0.0:
				total["triangles"] += triangles
				if instance is MultiMeshInstance3D:
					total["instances"] += count
			items.append([box, instance.visibility_range_begin, instance.visibility_range_end, triangles,
					mesh.get_surface_count(), instance.name.get_slice("_", 0) if instance is MeshInstance3D else "plants",
					instance.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, chunk,
					instance.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY])
		per_chunk.append(total)
	# the horizon is always there
	var horizon: Array = []
	for holder: Node in world.get_children():
		if not holder.name.begins_with("Horizon"):
			continue
		for node: Node in holder.get_children():
			var mi := node as MeshInstance3D
			horizon.append([mi.global_transform * mi.mesh.get_aabb(), _triangles(mi.mesh)])
	var camera := Camera3D.new()
	camera.fov = FOV_DEG
	camera.far = 2500.0
	root.add_child(camera)
	var samples: Array = []
	var worst: Dictionary = {"triangles": 0}
	for i: int in range(0, line.size() - 10, 20):
		var eye: Vector3 = line[i] + Vector3.UP * 2.2
		var ahead: Vector3 = (line[i + 8] - line[i]).normalized()
		camera.look_at_from_position(eye - ahead * 5.0, eye + ahead * 20.0)
		var planes: Array = []
		var tan_v: float = tan(deg_to_rad(FOV_DEG * 0.5))
		var basis: Basis = camera.global_basis
		var origin: Vector3 = camera.global_position
		for n: Vector3 in [Vector3(1, 0, tan_v * ASPECT), Vector3(-1, 0, tan_v * ASPECT),
				Vector3(0, 1, tan_v), Vector3(0, -1, tan_v), Vector3(0, 0, 1)]:
			planes.append(Plane((basis * n).normalized(), origin))
		var sum: Dictionary = {"s": i * 5, "triangles": 0, "draws": 0, "shadow": 0, "by": {}}
		for item: Array in items:
			var box: AABB = item[0]
			var distance: float = origin.distance_to(box.get_center())
			if distance < item[1] or (item[2] > 0.0 and distance >= item[2]):
				continue
			if (world.call("_distance", int(str(item[7].name).trim_prefix("Chunk")), origin) as float) > load_m:
				continue
			# casters around the car are drawn into the shadow map, in view or not
			if level > 0 and item[6] and distance < SHADOW_M + box.size.length() * 0.5:
				sum["shadow"] += item[3]
			if item[8] or not _in_view(box, planes):
				continue
			sum["triangles"] += item[3]
			sum["draws"] += item[4]
			sum["by"][item[5]] = int(sum["by"].get(item[5], 0)) + item[3]
		for piece: Array in horizon:
			if _in_view(piece[0], planes):
				sum["triangles"] += piece[1]
				sum["draws"] += 1
				sum["by"]["horizon"] = int(sum["by"].get("horizon", 0)) + piece[1]
		manager.call("refresh", origin, -camera.global_basis.z)
		for node: Node in manager.get_children():
			var drawn := node as MultiMeshInstance3D
			var count: int = drawn.multimesh.instance_count
			if not drawn.visible or count == 0:
				continue
			var mesh: Mesh = drawn.multimesh.mesh
			if not cache.has(mesh):
				cache[mesh] = _triangles(mesh)
			var triangles: int = cache[mesh] * count
			if level > 0 and drawn.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF:
				sum["shadow"] += triangles
			if drawn.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY:
				sum["triangles"] += triangles
				sum["draws"] += mesh.get_surface_count()
				sum["by"]["plants"] = int(sum["by"].get("plants", 0)) + triangles
		samples.append(sum)
		if sum["triangles"] > worst["triangles"]:
			worst = sum
	camera.free()
	var triangles: Array = samples.map(func(e: Dictionary) -> int: return e["triangles"])
	triangles.sort()
	var draws: Array = samples.map(func(e: Dictionary) -> int: return e["draws"])
	draws.sort()
	var shadows: Array = samples.map(func(e: Dictionary) -> int: return e["shadow"])
	shadows.sort()
	# memory of the chunks that are loaded together, without the kit's shared meshes and textures
	var most: float = 0.0
	for i: int in per_chunk.size():
		var held: float = 0.0
		var around: Vector3 = (world.get("_chunks")[i]["origin"] as Vector3)
		for k: int in per_chunk.size():
			if (world.call("_distance", k, around) as float) < load_m + 150.0:
				held += per_chunk[k]["bytes"]
		most = maxf(most, held)
	return {"shadow_p95": shadows[shadows.size() * 95 / 100], "loaded_mb_max": snappedf(most / 1e6, 0.1), "visible_median": triangles[triangles.size() / 2], "visible_p95": triangles[triangles.size() * 95 / 100],
			"visible_worst": worst, "draws_median": draws[draws.size() / 2], "draws_worst": draws[-1],
			"chunk_triangles_max": per_chunk.reduce(func(a: int, c: Dictionary) -> int: return maxi(a, c["triangles"]), 0),
			"chunk_instances_max": per_chunk.reduce(func(a: int, c: Dictionary) -> int: return maxi(a, c["instances"]), 0)}
