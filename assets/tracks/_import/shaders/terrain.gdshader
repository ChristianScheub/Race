shader_type spatial;
render_mode cull_disabled;
// Mountain ground from photo textures: meadow, rock on steep slopes, snow up high.
uniform sampler2D grass_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_normal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D snow_map : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D noise_map : filter_linear_mipmap, repeat_enable;
uniform float snow_line = 235.0;
uniform float all_rock = 0.0;
uniform vec3 ground_a : source_color = vec3(0.77, 0.94, 0.72);
uniform vec3 ground_b : source_color = vec3(1.06, 1.04, 0.86);
uniform vec3 rock_tint : source_color = vec3(1.0);
varying vec3 world;
varying vec3 world_normal;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec3 n = normalize(world_normal);
	vec3 variation = texture(noise_map, world.xz / 230.0).rgb;
	float detail = texture(noise_map, world.xz / 37.0).g;
	// two scales of the same photo hide the tiling
	vec3 grass = texture(grass_map, world.xz / 7.0).rgb * 0.55 + texture(grass_map, world.zx / 53.0).rgb * 0.45;
	grass *= mix(ground_a, ground_b, variation.r);
	vec3 weights = abs(n);
	weights /= weights.x + weights.y + weights.z;
	vec3 rock = texture(rock_map, world.zy / 14.0).rgb * weights.x + texture(rock_map, world.xz / 14.0).rgb * weights.y
			+ texture(rock_map, world.xy / 14.0).rgb * weights.z;
	rock *= rock_tint * (0.8 + 0.5 * variation.g);
	float steep = smoothstep(0.16, 0.34, 1.0 - n.y + (detail - 0.5) * 0.18);
	float snow = smoothstep(-12.0, 25.0, world.y - snow_line + (variation.b - 0.5) * 90.0) * smoothstep(0.45, 0.2, 1.0 - n.y);
	steep = max(steep, all_rock);
	snow *= 1.0 - all_rock;
	vec3 colour = mix(grass * 1.3, rock * 1.15, steep);
	colour = mix(colour, texture(snow_map, world.xz / 11.0).rgb, snow);
	ALBEDO = colour;
	ROUGHNESS = mix(0.95, 0.6, snow);
	NORMAL_MAP = mix(texture(grass_normal, world.xz / 7.0).rgb, vec3(0.5, 0.5, 1.0), all_rock);
	NORMAL_MAP_DEPTH = 0.8;
}
