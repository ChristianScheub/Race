shader_type spatial;
render_mode blend_mix, unshaded, depth_draw_never, shadows_disabled;
// Soft darkening right under the car.

void fragment() {
	vec2 p = (UV - 0.5) * vec2(3.4, 6.0);
	vec2 q = abs(p) - vec2(0.55, 1.65);
	float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0);
	ALBEDO = vec3(0.0);
	ALPHA = 0.88 * (1.0 - smoothstep(-0.35, 0.75, d));
}
