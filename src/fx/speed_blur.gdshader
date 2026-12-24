shader_type canvas_item;
render_mode unshaded;
// Radial blur that only touches the edges of the picture; the car and the road
// ahead stay sharp.

uniform sampler2D screen : hint_screen_texture, filter_linear;
uniform float amount : hint_range(0.0, 1.0) = 0.0;

void fragment() {
	vec2 from_center = SCREEN_UV - vec2(0.5, 0.45);
	float edge = smoothstep(0.22, 0.62, length(from_center));
	vec2 stride = from_center * amount * edge * 0.014;
	vec3 sum = vec3(0.0);
	for (int i = 0; i < 8; i++) {
		sum += texture(screen, SCREEN_UV - stride * float(i)).rgb;
	}
	COLOR = vec4(sum / 8.0, 1.0);
}
