shader_type spatial;
render_mode blend_mix, unshaded, depth_draw_never, shadows_disabled;
// Soft darkening under the car and tight dark spots where the tyres stand.

// Half track width and half wheelbase in metres.
uniform vec2 wheel = vec2(0.8, 1.3);

void fragment() {
	vec2 p = (UV - 0.5) * vec2(4.0, 7.0);
	vec2 q = abs(p) - vec2(wheel.x - 0.15, wheel.y + 0.45);
	float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0);
	float body = 0.88 * (1.0 - smoothstep(-0.35, 0.7, d));
	vec2 from_wheel = (abs(p) - wheel) / vec2(0.34, 0.55);
	float tyre = 0.96 * (1.0 - smoothstep(0.25, 1.0, length(from_wheel)));
	ALBEDO = vec3(0.0);
	ALPHA = max(body, tyre);
}
