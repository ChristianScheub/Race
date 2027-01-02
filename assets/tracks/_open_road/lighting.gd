extends RefCounted
## Sky, sun, fog and grading of the kit.

const NODE_NAME := "KitLighting"


static func apply(track_root: Node3D, preset: String) -> void:
	var old := track_root.get_node_or_null(NODE_NAME)
	if old != null:
		track_root.remove_child(old)
		old.queue_free()
	var holder := Node3D.new()
	holder.name = NODE_NAME
	track_root.add_child(holder)
	var sky_material := ProceduralSkyMaterial.new()
	sky_material.sky_top_color = Color(0.45, 0.53, 0.65)
	sky_material.sky_horizon_color = Color(0.7, 0.73, 0.76)
	sky_material.ground_horizon_color = Color(0.45, 0.45, 0.42)
	sky_material.ground_bottom_color = Color(0.2, 0.18, 0.15)
	var sky := Sky.new()
	sky.sky_material = sky_material
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.fog_enabled = true
	env.fog_density = 0.0012
	env.fog_aerial_perspective = 0.8
	var world := WorldEnvironment.new()
	world.environment = env
	holder.add_child(world)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-48.0, 35.0, 0.0)
	sun.light_energy = 1.1
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 80.0
	holder.add_child(sun)
	if preset == "night_rain":
		sky_material.sky_top_color = Color(0.01, 0.015, 0.03)
		sky_material.sky_horizon_color = Color(0.05, 0.045, 0.05)
		sun.light_energy = 0.08
