shader_type spatial;
// Harbor water: ripples, sky reflection and long reflections of the far shore lights.
uniform sampler2D noise_map : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D lightmap : hint_default_black, filter_linear, repeat_disable;
uniform vec2 map_origin;
uniform vec2 map_size;
varying vec3 world;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = world.xz;
	vec2 a = texture(noise_map, p / 19.0 + TIME * vec2(0.011, 0.007)).rg - 0.5;
	vec2 b = texture(noise_map, p / 7.0 - TIME * vec2(0.017, 0.013)).rg - 0.5;
	vec2 ripple = a + b * 0.6;
	NORMAL_MAP = vec3(0.5 + ripple.x * 0.35, 0.5 + ripple.y * 0.35, 1.0);
	ALBEDO = vec3(0.012, 0.03, 0.048);
	ROUGHNESS = 0.08;
	SPECULAR = 0.6;
	float column = texture(noise_map, vec2((p.y + ripple.x * 14.0) / 90.0, 0.37)).b;
	float streak = smoothstep(0.66, 0.8, column) * smoothstep(-20.0, -320.0, p.x + ripple.y * 40.0);
	vec3 tone = mix(vec3(1.0, 0.65, 0.3), vec3(0.45, 0.65, 1.0), step(0.5, fract(p.y / 83.0)));
	float near_column = texture(noise_map, vec2((p.y + ripple.x * 5.0) / 31.0, 0.71)).r;
	float quay_glint = smoothstep(0.62, 0.8, near_column) * smoothstep(-70.0, -20.0, p.x);
	float broken = 0.35 + 1.3 * clamp(0.5 + ripple.y * 3.0, 0.0, 1.0);
	EMISSION = (tone * streak * 0.8 + vec3(1.0, 0.62, 0.3) * quay_glint * 0.3) * broken + vec3(0.004, 0.01, 0.018);
}
