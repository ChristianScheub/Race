extends RefCounted
## Sky, sun, fog and grading of the kit.

const NODE_NAME := "KitLighting"
const DIR := "res://assets/tracks/_open_road/"


static func apply(track_root: Node3D, preset: String) -> Node3D:
	var old := track_root.get_node_or_null(NODE_NAME)
	if old != null:
		track_root.remove_child(old)
		old.queue_free()
	var night := preset == "night_rain"
	var sunny := preset == "day"
	var holder := Node3D.new()
	holder.name = NODE_NAME
	track_root.add_child(holder)

	var sky_material := ShaderMaterial.new()
	sky_material.shader = load(DIR + "shaders/sky.gdshader")
	sky_material.set_shader_parameter("photo", load(DIR + ("tex/sky_sunny.jpg" if sunny else "tex/sky.jpg")))
	var sky := Sky.new()
	sky.sky_material = sky_material
	sky.radiance_size = Sky.RADIANCE_SIZE_128
	sky.process_mode = Sky.PROCESS_MODE_QUALITY
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.fog_enabled = true
	env.fog_light_color = Color(0.62, 0.66, 0.7)
	env.fog_density = 0.0011
	env.fog_aerial_perspective = 0.5
	env.fog_sky_affect = 0.0
	env.adjustment_enabled = true

	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-46.0, 52.0, 0.0)
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = 55.0
	sun.directional_shadow_split_1 = 0.22
	sun.shadow_bias = 0.04
	sun.shadow_normal_bias = 1.6

	if night:
		sky_material.set_shader_parameter("energy", 0.07)
		sky_material.set_shader_parameter("tint", Color(0.55, 0.65, 1.0))
		sky_material.set_shader_parameter("haze", Color(0.5, 0.36, 0.28))
		sky_material.set_shader_parameter("hills", Color(0.04, 0.05, 0.06))
		sky_material.set_shader_parameter("ground", Color(0.06, 0.055, 0.05))
		sun.light_color = Color(0.6, 0.72, 1.0)
		sun.light_energy = 0.22
		# the sky alone leaves everything black: a little blue night and town glow from all sides
		env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		env.ambient_light_color = Color(0.32, 0.36, 0.5)
		env.ambient_light_energy = 0.42
		env.tonemap_exposure = 1.45
		env.fog_light_color = Color(0.085, 0.085, 0.11)
		env.fog_density = 0.006
		env.fog_aerial_perspective = 0.2
		env.glow_enabled = true
		env.glow_intensity = 0.7
		env.glow_bloom = 0.06
		env.glow_hdr_threshold = 0.9
	elif sunny:
		# broken cloud: a warm sun from the front left of the photographed one, cool light from the sky
		sky_material.set_shader_parameter("energy", 1.05)
		sky_material.set_shader_parameter("turn", 0.244)
		sky_material.set_shader_parameter("haze", Color(0.7, 0.75, 0.8))
		sun.light_color = Color(1.0, 0.945, 0.86)
		sun.light_energy = 2.5
		sun.shadow_opacity = 0.58
		sun.rotation_degrees.x = -54.0
		sun.shadow_blur = 1.8
		env.ambient_light_energy = 1.15
		env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
		env.tonemap_exposure = 1.0
		env.tonemap_white = 5.0
		env.fog_light_color = Color(0.64, 0.69, 0.72)
		env.fog_density = 0.00045
		env.fog_aerial_perspective = 0.32
		env.adjustment_saturation = 1.02
	else:
		sky_material.set_shader_parameter("energy", 1.35)
		sun.light_color = Color(1.0, 0.95, 0.88)
		sun.light_energy = 1.2
		# an overcast sky throws no hard shadows
		sun.shadow_opacity = 0.45
		sun.shadow_blur = 3.0
		env.ambient_light_energy = 1.2
		env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
		env.tonemap_exposure = 1.0
		env.tonemap_white = 5.0

	var world := WorldEnvironment.new()
	sun.set_script(load(DIR + "sun.gd"))
	world.environment = env
	holder.add_child(world)
	holder.add_child(sun)
	if night:
		var lens := CanvasLayer.new()
		lens.name = "KitLens"
		lens.layer = 0
		var drops := ColorRect.new()
		drops.set_anchors_preset(Control.PRESET_FULL_RECT)
		drops.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var material := ShaderMaterial.new()
		material.shader = load(DIR + "shaders/lens.gdshader")
		drops.material = material
		lens.add_child(drops)
		holder.add_child(lens)
	return holder
