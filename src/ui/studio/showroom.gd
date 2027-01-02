extends Node3D
## The car in a photographed place behind the menus: the photo is background,
## light and reflection at once, its floor lies under the tyres, and a baked
## contact shadow stands the car on it.

const PHOTO: String = "res://src/ui/studio/photo/%s.jpg"
const SHADOW: String = "res://src/ui/studio/shadow/%s.png"
## Per place: what is behind the car (turns), the height the photo was taken
## from, how far its walls are (metres), brightness of the picture, how much
## more light it gives the car, and how much the floor mirrors.
const PLACES: Dictionary = {
	"garage": {"yaw": 0.913, "height": 1.6, "radius": 14.0, "exposure": 0.46, "light": 2.4, "mirror": 0.6},
	"alpine_pass": {"yaw": 0.86, "height": 1.6, "radius": 30.0, "exposure": 0.8, "light": 1.6, "mirror": 0.0},
	"desert_loop": {"yaw": 0.5, "height": 1.6, "radius": 60.0, "exposure": 0.9, "light": 1.2, "mirror": 0.0},
	"b14_mainhardt": {"yaw": 0.5, "height": 1.6, "radius": 30.0, "exposure": 0.9, "light": 1.4, "mirror": 0.0},
	"b14_long": {"photo": "b14_mainhardt", "yaw": 0.5, "height": 1.6, "radius": 30.0, "exposure": 0.9, "light": 1.4,
			"mirror": 0.0},
	"b14_winnenden": {"yaw": 0.5, "height": 1.6, "radius": 30.0, "exposure": 0.9, "light": 1.4, "mirror": 0.0},
	"b14_sulzbach": {"yaw": 0.5, "height": 1.6, "radius": 30.0, "exposure": 0.9, "light": 1.4, "mirror": 0.0},
	"harbor_night": {"yaw": 0.63, "height": 1.6, "radius": 23.0, "exposure": 1.7, "light": 4.5, "mirror": 0.2},
}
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
var _shadow_material := ShaderMaterial.new()
var _floor: MeshInstance3D
var _sky_material := ShaderMaterial.new()
var _place: String = ""
var _rich: bool = true
var _sky: Sky
var _car_id: String = ""
var _look: Dictionary = {}
var _framing_now: float = 0.0
var _idle: float = 0.0


func _ready() -> void:
	_build_environment()
	_build_floor()
	_build_reflection()
	_apply_mirror()
	add_child(_turntable)
	_camera.fov = 30.0
	add_child(_camera)
	_camera.current = true
	_place_camera()


func _build_environment() -> void:
	_sky_material.shader = load("res://src/ui/studio/photo_sky.gdshader")
	var sky := Sky.new()
	_sky = sky
	sky.sky_material = _sky_material
	sky.radiance_size = Sky.RADIANCE_SIZE_256
	var environment := Environment.new()
	environment.background_mode = Environment.BG_SKY
	environment.sky = sky
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	environment.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	environment.tonemap_mode = Environment.TONE_MAPPER_AGX
	environment.tonemap_agx_contrast = 1.45
	environment.glow_enabled = true
	environment.glow_intensity = 0.25
	environment.glow_hdr_threshold = 1.6
	var holder := WorldEnvironment.new()
	holder.environment = environment
	add_child(holder)
	# No lamps: each would show in the clear coat as a white spot.
	set_place("garage")


## Moves the turntable to another photographed place.
func set_place(place: String) -> void:
	var wanted: String = place if PLACES.has(place) else "garage"
	if wanted == _place:
		return
	_place = wanted
	var spec: Dictionary = PLACES[_place]
	_sky_material.set_shader_parameter("panorama", load(PHOTO % spec.get("photo", _place)))
	_sky_material.set_shader_parameter("yaw", spec["yaw"])
	_sky_material.set_shader_parameter("photo_height", spec["height"])
	_sky_material.set_shader_parameter("radius", spec["radius"])
	_sky_material.set_shader_parameter("exposure", spec["exposure"])
	_sky_material.set_shader_parameter("light_boost", spec["light"])
	_floor_material.set_shader_parameter("strength", spec["mirror"])
	_apply_mirror()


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


## On the lowest level the hall does without the second (mirror) rendering:
## weak phones must stay able to tap the menus.
func set_detail(level: String) -> void:
	_rich = level != "low"
	_sky.radiance_size = Sky.RADIANCE_SIZE_256 if _rich else Sky.RADIANCE_SIZE_128
	_apply_mirror()


## Dry ground does not mirror: no second rendering then.
func _apply_mirror() -> void:
	if _floor == null:
		return
	var wanted: bool = _rich and float(PLACES[_place]["mirror"]) > 0.0
	_floor.visible = wanted
	_mirror_view.render_target_update_mode = SubViewport.UPDATE_ALWAYS if wanted else SubViewport.UPDATE_DISABLED


## A second camera under the floor renders what the concrete reflects.
func _build_reflection() -> void:
	add_child(_mirror_view)
	_mirror_camera.cull_mask = ~FLOOR_LAYER & 0xfffff
	_mirror_view.add_child(_mirror_camera)
	_mirror_camera.current = true
	_floor_material.set_shader_parameter("reflection_map", _mirror_view.get_texture())


## The car on the turntable.
func car_id() -> String:
	return _car_id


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
	if ResourceLoader.exists(SHADOW % car["id"]):
		_shadow_material.set_shader_parameter("baked", load(SHADOW % car["id"]))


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
