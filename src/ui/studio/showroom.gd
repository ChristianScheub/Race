extends Node3D
## The photo studio behind the menus: HDRI softboxes reflected in the paint,
## a polished concrete floor with a mirror image and a contact shadow.

const HDRI: String = "res://src/ui/studio/studio_small_09_1k.hdr"
const BACKDROP := Color(0.012, 0.015, 0.022)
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
var _car_id: String = ""
var _framing_now: float = 0.0
var _idle: float = 0.0


func _ready() -> void:
	_build_environment()
	_build_floor()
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
	environment.ambient_light_energy = 0.4
	environment.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	environment.tonemap_mode = Environment.TONE_MAPPER_ACES
	environment.tonemap_exposure = 1.0
	environment.glow_enabled = true
	environment.glow_intensity = 0.5
	var holder := WorldEnvironment.new()
	holder.environment = environment
	add_child(holder)
	var key := DirectionalLight3D.new()
	key.rotation_degrees = Vector3(-58.0, 35.0, 0.0)
	key.light_energy = 0.5
	key.shadow_enabled = true
	key.shadow_blur = 2.0
	key.directional_shadow_max_distance = 30.0
	add_child(key)
	var rim := DirectionalLight3D.new()
	rim.rotation_degrees = Vector3(-18.0, 205.0, 0.0)
	rim.light_color = Color(0.55, 0.7, 1.0)
	rim.light_energy = 0.5
	add_child(rim)


func _build_floor() -> void:
	var plane := PlaneMesh.new()
	plane.size = Vector2(80.0, 80.0)
	var material := ShaderMaterial.new()
	material.shader = load(FLOOR_SHADER)
	material.set_shader_parameter("albedo_map", load("res://src/ui/studio/floor_diff.jpg"))
	material.set_shader_parameter("rough_map", load("res://src/ui/studio/floor_rough.jpg"))
	material.set_shader_parameter("normal_map", load("res://src/ui/studio/floor_nor_gl.jpg"))
	material.set_shader_parameter("backdrop", BACKDROP)
	plane.material = material
	var floor_mesh := MeshInstance3D.new()
	floor_mesh.mesh = plane
	add_child(floor_mesh)
	var quad := PlaneMesh.new()
	quad.size = Vector2(3.4, 6.0)
	var shade := ShaderMaterial.new()
	shade.shader = load(SHADOW_SHADER)
	shade.render_priority = 1
	quad.material = shade
	_shadow.mesh = quad
	_shadow.position.y = 0.006
	_turntable.add_child(_shadow)


## Puts a car on the turntable (and its mirror image under the floor).
func show_car(car: Dictionary, color: Color) -> void:
	if car["id"] == _car_id:
		paint(color)
		return
	_car_id = car["id"]
	for child: Node in _turntable.get_children():
		if child != _shadow:
			child.name = "Old"
			child.queue_free()
	var model: Node3D = CarVisual.build(car, color)
	model.name = "Car"
	_turntable.add_child(model)
	var mirror: Node3D = CarVisual.build(car, color)
	mirror.name = "Mirror"
	mirror.scale.y = -1.0
	for node: Node in mirror.find_children("*", "MeshInstance3D", true, false):
		(node as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_turntable.add_child(mirror)


func paint(color: Color) -> void:
	for child: Node in _turntable.get_children():
		if child.name == "Car" or child.name == "Mirror":
			if ResourceLoader.exists(str(Catalog.car(_car_id)["model"])):
				CarVisual.paint(child as Node3D, color)
			else:
				var id: String = _car_id
				_car_id = ""
				show_car(Catalog.car(id), color)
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


## Jumps to the wanted framing without the easing (screenshots).
func settle() -> void:
	_framing_now = framing
