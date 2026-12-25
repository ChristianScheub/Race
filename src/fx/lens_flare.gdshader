shader_type canvas_item;
render_mode unshaded, blend_add;
// A restrained flare: a soft halo around the sun and a few faint ghosts on the
// line through the middle of the picture.

uniform vec2 sun = vec2(0.5, 0.2);
uniform float strength : hint_range(0.0, 1.0) = 0.0;
uniform vec3 tint : source_color = vec3(1.0, 0.8, 0.55);
uniform float aspect = 1.78;

float disc(vec2 uv, vec2 centre, float radius, float soft) {
	vec2 d = (uv - centre) * vec2(aspect, 1.0);
	return 1.0 - smoothstep(radius * (1.0 - soft), radius, length(d));
}

void fragment() {
	vec2 away = vec2(0.5) - sun;
	float glow = pow(disc(SCREEN_UV, sun, 0.42, 1.0), 2.0) * 0.30;
	// No small bright ghost beyond the middle: it lands on the followed car and
	// reads as a red spot on the paint.
	float ghosts = disc(SCREEN_UV, sun + away * 0.7, 0.035, 0.5) * 0.07
			+ disc(SCREEN_UV, sun + away * 1.25, 0.075, 0.3) * 0.02;
	COLOR = vec4(tint * (glow + ghosts) * strength, 1.0);
}
