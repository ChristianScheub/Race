shader_type spatial;
// Leaf and grass cards: alpha tested, lit by crown-shaped normals, sun shining through the leaves,
// a little wind. COLOR.rgb tint, COLOR.a baked occlusion, UV2.x sway weight.
render_mode cull_disabled, alpha_to_coverage, specular_schlick_ggx;

uniform sampler2D albedo_map : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D normal_map : filter_linear_mipmap, repeat_disable;
uniform float translucency = 0.75;
uniform float wetness = 0.0;

#include "tiled.gdshaderinc"

varying vec3 variation;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

void vertex() {
	vec3 world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec2 root = tiled_cell(MODEL_MATRIX[3].xz * 4.0, 0.25);
	float n = hash(root);
	float m = hash(root + 17.0);
	// no two plants have quite the same green
	variation = mix(vec3(0.86, 0.94, 1.02), vec3(1.16, 1.07, 0.82), n) * mix(0.82, 1.14, m);
	float gust = sin(TIME * 1.4 + world_wave(world.xz, vec2(75.0, 101.0))) * 0.6
			+ sin(TIME * 3.22 + world_wave(world.xz, vec2(172.0, 232.0)) + 1.7) * 0.4;
	float flutter = sin(TIME * 5.3 + world_wave(world.xz, vec2(1010.0, 880.0)) + world.y * 2.3);
	VERTEX.x += UV2.x * (gust * 0.045 + flutter * 0.008);
	VERTEX.z += UV2.x * (gust * 0.025 + flutter * 0.008);
}

void fragment() {
	vec4 leaf = texture(albedo_map, UV, -0.45);
	vec2 texel = UV * 2048.0;
	float lod = max(0.0, 0.5 * log2(max(dot(dFdx(texel), dFdx(texel)), dot(dFdy(texel), dFdy(texel)))));
	// mip maps average the gaps into the leaves: give the coverage back, or crowns thin out far away
	ALPHA = leaf.a * (1.0 + lod * 0.28);
	ALPHA_SCISSOR_THRESHOLD = 0.45;
	ALPHA_ANTIALIASING_EDGE = 0.35;
	ALPHA_TEXTURE_COORDINATE = UV * 2048.0;
	vec3 colour = leaf.rgb * variation * COLOR.rgb * mix(1.0, 0.7, wetness);
	ALBEDO = colour * mix(0.6, 1.0, COLOR.a);
	vec3 bump = texture(normal_map, UV).rgb * 2.0 - 1.0;
	vec3 crown = FRONT_FACING ? NORMAL : -NORMAL;
	NORMAL = normalize(crown * max(bump.z, 0.3) + TANGENT * bump.x * 0.8 - BINORMAL * bump.y * 0.8);
	ROUGHNESS = mix(0.72, 0.35, wetness);
	SPECULAR = mix(0.22, 0.4, wetness) * COLOR.a;
	AO = COLOR.a;
	AO_LIGHT_AFFECT = 0.15;
	// light that has bounced between the leaves: without it a crown against the sun turns black
	EMISSION = colour * vec3(0.95, 1.05, 0.8) * 0.15 * COLOR.a * (1.0 - wetness);
	BACKLIGHT = colour * vec3(1.1, 1.25, 0.55) * translucency * COLOR.a;
}
