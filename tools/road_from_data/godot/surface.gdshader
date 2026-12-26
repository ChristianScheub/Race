shader_type spatial;
// Opaque PBR surface; colorize keeps the texture's grain but takes the colour from the data.
uniform sampler2D albedo_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable, hint_default_white;
uniform sampler2D normal_map : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rough_map : filter_linear_mipmap_anisotropic, repeat_enable, hint_default_white;
uniform vec3 tint : source_color = vec3(1.0);
uniform float tile = 1.0;
uniform float colorize = 0.0;
uniform float mean_lum = 0.5;
uniform float roughness = 0.8;
uniform float metallic = 0.0;
uniform float normal_depth = 1.0;
varying vec3 world;
void vertex() { world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment() {
	vec2 uv = UV / tile;
	vec3 t = texture(albedo_map, uv).rgb;
	float l = dot(t, vec3(0.3, 0.55, 0.15));
	vec3 base = mix(t, vec3(clamp(l / mean_lum, 0.0, 2.0)), colorize);
	// large soft stains so that no wall or roof is one flat colour
	float stain = sin(world.x * 0.9 + sin(world.z * 0.7) * 2.0) * sin(world.y * 1.7 + world.z * 0.5) * 0.05;
	ALBEDO = base * tint * pow(COLOR.rgb, vec3(2.2)) * (1.0 + stain);
	ROUGHNESS = clamp(roughness * texture(rough_map, uv).r, 0.05, 1.0);
	METALLIC = metallic;
	NORMAL_MAP = texture(normal_map, uv).rgb;
	NORMAL_MAP_DEPTH = normal_depth;
}
