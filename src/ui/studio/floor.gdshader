shader_type spatial;
render_mode depth_draw_opaque, specular_schlick_ggx;
// Rough, stained concrete with a soft reflection, fading into the backdrop.

uniform sampler2D albedo_map : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D rough_map : repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D normal_map : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D reflection_map : source_color, repeat_disable, filter_linear;
uniform vec3 backdrop : source_color;

varying vec3 world;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 uv = world.xz / 2.6;
	float away = length(world.xz);
	float fade = smoothstep(7.0, 15.0, away);
	float rough = texture(rough_map, uv).r;
	vec3 grain = texture(albedo_map, uv).rgb;
	vec3 bump = texture(normal_map, uv).rgb;
	// The mirror camera sees the reflection upside down.
	vec2 at = vec2(SCREEN_UV.x, 1.0 - SCREEN_UV.y) + (bump.xy - 0.5) * 0.02;
	float spread = 0.002 + rough * rough * 0.016;
	vec3 mirrored = vec3(0.0);
	for (int i = 0; i < 24; i++) {
		float angle = float(i) * 2.39996;
		float radius = sqrt((float(i) + 0.5) / 24.0) * spread;
		mirrored += texture(reflection_map, at + vec2(cos(angle), sin(angle) * 1.8) * radius).rgb;
	}
	mirrored /= 24.0;
	float glance = 0.16 + 0.4 * pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	ALBEDO = mix(grain * 0.11, vec3(0.0), fade);
	ROUGHNESS = 0.82;
	SPECULAR = 0.08 * (1.0 - fade);
	NORMAL_MAP = bump;
	NORMAL_MAP_DEPTH = 0.8;
	EMISSION = mix(mirrored * glance * (1.15 - rough * 0.7), backdrop, fade);
}
