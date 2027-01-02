extends SceneTree
## A 220 m test road that follows the mesh contract of the look kit, rendered from the driver's
## view. Layout loosely after the B14 at Sulzbach: forest edge on the left, verge, path and fence on
## the right, then the first houses.
## Usage: godot --path . --rendering-method mobile --script tools/road_from_data/look/testscene.gd
##            -- <out dir> [preset] [view,view]

const Kit := preload("res://assets/tracks/_open_road/kit.gd")
const Geo := preload("res://assets/tracks/_open_road/geo.gd")

const SIZE := Vector2i(1600, 900)

var _surfaces: Dictionary = {}
var _items: Array = []
var _rng := RandomNumberGenerator.new()


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var out: String = args[0]
	var preset: String = args[1] if args.size() > 1 else "day"
	var wanted: PackedStringArray = (args[2] if args.size() > 2 else "driver,village").split(",")
	root.size = SIZE
	root.msaa_3d = Viewport.MSAA_4X
	RenderingServer.directional_shadow_atlas_set_size(4096, true)
	RenderingServer.directional_soft_shadow_filter_set_quality(RenderingServer.SHADOW_QUALITY_SOFT_MEDIUM)
	var world := Node3D.new()
	root.add_child(world)
	build(world)
	Kit.apply_lighting(world, preset)
	var camera := Camera3D.new()
	camera.keep_aspect = Camera3D.KEEP_WIDTH
	camera.far = 2000.0
	world.add_child(camera)
	camera.current = true
	var views := {
		# dashcam like the reference photos, right-hand lane
		"driver": [Vector3(1.9, 1.5, 0.0), Vector3(0.8, 1.35, -40.0), 80.0],
		# the game's chase camera
		"chase": [Vector3(1.75, 2.15, 4.0), Vector3(1.6, 1.0, -12.0), 68.0],
		"village": [Vector3(-3.0, 1.6, -118.0), Vector3(-9.4, 2.6, -150.0), 74.0],
		"close": [Vector3(-5.5, 1.7, -132.0), Vector3(-19.0, 2.4, -143.0), 66.0],
		"props": [Vector3(-2.5, 1.7, -128.0), Vector3(-13.0, 0.8, -137.0), 55.0],
		"plants": [Vector3(1.0, 1.7, -20.0), Vector3(-9.0, 2.6, -34.0), 66.0],
	}
	for name: String in wanted:
		var view: Array = views[name]
		camera.fov = view[2]
		camera.look_at_from_position(view[0], view[1])
		if preset == "night_rain":
			_headlights(camera)
		for i: int in 8:
			await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("%s/%s_%s.png" % [out, name, preset])
		var rid := root.get_viewport_rid()
		print("STAT %s %s visible_primitives %d draw_calls %d shadow_primitives %d video_mem_mb %.0f texture_mem_mb %.0f" % [
				name, preset,
				RenderingServer.viewport_get_render_info(rid, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME),
				RenderingServer.viewport_get_render_info(rid, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME),
				RenderingServer.viewport_get_render_info(rid, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_SHADOW, RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME),
				RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) / 1048576.0,
				RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TEXTURE_MEM_USED) / 1048576.0])
	quit()


## Stand-in for the player car's headlights, so that the night is judged as it will be driven.
func _headlights(camera: Camera3D) -> void:
	if camera.get_child_count() > 0:
		return
	for x: float in [-0.65, 0.65]:
		var light := SpotLight3D.new()
		light.light_color = Color(0.92, 0.95, 1.0)
		light.light_energy = 11.0
		light.spot_range = 60.0
		light.spot_angle = 38.0
		light.spot_attenuation = 0.8
		light.spot_angle_attenuation = 2.6
		light.light_specular = 0.2
		camera.add_child(light)
		light.position = Vector3(x, -0.7, -1.5)
		light.rotation_degrees = Vector3(-4.0, -signf(x) * 5.0, 0.0)


func _geo(slot: String) -> Geo:
	if not _surfaces.has(slot):
		_surfaces[slot] = Geo.new()
	return _surfaces[slot]


## Bends the straight layout: x offset of the road at distance d.
func _bend(d: float) -> float:
	return -pow(maxf(d - 55.0, 0.0), 2.0) * 0.0012


func _height(x: float, d: float) -> float:
	var rise := smoothstep(170.0, 380.0, d) * 22.0 * smoothstep(0.0, 60.0, absf(x + 20.0))
	return rise + smoothstep(10.0, 40.0, -x) * 2.5


func _at(x: float, d: float, y: float = 0.0) -> Vector3:
	return Vector3(x + _bend(d), y + _height(x, d), -d)


## A strip along the road between two offsets.
func _strip(slot: String, x0: float, x1: float, y0: float, y1: float, colour: Color,
		from: float = -20.0, to: float = 240.0, road_uv: bool = false, half_w: float = 3.5,
		line: float = 0.0) -> void:
	var g := _geo(slot)
	var step := 4.0
	var d := from
	while d < to:
		var e := minf(d + step, to)
		var pts := [_at(x0, d, y0), _at(x1, d, y1), _at(x1, e, y1), _at(x0, e, y0)]
		var uvs := [Vector2(x0, d), Vector2(x1, d), Vector2(x1, e), Vector2(x0, e)]
		var normal: Vector3 = (pts[1] - pts[0]).cross(pts[3] - pts[0]).normalized()
		if normal.y < 0.0:
			normal = -normal
		for i: int in [0, 2, 1, 0, 3, 2]:
			var uv: Vector2 = uvs[i]
			var c := colour
			if road_uv:
				uv.x -= (x0 + x1) * 0.5
			g.vertex(pts[i], normal, uv, c, Vector2(half_w, line) if road_uv else Vector2.ZERO)
		d = e


func _item(kind: String, x: float, d: float, yaw: float = 0.0, scale: float = 1.0,
		tint: Color = Color.WHITE, y: float = 0.0, text: String = "Sulzbach\nan der Murr") -> void:
	# turn along-the-road things with the bend
	var turn := rad_to_deg(atan(0.0024 * maxf(d - 55.0, 0.0)))
	_items.append({"kind": kind, "position": _at(x, d, y), "yaw": yaw + turn, "scale": scale,
			"tint": tint, "text": text})


func build(world: Node3D) -> void:
	_rng.seed = 7
	var asphalt := Color(0.09, 0.09, 0.088)
	var verge := Color(0.07, 0.11, 0.04)
	var path := Color(0.16, 0.13, 0.12)
	_strip("road", -3.6, 3.6, 0.0, 0.0, asphalt, -30.0, 300.0, true, 3.6, 0.0)
	# left: verge, then ground rising into the wood; in the village a pavement
	_strip("ground", -6.0, -3.6, 0.03, 0.0, verge, -30.0, 112.0)
	_strip("ground", -15.0, -6.0, 0.25, 0.03, verge, -30.0, 112.0)
	_strip("ground", -220.0, -15.0, 0.4, 0.25, verge, -30.0, 112.0)
	_strip("kerb", -3.75, -3.6, 0.13, 0.13, Color(0.28, 0.27, 0.25), 112.0, 240.0)
	_strip("pavement", -5.6, -3.75, 0.13, 0.13, path, 112.0, 240.0)
	_strip("ground", -220.0, -5.6, 0.1, 0.13, Color(0.09, 0.12, 0.05), 112.0, 300.0)
	# right: narrow verge, path, meadow
	_strip("ground", 3.6, 5.0, 0.0, 0.07, verge)
	_strip("sideroad", 5.0, 7.0, 0.08, 0.08, asphalt, -20.0, 240.0, true, 1.0, 2.0)
	_strip("ground", 7.0, 9.5, 0.07, 0.0, verge)
	for i: int in 16:
		_strip("ground", 9.5 + i * 16.0, 25.5 + i * 16.0, 0.0 if i == 0 else -0.2, -0.2, Color(0.08, 0.11, 0.043))
	# the hill behind the village
	for i: int in 36:
		for j: int in 12:
			var x0 := -200.0 + i * 16.0
			var d0 := 240.0 + j * 16.0
			var p := [_at(x0, d0), _at(x0 + 16.0, d0), _at(x0 + 16.0, d0 + 16.0), _at(x0, d0 + 16.0)]
			var n: Vector3 = (p[1] - p[0]).cross(p[3] - p[0]).normalized()
			if n.y < 0.0:
				n = -n
			for k: int in [0, 2, 1, 0, 3, 2]:
				_geo("ground").vertex(p[k], n, Vector2(p[k].x, -p[k].z), Color(0.06, 0.1, 0.035))

	_forest_edge()
	_right_side()
	_village()
	_far()

	var mesh := ArrayMesh.new()
	for slot: String in _surfaces:
		_surfaces[slot].commit(mesh, Kit.material(slot))
	var node := MeshInstance3D.new()
	node.mesh = mesh
	world.add_child(node)
	Kit.add_instances(world, _items)


func _forest_edge() -> void:
	var d := -12.0
	while d < 104.0:
		# front: bushes and herbs, behind them young trees, then the tall ones
		_item("bush", _rng.randf_range(-8.2, -6.8), d + _rng.randf_range(-1.0, 1.0), _rng.randf() * 360.0, _rng.randf_range(0.65, 1.25))
		_item("bush", _rng.randf_range(-10.5, -8.8), d + 1.6, _rng.randf() * 360.0, _rng.randf_range(1.1, 1.6))
		if int(d) % 6 < 3:
			_item("tree_broad", _rng.randf_range(-11.5, -9.5), d + _rng.randf_range(-1.5, 1.5), _rng.randf() * 360.0, _rng.randf_range(0.6, 0.85))
		_item("tree_broad", _rng.randf_range(-17.0, -12.5), d + 2.0, _rng.randf() * 360.0, _rng.randf_range(0.85, 1.35))
		_item("tree_broad", _rng.randf_range(-27.0, -20.0), d, _rng.randf() * 360.0, _rng.randf_range(1.0, 1.4))
		if _rng.randf() < 0.3:
			_item("tree_conifer", _rng.randf_range(-24.0, -15.0), d, _rng.randf() * 360.0, _rng.randf_range(0.8, 1.2))
		d += 3.4
	d = -14.0
	while d < 106.0:
		for k: int in 5:
			_item("grass", -4.1 - k * 0.75 + _rng.randf_range(-0.3, 0.3), d + _rng.randf_range(-0.5, 0.5),
					_rng.randf() * 360.0, _rng.randf_range(0.8, 1.15) * (0.55 if k == 0 else 1.0))
		d += 0.9
	_item("sign", 4.5, 16.0, 0.0, 1.0, Color.WHITE, 0.0, "warning--curve-left")
	_item("sign", -4.5, 62.0, 0.0, 1.0, Color.WHITE, 0.0, "regulatory--maximum-speed-limit-70")


func _right_side() -> void:
	var d := -12.0
	while d < 110.0:
		_item("fence", 7.6, d, 0.0)
		d += 2.0
	d = -10.0
	while d < 200.0:
		_item("grass", 4.2 + _rng.randf_range(-0.15, 0.15), d, _rng.randf() * 360.0, _rng.randf_range(0.5, 0.75))
		for k: int in 3:
			_item("grass", 8.2 + k * 1.1 + _rng.randf_range(-0.4, 0.4), d + _rng.randf_range(-0.6, 0.6), _rng.randf() * 360.0, _rng.randf_range(0.9, 1.4))
		d += 0.95
	d = -8.0
	while d < 150.0:
		if _rng.randf() < 0.75:
			_item("bush", _rng.randf_range(11.0, 16.0), d, _rng.randf() * 360.0, _rng.randf_range(0.7, 1.7))
		if _rng.randf() < 0.4:
			_item("tree_broad", _rng.randf_range(15.0, 30.0), d, _rng.randf() * 360.0, _rng.randf_range(0.6, 1.15))
		d += 4.0
	_item("lamp", 7.4, 40.0, 90.0)
	_item("lamp", 7.4, 80.0, 90.0)
	_item("sign_town", 4.4, 100.0, 0.0)
	_item("sign_way", 4.4, 48.0, 0.0, 1.0, Color.WHITE, 0.0, "left|Backnang 6\nright|Sulzbach")


func _village() -> void:
	var plasters := [Color(0.72, 0.68, 0.58), Color(0.35, 0.45, 0.55), Color(0.78, 0.77, 0.73),
			Color(0.62, 0.42, 0.24), Color(0.7, 0.55, 0.45), Color(0.55, 0.57, 0.52)]
	var roofs := [Color(0.2, 0.075, 0.048), Color(0.09, 0.085, 0.085), Color(0.16, 0.09, 0.062)]
	var list := [[-11.0, 128.0, 8.0, 10.0, 5.4], [-12.5, 145.0, 9.0, 11.0, 5.6], [-11.5, 163.0, 7.5, 9.0, 5.2],
			[-12.0, 182.0, 9.0, 12.0, 6.0], [-11.0, 203.0, 8.0, 10.0, 5.4], [14.0, 172.0, 10.0, 9.0, 5.2],
			[-12.0, 224.0, 8.0, 10.0, 5.4], [13.0, 205.0, 9.0, 11.0, 5.6]]
	for i: int in list.size():
		var h: Array = list[i]
		_house(h[0], h[1], h[2], h[3], h[4], plasters[i % plasters.size()], roofs[i % roofs.size()], fposmod(i * 0.37, 1.0))
	var d := 118.0
	while d < 136.0:
		_item("hedge", -6.1, d, 0.0, 1.0)
		d += 2.0
	d = 139.0
	while d < 160.0:
		_item("fence", -6.1, d, 0.0)
		d += 2.0
	for at: float in [118.0, 150.0, 185.0, 215.0]:
		_item("lamp", -4.6, at, -90.0)
	for at: float in [134.0, 168.0, 200.0]:
		_item("lamp", 4.3, at, 90.0)
	_item("car_parked", -8.0, 136.0, 90.0, 1.0, Color(0.5, 0.52, 0.55))
	_item("car_parked", 2.0 - 4.0, 176.0, 180.0, 1.0, Color(0.35, 0.02, 0.02))
	_item("bin", -5.9, 137.5, 90.0)
	_item("bin", -5.9, 138.4, 95.0)
	_item("power_pole", 10.0, 125.0)
	_item("power_pole", 10.0, 165.0)
	_item("guard_rail", 4.4, 112.0)
	for k: int in 6:
		_item("guard_rail", 4.4, 116.0 + k * 4.0)
	_item("traffic_light", 4.3, 160.0, 0.0)
	for k: int in 14:
		_item("bush", _rng.randf_range(-7.4, -6.6), 150.0 + k * 5.0, _rng.randf() * 360.0, _rng.randf_range(0.4, 0.8))


## One house with its ridge along the road.
func _house(x: float, d: float, w: float, l: float, eaves: float, plaster: Color, roof: Color,
		seed_value: float) -> void:
	var base := _at(x, d)
	var uv2 := func(y: float) -> Vector2: return Vector2(seed_value, y)
	var quad := func(slot: String, pts: Array, uvs: Array, colour: Color) -> void:
		var g := _geo(slot)
		var n: Vector3 = (pts[1] - pts[0]).cross(pts[pts.size() - 1] - pts[0]).normalized()
		for i: int in range(1, pts.size() - 1):
			for k: int in [0, i + 1, i]:
				var c := colour
				c.a = clampf(0.7 + (pts[k].y - base.y) * 0.25, 0.0, 1.0) if pts[k].y - base.y < 1.5 else 1.0
				g.vertex(pts[k], n, uvs[k], c, uv2.call(pts[k].y - base.y))
	var ridge := eaves + w * 0.42
	var corner := func(sx: float, y: float, sz: float) -> Vector3:
		return base + Vector3(sx * w * 0.5, y, sz * l * 0.5)
	# walls: [outward side, is gable]
	for side: float in [1.0, -1.0]:
		var a: Vector3 = corner.call(side, 0.0, side)
		var b: Vector3 = corner.call(side, 0.0, -side)
		quad.call("plaster", [a, b, b + Vector3.UP * eaves, a + Vector3.UP * eaves],
				[Vector2(0, 0), Vector2(l, 0), Vector2(l, eaves), Vector2(0, eaves)], plaster)
		_openings(a, b, eaves, seed_value, side > 0.0)
		var c: Vector3 = corner.call(-side, 0.0, side)
		var e: Vector3 = corner.call(side, 0.0, side)
		quad.call("plaster", [c, e, e + Vector3.UP * eaves, corner.call(0.0, ridge, side), c + Vector3.UP * eaves],
				[Vector2(0, 0), Vector2(w, 0), Vector2(w, eaves), Vector2(w * 0.5, ridge), Vector2(0, eaves)], plaster)
		_openings(c, e, eaves, seed_value + 0.3, false)
		# roof slope with overhang
		var over := 0.45
		var low_a: Vector3 = corner.call(side * (1.0 + over * 2.0 / w), eaves - over * 0.75, side * (1.0 + over * 2.0 / l))
		var low_b: Vector3 = corner.call(side * (1.0 + over * 2.0 / w), eaves - over * 0.75, -side * (1.0 + over * 2.0 / l))
		var top_b: Vector3 = corner.call(0.0, ridge + 0.06, -side * (1.0 + over * 2.0 / l))
		var top_a: Vector3 = corner.call(0.0, ridge + 0.06, side * (1.0 + over * 2.0 / l))
		var slope := low_a.distance_to(top_a)
		var length := low_a.distance_to(low_b)
		quad.call("roof_tile", [low_a, low_b, top_b, top_a],
				[Vector2(0, 0), Vector2(length, 0), Vector2(length, slope), Vector2(0, slope)], roof)
		_geo("timber").quad(low_b, low_a, low_a + Vector3.DOWN * 0.16, low_b + Vector3.DOWN * 0.16, Color(0.12, 0.08, 0.05))
		_geo("metal").tube(low_a + Vector3.DOWN * 0.08, low_b + Vector3.DOWN * 0.08, 0.07, 0.07, 6, Color(0.18, 0.19, 0.2))
		_geo("metal").tube(corner.call(side * 1.03, 0.0, side * 0.96), corner.call(side * 1.03, eaves - 0.2, side * 0.96), 0.045, 0.045, 5, Color(0.18, 0.19, 0.2))
	# chimney and plinth
	_geo("brick").box(base + Vector3(0.6, ridge - 0.1, l * 0.18), Vector3(0.55, 1.2, 0.55), Color(0.28, 0.13, 0.09))
	_geo("concrete").box(base + Vector3(0, 0.22, 0), Vector3(w + 0.08, 0.56, l + 0.08), Color(0.17, 0.16, 0.15))


## Windows (and a door) on the wall from a to b, as frames standing proud of recessed glass.
func _openings(a: Vector3, b: Vector3, eaves: float, seed_value: float, door: bool) -> void:
	var along := (b - a).normalized()
	var out := along.cross(Vector3.UP).normalized()
	var length := a.distance_to(b)
	var count := int(length / 2.6)
	var white := Color(0.75, 0.75, 0.72)
	for floor_index: int in int(eaves / 2.6):
		for i: int in count:
			var at := a + along * (length * (i + 0.5) / count) + Vector3.UP * (floor_index * 2.7 + 1.05)
			var w := 1.05
			var h := 1.3
			if door and floor_index == 0 and i == 1:
				_slab("door", at + Vector3.UP * (-0.55), along, out, 1.0, 2.1, 0.04, Color(0.16, 0.08, 0.04))
				_slab("concrete", at + Vector3.UP * (1.65) + out * 0.25, along, out, 1.6, 0.1, 0.55, Color(0.3, 0.3, 0.3))
				continue
			var lo := at - along * w * 0.5
			var pane := _geo("glass")
			var c := Color(w / 4.0, h / 4.0, 0.0, 1.0)
			var pts := [lo, lo + along * w, lo + along * w + Vector3.UP * h, lo + Vector3.UP * h]
			var uvs := [Vector2(0, 0), Vector2(w, 0), Vector2(w, h), Vector2(0, h)]
			for k: int in [0, 2, 1, 0, 3, 2]:
				pane.vertex(pts[k] + out * 0.015, out, uvs[k], c, Vector2(seed_value, 0.0))
			# casing: four bars and a stone sill
			_slab("frame", at + Vector3.UP * (h + 0.0), along, out, w + 0.14, 0.07, 0.09, white)
			_slab("frame", at + Vector3.UP * -0.07, along, out, w + 0.14, 0.07, 0.09, white)
			for s: float in [-1.0, 1.0]:
				_slab("frame", at + along * s * (w * 0.5 + 0.035), along, out, 0.07, h, 0.09, white)
			_slab("concrete", at + Vector3.UP * -0.14, along, out, w + 0.3, 0.07, 0.18, Color(0.4, 0.39, 0.36))
			if fposmod(seed_value * 7.0, 1.0) > 0.55:
				var green := Color(0.04, 0.08, 0.05) if seed_value > 0.5 else Color(0.12, 0.05, 0.03)
				for s: float in [-1.0, 1.0]:
					_slab("timber", at + along * s * (w * 0.5 + 0.36), along, out, 0.52, h + 0.06, 0.05, green)


## A box standing on a wall: width along it, height upwards from `at`, depth outwards.
func _slab(slot: String, at: Vector3, along: Vector3, out: Vector3, width: float, height: float,
		depth: float, colour: Color) -> void:
	_geo(slot).box(at + Vector3.UP * height * 0.5 + out * depth * 0.5, Vector3(width, height, depth),
			colour, Basis(along, Vector3.UP, along.cross(Vector3.UP)))


## Houses and woods on the slope behind, as the eye sees them from far away.
func _far() -> void:
	for i: int in 26:
		var x := _rng.randf_range(-70.0, 50.0)
		var d := _rng.randf_range(255.0, 370.0)
		_house(x, d, 8.0, 10.0, 5.2, [Color(0.75, 0.73, 0.68), Color(0.65, 0.6, 0.5)][i % 2],
				[Color(0.24, 0.07, 0.04), Color(0.1, 0.09, 0.09)][i % 2], fposmod(i * 0.29, 1.0))
	for i: int in 900:
		var x := _rng.randf_range(-200.0, 180.0)
		var d := _rng.randf_range(235.0, 425.0)
		if d > 340.0 or absf(x + 10.0) > 75.0 or _rng.randf() < 0.18:
			_item("tree_broad" if _rng.randf() < 0.8 else "tree_conifer", x, d, _rng.randf() * 360.0, _rng.randf_range(0.7, 1.3))
