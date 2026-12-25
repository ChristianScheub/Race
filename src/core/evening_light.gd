class_name EveningLight
extends RefCounted
## The low warm sun of the alpine pass: long shadows, warm light against cool
## shade and warm haze. Laid over what the track scene sets, at run time.

const SCENE: String = "alpine_pass_env.tscn"
const SUN_ELEVATION_DEG: float = 16.0
const SUN_COLOR := Color(1.0, 0.68, 0.42)
const SUN_ENERGY: float = 3.2
const SKY_FACTOR: float = 1.19


static func applies(world: WorldEnvironment) -> bool:
	var scene: Node = world.get_parent()
	return scene != null and scene.scene_file_path.ends_with(SCENE)


## The direction towards the sun, lowered to the evening height; same compass
## direction, so that the photographed sky still fits.
static func low_sun(towards: Vector3) -> Vector3:
	var flat: Vector3 = Vector3(towards.x, 0.0, towards.z).normalized()
	var height: float = deg_to_rad(SUN_ELEVATION_DEG)
	return flat * cos(height) + Vector3.UP * sin(height)


static func apply_sun(sun: DirectionalLight3D) -> void:
	var towards: Vector3 = low_sun(sun.transform.basis.z)
	sun.transform.basis = Basis.looking_at(-towards)
	sun.light_color = SUN_COLOR
	sun.light_energy = SUN_ENERGY


## `environment` is the copy in use, after the colour grade.
static func apply_environment(environment: Environment) -> void:
	environment.tonemap_mode = Environment.TONE_MAPPER_ACES
	environment.tonemap_exposure = 1.05
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = Color(0.36, 0.46, 0.66)
	environment.ambient_light_energy = 1.1
	environment.fog_enabled = true
	environment.fog_light_color = Color(0.93, 0.7, 0.52)
	environment.fog_density = 0.0016
	environment.fog_sun_scatter = 0.35
	environment.fog_aerial_perspective = 0.45
	environment.glow_intensity = 0.5
	environment.glow_hdr_threshold = 1.1
	environment.adjustment_color_correction = ColorGrade.texture("sunset")
	if environment.sky == null:
		return
	var material := environment.sky.sky_material as ShaderMaterial
	if material == null or material.get_shader_parameter("energy") == null:
		return
	var own := material.duplicate() as ShaderMaterial
	own.set_shader_parameter("energy", float(material.get_shader_parameter("energy")) * SKY_FACTOR)
	environment.sky = environment.sky.duplicate() as Sky
	environment.sky.sky_material = own
