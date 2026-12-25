shader_type spatial;
// Harbor water: swell and ripples, sky reflection, long reflections of the far shore lights,
// lamp glitter and a moving web of light along the quay.
uniform sampler2D noise_map : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D lightmap : hint_default_black, filter_linear, repeat_disable;
uniform vec2 map_origin;
uniform vec2 map_size;
// Graphics.reflection_level(): at 0 the glitter and light patterns are skipped
uniform int reflections = 2;
uniform float quay_edge = -12.5;
varying vec3 world;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = world.xz;
	vec2 a = texture(noise_map, p / 19.0 + TIME * vec2(0.011, 0.007)).rg - 0.5;
	vec2 b = texture(noise_map, p / 7.0 - TIME * vec2(0.017, 0.013)).rg - 0.5;
	// long swell, chop and a fine shiver on top of each other
	vec2 fine = texture(noise_map, vec2(p.y, p.x) / 2.9 - TIME * vec2(0.043, 0.031)).rg - 0.5;
	vec2 swell = vec2(sin(p.y * 0.21 + p.x * 0.09 + TIME * 0.9), cos(p.x * 0.17 - p.y * 0.05 + TIME * 0.7));
	vec2 ripple = a + b * 0.6 + fine * 0.35 + swell * 0.09;
	NORMAL_MAP = vec3(0.5 + ripple.x * 0.4, 0.5 + ripple.y * 0.4, 1.0);
	ALBEDO = vec3(0.012, 0.03, 0.048);
	ROUGHNESS = 0.08;
	SPECULAR = 0.6;
	float column = texture(noise_map, vec2((p.y + ripple.x * 14.0) / 90.0, 0.37)).b;
	float streak = smoothstep(0.66, 0.8, column) * smoothstep(-20.0, -320.0, p.x + ripple.y * 40.0);
	vec3 tone = mix(vec3(1.0, 0.65, 0.3), vec3(0.45, 0.65, 1.0), step(0.5, fract(p.y / 83.0)));
	float near_column = texture(noise_map, vec2((p.y + ripple.x * 5.0) / 31.0, 0.71)).r;
	float quay_glint = smoothstep(0.62, 0.8, near_column) * smoothstep(-70.0, -20.0, p.x);
	float broken = 0.35 + 1.3 * clamp(0.5 + ripple.y * 3.0, 0.0, 1.0);
	vec3 glow = (tone * streak * 0.8 + vec3(1.0, 0.62, 0.3) * quay_glint * 0.3) * broken + vec3(0.004, 0.01, 0.018);
	if (reflections > 0) {
		vec2 c = textureLod(noise_map, vec2(p.y, p.x) / 2.3 + TIME * vec2(0.05, -0.037), 1.0).rg - 0.5;
		// light of the quay lamps standing over this stretch of water
		vec3 lamps = textureLod(lightmap, (vec2(quay_edge + 3.0, world.z) - map_origin) / map_size, 0.0).rgb;
		lamps *= lamps;
		float out_from_wall = quay_edge - world.x;
		// shifting web of light on the water along the wall
		float shallows = smoothstep(11.0, 1.0, out_from_wall);
		float web = pow(clamp(1.0 - abs((a.r + b.g) * 3.2), 0.0, 1.0), 9.0) * pow(clamp(1.0 - abs((b.r - c.g) * 3.0), 0.0, 1.0), 3.0);
		// single sparks where a wavelet happens to catch a lamp
		float spark = smoothstep(0.27, 0.4, c.r + b.r * 0.5) * smoothstep(40.0, 6.0, out_from_wall);
		// sodium amber whatever colour the wall behind has
		float lit = dot(lamps, vec3(0.33));
		glow += vec3(1.0, 0.66, 0.34) * lit * (web * shallows * 0.9 + spark * 1.3);
	}
	EMISSION = glow;
}
