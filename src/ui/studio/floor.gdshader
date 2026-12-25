shader_type spatial;
render_mode blend_mix, unshaded, depth_draw_never, shadows_disabled;
// A sealed or wet floor: a soft reflection over the floor of the photo.

uniform sampler2D reflection_map : source_color, repeat_disable, filter_linear;
uniform float strength = 0.6;

varying vec3 world;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float away = length(world.xz);
	// The mirror camera sees the reflection upside down.
	vec2 at = vec2(SCREEN_UV.x, 1.0 - SCREEN_UV.y);
	// Sharp where the tyres touch, softer further out.
	float spread = mix(0.0006, 0.007, smoothstep(0.8, 3.5, away));
	vec3 mirrored = vec3(0.0);
	for (int i = 0; i < 16; i++) {
		float angle = float(i) * 2.39996;
		float radius = sqrt((float(i) + 0.5) / 16.0) * spread;
		mirrored += texture(reflection_map, at + vec2(cos(angle), sin(angle) * 1.8) * radius).rgb;
	}
	ALBEDO = mirrored / 16.0;
	float glance = 0.28 + 0.4 * pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	ALPHA = strength * glance * (1.0 - smoothstep(2.5, 9.0, away));
}
