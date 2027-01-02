class_name TrackWorld
extends RefCounted
## The scenery of a race: the track model with its environment scene, or a
## simple built road while the tracks package has not delivered.


## `start` (track coordinates): where the player begins; long tracks load what is around it.
static func build(track: Dictionary, path: TrackPath, start := Vector3.ZERO) -> Node3D:
	var model: String = str(track["model"])
	if ResourceLoader.exists(model):
		var world := Node3D.new()
		var scene: Node = Models.load_scene(model).instantiate()
		if scene.has_method("prepare"):
			scene.call("prepare", track, start)
		world.add_child(scene)
		var environment: String = model.get_basename() + "_env.tscn"
		if ResourceLoader.exists(environment):
			world.add_child(Models.load_scene(environment).instantiate())
		else:
			_light(world, str(track["environment"]))
		return world
	return _built(track, path)


## Passes the graphics setting on to the lighting of a delivered track.
static func set_quality(world: Node, level: String) -> void:
	var wanted: String = "high" if level == "ultra" else level
	for node: Node in world.find_children("*", "Node3D", true, false):
		if node.has_method("_apply") and "quality" in node:
			node.set("quality", wanted)


## Night and rain for a track lit by the road kit (call once the world is in the tree).
static func set_night(world: Node) -> void:
	var kit: GDScript = load("res://assets/tracks/_open_road/kit.gd")
	for node: Node in world.find_children("KitLighting", "", true, false):
		kit.call("apply_lighting", node.get_parent(), "night_rain")


## On a wet road at night the car's lamps need far more power to show as two soft cones.
static func widen_headlights(visuals: Node) -> void:
	for light: Node in visuals.find_children("*", "SpotLight3D", true, false):
		var lamp := light as SpotLight3D
		lamp.light_energy = 75.0
		lamp.spot_range = 60.0
		lamp.spot_angle = 24.0
		lamp.spot_angle_attenuation = 1.2
		lamp.spot_attenuation = 1.1
		lamp.rotation_degrees.x = -4.0
		lamp.light_specular = 0.2
		lamp.add_to_group("kit_headlights")  # the road kit draws their cones on the wet road


## Beyond this distance rivals on a road-kit track are drawn with their light copy (9 thousand
## triangles), per quality level. ULTRA keeps the usual FarModel.DISTANCE.
const RIVAL_NEAR_M: Array[float] = [9.0, 9.0, 20.0]
## How readily the full model of a rival uses its coarser versions, per quality level.
const RIVAL_LOD_BIAS: Array[float] = [0.25, 0.25, 0.5]


static func lighten_rival(vehicle: Node) -> void:
	var level: int = Graphics.quality
	if level >= RIVAL_NEAR_M.size():
		return
	for node: Node in vehicle.find_children("*", "GeometryInstance3D", true, false):
		var part := node as GeometryInstance3D
		if is_equal_approx(part.visibility_range_end, FarModel.DISTANCE):
			part.visibility_range_end = RIVAL_NEAR_M[level]
			part.lod_bias = RIVAL_LOD_BIAS[level]
		elif is_equal_approx(part.visibility_range_begin, FarModel.DISTANCE):
			part.visibility_range_begin = RIVAL_NEAR_M[level]


## The player's car on a road-kit track: it stays at full detail (see VehicleVisuals.set_full_detail),
## but its shadow is cast by the light copy; the full model would spend the shadow budget on it.
static func lighten_player(vehicle: Vehicle, car: Dictionary) -> void:
	var visuals: VehicleVisuals = vehicle.get_visuals()
	var path: String = FarModel.path_for(car)
	if visuals == null or not CarVisual.uses_model(car) or not ResourceLoader.exists(path):
		return
	for node: Node in visuals.find_children("*", "GeometryInstance3D", true, false):
		var part := node as GeometryInstance3D
		part.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var copy: Node3D = Models.load_scene(path).instantiate()
	for node: Node in copy.find_children("*", "GeometryInstance3D", true, false):
		(node as GeometryInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
		(node as GeometryInstance3D).layers = VehicleVisuals.CAR_LAYER
	visuals.add_child(copy)


## At night every car shows white headlamps and bright tail lights: glowing lenses only, real lamps
## cost the phone too much.
static func glow_headlamps(visuals: Node) -> void:
	for node: Node in visuals.find_children("*", "MeshInstance3D", true, false):
		var part := node as MeshInstance3D
		if part.visibility_range_begin > 0.0:
			continue  # on the light copy of a car the number plate wears this material
		for surface: int in part.mesh.get_surface_count():
			var material := part.get_active_material(surface) as BaseMaterial3D
			if material == null:
				continue
			var slot: String = part.mesh.surface_get_material(surface).resource_name
			if slot == "light_rear" and not material.has_meta("night"):
				# each car's own material (see VehicleVisuals); braking still scales its energy
				material.set_meta("night", true)
				material.emission = Color(material.emission.r * 3.5, material.emission.g * 2.0, material.emission.b * 2.0)
			if slot != "light_front":
				continue
			var lit := material.duplicate() as BaseMaterial3D
			lit.emission_enabled = true
			lit.emission = Color("#eef3ff")
			lit.emission_energy_multiplier = 3.0
			part.set_surface_override_material(surface, lit)


static func _light(world: Node3D, mood: String) -> void:
	var colors: Array = {"night": ["#05070f", "#1c2244", "#9db4ff", 0.5],
		"sunset": ["#2b3566", "#f08a4b", "#ffb070", 1.4]}.get(mood, ["#3f6fb5", "#bcd3ee", "#fff2dc", 1.3])
	var sky_material := ProceduralSkyMaterial.new()
	sky_material.sky_top_color = Color(colors[0])
	sky_material.sky_horizon_color = Color(colors[1])
	sky_material.ground_horizon_color = Color(colors[1]).darkened(0.4)
	sky_material.ground_bottom_color = Color(colors[0]).darkened(0.6)
	var sky := Sky.new()
	sky.sky_material = sky_material
	var environment := Environment.new()
	environment.background_mode = Environment.BG_SKY
	environment.sky = sky
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	environment.ambient_light_energy = 1.6 if mood == "night" else 1.0
	environment.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	environment.glow_enabled = true
	var holder := WorldEnvironment.new()
	holder.environment = environment
	world.add_child(holder)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-35.0 if mood != "sunset" else -12.0, -40.0, 0.0)
	sun.light_color = Color(colors[2])
	sun.light_energy = colors[3]
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 120.0
	world.add_child(sun)


static func _material(color: Color, roughness: float, emission: float = 0.0) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.albedo_color = color
	material.roughness = roughness
	material.cull_mode = BaseMaterial3D.CULL_DISABLED
	if emission > 0.0:
		material.emission_enabled = true
		material.emission = color
		material.emission_energy_multiplier = emission
	return material


static func _built(track: Dictionary, path: TrackPath) -> Node3D:
	var world := Node3D.new()
	_light(world, str(track["environment"]))
	var half: float = path.width * 0.5
	var asphalt: StandardMaterial3D = _material(Color(0.09, 0.095, 0.11), 0.55)
	var noise := NoiseTexture2D.new()
	noise.seamless = true
	noise.noise = FastNoiseLite.new()
	noise.as_normal_map = true
	noise.bump_strength = 2.0
	asphalt.normal_enabled = true
	asphalt.normal_texture = noise
	asphalt.uv1_scale = Vector3(4.0, 1.0, 1.0)
	_ribbon(world, path, -half, half, 0.0, 0.0, asphalt, true)
	var verge: Color = {"night": Color(0.05, 0.055, 0.07), "sunset": Color(0.42, 0.26, 0.14)}.get(
			str(track["environment"]), Color(0.13, 0.2, 0.08))
	_ribbon(world, path, -half - 30.0, -half, -0.02, -0.02, _material(verge, 0.95), true)
	_ribbon(world, path, half, half + 30.0, -0.02, -0.02, _material(verge, 0.95), true)
	var white: StandardMaterial3D = _material(Color(0.85, 0.85, 0.82), 0.6)
	for side: float in [-1.0, 1.0]:
		var at: float = side * (half - 0.35)
		_ribbon(world, path, at - 0.09, at + 0.09, 0.012, 0.012, white, false)
		var wall: float = side * (half + 1.2)
		_ribbon(world, path, wall, wall, 0.0, 1.0, _material(Color(0.5, 0.52, 0.56), 0.4), true)
		_ribbon(world, path, wall - side * 0.02, wall - side * 0.02, 0.78, 0.92,
				_material(Color(1.0, 0.45, 0.1), 0.3, 1.2 if track["environment"] == "night" else 0.0), false)
	var post := CylinderMesh.new()
	post.top_radius = 0.09
	post.bottom_radius = 0.12
	post.height = 6.0
	post.material = _material(Color(0.2, 0.22, 0.25), 0.4)
	var lamp := SphereMesh.new()
	lamp.radius = 0.28
	lamp.height = 0.56
	lamp.material = _material(Color(1.0, 0.82, 0.55), 0.3, 4.0 if track["environment"] == "night" else 0.3)
	var count: int = int(path.length / 24.0)
	for mesh: Mesh in [post, lamp]:
		var multi := MultiMesh.new()
		multi.transform_format = MultiMesh.TRANSFORM_3D
		multi.mesh = mesh
		multi.instance_count = count
		for i in count:
			var s: float = i * 24.0
			var side: float = 1.0 if i % 2 == 0 else -1.0
			var up: float = 3.0 if mesh == post else 6.1
			multi.set_instance_transform(i, Transform3D(Basis.IDENTITY,
					path.sample(s) + path.right(s) * side * (half + 2.2) + Vector3.UP * up))
		var instance := MultiMeshInstance3D.new()
		instance.multimesh = multi
		world.add_child(instance)
	return world


## A strip along the path between two side offsets and heights.
static func _ribbon(world: Node3D, path: TrackPath, from: float, to: float, from_up: float,
		to_up: float, material: Material, solid: bool) -> void:
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	var n: int = path.size()
	var last: int = n if path.closed else n - 1
	var v: float = 0.0
	for i in last:
		var j: int = (i + 1) % n
		var a: Vector3 = path.points[i]
		var b: Vector3 = path.points[j]
		var ra: Vector3 = path.right(path.distance_of(i))
		var rb: Vector3 = path.right(path.distance_of(j))
		var length: float = a.distance_to(b) / 6.0
		var quad: Array = [a + ra * from + Vector3.UP * from_up, a + ra * to + Vector3.UP * to_up,
				b + rb * to + Vector3.UP * to_up, b + rb * from + Vector3.UP * from_up]
		var uv: Array = [Vector2(0, v), Vector2(1, v), Vector2(1, v + length), Vector2(0, v + length)]
		for k: int in [0, 1, 2, 0, 2, 3]:
			tool.set_uv(uv[k])
			tool.add_vertex(quad[k])
		v += length
	tool.index()
	tool.generate_normals()
	tool.generate_tangents()
	tool.set_material(material)
	var instance := MeshInstance3D.new()
	instance.mesh = tool.commit()
	world.add_child(instance)
	if solid:
		var body := StaticBody3D.new()
		var shape := CollisionShape3D.new()
		var concave: ConcavePolygonShape3D = instance.mesh.create_trimesh_shape()
		concave.backface_collision = true
		shape.shape = concave
		body.add_child(shape)
		world.add_child(body)
