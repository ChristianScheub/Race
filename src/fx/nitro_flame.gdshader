shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never;
// A thin blue exhaust flame on a cone: bright at the pipe, fading and
// flickering towards the tip, soft at the silhouette.

uniform float seed = 0.0;
uniform float height = 0.55;
uniform float strength = 1.0;

varying float along;

void vertex() {
	// The cone's height runs along +Y from the pipe (-0.5) to the tip (0.5).
	along = VERTEX.y / height + 0.5;
	float wobble = sin(TIME * 53.0 + seed + VERTEX.y * 23.0) * 0.012 * along;
	VERTEX.x += wobble;
}

void fragment() {
	float t = clamp(along, 0.0, 1.0);
	float flicker = 0.8 + 0.2 * sin(TIME * 71.0 + seed * 3.0 - t * 14.0);
	float soft = pow(abs(dot(normalize(NORMAL), VIEW)), 0.6);
	vec3 core = mix(vec3(0.7, 0.85, 1.0), vec3(0.05, 0.3, 1.0), smoothstep(0.0, 0.35, t));
	ALBEDO = core * 2.6 * flicker;
	ALPHA = (1.0 - smoothstep(0.35, 1.0, t)) * soft * flicker * strength;
}
