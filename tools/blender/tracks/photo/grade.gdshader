shader_type canvas_item;
// Lens: slight vignette, chromatic fringe and film grain.
uniform sampler2D screen : hint_screen_texture, filter_linear;

void fragment() {
	vec2 d = SCREEN_UV - vec2(0.5);
	float r2 = dot(d, d);
	vec2 shift = d * r2 * 0.004;
	vec3 c = vec3(texture(screen, SCREEN_UV + shift).r, texture(screen, SCREEN_UV).g,
			texture(screen, SCREEN_UV - shift).b);
	c *= 1.0 - r2 * 0.55;
	float grain = fract(sin(dot(FRAGCOORD.xy, vec2(12.9898, 78.233))) * 43758.5453) - 0.5;
	COLOR = vec4(c + grain * 0.022, 1.0);
}
