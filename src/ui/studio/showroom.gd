extends Node3D
## The photo studio behind the menus: HDRI softboxes reflected in the paint,
## a polished concrete floor with a mirror image and a contact shadow.

## Photo of an empty workshop hall (Poly Haven, CC0): background and what the
## paint reflects.
const HALL: String = "res://src/ui/studio/warehouse.jpg"
## Render layer of floor and contact shadow: the reflection camera skips it.
const FLOOR_LAYER: int = 2
const FLOOR_SHADER: String = "res://src/ui/studio/floor.gdshader"
const SHADOW_SHADER: String = "res://src/ui/studio/contact_shadow.gdshader"
const TURN_SPEED: float = 0.12
## Which part of the hall is behind the car.
const HALL_TURN: float = 5.4
var hall_turn: float = HALL_TURN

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
var _shadow_material := ShaderMaterial.new()
var _floor: MeshInstance3D
var _key: DirectionalLight3D
var _sky: Sky
var _car_id: String = ""
var _look: Dictionary = {}
var _framing_now: float = 0.0
var _idle: float = 0.0


func _ready() -> void:
	_build_environment()
	_build_floor()
	_build_reflection()
	add_child(_turntable)
	_camera.fov = 30.0
	add_child(_camera)
	_camera.current = true
	_place_camera()


func _build_environment() -> void:
	var panorama := ShaderMaterial.new()
	panorama.shader = load("res://src/ui/studio/hall_sky.gdshader")
	panorama.set_shader_parameter("panorama", load(HALL))
	var sky := Sky.new()
	_sky = sky
	sky.sky_material = panorama
	sky.radiance_size = Sky.RADIANCE_SIZE_512
	var environment := Environment.new()
	environment.background_mode = Environment.BG_SKY
	environment.sky = sky
	environment.sky_rotation = Vector3(0.0, hall_turn, 0.0)
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	environment.ambient_light_energy = 1.0
	environment.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	environment.tonemap_mode = Environment.TONE_MAPPER_ACES
	environment.tonemap_exposure = 1.0
	var holder := WorldEnvironment.new()
	holder.environment = environment
	add_child(holder)
	var key := DirectionalLight3D.new()
	key.rotation_degrees = Vector3(-58.0, 35.0, 0.0)
	key.light_energy = 0.35
	key.shadow_enabled = true
	key.shadow_blur = 2.0
	key.shadow_normal_bias = 2.0
	key.directional_shadow_max_distance = 30.0
	add_child(key)
	_key = key
	var rim := DirectionalLight3D.new()
	rim.rotation_degrees = Vector3(-18.0, 205.0, 0.0)
	rim.light_color = Color(0.55, 0.7, 1.0)
	rim.light_energy = 0.3
	add_child(rim)


## The floor of the photo stays visible; this plane only lays the reflection
## over it, and the shadow quad darkens what the car covers.
func _build_floor() -> void:
	var plane := PlaneMesh.new()
	plane.size = Vector2(30.0, 30.0)
	var material: ShaderMaterial = _floor_material
	material.shader = load(FLOOR_SHADER)
	# Over the shadow, so that the reflection starts right at the tyres.
	material.render_priority = 1
	plane.material = material
	var floor_mesh := MeshInstance3D.new()
	floor_mesh.mesh = plane
	floor_mesh.layers = FLOOR_LAYER
	add_child(floor_mesh)
	_floor = floor_mesh
	var quad := PlaneMesh.new()
	quad.size = Vector2(4.0, 7.0)
	_shadow_material.shader = load(SHADOW_SHADER)
	_shadow_material.render_priority = -1
	quad.material = _shadow_material
	_shadow.mesh = quad
	_shadow.position.y = 0.006
	_shadow.layers = FLOOR_LAYER
	_turntable.add_child(_shadow)


## On the lowest level the hall does without the second (mirror) rendering and
## the shadow pass: weak phones must stay able to tap the menus.
func set_detail(level: String) -> void:
	var rich: bool = level != "low"
	_floor.visible = rich
	_key.shadow_enabled = rich
	_mirror_view.render_target_update_mode = SubViewport.UPDATE_ALWAYS if rich else SubViewport.UPDATE_DISABLED
	_sky.radiance_size = Sky.RADIANCE_SIZE_512 if rich else Sky.RADIANCE_SIZE_128


## A second camera under the floor renders what the concrete reflects.
func _build_reflection() -> void:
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
	# Dark spots exactly under the tyres ground the car.
	_shadow_material.set_shader_parameter("wheel", Vector2(float(car["track_width_m"]) * 0.5,
			float(car["wheelbase_m"]) * 0.5))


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
