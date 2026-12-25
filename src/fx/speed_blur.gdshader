shader_type canvas_item;
render_mode unshaded;
// Radial blur that only touches the edges of the picture; the followed car and
// the road ahead stay sharp. Nitro adds a blue tint at the rim.

uniform sampler2D screen : hint_screen_texture, filter_linear;
uniform float amount : hint_range(0.0, 1.0) = 0.0;
uniform float rush : hint_range(0.0, 1.0) = 0.0;
uniform float boost : hint_range(0.0, 1.0) = 0.0;
// Ellipse around the car in screen UV, left sharp.
uniform vec2 car_center = vec2(0.5, 0.72);
uniform vec2 car_radius = vec2(0.2, 0.2);

void fragment() {
	vec2 from_center = SCREEN_UV - vec2(0.5, 0.45);
	float edge = smoothstep(0.36, 0.72, length(from_center));
	float car = smoothstep(1.0, 1.45, length((SCREEN_UV - car_center) / max(car_radius, vec2(0.01))));
	// The outer 15 % left and right; the bottom corners keep the road sharp.
	float side = smoothstep(0.34, 0.47, abs(SCREEN_UV.x - 0.5))
			* (1.0 - smoothstep(0.75, 0.95, SCREEN_UV.y));
	float strength = max(amount * edge, rush * side * 0.9);
	vec2 stride = from_center * strength * car * 0.0055;
	vec3 sum = texture(screen, SCREEN_UV).rgb;
	// Only the smeared parts pay for the samples. The offset differs from pixel
	// to pixel, which turns steps and ghost images into fine grain.
	if (length(stride / SCREEN_PIXEL_SIZE) > 0.05) {
		float jitter = fract(52.9829189 * fract(dot(FRAGCOORD.xy, vec2(0.06711056, 0.00583715))));
		sum = vec3(0.0);
		for (int i = 0; i < 16; i++) {
			// Same reach as before: nine strides.
			sum += textureLod(screen, SCREEN_UV - stride * ((float(i) + jitter) * 0.5625), 0.0).rgb;
		}
		sum /= 16.0;
	}
	float rim = smoothstep(0.35, 0.75, length(from_center)) * boost;
	COLOR = vec4(sum + vec3(0.02, 0.12, 0.3) * rim * car, 1.0);
}
