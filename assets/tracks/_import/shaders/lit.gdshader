shader_type spatial;
// Static scenery. Lamp and neon light comes from the baked light map (world x/z),
// so it costs one texture lookup instead of realtime lights.
render_mode cull_disabled;

uniform sampler2D albedo_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_map : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D emission_map : source_color, hint_default_black, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D lightmap : hint_default_black, filter_linear, repeat_disable;
uniform vec2 map_origin;
uniform vec2 map_size;
uniform vec3 tint : source_color = vec3(1.0);
uniform float roughness = 0.7;
uniform float metallic = 0.0;
uniform float uv_scale = 1.0;
uniform float emission_strength = 0.0;
uniform float light_amount = 1.0;
uniform float cutout = 0.0;
// leaf cards are lit like a crown from above, whichever side is looked at
uniform float foliage = 0.0;
varying vec3 world;
varying vec2 lookup;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	// read the light just in front of the surface, not from the ground it covers
	lookup = world.xz + (MODEL_MATRIX * vec4(NORMAL, 0.0)).xz * 0.9;
}

void fragment() {
	vec4 photo = texture(albedo_map, UV * uv_scale);
	if (photo.a < cutout) {
		discard;
	}
	vec3 colour = photo.rgb * tint * COLOR.rgb;
	ALBEDO = colour;
	NORMAL = normalize(mix(NORMAL, (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz, foliage));
	ROUGHNESS = roughness;
	METALLIC = metallic;
	SPECULAR = 0.5 * (1.0 - foliage);  // flat leaf cards would glare pale
	NORMAL_MAP = texture(normal_map, UV * uv_scale).rgb;
	vec3 stored = texture(lightmap, (lookup - map_origin) / map_size).rgb;
	float falloff = exp(-max(world.y - 4.0, 0.0) / 7.0);
	EMISSION = colour * stored * stored * 4.0 * falloff * light_amount
			+ texture(emission_map, UV * uv_scale).rgb * emission_strength;
}
