shader_type spatial;
// Wet asphalt: photo textures in world space, puddles, painted markings.
uniform sampler2D albedo_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_map : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D noise_map : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float markings = 1.0;
varying vec3 world;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float line_at(float x, float centre, float half_width) {
	float w = fwidth(x);
	return 1.0 - smoothstep(half_width - w, half_width + w, abs(x - centre));
}

void fragment() {
	vec2 p = world.xz;
	vec3 base = texture(albedo_map, p / 2.6).rgb;
	base = mix(base, texture(albedo_map, p.yx / 11.0).rgb, 0.35);
	vec3 big = texture(noise_map, p / 47.0).rgb;
	vec3 mid = texture(noise_map, p / 13.0).rgb;
	float puddle = smoothstep(0.48, 0.58, big.r * 0.65 + mid.g * 0.35);
	float lanes = exp(-pow((abs(p.x) - 2.0) / 0.45, 2.0)) + exp(-pow((abs(p.x) - 4.9) / 0.45, 2.0));
	puddle = clamp(puddle + lanes * smoothstep(0.45, 0.62, big.g) * 0.7, 0.0, 1.0);
	float paint = 0.0;
	paint = max(paint, line_at(world.x, -6.6, 0.09));
	paint = max(paint, line_at(world.x, 6.6, 0.09));
	paint = max(paint, line_at(world.x, 0.0, 0.08) * step(fract(world.z / 9.0), 0.42));
	paint *= markings * smoothstep(0.28, 0.5, texture(noise_map, p / 1.7).b + 0.08);
	float grid = line_at(mod(world.z, 8.0), 4.0, 0.09) * step(1.4, abs(world.x)) * step(abs(world.x), 4.0)
			* step(-32.0, world.z) * step(world.z, 0.0);
	paint = max(paint, grid * markings);
	float patch_tone = mix(0.8, 1.12, smoothstep(0.4, 0.6, mid.b));
	vec3 colour = base * patch_tone * mix(0.95, 0.45, puddle);
	colour = mix(colour, vec3(0.52, 0.53, 0.5), paint * 0.85);
	ALBEDO = colour;
	ROUGHNESS = mix(mix(0.17, 0.36, mid.r), 0.025, puddle);
	SPECULAR = 0.55;
	NORMAL_MAP = mix(texture(normal_map, p / 2.6).rgb, vec3(0.5, 0.5, 1.0), puddle * 0.94);
	NORMAL_MAP_DEPTH = 1.1;
}
