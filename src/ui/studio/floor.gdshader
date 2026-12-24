shader_type spatial;
render_mode blend_mix, depth_draw_always, specular_schlick_ggx;
// Polished dark concrete: lets the mirrored car through and fades into the backdrop.

uniform sampler2D albedo_map : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D rough_map : repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D normal_map : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform vec3 backdrop : source_color;

varying vec3 world;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 uv = world.xz / 2.6;
	float away = length(world.xz);
	float fade = smoothstep(3.0, 11.0, away);
	float rough = texture(rough_map, uv).r;
	vec3 grain = texture(albedo_map, uv).rgb;
	ALBEDO = mix(grain * 0.07, vec3(0.0), fade);
	ROUGHNESS = mix(0.3 + rough * 0.5, 1.0, fade);
	SPECULAR = 0.08 * (1.0 - fade);
	NORMAL_MAP = texture(normal_map, uv).rgb;
	NORMAL_MAP_DEPTH = 0.4;
	EMISSION = backdrop * fade;
	ALPHA = mix(0.72 + rough * 0.2, 1.0, smoothstep(2.5, 6.0, away));
}
