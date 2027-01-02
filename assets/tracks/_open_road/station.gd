extends RefCounted
## A petrol station without a brand: canopy on posts over two islands with four pumps, a price pylon, an
## air and vacuum stand, and on request a shop one can look into (variants 2 and 3; left out by default,
## since the map data usually has the station's building already). Origin at the middle of the forecourt, -Z
## towards the road. Footprint 20 x 17 m. Two neutral colour schemes (variant): dark navy with light
## grey and a thin orange stripe, dark green with cream.

const Geo := preload("geo.gd")
const Surfaces := preload("surfaces.gd")
const DIR := "res://assets/tracks/_open_road/"

## Where the light under the canopy sits, for the night preset.
const LAMP_HEAD := Vector3(0.0, 4.6, -1.0)

## main, second, stripe (linear)
const SCHEMES: Array = [
		[Color(0.012, 0.04, 0.16), Color(0.5, 0.52, 0.53), Color(0.75, 0.2, 0.008)],
		[Color(0.012, 0.1, 0.048), Color(0.72, 0.64, 0.42), Color(0.72, 0.64, 0.42)]]
## Which of the seven segments each digit lights: top, top right, bottom right, bottom, bottom left,
## top left, middle.
const DIGITS: Dictionary = {1: [1, 2], 5: [0, 5, 6, 2, 3], 6: [0, 5, 4, 3, 2, 6], 7: [0, 1, 2],
		8: [0, 1, 2, 3, 4, 5, 6], 9: [0, 1, 5, 6, 2, 3]}
## Emission of the lit parts: by day, by night.
const GLOW: Dictionary = {"panel": [0.15, 3.0], "goods": [0.12, 1.1], "room": [0.22, 1.6], "digit": [0.5, 2.5],
		"sign": [0.0, 0.9]}
const GOODS: Array[Color] = [Color(0.35, 0.04, 0.02), Color(0.05, 0.16, 0.3), Color(0.5, 0.33, 0.03),
		Color(0.04, 0.2, 0.08), Color(0.45, 0.45, 0.42)]

static var _materials: Dictionary = {}


static func _flat(name: String, colour: Color, rough: float, metal: float = 0.0,
		glow: String = "") -> StandardMaterial3D:
	if not _materials.has(name):
		var m := StandardMaterial3D.new()
		m.albedo_color = colour
		m.roughness = rough
		m.metallic = metal
		if not glow.is_empty():
			m.emission_enabled = true
			m.emission = colour if glow != "room" else Color(0.55, 0.45, 0.32)
			m.emission_energy_multiplier = GLOW[glow][0]
			m.set_meta("glow", glow)
		_materials[name] = m
	return _materials[name]


## Plaster and concrete of the houses, with their dirt; the colour comes with the vertices.
static func _wall(slot: String) -> Material:
	var name := "surface_" + slot
	if not _materials.has(name):
		var m := Surfaces.make(slot) as ShaderMaterial
		# keep the given colour: houses get theirs repainted
		m.set_shader_parameter("repaint", 0.0)
		m.set_shader_parameter("streaks", 0.18)
		_materials[name] = m
	return _materials[name]


## Paving slabs with joints, tyre marks and oil stains by the pumps.
static func _paving() -> Material:
	if not _materials.has("paving"):
		var shader := Shader.new()
		shader.code = """shader_type spatial;
uniform sampler2D slabs : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D wear_map : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float wetness = 0.0;
#include "res://assets/tracks/_open_road/shaders/tiled.gdshaderinc"
varying vec3 world;
void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}
void fragment() {
	vec2 p = world.xz;
	vec4 large = texture(wear_map, tiled(p, 11.0));
	vec4 small = texture(wear_map, tiled(p, 1.7) + 0.3);
	vec3 colour = texture(slabs, tiled(p, 1.8)).rgb * vec3(0.2, 0.197, 0.188) * (0.75 + 0.5 * large.b);
	vec2 joint = abs(fract(tiled(p, 1.2)) - 0.5) * 1.2;
	float px = max(fwidth(p.x), fwidth(p.y));
	colour *= 1.0 - 0.45 * smoothstep(0.6 - 0.012 - px, 0.6 - 0.004, max(joint.x, joint.y)) * (1.0 - smoothstep(0.01, 0.05, px));
	float oil = smoothstep(0.72, 0.8, small.g * 0.7 + large.g * 0.35);
	colour = mix(colour, colour * 0.35, oil);
	ALBEDO = colour * mix(1.0, 0.6, wetness);
	ROUGHNESS = mix(mix(0.85, 0.4, oil), 0.2, wetness);
}"""
		var m := ShaderMaterial.new()
		m.shader = shader
		m.set_shader_parameter("slabs", load(DIR + "tex/paving_albedo.jpg"))
		m.set_shader_parameter("wear_map", load(DIR + "tex/wear.png"))
		_materials["paving"] = m
	return _materials["paving"]


static func _glass() -> StandardMaterial3D:
	if not _materials.has("glass"):
		var m := _flat("glass", Color(0.12, 0.17, 0.2, 0.22), 0.03, 0.4)
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.metallic_specular = 1.0
	return _materials["glass"]


static func set_preset(night: bool) -> void:
	for name: String in _materials:
		var standard := _materials[name] as StandardMaterial3D
		if standard != null and standard.has_meta("glow"):
			standard.emission_energy_multiplier = GLOW[standard.get_meta("glow")][1 if night else 0]
		elif _materials[name] is ShaderMaterial:
			var shader := _materials[name] as ShaderMaterial
			shader.set_shader_parameter("wetness", 1.0 if night else 0.0)


static func mesh(lod: int, variant: int) -> Mesh:
	var result := ArrayMesh.new()
	var shop := variant >= 2
	variant %= 2
	var scheme: Array = SCHEMES[variant]
	var main := _flat("station_main_%d" % variant, scheme[0], 0.3, 0.15, "sign")
	var second := _flat("station_second_%d" % variant, scheme[1], 0.35, 0.1, "sign")
	var stripe := _flat("station_stripe_%d" % variant, scheme[2], 0.35, 0.0, "sign")
	var steel := _flat("station_steel", Color(0.5, 0.51, 0.52), 0.32, 0.7)
	var dark := _flat("station_dark", Color(0.02, 0.022, 0.026), 0.45, 0.2)
	var rubber := _flat("station_rubber", Color(0.012, 0.012, 0.013), 0.6)
	var near := lod == 0
	var g := Geo.new()
	# forecourt: sunk deep, so that it does not float on uneven ground, with a kerb at the back and sides
	g.box(Vector3(0.0, -0.02, 0.5), Vector3(20.0, 0.14, 16.0), Color.WHITE)
	g.commit(result, _paving())
	g.box(Vector3(0.0, -0.45, 0.5), Vector3(19.9, 0.74, 15.9), Color(0.13, 0.125, 0.11))
	var kerb := Color(0.3, 0.29, 0.27)
	g.box(Vector3(0.0, 0.09, 8.55), Vector3(20.2, 0.18, 0.18), kerb)
	for x: float in [-10.05, 10.05]:
		g.box(Vector3(x, 0.09, 0.5), Vector3(0.18, 0.18, 16.0), kerb)
	for x: float in [-3.3, 3.3]:
		g.box(Vector3(x, 0.08, -1.0), Vector3(1.3, 0.16, 5.4), kerb)
		g.box(Vector3(x, 0.19, -1.0), Vector3(1.1, 0.07, 5.2), kerb * 0.8)
	g.commit(result, _wall("concrete"))
	# canopy: posts with sheathed feet, layered fascia, ceiling with lamp panels
	for x: float in [-3.3, 3.3]:
		g.box(Vector3(x, 2.5, -1.0), Vector3(0.26, 4.7, 0.26), Color.WHITE)
	g.commit(result, steel)
	for x: float in [-3.3, 3.3]:
		g.box(Vector3(x, 0.72, -1.0), Vector3(0.4, 1.0, 0.4), Color.WHITE)
	g.box(Vector3(0.0, 5.3, -1.0), Vector3(11.4, 0.46, 7.4), Color.WHITE)
	g.commit(result, main)
	g.box(Vector3(0.0, 5.02, -1.0), Vector3(11.5, 0.12, 7.5), Color.WHITE)
	g.box(Vector3(0.0, 5.57, -1.0), Vector3(11.55, 0.1, 7.55), Color.WHITE)
	g.commit(result, second)
	g.box(Vector3(0.0, 5.11, -1.0), Vector3(11.46, 0.06, 7.46), Color.WHITE)
	g.commit(result, stripe)
	g.box(Vector3(0.0, 4.91, -1.0), Vector3(11.1, 0.1, 7.1), Color.WHITE)
	g.commit(result, _flat("station_soffit", Color(0.55, 0.56, 0.55), 0.55, 0.1))
	if near:
		for i: int in 10:
			g.box(Vector3(-4.95 + i * 1.1, 4.855, -1.0), Vector3(0.025, 0.012, 7.05), Color.WHITE)
		g.commit(result, dark)
		for x: float in [-3.3, 0.0, 3.3]:
			for z: float in [-2.8, 0.8]:
				g.box(Vector3(x, 4.84, z), Vector3(1.1, 0.03, 0.6), Color.WHITE)
		g.commit(result, _flat("station_panel", Color(0.92, 0.93, 0.9), 0.4, 0.0, "panel"))
	_pumps(result, near, main, second, steel, dark, rubber)
	if shop:
		_shop(result, near, main, stripe, dark)
	_pylon(result, near, variant, main, second, stripe, steel, dark)
	if near:
		_yard(result, second, stripe, steel, dark, rubber)
	return result


static func _pumps(result: ArrayMesh, near: bool, main: Material, second: Material, steel: Material,
		dark: Material, rubber: Material) -> void:
	var g := Geo.new()
	var spots: Array[Vector3] = [Vector3(-3.3, 0, -2.4), Vector3(-3.3, 0, 0.4), Vector3(3.3, 0, -2.4), Vector3(3.3, 0, 0.4)]
	for at: Vector3 in spots:
		g.box(at + Vector3(0, 0.95, 0), Vector3(0.5, 1.45, 0.86), Color.WHITE)
	g.commit(result, second)
	for at: Vector3 in spots:
		g.box(at + Vector3(0, 1.79, 0), Vector3(0.6, 0.26, 0.96), Color.WHITE)
		g.box(at + Vector3(0, 0.3, 0), Vector3(0.54, 0.12, 0.9), Color.WHITE)
	g.commit(result, main)
	if not near:
		return
	var screens := Geo.new()
	var hoses := Geo.new()
	var guns := Geo.new()
	for at: Vector3 in spots:
		for s: float in [-1.0, 1.0]:
			screens.box(at + Vector3(s * 0.255, 1.44, 0.0), Vector3(0.015, 0.3, 0.44), Color.WHITE)
			g.box(at + Vector3(s * 0.256, 1.13, -0.08), Vector3(0.015, 0.16, 0.18), Color.WHITE)
			for k: int in 2:
				var z := 0.2 - k * 0.44
				# holster, pistol grip and spout, hose in a loop to the foot of the pump
				guns.box(at + Vector3(s * 0.3, 1.02, z), Vector3(0.09, 0.2, 0.11), Color.WHITE)
				guns.tube(at + Vector3(s * 0.31, 1.08, z), at + Vector3(s * 0.24, 1.2, z), 0.022, 0.018, 6, Color.WHITE)
				var path: Array[Vector3] = [Vector3(s * 0.34, 0.96, z), Vector3(s * 0.42, 0.62, z + 0.04),
						Vector3(s * 0.4, 0.36, z), Vector3(s * 0.33, 0.33, z - 0.07), Vector3(s * 0.28, 0.5, z - 0.1),
						Vector3(s * 0.27, 1.6, z - 0.1)]
				for i: int in path.size() - 1:
					hoses.tube(at + path[i], at + path[i + 1], 0.018, 0.018, 5, Color.WHITE)
	g.commit(result, steel)
	screens.commit(result, _flat("station_screen", Color(0.015, 0.03, 0.04), 0.06, 0.4))
	hoses.commit(result, rubber)
	guns.commit(result, dark)
	# bollards that guard the islands
	var posts := Geo.new()
	var caps := Geo.new()
	for x: float in [-3.3, 3.3]:
		for z: float in [-3.95, 1.95]:
			for dx: float in [-0.45, 0.45]:
				posts.tube(Vector3(x + dx, 0.15, z), Vector3(x + dx, 0.85, z), 0.065, 0.065, 8, Color.WHITE)
				caps.tube(Vector3(x + dx, 0.85, z), Vector3(x + dx, 0.95, z), 0.068, 0.04, 8, Color.WHITE, 0.0, true)
	posts.commit(result, steel)
	caps.commit(result, dark)


static func _shop(result: ArrayMesh, near: bool, main: Material, stripe: Material, dark: Material) -> void:
	var g := Geo.new()
	var render := Color(0.5, 0.48, 0.43)
	# back, ends and the pier by the door; the front is glass
	g.box(Vector3(0.0, 1.75, 8.25), Vector3(12.0, 3.5, 0.2), render)
	for x: float in [-5.9, 5.9]:
		g.box(Vector3(x, 1.75, 6.2), Vector3(0.22, 3.5, 4.4), render)
	g.box(Vector3(4.15, 1.75, 4.1), Vector3(0.4, 3.5, 0.2), render)
	g.box(Vector3(5.65, 1.75, 4.1), Vector3(0.5, 3.5, 0.2), render)
	g.box(Vector3(-0.9, 3.1, 4.1), Vector3(9.8, 0.75, 0.2), render)
	g.commit(result, _wall("plaster"))
	g.box(Vector3(-0.9, 0.17, 4.08), Vector3(9.8, 0.34, 0.24), Color(0.17, 0.165, 0.15))
	g.commit(result, _wall("concrete"))
	g.box(Vector3(0.0, 3.62, 6.1), Vector3(12.5, 0.3, 4.8), Color.WHITE)
	g.box(Vector3(0.0, 3.1, 3.6), Vector3(12.2, 0.1, 0.8), Color.WHITE)
	g.commit(result, main)
	g.box(Vector3(0.0, 3.43, 3.74), Vector3(12.52, 0.08, 0.04), Color.WHITE)
	g.commit(result, stripe)
	g.box(Vector3(0.0, 0.12, 6.2), Vector3(11.6, 0.1, 4.2), Color.WHITE)
	g.box(Vector3(0.0, 2.75, 8.12), Vector3(11.6, 1.5, 0.06), Color.WHITE)
	g.box(Vector3(0.0, 2.68, 6.2), Vector3(11.6, 0.06, 4.2), Color.WHITE)
	g.commit(result, _flat("station_room", Color(0.32, 0.29, 0.24), 0.9, 0.0, "room"))
	if near:
		# shelves with goods and a counter
		for x: float in [-4.4, -2.4, -0.4, 1.6]:
			g.box(Vector3(x, 0.9, 6.5), Vector3(1.5, 1.5, 0.45), Color.WHITE)
		g.box(Vector3(4.6, 0.65, 5.3), Vector3(1.9, 1.0, 0.7), Color.WHITE)
		g.commit(result, dark)
		var rng := RandomNumberGenerator.new()
		rng.seed = 5
		var goods: Array[Geo] = []
		for i: int in GOODS.size():
			goods.append(Geo.new())
		for x: float in [-4.4, -2.4, -0.4, 1.6]:
			for row: int in 4:
				var at := -0.7
				while at < 0.68:
					var width := rng.randf_range(0.09, 0.24)
					var tall := rng.randf_range(0.14, 0.27)
					goods[rng.randi() % GOODS.size()].box(Vector3(x + at + width * 0.5, 0.35 + row * 0.36 + tall * 0.5, 6.25),
							Vector3(width * 0.9, tall, 0.06), Color.WHITE)
					at += width
		for i: int in GOODS.size():
			goods[i].commit(result, _flat("station_goods_%d" % i, GOODS[i], 0.5, 0.0, "goods"))
		for i: int in 9:
			g.box(Vector3(-5.75 + i * 1.22, 1.53, 4.06), Vector3(0.07, 2.4, 0.09), Color.WHITE)
		for y: float in [0.37, 2.3, 2.7]:
			g.box(Vector3(-0.9, y, 4.06), Vector3(9.8, 0.07, 0.09), Color.WHITE)
		for x: float in [4.4, 4.9, 5.4]:
			g.box(Vector3(x, 1.2, 4.05), Vector3(0.07, 2.4, 0.09), Color.WHITE)
		g.box(Vector3(4.9, 2.42, 4.05), Vector3(1.07, 0.09, 0.09), Color.WHITE)
		g.box(Vector3(4.78, 1.1, 3.99), Vector3(0.04, 0.5, 0.05), Color.WHITE)
		g.commit(result, _flat("station_frame", Color(0.09, 0.095, 0.1), 0.35, 0.7))
	for pane: Array in [[-5.75, 4.01], [4.38, 5.42]]:
		g.quad(Vector3(pane[1], 0.34, 4.07), Vector3(pane[0], 0.34, 4.07), Vector3(pane[0], 2.72, 4.07),
				Vector3(pane[1], 2.72, 4.07), Color.WHITE, [], Vector3.FORWARD)
	g.commit(result, _glass())


static func _pylon(result: ArrayMesh, near: bool, variant: int, main: Material, second: Material,
		stripe: Material, steel: Material, dark: Material) -> void:
	var g := Geo.new()
	g.box(Vector3(8.6, 3.75, -6.2), Vector3(1.9, 4.9, 0.34), Color.WHITE)
	g.commit(result, main)
	g.box(Vector3(8.6, 6.5, -6.2), Vector3(2.02, 0.6, 0.42), Color.WHITE)
	g.commit(result, second)
	g.box(Vector3(8.6, 6.17, -6.2), Vector3(1.98, 0.07, 0.4), Color.WHITE)
	g.commit(result, stripe)
	for x: float in [7.9, 9.3]:
		g.box(Vector3(x, 0.7, -6.2), Vector3(0.16, 1.3, 0.16), Color.WHITE)
	g.commit(result, steel)
	g.box(Vector3(8.6, 0.12, -6.2), Vector3(2.2, 0.24, 0.7), Color(0.28, 0.27, 0.25))
	g.commit(result, _wall("concrete"))
	for side: float in [-1.0, 1.0]:
		for row: int in 3:
			g.box(Vector3(8.6, 5.25 - row * 1.25, -6.2 + side * 0.18), Vector3(1.66, 0.9, 0.02), Color.WHITE)
	g.commit(result, dark)
	if not near:
		return
	var prices: Array = [[1, 7, 9], [1, 8, 5], [1, 6, 9]]
	for side: float in [-1.0, 1.0]:
		for row: int in 3:
			var at := Vector3(8.6, 5.25 - row * 1.25, -6.2 + side * 0.2)
			for i: int in 3:
				# read from the front of each side: x runs the other way on the back
				_digit(g, at + Vector3(-side * (0.5 - i * 0.42 - (0.08 if i > 0 else 0.0)), 0.0, 0.0), prices[row][i])
			g.box(at + Vector3(-side * 0.26, -0.28, 0.0), Vector3(0.07, 0.07, 0.012), Color.WHITE)
	g.commit(result, _flat("station_digit", Color(0.95, 0.9, 0.75), 0.4, 0.0, "digit"))


## Air and vacuum stand, bins, a rack and a bucket for the windscreen at each island.
static func _yard(result: ArrayMesh, second: Material, stripe: Material, steel: Material, dark: Material,
		rubber: Material) -> void:
	var g := Geo.new()
	g.box(Vector3(-8.6, 0.75, 3.2), Vector3(0.55, 1.4, 0.45), Color.WHITE)
	g.box(Vector3(-8.6, 0.6, 4.4), Vector3(0.8, 1.1, 0.6), Color.WHITE)
	g.commit(result, second)
	g.box(Vector3(-8.6, 1.52, 3.2), Vector3(0.6, 0.14, 0.5), Color.WHITE)
	g.box(Vector3(-8.6, 1.22, 4.4), Vector3(0.84, 0.14, 0.64), Color.WHITE)
	g.commit(result, stripe)
	g.box(Vector3(-8.31, 1.15, 3.2), Vector3(0.02, 0.22, 0.28), Color.WHITE)
	for x: float in [-3.3, 3.3]:
		g.box(Vector3(x, 0.55, -1.75), Vector3(0.34, 0.66, 0.34), Color.WHITE)
	for x: float in [-6.6, 2.9]:
		g.box(Vector3(x, 0.55, 3.75), Vector3(0.5, 1.0, 0.5), Color.WHITE)
	g.box(Vector3(-7.4, 0.75, 5.0), Vector3(1.1, 1.4, 0.5), Color.WHITE)
	g.commit(result, dark)
	var last := Vector3(-8.3, 1.3, 3.2)
	for i: int in range(1, 25):
		var a := i * 0.55
		var next := Vector3(-8.28 + 0.01 * i / 24.0, 0.85 + sin(a) * 0.22, 3.2 + cos(a) * 0.22)
		g.tube(last, next, 0.016, 0.016, 5, Color.WHITE)
		last = next
	g.commit(result, rubber)
	for x: float in [-6.6, 2.9]:
		g.box(Vector3(x, 1.09, 3.75), Vector3(0.56, 0.08, 0.56), Color.WHITE)
	for y: float in [0.5, 0.95, 1.4]:
		g.box(Vector3(-7.4, y, 4.73), Vector3(1.06, 0.04, 0.05), Color.WHITE)
	g.commit(result, steel)


## A digit of seven bars, 0.3 x 0.62 m, upright in the XY plane.
static func _digit(g: Geo, at: Vector3, value: int) -> void:
	var bars: Array = [[0.0, 0.3, true], [0.14, 0.15, false], [0.14, -0.15, false], [0.0, -0.3, true],
			[-0.14, -0.15, false], [-0.14, 0.15, false], [0.0, 0.0, true]]
	var back := 1.0 if at.z > -6.2 else -1.0
	for i: int in DIGITS[value]:
		var bar: Array = bars[i]
		g.box(at + Vector3(float(bar[0]) * back, bar[1], 0.0),
				Vector3(0.28, 0.065, 0.012) if bar[2] else Vector3(0.065, 0.26, 0.012), Color.WHITE)
