extends Node3D
## The photo studio behind the menus: HDRI softboxes reflected in the paint,
## a polished concrete floor with a mirror image and a contact shadow.

const HDRI: String = "res://src/ui/studio/studio_small_09_1k.hdr"
const BACKDROP := Color(0.012, 0.015, 0.022)
## Render layer of floor and contact shadow: the reflection camera skips it.
const FLOOR_LAYER: int = 2
const FLOOR_SHADER: String = "res://src/ui/studio/floor.gdshader"
const SHADOW_SHADER: String = "res://src/ui/studio/contact_shadow.gdshader"
const TURN_SPEED: float = 0.12

var yaw: float = 0.62
var spinning: bool = true
## Where the car sits on screen: -0.5 .. 0.5 of the width from the middle.
var framing: float = 0.0:
	set(value):
		framing = value
var distance: float = 9.0
## Moves the car up by this share of the screen height.
var lift: float = 0.0

var _camera := Camera3D.new()
var _turntable := Node3D.new()
var _shadow := MeshInstance3D.new()
var _mirror_view := SubViewport.new()
var _mirror_camera := Camera3D.new()
var _floor_material := ShaderMaterial.new()
var _car_id: String = ""
var _look: Dictionary = {}
var _framing_now: float = 0.0
var _idle: float = 0.0


func _ready() -> void:
	_build_environment()
	_build_hall()
	_build_floor()
	_build_reflection()
	add_child(_turntable)
	_camera.fov = 30.0
	add_child(_camera)
	_camera.current = true
	_place_camera()


func _build_environment() -> void:
	var panorama := PanoramaSkyMaterial.new()
	panorama.panorama = load(HDRI)
	var sky := Sky.new()
	sky.sky_material = panorama
	sky.radiance_size = Sky.RADIANCE_SIZE_512
	var environment := Environment.new()
	environment.background_mode = Environment.BG_COLOR
	environment.background_color = BACKDROP
	environment.sky = sky
	environment.sky_rotation = Vector3(0.0, 1.9, 0.0)
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	environment.ambient_light_energy = 0.32
	# Softboxes in the HDRI must not burn light paints out.
	panorama.energy_multiplier = 0.7
	environment.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	environment.tonemap_mode = Environment.TONE_MAPPER_ACES
	environment.tonemap_exposure = 0.64
	environment.glow_enabled = true
	environment.glow_intensity = 0.25
	environment.glow_bloom = 0.0
	environment.glow_hdr_threshold = 1.8
	var holder := WorldEnvironment.new()
	holder.environment = environment
	add_child(holder)
	var key := DirectionalLight3D.new()
	key.rotation_degrees = Vector3(-58.0, 35.0, 0.0)
	key.light_energy = 0.4
	key.shadow_enabled = true
	key.shadow_blur = 2.0
	key.shadow_normal_bias = 2.0
	key.directional_shadow_max_distance = 30.0
	add_child(key)
	var rim := DirectionalLight3D.new()
	rim.rotation_degrees = Vector3(-18.0, 205.0, 0.0)
	rim.light_color = Color(0.55, 0.7, 1.0)
	rim.light_energy = 0.25
	add_child(rim)


func _build_floor() -> void:
	var plane := PlaneMesh.new()
	plane.size = Vector2(80.0, 80.0)
	var material: ShaderMaterial = _floor_material
	material.shader = load(FLOOR_SHADER)
	material.set_shader_parameter("albedo_map", load("res://src/ui/studio/floor_diff.jpg"))
	material.set_shader_parameter("rough_map", load("res://src/ui/studio/floor_rough.jpg"))
	material.set_shader_parameter("normal_map", load("res://src/ui/studio/floor_nor_gl.jpg"))
	material.set_shader_parameter("backdrop", BACKDROP)
	plane.material = material
	var floor_mesh := MeshInstance3D.new()
	floor_mesh.mesh = plane
	floor_mesh.layers = FLOOR_LAYER
	add_child(floor_mesh)
	var quad := PlaneMesh.new()
	quad.size = Vector2(3.4, 6.0)
	var shade := ShaderMaterial.new()
	shade.shader = load(SHADOW_SHADER)
	shade.render_priority = 1
	quad.material = shade
	_shadow.mesh = quad
	_shadow.position.y = 0.006
	_shadow.layers = FLOOR_LAYER
	_turntable.add_child(_shadow)


## A rough concrete wall with vertical light bands behind the car.
func _build_hall() -> void:
	var concrete := StandardMaterial3D.new()
	concrete.albedo_texture = load("res://src/ui/studio/floor_diff.jpg")
	concrete.albedo_color = Color(0.2, 0.21, 0.24)
	concrete.normal_enabled = true
	concrete.normal_texture = load("res://src/ui/studio/floor_nor_gl.jpg")
	concrete.roughness = 0.9
	concrete.uv1_scale = Vector3(12.0, 3.0, 1.0)
	var wall := QuadMesh.new()
	wall.size = Vector2(56.0, 14.0)
	wall.material = concrete
	_add_static(wall, Vector3(0.0, 7.0, -13.0))
	var glow := StandardMaterial3D.new()
	glow.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	glow.albedo_color = Color(0.4, 0.5, 0.72)
	var tube := BoxMesh.new()
	tube.size = Vector3(0.1, 2.6, 0.06)
	tube.material = glow
	# Each light sits in a steel frame that stands on the floor and reaches up
	# into a beam, so that nothing floats.
	var steel := StandardMaterial3D.new()
	steel.albedo_color = Color(0.05, 0.055, 0.065)
	steel.metallic = 0.7
	steel.roughness = 0.45
	var post := BoxMesh.new()
	post.size = Vector3(0.16, 7.0, 0.3)
	post.material = steel
	var sill := BoxMesh.new()
	sill.size = Vector3(0.66, 0.16, 0.3)
	sill.material = steel
	for x: float in [-13.5, -9.0, -4.5, 4.5, 9.0, 13.5]:
		tube.size = Vector3(0.18, 2.6, 0.06)
		_add_static(tube, Vector3(x, 1.85, -12.9))
		for side: float in [-0.25, 0.25]:
			_add_static(post, Vector3(x + side, 3.5, -12.82))
		for y: float in [0.45, 3.25]:
			_add_static(sill, Vector3(x, y, -12.82))
	var beam := BoxMesh.new()
	beam.size = Vector3(56.0, 0.45, 0.5)
	beam.material = steel
	for y: float in [0.1, 4.6]:
		_add_static(beam, Vector3(0.0, y, -12.75))


func _add_static(mesh: Mesh, where: Vector3) -> void:
	var instance := MeshInstance3D.new()
	instance.mesh = mesh
	instance.position = where
	instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(instance)


## A second camera under the floor renders what the concrete reflects.
func _build_reflection() -> void:
	_mirror_view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(_mirror_view)
	_mirror_camera.cull_mask = ~FLOOR_LAYER & 0xfffff
	_mirror_view.add_child(_mirror_camera)
	_mirror_camera.current = true
	_floor_material.set_shader_parameter("reflection_map", _mirror_view.get_texture())


## Puts a car on the turntable.
func show_car(car: Dictionary, color: Color, look: Dictionary = {}) -> void:
	if car["id"] == _car_id and look == _look:
		paint(color)
		return
	_look = look.duplicate()
	_car_id = car["id"]
	for child: Node in _turntable.get_children():
		if child != _shadow:
			child.name = "Old"
			child.queue_free()
	var model: Node3D = CarVisual.build(car, color)
	model.name = "Car"
	_turntable.add_child(model)
	CarLook.apply(model, look, color)
	_calm_lights(model)


## Lamps made for night racing burn out in the studio.
func _calm_lights(model: Node3D) -> void:
	for node: Node in model.find_children("*", "MeshInstance3D", true, false):
		var instance := node as MeshInstance3D
		for surface in instance.mesh.get_surface_count():
			var material := instance.get_active_material(surface) as BaseMaterial3D
			if material != null and material.emission_enabled:
				var copy := material.duplicate() as BaseMaterial3D
				copy.emission_energy_multiplier *= 0.12
				instance.set_surface_override_material(surface, copy)


## Repaints the car on the turntable.
func paint(color: Color) -> void:
	for child: Node in _turntable.get_children():
		if child.name == "Car":
			if ResourceLoader.exists(str(Catalog.car(_car_id)["model"])):
				CarVisual.paint(child as Node3D, color)
				CarLook.apply(child as Node3D, _look, color)
			else:
				var id: String = _car_id
				_car_id = ""
				show_car(Catalog.car(id), color, _look)
				return


## Turning by swiping, in pixels.
func drag(pixels: float) -> void:
	yaw += pixels * 0.008
	_idle = 0.0


func _process(delta: float) -> void:
	_idle += delta
	if spinning and _idle > 4.0:
		yaw += TURN_SPEED * delta
	_turntable.rotation.y = yaw
	_framing_now = lerpf(_framing_now, framing, 1.0 - exp(-6.0 * delta))
	_place_camera()


func _place_camera() -> void:
	var target := Vector3(0.0, 0.42, 0.0)
	_camera.position = target + Vector3(0.0, 0.95, distance)
	_camera.look_at_from_position(_camera.position, target)
	var view: Vector2 = get_viewport().get_visible_rect().size
	var width_at_car: float = 2.0 * distance * tan(deg_to_rad(_camera.fov) * 0.5) * view.x / maxf(view.y, 1.0)
	_camera.h_offset = -_framing_now * width_at_car
	_camera.v_offset = -lift * width_at_car * view.y / maxf(view.x, 1.0)
	# Half resolution is enough for a reflection in rough concrete.
	var half := Vector2i((view * 0.5).max(Vector2(64, 64)))
	if _mirror_view.size != half:
		_mirror_view.size = half
	_mirror_camera.fov = _camera.fov
	_mirror_camera.h_offset = _camera.h_offset
	_mirror_camera.v_offset = -_camera.v_offset
	var down := Vector3(1.0, -1.0, 1.0)
	_mirror_camera.look_at_from_position(_camera.position * down, target * down)


## Jumps to the wanted framing without the easing (screenshots).
func settle() -> void:
	_framing_now = framing
