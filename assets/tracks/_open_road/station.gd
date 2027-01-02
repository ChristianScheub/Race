extends RefCounted
## A petrol station without a brand: canopy on posts over two islands with four pumps, a shop with a
## glass front and a price pylon. Origin at the middle of the forecourt, -Z towards the road.
## Footprint 20 x 17 m. Two colour schemes (variant): blue and white, yellow and red.

const Geo := preload("geo.gd")

## Where the light under the canopy sits, for the night preset.
const LAMP_HEAD := Vector3(0.0, 4.6, -1.0)

const SCHEMES: Array = [[Color(0.015, 0.09, 0.3), Color(0.72, 0.73, 0.74)],
		[Color(0.8, 0.5, 0.012), Color(0.35, 0.018, 0.012)]]
## Which of the seven segments each digit lights: top, top right, bottom right, bottom, bottom left,
## top left, middle.
const DIGITS: Dictionary = {1: [1, 2], 5: [0, 5, 6, 2, 3], 6: [0, 5, 4, 3, 2, 6], 7: [0, 1, 2],
		8: [0, 1, 2, 3, 4, 5, 6], 9: [0, 1, 5, 6, 2, 3]}
## Emission of the lit parts: by day, by night.
const GLOW: Dictionary = {"panel": [0.15, 3.0], "shop": [0.05, 2.8], "digit": [0.5, 2.5], "sign": [0.0, 1.4]}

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
			m.emission = colour if glow != "shop" else Color(1.0, 0.86, 0.62)
			m.emission_energy_multiplier = GLOW[glow][0]
			m.set_meta("glow", glow)
		_materials[name] = m
	return _materials[name]


static func set_preset(night: bool) -> void:
	for m: StandardMaterial3D in _materials.values():
		if m.has_meta("glow"):
			m.emission_energy_multiplier = GLOW[m.get_meta("glow")][1 if night else 0]


static func mesh(lod: int, variant: int) -> Mesh:
	var result := ArrayMesh.new()
	var main: Color = SCHEMES[variant][0]
	var second: Color = SCHEMES[variant][1]
	var near := lod == 0
	var g := Geo.new()
	# forecourt: sunk deep, so that it does not float on uneven ground
	g.box(Vector3(0.0, -0.35, 0.5), Vector3(20.0, 0.8, 16.0), Color.WHITE)
	g.commit(result, _flat("station_ground", Color(0.16, 0.16, 0.16), 0.85))
	for x: float in [-3.3, 3.3]:
		g.box(Vector3(x, 0.14, -1.0), Vector3(1.1, 0.16, 5.0), Color.WHITE)
	g.commit(result, _flat("station_kerb", Color(0.42, 0.41, 0.39), 0.8))
	# canopy
	for x: float in [-3.3, 3.3]:
		g.box(Vector3(x, 2.5, -1.0), Vector3(0.28, 4.7, 0.28), Color.WHITE)
	g.commit(result, _flat("station_steel", Color(0.6, 0.61, 0.62), 0.35, 0.6))
	g.box(Vector3(0.0, 5.2, -1.0), Vector3(11.4, 0.62, 7.4), Color.WHITE)
	g.commit(result, _flat("station_main_%d" % variant, main, 0.35, 0.0, "sign"))
	g.box(Vector3(0.0, 5.06, -1.0), Vector3(11.46, 0.14, 7.46), Color.WHITE)
	g.box(Vector3(0.0, 5.53, -1.0), Vector3(11.5, 0.07, 7.5), Color.WHITE)
	g.commit(result, _flat("station_second_%d" % variant, second, 0.35, 0.0, "sign"))
	g.box(Vector3(0.0, 4.86, -1.0), Vector3(11.1, 0.06, 7.1), Color.WHITE)
	g.commit(result, _flat("station_soffit", Color(0.68, 0.69, 0.68), 0.6))
	if near:
		for x: float in [-3.3, 0.0, 3.3]:
			for z: float in [-2.8, 0.8]:
				g.box(Vector3(x, 4.82, z), Vector3(1.0, 0.03, 0.55), Color.WHITE)
		g.commit(result, _flat("station_panel", Color(0.92, 0.93, 0.9), 0.4, 0.0, "panel"))
	# pumps, two on each island
	for x: float in [-3.3, 3.3]:
		for z: float in [-2.4, 0.4]:
			g.box(Vector3(x, 0.92, z), Vector3(0.52, 1.4, 0.82), Color.WHITE)
	g.commit(result, _flat("station_pump", Color(0.74, 0.75, 0.75), 0.3, 0.2))
	for x: float in [-3.3, 3.3]:
		for z: float in [-2.4, 0.4]:
			g.box(Vector3(x, 1.74, z), Vector3(0.58, 0.26, 0.88), Color.WHITE)
	g.commit(result, _flat("station_main_%d" % variant, main, 0.35, 0.0, "sign"))
	if near:
		var hoses := Geo.new()
		for x: float in [-3.3, 3.3]:
			for z: float in [-2.4, 0.4]:
				for s: float in [-1.0, 1.0]:
					g.box(Vector3(x + s * 0.265, 1.32, z), Vector3(0.015, 0.3, 0.46), Color.WHITE)
					hoses.box(Vector3(x + s * 0.29, 0.98, z + 0.26), Vector3(0.07, 0.24, 0.1), Color.WHITE)
					hoses.tube(Vector3(x + s * 0.3, 0.9, z + 0.28), Vector3(x + s * 0.36, 0.42, z + 0.02), 0.022, 0.022, 5,
							Color.WHITE)
					hoses.tube(Vector3(x + s * 0.36, 0.42, z + 0.02), Vector3(x + s * 0.28, 1.5, z - 0.3), 0.022, 0.022, 5,
							Color.WHITE)
		g.commit(result, _flat("station_screen", Color(0.02, 0.025, 0.03), 0.1, 0.3))
		hoses.commit(result, _flat("station_rubber", Color(0.015, 0.015, 0.016), 0.6))
	# shop behind the pumps
	g.box(Vector3(0.0, 1.75, 6.2), Vector3(12.0, 3.5, 4.4), Color.WHITE)
	g.commit(result, _flat("station_wall", Color(0.66, 0.65, 0.61), 0.85))
	g.box(Vector3(0.0, 3.62, 6.0), Vector3(12.5, 0.34, 5.0), Color.WHITE)
	g.commit(result, _flat("station_main_%d" % variant, main, 0.35, 0.0, "sign"))
	g.box(Vector3(-0.9, 1.55, 3.975), Vector3(9.4, 2.5, 0.05), Color.WHITE)
	g.commit(result, _flat("station_glass", Color(0.03, 0.045, 0.055), 0.05, 0.6, "shop"))
	if near:
		for i: int in 9:
			g.box(Vector3(-5.6 + i * 1.175, 1.55, 3.94), Vector3(0.07, 2.56, 0.06), Color.WHITE)
		for y: float in [0.28, 2.3, 2.82]:
			g.box(Vector3(-0.9, y, 3.94), Vector3(9.47, 0.07, 0.06), Color.WHITE)
		g.box(Vector3(5.0, 1.15, 3.95), Vector3(1.1, 2.2, 0.08), Color.WHITE)
		g.commit(result, _flat("station_frame", Color(0.1, 0.11, 0.12), 0.4, 0.5))
	# price pylon at the front right corner
	g.box(Vector3(8.6, 3.6, -6.2), Vector3(1.9, 5.2, 0.34), Color.WHITE)
	g.commit(result, _flat("station_main_%d" % variant, main, 0.35, 0.0, "sign"))
	g.box(Vector3(8.6, 6.5, -6.2), Vector3(2.0, 0.6, 0.42), Color.WHITE)
	g.commit(result, _flat("station_second_%d" % variant, second, 0.35, 0.0, "sign"))
	for x: float in [7.9, 9.3]:
		g.box(Vector3(x, 0.5, -6.2), Vector3(0.18, 1.1, 0.18), Color.WHITE)
	g.commit(result, _flat("station_steel", Color(0.6, 0.61, 0.62), 0.35, 0.6))
	for side: float in [-1.0, 1.0]:
		for row: int in 3:
			g.box(Vector3(8.6, 5.15 - row * 1.35, -6.2 + side * 0.18), Vector3(1.66, 0.95, 0.02), Color.WHITE)
	g.commit(result, _flat("station_board", Color(0.012, 0.012, 0.014), 0.5))
	if near:
		var prices: Array = [[1, 7, 9], [1, 8, 5], [1, 6, 9]]
		for side: float in [-1.0, 1.0]:
			for row: int in 3:
				var at := Vector3(8.6, 5.15 - row * 1.35, -6.2 + side * 0.2)
				for i: int in 3:
					# read from the front of each side: x runs the other way on the back
					_digit(g, at + Vector3(-side * (0.5 - i * 0.42 - (0.08 if i > 0 else 0.0)), 0.0, 0.0), prices[row][i])
				g.box(at + Vector3(-side * 0.26, -0.28, 0.0), Vector3(0.07, 0.07, 0.012), Color.WHITE)
		g.commit(result, _flat("station_digit", Color(0.95, 0.9, 0.75), 0.4, 0.0, "digit"))
	return result


## A digit of seven bars, 0.3 x 0.62 m, upright in the XY plane.
static func _digit(g: Geo, at: Vector3, value: int) -> void:
	var bars: Array = [[0.0, 0.3, true], [0.14, 0.15, false], [0.14, -0.15, false], [0.0, -0.3, true],
			[-0.14, -0.15, false], [-0.14, 0.15, false], [0.0, 0.0, true]]
	var back := 1.0 if at.z > -6.2 else -1.0
	for i: int in DIGITS[value]:
		var bar: Array = bars[i]
		g.box(at + Vector3(float(bar[0]) * back, bar[1], 0.0),
				Vector3(0.28, 0.065, 0.012) if bar[2] else Vector3(0.065, 0.26, 0.012), Color.WHITE)
