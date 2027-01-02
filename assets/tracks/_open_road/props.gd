extends RefCounted
## Street furniture of the kit, built by rule: unbranded cars, signs, lamps, traffic lights, guard
## rails, garden fences and walls, bins and wooden poles. See kit.gd for the conventions of position and yaw.

const Geo := preload("geo.gd")
const Surfaces := preload("surfaces.gd")
const Models := preload("res://src/core/models.gd")
const Station := preload("station.gd")
const Marks := preload("marks.gd")
const MARKS: Array[String] = ["mark_arrow", "mark_stop", "mark_yield", "mark_hatch", "island"]
const DIR := "res://assets/tracks/_open_road/"

## Where the light sits, relative to a lamp's foot (heading -Z = towards the road).
const LAMP_HEAD := Vector3(0.0, 7.86, -1.35)

static var _materials: Dictionary = {}
static var _faces: Dictionary = {}

## Kinds whose picture is chosen by the sign value in the instance's text. The old names by shape
## stay valid.
const VALUE_SIGNS: Array[String] = ["sign", "sign_round", "sign_triangle", "sign_rect"]
## Kinds lettered with the instance's text (place names from open data): face in the atlas, plate
## width and height of its centre.
const PLATES: Dictionary = {"sign_town": ["town", 1.5, 1.85], "sign_town_end": ["town-end", 1.5, 1.85],
		"sign_way": ["way", 1.7, 1.9], "sign_way_plate": ["way", 1.7, 1.9]}
const WAY_DIRECTIONS: Array[String] = ["left", "right", "ahead"]
## Red and white curve boards: one chevron plate or a row of four, pointing the way the bend goes.
const CURVE_BOARDS: Array[String] = ["right", "left", "right-row", "left-row"]
## Height of one direction plate.
const WAY_STEP := 0.52


## Most plates on one post, the highest top edge of such a post and the lowest free edge, in metres.
const STACK := 3
const TOP_EDGE := 3.7
const LOW_EDGE := 1.2
## Height of the centre of the lowest plate in the sign mesh.
const PLATE_AT := 2.25


## Edge length of the square a sign of this cell is drawn into.
static func size_of(cell: int) -> float:
	var value: String = faces().find_key(float(cell))
	if value.begins_with("warning--") or value.ends_with("yield"):
		return 0.95
	if value.begins_with("information--") or value.ends_with("priority-road") or value.ends_with("zone"):
		return 0.66
	return 0.75


## Turns one sign instance into one per plate. item.text has one value per line, top to bottom. The
## lowest plate stands on the post, the others continue it upwards; a tall stack starts lower, so that
## its top stays at a usual height. Values without a picture are left out; nothing left = no sign.
static func plates_of(item: Dictionary) -> Array:
	if item["kind"] == "sign_way":
		return _way_plates_of(item)
	var cells: Array[int] = []
	for line: String in str(item.get("text", "")).split("\n", false):
		var cell := face_of(line.strip_edges())
		if cell >= 0 and cells.size() < STACK:
			cells.append(cell)
	if cells.is_empty():
		return []
	cells.reverse()  # from the lowest up
	# centre of each plate above the centre of the lowest
	var lifts: Array[float] = [0.0]
	for i: int in range(1, cells.size()):
		lifts.append(lifts[i - 1] + (size_of(cells[i - 1]) + size_of(cells[i])) * 0.5 + 0.03)
	var top: float = PLATE_AT + lifts[-1] + size_of(cells[-1]) * 0.5
	var bottom := PLATE_AT - size_of(cells[0]) * 0.5
	var sink := clampf(top - TOP_EDGE, 0.0, maxf(bottom - LOW_EDGE, 0.0)) if cells.size() > 1 else 0.0
	var result: Array = []
	for i: int in cells.size():
		var copy := item.duplicate()
		copy["kind"] = "sign" if i == 0 else "sign_plate"
		copy["variant"] = cells[i]
		copy["position"] = (item["position"] as Vector3) + Vector3.UP * (lifts[i] - sink) * float(item.get("scale", 1.0))
		result.append(copy)
	return result


## One plate per "direction|name" line, the last line lowest; lines without a direction are left out.
static func _way_plates_of(item: Dictionary) -> Array:
	var found: Array = []
	for line: String in str(item.get("text", "")).split("\n", false):
		var parts := line.split("|")
		if parts.size() == 2 and parts[0].strip_edges() in WAY_DIRECTIONS and not parts[1].strip_edges().is_empty() \
				and found.size() < STACK:
			found.append([WAY_DIRECTIONS.find(parts[0].strip_edges()), parts[1].strip_edges()])
	found.reverse()
	var result: Array = []
	for i: int in found.size():
		var copy := item.duplicate()
		copy["kind"] = "sign_way" if i == 0 else "sign_way_plate"
		copy["variant"] = found[i][0]
		copy["text"] = found[i][1]
		copy["position"] = (item["position"] as Vector3) + Vector3.UP * WAY_STEP * i * float(item.get("scale", 1.0))
		result.append(copy)
	return result


## value -> cell of the sign atlas.
static func faces() -> Dictionary:
	if _faces.is_empty():
		var parsed: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(DIR + "tex/signs.json"))
		_faces = parsed["faces"]
	return _faces


## Cell of a sign value such as "regulatory--maximum-speed-limit-50--g1", -1 if there is no picture.
static func face_of(value: String) -> int:
	var cut := value.rfind("--g")
	return int(faces().get(value.substr(0, cut) if cut > 0 else value, -1))


static func variants(kind: String) -> int:
	if kind in VALUE_SIGNS or kind == "sign_plate":
		return faces().size()
	match kind:
		"petrol_station":
			return 4  # two colour schemes, without and with shop
		"curve_board":
			return CURVE_BOARDS.size()
		"mark_arrow":
			return 5
		"sign_way", "sign_way_plate":
			return WAY_DIRECTIONS.size()
		"bin":
			return 3
		"fence":
			return 3
	return 1


static func lod_ranges(kind: String) -> Array:
	if kind in MARKS:
		return [[0.0, 140.0]]
	match kind:
		"curve_board":
			return [[0.0, 220.0]]
		"petrol_station":
			return [[0.0, 90.0], [90.0, 500.0]]
		"car_parked":
			return [[0.0, 45.0], [45.0, 220.0]]
		"fence", "bin":
			return [[0.0, 110.0]]
		"delineator":
			return [[0.0, 130.0]]
		"guard_rail":
			return [[0.0, 160.0]]
		"sign", "sign_plate", "sign_round", "sign_triangle", "sign_rect", "sign_town", "sign_town_end", "sign_way", \
				"sign_way_plate":
			return [[0.0, 150.0]]
	return [[0.0, 300.0]]


## Footprint (x, z) of the soft contact shadow, zero = none.
static func contact_size(kind: String) -> Vector2:
	match kind:
		"car_parked":
			return Vector2(2.5, 5.0)
		"bin":
			return Vector2(1.1, 1.1)
		"bush":
			return Vector2(3.0, 3.0)
		"tree_broad":
			return Vector2(4.5, 4.5)
		"tree_conifer":
			return Vector2(5.5, 5.5)
		"hedge":
			return Vector2(1.7, 2.3)
	return Vector2.ZERO


static func contact_mesh() -> Mesh:
	var plane := PlaneMesh.new()
	plane.size = Vector2.ONE
	var shader := Shader.new()
	shader.code = """shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_back, shadows_disabled, fog_disabled;
void fragment() {
	vec2 d = abs(UV - 0.5) * 2.0;
	float r = length(max(d - 0.25, 0.0)) / 0.75;
	ALBEDO = vec3(0.0);
	ALPHA = 0.6 * (1.0 - smoothstep(0.0, 1.0, r));
}"""
	var m := ShaderMaterial.new()
	m.shader = shader
	m.render_priority = -1
	plane.material = m
	return plane


## The lettering of a town sign or direction plate, one name per line.
static func plate_label(kind: String, text: String, at: Transform3D, direction: int = -1) -> Label3D:
	var label := Label3D.new()
	label.text = text
	label.font = load("res://src/ui/fonts/BarlowCondensed-Bold.ttf")
	label.font_size = 96
	# long names shrink to the width of the plate
	var room: float = float(PLATES[kind][1]) - (0.5 if direction >= 0 else 0.14)
	# a long name on a direction plate breaks into two lines rather than shrinking to a thread
	if direction >= 0 and " " in text \
			and label.font.get_string_size(text, HORIZONTAL_ALIGNMENT_CENTER, -1, 96).x * 0.0021 > room:
		var cut := text.rfind(" ", text.length() / 2 + 2)
		if cut < 0:
			cut = text.find(" ")
		text = text.substr(0, cut) + "\n" + text.substr(cut + 1)
		label.text = text
	var widest := 1.0
	for line: String in text.split("\n"):
		widest = maxf(widest, label.font.get_string_size(line, HORIZONTAL_ALIGNMENT_CENTER, -1, 96).x)
	label.pixel_size = minf(0.0021 if "\n" in text and direction >= 0 else 0.0027, room / widest)
	# beside the arrow
	var shift := 0.0 if direction < 0 else (-0.16 if direction == 1 else 0.16)
	label.modulate = Color(0.015, 0.015, 0.015)
	label.outline_size = 0
	label.double_sided = false
	label.line_spacing = -12.0
	label.transform = at * Transform3D(Basis.IDENTITY, Vector3(shift, float(PLATES[kind][2]), 0.035))
	label.visibility_range_end = 90.0
	return label


## The neutral word on the canopy edge of a station, front and back.
static func station_lettering(at: Transform3D) -> Array[Label3D]:
	var result: Array[Label3D] = []
	for side: Array in [[Vector3(0.0, 5.32, -4.72), PI], [Vector3(0.0, 5.32, 2.72), 0.0]]:
		var label := Label3D.new()
		label.text = "TANKSTELLE"
		label.font = load("res://src/ui/fonts/BarlowCondensed-Bold.ttf")
		label.font_size = 96
		label.pixel_size = 0.0036
		label.modulate = Color(0.85, 0.86, 0.86)
		label.outline_size = 0
		label.double_sided = false
		label.transform = at * Transform3D(Basis(Vector3.UP, side[1]), side[0])
		label.visibility_range_end = 120.0
		result.append(label)
	return result


## A plain material whose colour ignores the instance tint (unless `tinted`).
static func _flat(name: String, colour: Color, rough: float, metal: float = 0.0,
		tinted: bool = false, extra: Dictionary = {}) -> StandardMaterial3D:
	if not _materials.has(name):
		var m := StandardMaterial3D.new()
		m.albedo_color = colour
		m.roughness = rough
		m.metallic = metal
		m.vertex_color_use_as_albedo = tinted
		for key: String in extra:
			m.set(key, extra[key])
		_materials[name] = m
	return _materials[name]


static func _textured(slot: String) -> Material:
	if not _materials.has("surface_" + slot):
		_materials["surface_" + slot] = Surfaces.make(slot)
	return _materials["surface_" + slot]


## Materials that change with the preset.
static func set_preset(preset: String) -> void:
	var night := preset == "night_rain"
	Station.set_preset(night)
	Marks.set_preset(night)
	for name: String in _materials:
		if name.begins_with("surface_"):
			Surfaces.set_preset(_materials[name], preset)
	for name: String in ["lamp_lens", "signal_green", "signal_red"]:
		if _materials.has(name):
			var m: StandardMaterial3D = _materials[name]
			m.emission_energy_multiplier = (6.0 if name == "lamp_lens" else 3.0) if night \
					else (0.0 if name == "lamp_lens" else 1.2)
	if _materials.has("reflector"):
		# marker posts flash back at night
		(_materials["reflector"] as StandardMaterial3D).emission_energy_multiplier = 4.5 if night else 0.2
	for name: String in ["board_red", "board_white"]:
		if _materials.has(name):
			# reflective sheeting, like the signs
			(_materials[name] as StandardMaterial3D).emission_energy_multiplier = 0.5 if night else 0.0
	if _materials.has("sign_face"):
		# retroreflective sheeting: signs stay readable at night
		(_materials["sign_face"] as ShaderMaterial).set_shader_parameter("glow", 0.75 if night else 0.0)


static func mesh(kind: String, lod: int, variant: int) -> Mesh:
	var result := ArrayMesh.new()
	if kind in MARKS:
		return Marks.mesh(kind, variant)
	match kind:
		"petrol_station":
			return Station.mesh(lod, variant)
		"curve_board":
			_curve_board(result, variant)
		"car_parked":
			return _car(lod)
		"lamp":
			_lamp(result)
		"traffic_light":
			_traffic_light(result)
		"sign", "sign_plate", "sign_round", "sign_triangle", "sign_rect", "sign_town", "sign_town_end", "sign_way", \
				"sign_way_plate":
			_sign(result, kind, variant)
		"guard_rail":
			_guard_rail(result)
		"fence":
			_fence(result, variant)
		"bin":
			_bin(result, variant)
		"power_pole":
			_power_pole(result)
		"delineator":
			_delineator(result)
	return result


static func _galvanised() -> StandardMaterial3D:
	return _flat("galvanised", Color(0.43, 0.45, 0.46), 0.45, 0.7)


static func _black() -> StandardMaterial3D:
	return _flat("black", Color(0.022, 0.023, 0.025), 0.55)


static func _lens(name: String, colour: Color) -> StandardMaterial3D:
	return _flat(name, colour * 0.35, 0.2, 0.0, false, {"emission_enabled": true,
			"emission": colour, "emission_energy_multiplier": 0.0 if name == "lamp_lens" else 1.2})


static func _lamp(result: ArrayMesh) -> void:
	var g := Geo.new()
	g.tube(Vector3.ZERO, Vector3(0, 1.0, 0), 0.11, 0.1, 10, Color.WHITE)
	g.tube(Vector3(0, 1.0, 0), Vector3(0, 7.5, 0), 0.08, 0.055, 10, Color.WHITE)
	g.tube(Vector3(0, 7.5, 0), Vector3(0, 7.9, -0.25), 0.055, 0.045, 8, Color.WHITE)
	g.tube(Vector3(0, 7.9, -0.25), Vector3(0, 7.98, -1.1), 0.045, 0.04, 8, Color.WHITE)
	g.commit(result, _galvanised())
	g.box(Vector3(0, 7.97, -1.35), Vector3(0.28, 0.11, 0.62), Color.WHITE)
	g.commit(result, _flat("lamp_head", Color(0.16, 0.17, 0.18), 0.4, 0.5))
	g.box(Vector3(0, 7.9, -1.4), Vector3(0.2, 0.035, 0.4), Color.WHITE)
	g.commit(result, _lens("lamp_lens", Color(1.0, 0.78, 0.5)))


static func _traffic_light(result: ArrayMesh) -> void:
	var g := Geo.new()
	g.tube(Vector3.ZERO, Vector3(0, 4.8, 0), 0.11, 0.09, 10, Color.WHITE)
	# the curved arm over the road
	var last := Vector3(0, 4.8, 0)
	for i: int in range(1, 7):
		var a := i / 6.0 * PI * 0.5
		var next := Vector3(-1.0 * (1.0 - cos(a)), 4.8 + sin(a) * 0.9, 0)
		g.tube(last, next, 0.085, 0.085, 8, Color.WHITE)
		last = next
	g.tube(last, Vector3(-3.8, 5.75, 0), 0.08, 0.06, 8, Color.WHITE)
	g.commit(result, _galvanised())
	var heads: Array[Vector3] = [Vector3(0.0, 3.1, 0.16), Vector3(-3.8, 5.25, 0.0)]
	for head: Vector3 in heads:
		g.box(head, Vector3(0.3, 0.92, 0.22), Color.WHITE)
		for k: int in 3:
			# visor above each lens
			g.box(head + Vector3(0, 0.38 - k * 0.29, 0.16), Vector3(0.24, 0.025, 0.14), Color.WHITE)
	g.commit(result, _black())
	var lenses := [["signal_off", Color(0.09, 0.012, 0.008)], ["signal_off2", Color(0.09, 0.055, 0.004)]]
	for head: Vector3 in heads:
		for k: int in 3:
			var at := head + Vector3(0, 0.27 - k * 0.29, 0.113)
			var lens := Geo.new()
			for i: int in 10:
				var a := TAU * i / 10.0
				var b := TAU * (i + 1) / 10.0
				for p: Vector3 in [at, at + Vector3(cos(b), sin(b), 0) * 0.1, at + Vector3(cos(a), sin(a), 0) * 0.1]:
					lens.vertex(p, Vector3.BACK, Vector2.ZERO, Color.WHITE)
			if k == 2:
				lens.commit(result, _lens("signal_green", Color(0.05, 0.75, 0.4)))
			else:
				lens.commit(result, _flat(lenses[k][0], lenses[k][1], 0.15))


## Sign faces look towards +Z.
static func _sign(result: ArrayMesh, kind: String, variant: int) -> void:
	var g := Geo.new()
	# its own shader: a StandardMaterial3D with alpha scissor got no light at all on the software
	# Vulkan driver (black signs), this one is lit everywhere
	if not _materials.has("sign_face"):
		var face_shader := Shader.new()
		face_shader.code = """shader_type spatial;
uniform sampler2D faces : source_color, filter_linear_mipmap_anisotropic;
uniform float glow = 0.0; // retroreflective sheeting at night
void fragment() {
	// it throws the headlights straight back: bright when seen face on, fading with distance
	float back = smoothstep(0.55, 0.95, dot(NORMAL, VIEW)) / (1.0 + pow(length(VERTEX) / 70.0, 2.0));
	vec4 c = texture(faces, UV);
	ALBEDO = c.rgb;
	ALPHA = c.a;
	ALPHA_SCISSOR_THRESHOLD = 0.5;
	ROUGHNESS = 0.4;
	EMISSION = c.rgb * glow * back;
}"""
		var made := ShaderMaterial.new()
		made.shader = face_shader
		made.set_shader_parameter("faces", load(DIR + "tex/signs.png"))
		_materials["sign_face"] = made
	var face: ShaderMaterial = _materials["sign_face"]
	var cell_index: int = variant
	var size := 0.75
	var height := 2.25
	var posts: Array[float] = [0.0]
	if PLATES.has(kind):
		var face_name: String = PLATES[kind][0]
		if face_name == "way":
			face_name = "way-" + WAY_DIRECTIONS[variant]
		cell_index = faces()[face_name]
		size = PLATES[kind][1]
		height = PLATES[kind][2]
		posts = [-0.5, 0.5]
	else:
		size = size_of(variant)
	# a plate above another one only needs the piece of post down to it
	var foot := height - (size * 0.9 if kind == "sign_plate" else WAY_STEP) if kind.ends_with("_plate") else 0.0
	var tall := WAY_STEP * 0.5 if kind.begins_with("sign_way") else size * 0.5
	for x: float in posts:
		g.tube(Vector3(x, foot, -0.045), Vector3(x, height + tall * 0.24, -0.045), 0.032, 0.032, 8, Color.WHITE,
				0.0, true)
		# the two clamps that hold the plate
		for y: float in [-0.28, 0.2]:
			g.box(Vector3(x, height + y * tall, -0.018), Vector3(size * 0.34 / posts.size(), 0.04, 0.035),
					Color.WHITE)
	g.commit(result, _galvanised())
	var cell := Vector2(cell_index % 8, cell_index / 8) * 0.125
	var h := size * 0.5
	var corners := [Vector2(-h, -h), Vector2(h, -h), Vector2(h, h), Vector2(-h, h)]
	var uvs := [Vector2(0, 1), Vector2(1, 1), Vector2(1, 0), Vector2(0, 0)]
	for i: int in [0, 2, 1, 0, 3, 2]:
		var p: Vector2 = corners[i]
		g.vertex(Vector3(p.x, height + p.y, 0.012), Vector3.BACK, cell + uvs[i] * 0.125, Color.WHITE)
	g.commit(result, face)
	# the grey back, cut to the same outline by its own picture
	for i: int in [0, 1, 2, 0, 2, 3]:
		var p: Vector2 = corners[i]
		g.vertex(Vector3(p.x, height + p.y, 0.004), Vector3.FORWARD, cell + uvs[i] * 0.125, Color.WHITE)
	var back := _flat("sign_back", Color.WHITE, 0.6, 0.3)
	if not back.has_meta("set"):
		var shader := Shader.new()
		shader.code = """shader_type spatial;
uniform sampler2D faces : filter_linear_mipmap;
void fragment() {
	ALPHA = texture(faces, UV).a;
	ALPHA_SCISSOR_THRESHOLD = 0.5;
	ALBEDO = vec3(0.16, 0.17, 0.175);
	METALLIC = 0.4;
	ROUGHNESS = 0.55;
}"""
		var m := ShaderMaterial.new()
		m.shader = shader
		m.set_shader_parameter("faces", load(DIR + "tex/signs.png"))
		_materials["sign_back_shader"] = m
		back.set_meta("set", true)
	g.commit(result, _materials["sign_back_shader"])


## Red plates with a white chevron, facing +Z like the signs: one, or four side by side on two posts.
static func _curve_board(result: ArrayMesh, variant: int) -> void:
	var row := CURVE_BOARDS[variant].ends_with("row")
	var way := -1.0 if CURVE_BOARDS[variant].begins_with("left") else 1.0
	var count := 4 if row else 1
	const SIDE := 0.6
	var wide := SIDE * count
	var g := Geo.new()
	for x: float in ([-wide * 0.3, wide * 0.3] if row else [0.0]):
		g.tube(Vector3(x, 0, -0.04), Vector3(x, 1.5, -0.04), 0.032, 0.032, 8, Color.WHITE, 0.0, true)
	g.commit(result, _galvanised())
	g.box(Vector3(0.0, 1.35, 0.0), Vector3(wide, SIDE, 0.025), Color.WHITE)
	g.commit(result, _flat("board_red", Color(0.45, 0.012, 0.012), 0.35, 0.0, false,
			{"emission_enabled": true, "emission": Color(0.45, 0.012, 0.012), "emission_energy_multiplier": 0.0}))
	for i: int in count:
		var c := Vector3((i - (count - 1) * 0.5) * SIDE, 1.35, 0.016)
		# two slanted bars that meet in a point
		for up: float in [1.0, -1.0]:
			var tip := c + Vector3(0.17 * way, 0.0, 0.0)
			var end := c + Vector3(-0.09 * way, 0.26 * up, 0.0)
			var back := Vector3(-0.17 * way, 0.0, 0.0)
			var quad: Array[Vector3] = [tip, tip + back, end + back, end]
			# Geo.quad wants the corners counter-clockwise seen from the front (+Z)
			if (quad[1] - quad[0]).cross(quad[2] - quad[0]).z < 0.0:
				quad.reverse()
			g.quad(quad[0], quad[1], quad[2], quad[3], Color.WHITE, [], Vector3.BACK)
	g.commit(result, _flat("board_white", Color(0.72, 0.72, 0.7), 0.35, 0.0, false,
			{"emission_enabled": true, "emission": Color(0.72, 0.72, 0.7), "emission_energy_multiplier": 0.0}))


## 4 m of W-beam along Z on posts; the beam faces -X (the road, when placed on its right).
static func _guard_rail(result: ArrayMesh) -> void:
	var g := Geo.new()
	var profile: Array[Vector2] = [Vector2(-0.07, 0.44), Vector2(-0.125, 0.49), Vector2(-0.07, 0.56),
			Vector2(-0.07, 0.62), Vector2(-0.125, 0.69), Vector2(-0.07, 0.75)]
	for i: int in profile.size() - 1:
		var a := profile[i]
		var b := profile[i + 1]
		var n := Vector3(-(b.y - a.y), b.x - a.x, 0).normalized()
		g.quad(Vector3(a.x, a.y, -2.0), Vector3(a.x, a.y, 2.0), Vector3(b.x, b.y, 2.0),
				Vector3(b.x, b.y, -2.0), Color.WHITE, [], n)
		g.quad(Vector3(a.x, a.y, 2.0), Vector3(a.x, a.y, -2.0), Vector3(b.x, b.y, -2.0),
				Vector3(b.x, b.y, 2.0), Color.WHITE, [], -n)
	for z: float in [-1.0, 1.0]:
		g.box(Vector3(0.0, 0.36, z), Vector3(0.06, 0.76, 0.11), Color.WHITE)
	g.commit(result, _galvanised())


## 2 m of garden boundary along Z, as usual in German villages: 0 Jaegerzaun (crossed slats),
## 1 picket fence, 2 metal bars on a concrete plinth. No walls: the generator's lines still step down
## slopes and cross pavements, where a solid wall looks like loose blocks.
static func _fence(result: ArrayMesh, variant: int) -> void:
	var g := Geo.new()
	match variant:
		0:
			var wood := Color(0.2, 0.11, 0.055)
			for i: int in 11:
				var z := -1.0 + i * 0.2
				for lean: float in [-1.0, 1.0]:
					var turn := Basis(Vector3.RIGHT, lean * 0.62)
					g.box(Vector3(lean * 0.012, 0.52, z), Vector3(0.022, 0.92, 0.045), wood, turn)
			for y: float in [0.26, 0.74]:
				g.box(Vector3(0.04, y, 0.0), Vector3(0.03, 0.07, 2.0), wood * 0.8)
			g.box(Vector3(0.07, 0.5, -0.98), Vector3(0.09, 1.04, 0.09), wood * 0.7)
			g.commit(result, _textured("timber"))
		1:
			var paint := Color(0.62, 0.6, 0.55)
			for i: int in 14:
				var z := -0.93 + i * 0.143
				g.box(Vector3(0.0, 0.52, z), Vector3(0.022, 0.92, 0.075), paint * (0.9 + 0.1 * (i % 3) * 0.5))
				g.box(Vector3(0.0, 1.0, z), Vector3(0.022, 0.05, 0.04), paint)
			for y: float in [0.28, 0.76]:
				g.box(Vector3(0.028, y, 0.0), Vector3(0.035, 0.07, 2.0), paint * 0.8)
			g.box(Vector3(0.06, 0.54, -0.98), Vector3(0.08, 1.12, 0.08), paint * 0.85)
			g.commit(result, _textured("concrete"))
		2:
			g.box(Vector3(0.0, 0.1, 0.0), Vector3(0.22, 0.32, 2.0), Color(0.22, 0.215, 0.2))
			g.box(Vector3(0.0, 0.62, -0.97), Vector3(0.2, 0.9, 0.2), Color(0.25, 0.235, 0.21))
			g.commit(result, _textured("concrete"))
			for i: int in 13:
				g.box(Vector3(0.0, 0.62, -0.8 + i * 0.143), Vector3(0.018, 0.74, 0.018), Color.WHITE)
			for y: float in [0.34, 0.93]:
				g.box(Vector3(0.0, y, 0.07), Vector3(0.028, 0.035, 1.86), Color.WHITE)
			g.commit(result, _black())


static func _bin(result: ArrayMesh, variant: int) -> void:
	var colour: Color = [Color(0.04, 0.045, 0.05), Color(0.02, 0.06, 0.04), Color(0.07, 0.04, 0.02)][variant]
	var g := Geo.new()
	var low := Vector2(0.23, 0.28)
	var high := Vector2(0.3, 0.37)
	var ring: Array[Vector2] = [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1)]
	for i: int in 4:
		var a := ring[i]
		var b := ring[(i + 1) % 4]
		g.quad(Vector3(a.x * low.x, 0.06, a.y * low.y), Vector3(a.x * high.x, 1.0, a.y * high.y),
				Vector3(b.x * high.x, 1.0, b.y * high.y), Vector3(b.x * low.x, 0.06, b.y * low.y), Color.WHITE)
	g.box(Vector3(0, 1.04, 0.0), Vector3(0.66, 0.09, 0.8), Color.WHITE)
	g.box(Vector3(0, 1.03, 0.43), Vector3(0.5, 0.05, 0.08), Color.WHITE)
	g.commit(result, _flat("bin_%d" % variant, colour, 0.5))
	for x: float in [-0.25, 0.25]:
		g.tube(Vector3(x - 0.04, 0.11, 0.26), Vector3(x + 0.04, 0.11, 0.26), 0.11, 0.11, 10, Color.WHITE, 0.0, true)
	g.commit(result, _black())


static func _power_pole(result: ArrayMesh) -> void:
	var g := Geo.new()
	var wood := Color(0.1, 0.075, 0.055)
	g.tube(Vector3.ZERO, Vector3(0, 9.0, 0), 0.15, 0.1, 9, wood, 0.0, true)
	g.box(Vector3(0, 8.6, 0), Vector3(1.5, 0.09, 0.09), wood)
	g.commit(result, _textured("timber"))
	for x: float in [-0.65, -0.3, 0.3, 0.65]:
		g.tube(Vector3(x, 8.64, 0), Vector3(x, 8.8, 0), 0.035, 0.025, 6, Color.WHITE, 0.0, true)
	g.commit(result, _flat("insulator", Color(0.3, 0.36, 0.34), 0.15))


## Beyond that a simple lofted shape stands in. Side profile of it along the length, front first:
## z, underside, belt line, roof, half width below, at the belt, at the roof.
const _HATCH := [
	[-2.12, 0.42, 0.62, 0.62, 0.6, 0.62, 0.5],
	[-2.0, 0.24, 0.72, 0.72, 0.8, 0.8, 0.62],
	[-1.55, 0.2, 0.82, 0.82, 0.88, 0.86, 0.7],
	[-0.88, 0.2, 0.93, 0.95, 0.89, 0.87, 0.72],
	[-0.2, 0.2, 0.96, 1.42, 0.89, 0.86, 0.6],
	[0.4, 0.2, 0.97, 1.47, 0.89, 0.86, 0.62],
	[1.25, 0.2, 0.98, 1.42, 0.89, 0.86, 0.62],
	[1.85, 0.22, 1.0, 1.18, 0.87, 0.84, 0.6],
	[2.06, 0.3, 0.95, 0.96, 0.82, 0.8, 0.6],
	[2.14, 0.45, 0.8, 0.8, 0.7, 0.72, 0.6],
]


static func _paint() -> StandardMaterial3D:
	# the instance tint is the paint colour
	return _flat("car_paint", Color.WHITE, 0.28, 0.35, true, {"clearcoat_enabled": true,
			"clearcoat": 0.8, "clearcoat_roughness": 0.08, "vertex_color_is_srgb": false})


## Near parked cars are the game's own unbranded models (their light version), one surface per
## material; only the paint is replaced, so that the instance tint colours it.
static func _parked_model(id: String) -> ArrayMesh:
	var scene: Node = Models.load_scene("res://assets/cars/%s/%s_far.glb" % [id, id]).instantiate()
	var tools: Dictionary = {}
	var materials: Dictionary = {}
	for node: Node in scene.find_children("*", "MeshInstance3D", true, false):
		var part := node as MeshInstance3D
		var place := part.transform
		var parent := part.get_parent()
		while parent != scene and parent is Node3D:
			place = (parent as Node3D).transform * place
			parent = parent.get_parent()
		for s: int in part.mesh.get_surface_count():
			var source := part.mesh.surface_get_material(s)
			var name := source.resource_name
			if not tools.has(name):
				tools[name] = SurfaceTool.new()
				materials[name] = _paint() if name == "paint" else source
			(tools[name] as SurfaceTool).append_from(part.mesh, s, place)
	scene.free()
	var result := ArrayMesh.new()
	for name: String in tools:
		(tools[name] as SurfaceTool).commit(result)
		result.surface_set_material(result.get_surface_count() - 1, materials[name])
	return result


static func _car(lod: int) -> Mesh:
	if lod == 0:
		return _parked_model("valden")
	var sections: Array = _HATCH
	var paint := Geo.new()
	var glass := Geo.new()
	var dark := Geo.new()
	var step := 1 if lod == 0 else 2
	var picked: Array = []
	for i: int in range(0, sections.size(), step):
		picked.append(sections[i])
	if picked[-1] != sections[-1]:
		picked.append(sections[-1])
	# a ring of points per section, right side from underside to roof, then mirrored
	var rings: Array = []
	for s: Array in picked:
		var z: float = s[0]
		var y0: float = s[1]
		var belt: float = s[2]
		var roof: float = s[3]
		var w0: float = s[4]
		var w1: float = s[5]
		var w2: float = s[6]
		var cabin := clampf((roof - belt) / 0.4, 0.0, 1.0)
		var right: Array[Vector3] = [
			Vector3(w0 * 0.8, y0, z), Vector3(w0, y0 + 0.16, z), Vector3(w0 * 1.02, lerpf(y0, belt, 0.6), z),
			Vector3(w1, belt, z), Vector3(lerpf(w1, w2, 0.22), belt + 0.03 * cabin, z),
			Vector3(lerpf(w1, w2, 0.9), lerpf(belt, roof, 0.88), z),
			Vector3(w2 * 0.86, roof, z), Vector3(w2 * 0.45, roof + 0.035, z)]
		var ring: Array[Vector3] = right.duplicate()
		for k: int in range(right.size() - 1, -1, -1):
			ring.append(Vector3(-right[k].x, right[k].y, right[k].z))
		rings.append(ring)
	var n := rings.size()
	var m: int = rings[0].size()
	var normals: Array = []
	for i: int in n:
		var row: Array[Vector3] = []
		for k: int in m:
			var along: Vector3 = rings[mini(i + 1, n - 1)][k] - rings[maxi(i - 1, 0)][k]
			var around: Vector3 = rings[i][mini(k + 1, m - 1)] - rings[i][maxi(k - 1, 0)]
			var normal := around.cross(along).normalized()
			var centre := Vector3(0.0, 0.7, rings[i][k].z)
			if normal.dot(rings[i][k] - centre) < 0.0:
				normal = -normal
			row.append(normal)
		normals.append(row)
	for i: int in n - 1:
		var z_mid: float = (picked[i][0] + picked[i + 1][0]) * 0.5
		var cabin_here: float = maxf(picked[i][3] - picked[i][2], picked[i + 1][3] - picked[i + 1][2])
		var slope: float = absf((picked[i + 1][3] - picked[i][3]) / (picked[i + 1][0] - picked[i][0]))
		for k: int in m - 1:
			var side_window := (k == 4 or k == m - 6) and cabin_here > 0.3 and absf(z_mid - 0.55) > 0.09 and z_mid < 1.7
			var screen := k >= 5 and k <= m - 7 and cabin_here > 0.18 and slope > 0.25
			var target := glass if side_window or screen else paint
			if k == 0 or k == m - 2:
				target = dark
			var quad := [[i, k], [i + 1, k], [i + 1, k + 1], [i, k + 1]]
			var p0: Vector3 = rings[i][k]
			var flip: bool = (rings[i + 1][k] - p0).cross(rings[i][k + 1] - p0).dot(normals[i][k]) > 0.0
			for t: int in ([0, 1, 2, 0, 2, 3] if not flip else [0, 2, 1, 0, 3, 2]):
				var q: Array = quad[t]
				var shade := clampf(0.35 + rings[q[0]][q[1]].y * 0.9, 0.0, 1.0)
				target.vertex(rings[q[0]][q[1]], normals[q[0]][q[1]], Vector2.ZERO, Color(shade, shade, shade))
	# underside and the two ends
	for end: int in [0, n - 1]:
		var centre := Vector3(0.0, (picked[end][1] + picked[end][3]) * 0.5, picked[end][0])
		var normal := Vector3.FORWARD if end == 0 else Vector3.BACK
		for k: int in m - 1:
			var tri: Array[Vector3] = [centre, rings[end][k], rings[end][k + 1]]
			if (tri[1] - tri[0]).cross(tri[2] - tri[0]).dot(normal) > 0.0:
				tri = [centre, rings[end][k + 1], rings[end][k]]
			for p: Vector3 in tri:
				paint.vertex(p, normal, Vector2.ZERO, Color(0.75, 0.75, 0.75))
	var front: float = picked[0][0]
	var back: float = picked[-1][0]
	dark.box(Vector3(0, 0.24, 0), Vector3(1.45, 0.12, back - front - 0.5), Color.WHITE)
	dark.box(Vector3(0, 0.45, front + 0.03), Vector3(1.0, 0.2, 0.06), Color.WHITE)
	var result := ArrayMesh.new()
	paint.commit(result, _paint())
	glass.commit(result, _flat("car_glass", Color(0.015, 0.02, 0.025), 0.03, 0.5))
	var tyres := Geo.new()
	var rims := Geo.new()
	var arches := Geo.new()
	var sides := 16 if lod == 0 else 8
	for z: float in [-1.38, 1.36]:
		for x: float in [-0.8, 0.8]:
			var s := signf(x)
			arches.tube(Vector3(s * 0.5, 0.32, z), Vector3(s * 0.893, 0.32, z), 0.39, 0.39, sides, Color.WHITE, 0.0, true)
			tyres.tube(Vector3(x - s * 0.08, 0.32, z), Vector3(x + s * 0.11, 0.32, z), 0.32, 0.31, sides, Color.WHITE, 0.0, true)
			rims.tube(Vector3(x + s * 0.09, 0.32, z), Vector3(x + s * 0.117, 0.32, z), 0.2, 0.19, sides, Color.WHITE, 0.0, true)
	dark.commit(result, _black())
	arches.commit(result, _black())
	tyres.commit(result, _flat("tyre", Color(0.012, 0.012, 0.013), 0.85))
	rims.commit(result, _flat("rim", Color(0.4, 0.41, 0.43), 0.3, 0.85))
	if lod == 0:
		var lights := Geo.new()
		var tail := Geo.new()
		var plate := Geo.new()
		for x: float in [-0.52, 0.52]:
			lights.box(Vector3(x, 0.66, front + 0.09), Vector3(0.3, 0.11, 0.08), Color.WHITE)
			tail.box(Vector3(x * 1.2, 0.86, back - 0.06), Vector3(0.22, 0.13, 0.08), Color.WHITE)
		plate.box(Vector3(0, 0.6, back + 0.005), Vector3(0.52, 0.12, 0.02), Color.WHITE)
		plate.box(Vector3(0, 0.46, front - 0.005), Vector3(0.52, 0.11, 0.02), Color.WHITE)
		for s: float in [-1.0, 1.0]:
			arches.box(Vector3(s * 0.95, 1.0, -0.72), Vector3(0.16, 0.12, 0.1), Color.WHITE)
		lights.commit(result, _flat("headlight", Color(0.75, 0.78, 0.8), 0.05, 0.8))
		tail.commit(result, _flat("taillight", Color(0.25, 0.008, 0.008), 0.08, 0.2))
		plate.commit(result, _flat("plate", Color(0.7, 0.7, 0.68), 0.35))
		arches.commit(result, _black())
	return result


## Leitpfosten: white post with a black band and a reflector, 1 m, reflector towards +Z.
static func _delineator(result: ArrayMesh) -> void:
	var g := Geo.new()
	g.box(Vector3(0, 0.36, 0), Vector3(0.12, 0.74, 0.1), Color.WHITE)
	g.box(Vector3(0, 0.97, 0), Vector3(0.12, 0.08, 0.1), Color.WHITE)
	g.commit(result, _flat("post_white", Color(0.72, 0.72, 0.7), 0.45))
	g.box(Vector3(0, 0.83, 0), Vector3(0.121, 0.2, 0.101), Color.WHITE)
	g.commit(result, _black())
	g.box(Vector3(0, 0.83, 0.052), Vector3(0.04, 0.16, 0.006), Color.WHITE)
	g.commit(result, _lens("reflector", Color(0.9, 0.9, 0.85)))
