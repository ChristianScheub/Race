shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never;
// Nitro exhaust from a rendered flame flipbook (16 frames, 8 x 2), shown on two
// crossed planes along the flame axis.

uniform sampler2D frames : source_color, filter_linear_mipmap, repeat_disable;
uniform float seed = 0.0;
uniform float strength = 2.4;

void fragment() {
	float index = floor(mod(TIME * 30.0 + seed, 16.0));
	vec2 cell = vec2(mod(index, 8.0), floor(index / 8.0));
	// UV.y runs from the tip (0) to the pipe (1), like the rendered frames.
	vec2 uv = (cell + clamp(UV, vec2(0.01), vec2(0.99))) / vec2(8.0, 2.0);
	// Fade planes seen edge-on, so they never show as hard lines.
	float facing = smoothstep(0.05, 0.45, abs(dot(normalize(NORMAL), VIEW)));
	ALBEDO = texture(frames, uv).rgb * strength * mix(0.45, 1.0, facing);
}
