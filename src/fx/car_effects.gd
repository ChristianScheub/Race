class_name CarEffects
extends Node3D
## Tyre smoke, skid marks, sparks on impact and nitro flames.

const MARK_SEGMENTS: int = 400
const MARK_WIDTH: float = 0.32
const FLAME_SHADER := preload("res://src/fx/nitro_flipbook.gdshader")
## Rendered with tools/blender/fx/render_flipbooks.py.
const FLAME_FRAMES := preload("res://src/fx/textures/nitro_flame.png")
const SMOKE_FRAMES := preload("res://src/fx/textures/smoke.png")
const FLAME_LENGTH: float = 1.6
## The flames dip a little, so the chase camera sees their length and not only
## their round end.
const FLAME_DIP_DEG: float = 11.0

var _vehicle: Vehicle
var _smoke: Array[GPUParticles3D] = []
var _flames: Array[Node3D] = []
var _flame_light := OmniLight3D.new()
var _sparks: GPUParticles3D
var _marks := ImmediateMesh.new()
var _mark_instance := MeshInstance3D.new()
## Ring buffer of quads: four corners each.
var _quads: Array[PackedVector3Array] = []
var _quad_next: int = 0
var _last_edge: Array[PackedVector3Array] = [PackedVector3Array(), PackedVector3Array()]
var _marks_dirty: bool = false
## Physics frames until the last particle is gone.
var _airborne: int = 0

static var _puff: Texture2D


func build(vehicle: Vehicle, visuals: VehicleVisuals) -> void:
	_vehicle = vehicle
	name = "Effects"
	if _puff == null:
		_puff = _soft_noise_texture()
	var specs: DriveSpecs = vehicle.get_specs()
	var rear: float = specs.wheelbase * 0.5
	for x: float in [-1.0, 1.0]:
		var smoke := _smoke_emitter()
		smoke.position = Vector3(x * specs.track_width * 0.5, 0.15, rear + 0.15)
		add_child(smoke)
		_smoke.append(smoke)
		var flame := _flame(x * 2.3)
		flame.position = Vector3(x * 0.54, 0.4, visuals.rear_z - 0.04)
		add_child(flame)
		_flames.append(flame)
	_flame_light.position = Vector3(0.0, 0.3, visuals.rear_z + 1.3)
	# On the road only: on the paint it showed as a stray red dot.
	_flame_light.light_cull_mask = 0xFFFFF & ~VehicleVisuals.CAR_LAYER
	_flame_light.light_color = Color("#3aa8ff")
	_flame_light.light_energy = 3.5
	_flame_light.omni_range = 7.0
	_flame_light.visible = false
	add_child(_flame_light)
	_sparks = _spark_emitter()
	add_child(_sparks)
	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.albedo_color = Color(0.0, 0.0, 0.0, 0.82)
	material.cull_mode = BaseMaterial3D.CULL_DISABLED
	material.render_priority = -2
	_mark_instance.mesh = _marks
	_mark_instance.material_override = material
	_mark_instance.top_level = true
	_mark_instance.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	_mark_instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_mark_instance)
	_mark_instance.global_transform = Transform3D.IDENTITY
	vehicle.collided.connect(_on_collided)


func has_particles() -> bool:
	return _airborne > 0


## The world's origin moves by `step`: the marks stay on the road, particles still flying are dropped.
func shift_world(step: Vector3) -> void:
	var shift := Transform3D(Basis.IDENTITY, -step)
	for i in _quads.size():
		_quads[i] = shift * _quads[i]
	for i in _last_edge.size():
		_last_edge[i] = shift * _last_edge[i]
	# The mesh keeps its old numbers until the next mark is drawn.
	_mark_instance.global_position -= step
	if _airborne > 0:
		_airborne = 0
		for particles: GPUParticles3D in _smoke + [_sparks]:
			particles.restart()
			particles.emitting = false


## Forgets all skid marks (e.g. when a race restarts).
func clear_marks() -> void:
	_quads.clear()
	_quad_next = 0
	_marks.clear_surfaces()
	_last_edge = [PackedVector3Array(), PackedVector3Array()]


func _physics_process(_delta: float) -> void:
	if _vehicle == null:
		return
	_airborne = maxi(_airborne - 1, 0)
	var index: int = 0
	for wheel: Vehicle.Wheel in _vehicle.wheels:
		if wheel.is_front:
			continue
		var skidding: bool = wheel.grounded and wheel.skidding and _vehicle.speed_kmh > 25.0
		_smoke[index].emitting = skidding and Graphics.particles
		if _smoke[index].emitting:
			_airborne = int(_smoke[index].lifetime * Engine.physics_ticks_per_second) + 2
		_extend_mark(index, wheel, skidding)
		index += 1
	for flame: Node3D in _flames:
		flame.visible = _vehicle.nitro_active
	_flame_light.visible = _vehicle.nitro_active
	if _marks_dirty:
		_marks_dirty = false
		_rebuild_marks()


func _extend_mark(index: int, wheel: Vehicle.Wheel, skidding: bool) -> void:
	if not skidding:
		_last_edge[index] = PackedVector3Array()
		return
	var direction: Vector3 = _vehicle.linear_velocity.normalized()
	var side: Vector3 = direction.cross(wheel.contact_normal).normalized() * MARK_WIDTH * 0.5
	var at: Vector3 = wheel.contact_point + wheel.contact_normal * 0.015
	var edge := PackedVector3Array([at - side, at + side])
	var last: PackedVector3Array = _last_edge[index]
	if last.is_empty():
		_last_edge[index] = edge
		return
	if last[0].distance_to(edge[0]) < 0.35:
		return
	var quad := PackedVector3Array([last[0], last[1], edge[1], edge[0]])
	if _quads.size() < MARK_SEGMENTS:
		_quads.append(quad)
	else:
		_quads[_quad_next] = quad
		_quad_next = (_quad_next + 1) % MARK_SEGMENTS
	_last_edge[index] = edge
	_marks_dirty = true


func _rebuild_marks() -> void:
	_marks.clear_surfaces()
	_mark_instance.global_position = Vector3.ZERO
	if _quads.is_empty():
		return
	_marks.surface_begin(Mesh.PRIMITIVE_TRIANGLES)
	for quad: PackedVector3Array in _quads:
		for corner: int in [0, 1, 2, 0, 2, 3]:
			_marks.surface_add_vertex(quad[corner])
	_marks.surface_end()


func _on_collided(impact: float) -> void:
	if impact < 2.0 or not Graphics.particles:
		return
	# Sparks on the side the car was moving towards.
	var local: Vector3 = _vehicle.global_basis.inverse() * _vehicle.linear_velocity
	var side: float = -signf(local.x) if absf(local.x) > 0.5 else 1.0
	_sparks.position = Vector3(side * (_vehicle.get_specs().track_width * 0.5 + 0.2), 0.5, -0.5)
	_sparks.restart()
	_sparks.emitting = true
	_airborne = maxi(_airborne, int(_sparks.lifetime * Engine.physics_ticks_per_second) + 2)


func _particle_quad(size: float, additive: bool, texture: Texture2D) -> QuadMesh:
	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	material.particles_anim_h_frames = 1
	material.particles_anim_v_frames = 1
	material.vertex_color_use_as_albedo = true
	material.albedo_texture = texture
	material.disable_receive_shadows = true
	if additive:
		material.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	var mesh := QuadMesh.new()
	mesh.size = Vector2(size, size)
	mesh.material = material
	return mesh


func _ramp(colors: PackedColorArray, offsets: PackedFloat32Array) -> GradientTexture1D:
	var gradient := Gradient.new()
	gradient.offsets = offsets
	gradient.colors = colors
	var texture := GradientTexture1D.new()
	texture.gradient = gradient
	return texture


func _growth(from: float, to: float) -> CurveTexture:
	var curve := Curve.new()
	curve.max_value = maxf(from, to)
	curve.add_point(Vector2(0.0, from))
	curve.add_point(Vector2(1.0, to))
	var texture := CurveTexture.new()
	texture.curve = curve
	return texture


func _emitter(amount: int, lifetime: float, mesh: Mesh, process: ParticleProcessMaterial,
		local: bool) -> GPUParticles3D:
	var particles := GPUParticles3D.new()
	particles.amount = amount
	particles.lifetime = lifetime
	particles.draw_pass_1 = mesh
	particles.process_material = process
	particles.local_coords = local
	particles.emitting = false
	particles.visibility_aabb = AABB(Vector3(-12, -4, -12), Vector3(24, 10, 24))
	particles.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return particles


func _smoke_emitter() -> GPUParticles3D:
	var process := ParticleProcessMaterial.new()
	process.direction = Vector3(0, 1, 0.4)
	process.spread = 40.0
	process.initial_velocity_min = 0.6
	process.initial_velocity_max = 1.8
	process.gravity = Vector3(0, 0.5, 0)
	process.angle_min = -180.0
	process.angle_max = 180.0
	process.damping_min = 6.0
	process.damping_max = 11.0
	process.scale_min = 0.8
	process.scale_max = 1.3
	process.scale_curve = _growth(0.9, 2.2)
	# The cloud is dragged along for a moment; left fully behind, it would be
	# out of the picture at speed.
	process.inherit_velocity_ratio = 0.55
	process.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
	process.emission_sphere_radius = 0.35
	# Thin enough that the next corner stays visible (UX bar T9).
	process.color_ramp = _ramp(PackedColorArray([Color(0.66, 0.66, 0.7, 0.0),
			Color(0.66, 0.65, 0.69, 0.85), Color(0.5, 0.5, 0.54, 0.0)]), PackedFloat32Array([0.0, 0.12, 1.0]))
	var quad: QuadMesh = _particle_quad(1.3, false, SMOKE_FRAMES)
	var material := quad.material as StandardMaterial3D
	material.particles_anim_h_frames = 8
	material.particles_anim_v_frames = 8
	material.particles_anim_loop = false
	# Fades out where a billboard would cut into the road or the car.
	material.proximity_fade_enabled = true
	material.proximity_fade_distance = 0.6
	# One run through the frames over each particle's life.
	process.anim_speed_min = 1.0
	process.anim_speed_max = 1.0
	return _emitter(110, 1.2, quad, process, false)


## Two crossed planes starting at the pipe and reaching backwards (+Z).
func _flame(seed_value: float) -> Node3D:
	var root := Node3D.new()
	var material := ShaderMaterial.new()
	material.shader = FLAME_SHADER
	material.set_shader_parameter("frames", FLAME_FRAMES)
	material.set_shader_parameter("seed", seed_value * 3.0)
	for turn: float in [0.0, 90.0]:
		var quad := QuadMesh.new()
		quad.size = Vector2(FLAME_LENGTH * 0.375, FLAME_LENGTH)
		quad.material = material
		var plane := MeshInstance3D.new()
		plane.mesh = quad
		# Top of the frame (the tip) points backwards.
		plane.basis = Basis(Vector3.BACK, deg_to_rad(turn)) * Basis(Vector3.RIGHT, PI * 0.5)
		plane.position.z = FLAME_LENGTH * 0.5
		plane.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		root.add_child(plane)
	root.rotation_degrees.x = FLAME_DIP_DEG
	# Glow at the pipe, always facing the camera.
	var glow := QuadMesh.new()
	glow.size = Vector2(0.42, 0.42)
	var glow_material := StandardMaterial3D.new()
	glow_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	glow_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	glow_material.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	glow_material.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	glow_material.albedo_texture = _puff
	glow_material.albedo_color = Color(0.35, 0.65, 1.6, 0.85)
	glow.material = glow_material
	var halo := MeshInstance3D.new()
	halo.mesh = glow
	halo.position.z = 0.1
	halo.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(halo)
	root.visible = false
	return root


## Short glowing streaks along their flight path (round sprites bloomed into
## floating balls).
func _spark_emitter() -> GPUParticles3D:
	var process := ParticleProcessMaterial.new()
	process.direction = Vector3(0, 0.45, 1)
	process.spread = 35.0
	process.initial_velocity_min = 6.0
	process.initial_velocity_max = 14.0
	process.gravity = Vector3(0, -9.8, 0)
	process.particle_flag_align_y = true
	process.scale_min = 0.6
	process.scale_max = 1.2
	process.color_ramp = _ramp(PackedColorArray([Color(1.6, 1.2, 0.6, 1.0),
			Color(1.4, 0.55, 0.1, 0.9), Color(0.6, 0.1, 0.0, 0.0)]), PackedFloat32Array([0.0, 0.5, 1.0]))
	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	material.vertex_color_use_as_albedo = true
	material.cull_mode = BaseMaterial3D.CULL_DISABLED
	var streak := QuadMesh.new()
	streak.size = Vector2(0.012, 0.16)
	streak.material = material
	var particles := _emitter(28, 0.35, streak, process, false)
	particles.transform_align = GPUParticles3D.TRANSFORM_ALIGN_Y_TO_VELOCITY
	particles.one_shot = true
	particles.explosiveness = 0.85
	return particles


## A round, ragged puff: radial falloff broken up by noise.
static func _soft_noise_texture() -> ImageTexture:
	var size: int = 128
	var noise := FastNoiseLite.new()
	noise.seed = 5
	noise.frequency = 0.035
	noise.fractal_octaves = 4
	var image := Image.create_empty(size, size, false, Image.FORMAT_RGBA8)
	for y in size:
		for x in size:
			var d: float = Vector2(x + 0.5 - size * 0.5, y + 0.5 - size * 0.5).length() / (size * 0.5)
			var falloff: float = clampf(1.0 - d, 0.0, 1.0)
			var alpha: float = clampf(falloff * 1.6 * (0.65 + 0.7 * noise.get_noise_2d(x, y)), 0.0, 1.0)
			image.set_pixel(x, y, Color(1, 1, 1, alpha))
	image.generate_mipmaps()
	return ImageTexture.create_from_image(image)
