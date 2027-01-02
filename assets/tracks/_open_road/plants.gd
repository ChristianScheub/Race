extends RefCounted
## Plants of the kit: trunks and limbs grown by rule, crowns made of cards that carry clusters of
## scanned leaves (tools/road_from_data/look/leaves.py). Normals follow the crown, so a plant is
## lit as one volume. LOD 0 full, LOD 1 fewer and larger cards, LOD 2 an impostor.

const Geo := preload("geo.gd")
const FOLIAGE := "res://assets/tracks/_open_road/tex/foliage_albedo.png"

## Models behind each kind.
const TREES_BROAD: Array[String] = ["lime", "ash", "coppice"]
const CONIFERS: Array[String] = ["spruce", "fir"]
const BUSHES: Array[String] = ["hazel", "elder", "willow"]
## Row of each model in the impostor atlas.
const IMPOSTORS: Array[String] = ["lime", "ash", "coppice", "spruce", "fir", "hazel", "elder", "willow"]
const IMPOSTOR_VIEWS := 8
## Width and height in metres that one impostor cell covers, per atlas row.
const IMPOSTOR_SIZE: Array[float] = [13.0, 14.5, 11.0, 15.0, 15.0, 3.6, 3.2, 4.2]

static var _polygons: Array = []
static var _leaf_material: ShaderMaterial
static var _bark_material: ShaderMaterial
static var _impostor_material: ShaderMaterial


static func handles(kind: String) -> bool:
	return kind in ["tree_broad", "tree_conifer", "bush", "hedge", "grass"]


static func variants(kind: String) -> int:
	match kind:
		"tree_broad":
			return TREES_BROAD.size()
		"tree_conifer":
			return CONIFERS.size()
		"bush":
			return BUSHES.size()
		"grass":
			return 3
	return 2


static func lod_ranges(kind: String) -> Array:
	match kind:
		"grass":
			return [[0.0, 26.0], [26.0, 65.0]]
		"hedge":
			return [[0.0, 38.0], [38.0, 0.0]]
		"bush":
			return [[0.0, 30.0], [30.0, 75.0], [75.0, 0.0]]
	return [[0.0, 42.0], [42.0, 95.0], [95.0, 0.0]]


static func leaf_material() -> ShaderMaterial:
	if _leaf_material == null:
		_leaf_material = ShaderMaterial.new()
		_leaf_material.shader = load("res://assets/tracks/_open_road/shaders/foliage.gdshader")
		_leaf_material.set_shader_parameter("albedo_map", load(FOLIAGE))
		_leaf_material.set_shader_parameter("normal_map",
				load("res://assets/tracks/_open_road/tex/foliage_normal.png"))
	return _leaf_material


static func bark_material() -> ShaderMaterial:
	if _bark_material == null:
		_bark_material = ShaderMaterial.new()
		_bark_material.shader = load("res://assets/tracks/_open_road/shaders/bark.gdshader")
		_bark_material.set_shader_parameter("albedo_map",
				load("res://assets/tracks/_open_road/tex/bark_albedo.jpg"))
	return _bark_material


static func impostor_material() -> ShaderMaterial:
	if _impostor_material == null:
		_impostor_material = ShaderMaterial.new()
		_impostor_material.shader = load("res://assets/tracks/_open_road/shaders/impostor.gdshader")
		_impostor_material.set_shader_parameter("albedo_map",
				load("res://assets/tracks/_open_road/tex/impostor_albedo.png"))
		_impostor_material.set_shader_parameter("normal_map",
				load("res://assets/tracks/_open_road/tex/impostor_normal.png"))
	return _impostor_material


static func mesh(kind: String, lod: int, variant: int) -> Mesh:
	match kind:
		"tree_broad":
			return plant(TREES_BROAD[variant], lod)
		"tree_conifer":
			return plant(CONIFERS[variant], lod)
		"bush":
			return plant(BUSHES[variant], lod)
		"hedge":
			return _hedge(lod, variant)
	return _grass(lod, variant)


## One model by name at a level of detail (2 = impostor).
static func plant(model: String, lod: int) -> Mesh:
	if lod >= 2:
		return _impostor(IMPOSTORS.find(model))
	var rng := RandomNumberGenerator.new()
	rng.seed = hash(model)
	var wood := Geo.new()
	var leaves := Geo.new()
	match model:
		"lime":
			_broadleaf(wood, leaves, rng, lod, {"height": 12.0, "trunk": 0.2, "crown": 7.3,
					"radius": Vector3(4.6, 4.9, 4.6), "clumps": 17, "clump": 1.75,
					"cards": 700, "card": 1.02, "cells": [0, 1, 0, 3]})
		"ash":
			_broadleaf(wood, leaves, rng, lod, {"height": 13.5, "trunk": 0.18, "crown": 8.4,
					"radius": Vector3(5.0, 5.0, 5.0), "clumps": 15, "clump": 1.7,
					"cards": 480, "card": 1.35, "cells": [4, 5]})
		"coppice":
			_broadleaf(wood, leaves, rng, lod, {"height": 9.5, "trunk": 0.14, "crown": 5.0,
					"radius": Vector3(4.0, 4.4, 4.0), "clumps": 18, "clump": 1.55,
					"cards": 640, "card": 0.98, "cells": [2, 3, 2, 1], "stems": 4})
		"spruce":
			_conifer(wood, leaves, rng, lod, 14.0, 3.3, 1.6, Color(1.0, 1.0, 1.0))
		"fir":
			_conifer(wood, leaves, rng, lod, 13.0, 2.6, 2.4, Color(1.15, 1.12, 0.9))
		"hazel":
			_broadleaf(wood, leaves, rng, lod, {"height": 2.6, "trunk": 0.035, "crown": 1.3,
					"radius": Vector3(1.4, 1.3, 1.4), "clumps": 9, "clump": 0.62,
					"cards": 210, "card": 0.54, "cells": [2, 3], "stems": 6})
		"elder":
			_broadleaf(wood, leaves, rng, lod, {"height": 2.2, "trunk": 0.03, "crown": 1.1,
					"radius": Vector3(1.25, 1.1, 1.25), "clumps": 8, "clump": 0.55,
					"cards": 180, "card": 0.52, "cells": [11, 0, 3], "stems": 5})
		"willow":
			_broadleaf(wood, leaves, rng, lod, {"height": 3.4, "trunk": 0.05, "crown": 1.8,
					"radius": Vector3(1.7, 1.7, 1.7), "clumps": 10, "clump": 0.72,
					"cards": 230, "card": 0.68, "cells": [6, 7, 1], "stems": 5})
	var result := ArrayMesh.new()
	wood.commit(result, bark_material())
	leaves.commit(result, leaf_material())
	return result


static func _polygon(cell: int) -> PackedVector2Array:
	if _polygons.is_empty():
		var text := FileAccess.get_file_as_string("res://assets/tracks/_open_road/tex/foliage.json")
		for list: Array in JSON.parse_string(text)["polygons"]:
			var points := PackedVector2Array()
			for p: Array in list:
				points.append(Vector2(p[0], p[1]))
			_polygons.append(points)
	return _polygons[cell]


## A card showing atlas cell `cell`, `size` wide and high, spanned by `right` and `up`.
## `centre_of` is the middle of the crown that shapes the normals.
static func card(g: Geo, cell: int, at: Vector3, right: Vector3, up: Vector3, size: Vector2,
		crown: Vector3, roundness: float, colour: Color, sway: float) -> void:
	var points := _polygon(cell)
	var face := right.cross(up).normalized()
	if face.dot(at - crown) < 0.0:
		face = -face
	var corner := Vector2(cell % 4, cell / 4)
	# grass fills only the lower part of its cell: stretch that part over the card
	var top := 0.0
	var tall := 1.0
	if cell >= 12:
		var lowest := 0.0
		top = 1.0
		for p: Vector2 in points:
			top = minf(top, p.y)
			lowest = maxf(lowest, p.y)
		tall = lowest - top
	var verts: Array[Vector3] = []
	var uvs: Array[Vector2] = []
	for p: Vector2 in points:
		verts.append(at + right * (p.x - 0.5) * size.x + up * (0.5 - (p.y - top) / tall) * size.y)
		uvs.append((corner + p) * 0.25)
	for i: int in range(1, points.size() - 1):
		for k: int in [0, i, i + 1]:
			var out := (verts[k] - crown).normalized()
			var normal := face.lerp(out, roundness).normalized()
			var tangent := (right - normal * normal.dot(right)).normalized()
			g.leaf_vertex(verts[k], normal, tangent, uvs[k], colour, Vector2(sway, verts[k].y))


static func _random_direction(rng: RandomNumberGenerator) -> Vector3:
	var z := rng.randf_range(-1.0, 1.0)
	var a := rng.randf() * TAU
	var r := sqrt(1.0 - z * z)
	return Vector3(r * cos(a), z, r * sin(a))


static func _broadleaf(wood: Geo, leaves: Geo, rng: RandomNumberGenerator, lod: int,
		p: Dictionary) -> void:
	var height: float = p["height"]
	var radius: Vector3 = p["radius"]
	var crown := Vector3(0.0, p["crown"], 0.0)
	var clump: float = p["clump"]
	var clumps: Array[Vector3] = [crown + Vector3(0.0, radius.y - clump * 0.8, 0.0)]
	var golden := PI * (3.0 - sqrt(5.0))
	var count: int = p["clumps"]
	# spread the clumps of foliage evenly over the crown, then push each one a little
	for i: int in count - 1:
		var y := 0.85 - 1.7 * (i + 0.5) / (count - 1)
		var r := sqrt(1.0 - y * y)
		var d := Vector3(cos(golden * i) * r, y, sin(golden * i) * r)
		var reach := rng.randf_range(0.45, 0.95) if i % 3 == 0 else rng.randf_range(0.72, 1.0)
		var c := crown + d * (radius - Vector3.ONE * clump * 0.75) * reach
		c += _random_direction(rng) * clump * 0.3
		c.y = maxf(c.y, clump * 0.55)
		clumps.append(c)
	var bark := Color(0.5, 0.47, 0.42, 0.8)
	var stems: int = p.get("stems", 1)
	var fork := Vector3(0.0, maxf(crown.y - radius.y * 0.75, height * 0.12), 0.0)
	var sides := 7 if lod == 0 else 4
	if stems == 1:
		wood.tube(Vector3.ZERO, Vector3(0.0, 0.4, 0.0), p["trunk"] * 1.5, p["trunk"], sides, bark)
		wood.tube(Vector3(0.0, 0.4, 0.0), fork, p["trunk"], p["trunk"] * 0.8, sides, bark, 0.4)
		wood.tube(fork, crown + Vector3(0.0, radius.y * 0.4, 0.0), p["trunk"] * 0.8,
				p["trunk"] * 0.2, sides, bark.darkened(0.15), fork.y)
	for i: int in clumps.size():
		var from := fork.lerp(crown, rng.randf_range(0.0, 0.7))
		if stems > 1:
			var a := TAU * (i % stems) / stems
			from = Vector3(cos(a), 0.0, sin(a)) * float(p["trunk"]) * 2.0
		if (stems == 1 and (lod == 0 or i % 3 == 0)) or (stems > 1 and i % 3 == 0):
			var bend := from.lerp(clumps[i], 0.5) + Vector3(0.0, clump * 0.3, 0.0)
			var thick: float = p["trunk"] * (0.42 if stems == 1 else 0.4)
			wood.tube(from, bend, thick, thick * 0.65, 5 if lod == 0 else 3, bark.darkened(0.15))
			wood.tube(bend, clumps[i], thick * 0.65, thick * 0.2, 5 if lod == 0 else 3,
					bark.darkened(0.25))
	var cells: Array = p["cells"]
	var total: int = p["cards"] if lod == 0 else p["cards"] / 3
	var grow := 1.0 if lod == 0 else 1.55
	for i: int in total:
		var which := i % clumps.size()
		var c: Vector3 = clumps[which]
		var d := _random_direction(rng)
		var reach := pow(rng.randf(), 0.35)
		var at := c + d * clump * reach * Vector3(1.0, 0.8, 1.0)
		var out := (at - crown) / radius
		# deep and low leaves get little sky
		var open := clampf(out.length() * 0.75 + out.y * 0.3 + (reach - 0.7) * 0.5, 0.0, 1.0)
		var ao := lerpf(0.45, 1.0, smoothstep(0.15, 0.95, open))
		var facing := ((at - crown).normalized() + _random_direction(rng) * 0.9).normalized()
		var right := facing.cross(Vector3.UP)
		right = right.normalized() if right.length() > 0.01 else Vector3.RIGHT
		var up := right.cross(facing).normalized().rotated(facing, rng.randf_range(-0.7, 0.7))
		right = up.cross(facing).normalized()
		var size: float = p["card"] * rng.randf_range(0.8, 1.15) * grow
		var colour := Color(1.0, 1.0, 1.0) * rng.randf_range(0.88, 1.12)
		colour.a = ao
		card(leaves, cells[(which + i / clumps.size() / 3) % cells.size()], at, right, up,
				Vector2(size, size), c.lerp(crown, 0.55), 0.8, colour, clampf(at.y / height, 0.1, 1.0))


static func _conifer(wood: Geo, leaves: Geo, rng: RandomNumberGenerator, lod: int, height: float,
		spread: float, base: float, tone: Color) -> void:
	var bark := Color(0.38, 0.3, 0.25, 0.7)
	wood.tube(Vector3.ZERO, Vector3(0.0, height - 0.3, 0.0), height * 0.012, 0.02,
			7 if lod == 0 else 4, bark)
	var whorls := 26 if lod == 0 else 12
	var around := 6 if lod == 0 else 5
	var grow := 1.0 if lod == 0 else 1.35
	for w: int in whorls:
		var t := float(w) / whorls
		var y := lerpf(base, height - 0.9, t)
		var reach := lerpf(spread, 0.55, pow(t, 0.9)) * rng.randf_range(0.85, 1.1)
		for k: int in around:
			var a := TAU * (k + rng.randf_range(-0.25, 0.25)) / around + w * 0.9
			var out := Vector3(cos(a), 0.0, sin(a))
			var droop := lerpf(-0.42, 0.35, t) + rng.randf_range(-0.12, 0.12)
			var along := (out + Vector3(0.0, droop, 0.0)).normalized()
			var right := along.cross(Vector3.UP).normalized()
			right = right.rotated(along, rng.randf_range(-0.45, 0.45))
			var length := reach * 1.15 * grow
			var colour := tone * rng.randf_range(0.85, 1.12)
			colour.a = lerpf(0.55, 1.0, t) * rng.randf_range(0.85, 1.0)
			card(leaves, 8 + (w + k) % 2, Vector3(0.0, y, 0.0) + along * length * 0.5, right, along,
					Vector2(length * 1.05, length), Vector3(0.0, y - 1.5, 0.0), 0.65, colour, t * 0.7)
		# a darker heart, so that the sky does not show through the stem
		if w % 2 == 0:
			for k: int in 2:
				var a := w * 1.3 + k * PI * 0.5
				var colour := tone * 0.8
				colour.a = 0.35
				card(leaves, 8, Vector3(0.0, y + 0.4, 0.0), Vector3(cos(a), 0, sin(a)), Vector3.UP,
						Vector2(reach * 1.5, 1.7), Vector3(0.0, y, 0.0), 0.7, colour, t * 0.4)
	for k: int in 3:
		var a := TAU * k / 3.0
		card(leaves, 8, Vector3(0.0, height - 0.7, 0.0), Vector3(cos(a), 0, sin(a)), Vector3.UP,
				Vector2(1.1, 1.8), Vector3(0.0, height - 1.5, 0.0), 0.5, tone, 0.8)


## A clipped hedge segment, 2 m along Z, 0.8 m wide, 1.4 m high.
static func _hedge(lod: int, variant: int) -> Mesh:
	var rng := RandomNumberGenerator.new()
	rng.seed = 40 + variant
	var leaves := Geo.new()
	var core := Geo.new()
	core.box(Vector3(0.0, 0.62, 0.0), Vector3(0.45, 1.18, 2.0), Color(0.022, 0.032, 0.012, 1.0))
	var total := 190 if lod == 0 else 44
	var grow := 1.0 if lod == 0 else 1.9
	var cells: Array = [10, 10, 2] if variant == 0 else [10, 11, 3]
	for i: int in total:
		var top := rng.randf() < 0.28
		var at := Vector3(0.0, rng.randf_range(0.18, 1.3), rng.randf_range(-1.05, 1.05))
		var face: Vector3
		if top:
			at.x = rng.randf_range(-0.3, 0.3)
			at.y = rng.randf_range(1.2, 1.42)
			face = Vector3.UP
		else:
			var side := 1.0 if i % 2 == 0 else -1.0
			at.x = side * rng.randf_range(0.26, 0.42)
			face = Vector3(side, 0.15, 0.0)
		face = (face + _random_direction(rng) * 0.6).normalized()
		var right := face.cross(Vector3.UP if absf(face.y) < 0.9 else Vector3.BACK).normalized()
		var up := right.cross(face).normalized().rotated(face, rng.randf_range(-1.5, 1.5))
		var colour := Color.WHITE * rng.randf_range(0.85, 1.15)
		colour.a = clampf(0.35 + at.y * 0.55, 0.0, 1.0)
		var size := rng.randf_range(0.42, 0.6) * grow
		card(leaves, cells[i % 3], at, up.cross(face).normalized(), up, Vector2(size, size),
				Vector3(0.0, 0.4, at.z), 0.75, colour, 0.08)
	var result := ArrayMesh.new()
	var solid := StandardMaterial3D.new()
	solid.vertex_color_use_as_albedo = true
	solid.roughness = 1.0
	core.commit(result, solid)
	leaves.commit(result, leaf_material())
	return result


## A patch of verge or meadow, about 1.4 m across. Variants: short, with herbs, tall.
static func _grass(lod: int, variant: int) -> Mesh:
	var rng := RandomNumberGenerator.new()
	rng.seed = 60 + variant
	var leaves := Geo.new()
	var count := 64 if lod == 0 else 16
	var grow := 1.0 if lod == 0 else 1.5
	for i: int in count:
		var a := i * 2.4
		var r := sqrt((i + 0.5) / count) * 0.8
		var at := Vector3(cos(a) * r, 0.0, sin(a) * r)
		var cell := 13
		if variant == 1:
			cell = [13, 12, 13][i % 3]
		elif variant == 2:
			cell = [15, 12, 13][i % 3]
		# a few straw-coloured tufts among the green
		var dry := rng.randf() < 0.16
		# mown unevenly: some corners of the patch stand higher
		var lush := 0.6 + 0.8 * absf(sin(a * 0.9 + variant * 2.0))
		var tall := rng.randf_range(0.06, 0.13) * lush if variant < 2 else rng.randf_range(0.22, 0.42)
		var wide := rng.randf_range(0.11, 0.19) * grow
		var yaw := rng.randf() * TAU
		var right := Vector3(cos(yaw), 0.0, sin(yaw))
		var lean := Vector3(-right.z, 0.0, right.x) * rng.randf_range(-0.35, 0.35)
		var up := (Vector3.UP + lean).normalized()
		var colour := Color(0.86, 0.86, 0.84) * rng.randf_range(0.8, 1.15)
		if dry:
			colour = Color(1.7, 1.25, 0.8) * rng.randf_range(0.85, 1.1)
		colour.a = 0.95
		card(leaves, cell, at + up * tall * 0.46, right, up, Vector2(wide, tall),
				at + Vector3(0.0, -2.5, 0.0), 0.92, colour, 0.25)
	return leaves.commit(ArrayMesh.new(), leaf_material())


static func _impostor(row: int) -> Mesh:
	var size: float = IMPOSTOR_SIZE[row]
	var g := Geo.new()
	var corners := [Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 1)]
	for i: int in [0, 1, 2, 0, 2, 3]:
		var uv: Vector2 = corners[i]
		g.vertex(Vector3((uv.x - 0.5) * size, (1.0 - uv.y) * size, 0.0), Vector3.BACK, uv,
				Color.WHITE, Vector2(float(row), size))
	var result := g.commit(ArrayMesh.new(), impostor_material())
	result.custom_aabb = AABB(Vector3(-size * 0.5, 0.0, -size * 0.5), Vector3(size, size, size))
	return result
