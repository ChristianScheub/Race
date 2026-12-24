class_name TestTrack
extends Node3D
## A closed test loop for the driving package: asphalt, kerbs, barriers, lamp
## posts and an evening sky. Used until a real track is there, and by tests.

const ROAD_WIDTH: float = 14.0
const BARRIER_OFFSET: float = 9.5
const SPACING: float = 5.0

## Points in driving direction, about 5 m apart, like the track data files.
var centerline := PackedVector3Array()


func _ready() -> void:
	centerline = build_centerline()
	_build_sky()
	_build_ground()
	_build_road()
	_build_barriers()
	_build_lamps()


## Two long straights joined by a wide and a tight end with an S bend.
static func build_centerline() -> PackedVector3Array:
	var curve := Curve3D.new()
	var corners: Array[Vector3] = [Vector3(0, 0, 250), Vector3(0, 0, -250), Vector3(60, 0, -330),
			Vector3(160, 0, -300), Vector3(190, 0, -180), Vector3(140, 0, -60), Vector3(190, 0, 60),
			Vector3(190, 0, 240), Vector3(100, 0, 330)]
	var count: int = corners.size()
	for i in count + 1:
		var here: Vector3 = corners[i % count]
		var handle: Vector3 = (corners[(i + 1) % count] - corners[(i + count - 1) % count]) / 6.0
		curve.add_point(here, -handle, handle)
	var length: float = curve.get_baked_length()
	var steps: int = int(round(length / SPACING))
	var points := PackedVector3Array()
	for i in steps:
		points.append(curve.sample_baked(length * i / steps, true))
	return points


## Start position a little behind the line, facing along the road.
func start_transform() -> Transform3D:
	var from: Vector3 = centerline[0]
	var direction: Vector3 = (centerline[1] - from).normalized()
	return Transform3D(Basis.looking_at(direction), from + Vector3(0.0, 0.05, 0.0))


func _side(index: int) -> Vector3:
	var count: int = centerline.size()
	var direction: Vector3 = (centerline[(index + 1) % count] - centerline[(index + count - 1) % count]).normalized()
	return direction.cross(Vector3.UP)


func _build_sky() -> void:
	var sky_material := ProceduralSkyMaterial.new()
	sky_material.sky_top_color = Color("#27406e")
	sky_material.sky_horizon_color = Color("#e3a374")
	sky_material.ground_horizon_color = Color("#6d5a55")
	sky_material.ground_bottom_color = Color("#1c1a1c")
	sky_material.sun_angle_max = 8.0
	var sky := Sky.new()
	sky.sky_material = sky_material
	var environment := Environment.new()
	environment.background_mode = Environment.BG_SKY
	environment.sky = sky
	environment.tonemap_mode = Environment.TONE_MAPPER_AGX
	environment.tonemap_exposure = 1.15
	environment.glow_enabled = true
	environment.glow_hdr_threshold = 1.2
	environment.fog_enabled = true
	environment.fog_light_color = Color("#b98a70")
	environment.fog_density = 0.0009
	environment.fog_sky_affect = 0.2
	var world := WorldEnvironment.new()
	world.environment = environment
	add_child(world)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-24.0, 55.0, 0.0)
	sun.light_color = Color("#ffd0a0")
	sun.light_energy = 1.6
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 120.0
	add_child(sun)


func _noise_material(dark: Color, light: Color, metres_per_tile: float, roughness: float,
		bump: float) -> StandardMaterial3D:
	var noise := FastNoiseLite.new()
	noise.seed = 21
	noise.frequency = 0.09
	noise.fractal_octaves = 5
	var ramp := Gradient.new()
	ramp.colors = PackedColorArray([dark, light])
	var albedo := NoiseTexture2D.new()
	albedo.width = 512
	albedo.height = 512
	albedo.seamless = true
	albedo.noise = noise
	albedo.color_ramp = ramp
	var normal := NoiseTexture2D.new()
	normal.width = 512
	normal.height = 512
	normal.seamless = true
	normal.noise = noise
	normal.as_normal_map = true
	normal.bump_strength = bump
	var material := StandardMaterial3D.new()
	material.albedo_texture = albedo
	material.normal_enabled = true
	material.normal_texture = normal
	material.roughness = roughness
	material.uv1_scale = Vector3.ONE / metres_per_tile
	material.uv1_triplanar = true
	material.uv1_world_triplanar = true
	return material


func _build_ground() -> void:
	var body := StaticBody3D.new()
	body.name = "Ground"
	var shape := CollisionShape3D.new()
	shape.shape = WorldBoundaryShape3D.new()
	body.add_child(shape)
	add_child(body)
	var plane := PlaneMesh.new()
	plane.size = Vector2(3000.0, 3000.0)
	plane.material = _noise_material(Color("#2b2a20"), Color("#56503c"), 14.0, 0.95, 6.0)
	var mesh := MeshInstance3D.new()
	mesh.mesh = plane
	mesh.position.y = -0.02
	add_child(mesh)


## A ribbon following the centreline, between two offsets to the right of it.
func _ribbon(left: float, right: float, height: float, material: Material,
		every_other: int = 0) -> void:
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	tool.set_normal(Vector3.UP)
	var count: int = centerline.size()
	for i in count:
		if every_other > 0 and i % 2 != every_other - 1:
			continue
		var j: int = (i + 1) % count
		var up := Vector3(0.0, height, 0.0)
		var a: Vector3 = centerline[i] + _side(i) * left + up
		var b: Vector3 = centerline[i] + _side(i) * right + up
		var c: Vector3 = centerline[j] + _side(j) * right + up
		var d: Vector3 = centerline[j] + _side(j) * left + up
		for corner: Vector3 in [a, c, b, a, d, c]:
			tool.add_vertex(corner)
	var mesh := MeshInstance3D.new()
	mesh.mesh = tool.commit()
	mesh.material_override = material
	mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mesh)


func _flat(color: Color, roughness: float) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.albedo_color = color
	material.roughness = roughness
	material.cull_mode = BaseMaterial3D.CULL_DISABLED
	return material


func _build_road() -> void:
	var half: float = ROAD_WIDTH * 0.5
	var asphalt := _noise_material(Color("#17181a"), Color("#2c2d30"), 3.0, 0.62, 3.0)
	asphalt.cull_mode = BaseMaterial3D.CULL_DISABLED
	_ribbon(-half, half, 0.0, asphalt)
	var rubber := _flat(Color(0.02, 0.02, 0.02, 0.35), 0.5)
	rubber.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_ribbon(-2.6, -1.2, 0.004, rubber)
	_ribbon(1.0, 2.4, 0.004, rubber)
	var white := _flat(Color("#cfcfc8"), 0.6)
	_ribbon(-half + 0.25, -half + 0.45, 0.008, white)
	_ribbon(half - 0.45, half - 0.25, 0.008, white)
	_ribbon(-0.08, 0.08, 0.008, white, 1)
	for sign_x: float in [-1.0, 1.0]:
		_ribbon(sign_x * half - 0.45, sign_x * half + 0.45, 0.012, _flat(Color("#9d1c1c"), 0.55), 1)
		_ribbon(sign_x * half - 0.45, sign_x * half + 0.45, 0.012, _flat(Color("#d6d6d0"), 0.55), 2)


func _build_barriers() -> void:
	var concrete := _noise_material(Color("#6f6c66"), Color("#9a968d"), 2.0, 0.85, 4.0)
	var profile := BoxMesh.new()
	profile.size = Vector3(0.4, 0.9, 1.0)
	profile.material = concrete
	var count: int = centerline.size()
	var body := StaticBody3D.new()
	body.name = "Barriers"
	add_child(body)
	var multimesh := MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.mesh = profile
	multimesh.instance_count = count * 2
	var index: int = 0
	for sign_x: float in [-1.0, 1.0]:
		for i in count:
			var j: int = (i + 1) % count
			var a: Vector3 = centerline[i] + _side(i) * BARRIER_OFFSET * sign_x
			var b: Vector3 = centerline[j] + _side(j) * BARRIER_OFFSET * sign_x
			var length: float = a.distance_to(b) + 0.06
			var at := Transform3D(Basis.looking_at((b - a).normalized()), (a + b) * 0.5 + Vector3(0, 0.45, 0))
			multimesh.set_instance_transform(index,
					Transform3D(at.basis * Basis.from_scale(Vector3(1, 1, length - 0.12)), at.origin))
			index += 1
			var box := BoxShape3D.new()
			box.size = Vector3(0.4, 1.4, length)
			var collision := CollisionShape3D.new()
			collision.shape = box
			collision.transform = at.translated(Vector3(0, 0.25, 0))
			body.add_child(collision)
	var instance := MultiMeshInstance3D.new()
	instance.multimesh = multimesh
	add_child(instance)


## Close, regular objects beside the road carry the feeling of speed (UX T3).
func _build_lamps() -> void:
	var metal := _flat(Color("#3b3d42"), 0.45)
	metal.metallic = 0.8
	var pole := CylinderMesh.new()
	pole.top_radius = 0.07
	pole.bottom_radius = 0.11
	pole.height = 6.0
	pole.material = metal
	var head := BoxMesh.new()
	head.size = Vector3(0.7, 0.14, 0.3)
	var glow := _flat(Color("#ffdca8"), 0.3)
	glow.emission_enabled = true
	glow.emission = Color("#ffc878")
	glow.emission_energy_multiplier = 4.0
	head.material = glow
	for i in range(0, centerline.size(), 4):
		var side: Vector3 = _side(i)
		for part: Array in [[pole, 3.0, BARRIER_OFFSET + 0.8], [head, 6.0, BARRIER_OFFSET + 0.5]]:
			var mesh := MeshInstance3D.new()
			mesh.mesh = part[0]
			mesh.transform = Transform3D(Basis.looking_at(side),
					centerline[i] + side * float(part[2]) + Vector3(0, part[1], 0))
			add_child(mesh)
