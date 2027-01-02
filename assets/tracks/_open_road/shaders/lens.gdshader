shader_type canvas_item;
// Rain: streaks falling past the camera and a few small clear drops on the lens, each bending
// the picture like a tiny lens and catching a highlight. One screen read, only inside a drop.
uniform sampler2D screen : hint_screen_texture, filter_linear;
uniform float amount = 0.6;

vec2 hash2(vec2 p) {
	return fract(sin(vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)))) * 43758.5453);
}

float streaks(vec2 p, float cells, float speed, float length_of) {
	p.x += p.y * 0.08;
	vec2 q = vec2(p.x * cells, p.y * cells / length_of - TIME * speed);
	vec2 id = floor(q);
	vec2 r = hash2(id);
	vec2 f = fract(q);
	float line = 1.0 - smoothstep(0.015, 0.055, abs(f.x - 0.2 - r.x * 0.6));
	return line * smoothstep(0.0, 0.5, f.y) * (1.0 - smoothstep(0.55, 1.0, f.y)) * step(r.y, 0.3);
}

void fragment() {
	vec2 size = 1.0 / SCREEN_PIXEL_SIZE;
	vec2 p = SCREEN_UV * vec2(size.x / size.y, 1.0);
	float rain = streaks(p, 38.0, 9.0, 7.0) * 0.16 + streaks(p + 3.7, 71.0, 13.0, 6.0) * 0.1;
	vec4 drop = vec4(0.0);
	float cells = 13.0;
	vec2 q = p * cells;
	vec2 id = floor(q);
	vec2 r = hash2(id + 31.0);
	// drops appear, sit and dry again
	float life = fract(TIME * (0.06 + r.x * 0.08) + r.y);
	if (hash2(id * 1.7 + 5.0).x < 0.16 * amount) {
		vec2 d = fract(q) - 0.5 - (hash2(id + 9.0) - 0.5) * 0.5;
		d.y *= 0.85;
		float radius = (0.07 + r.x * 0.1) * smoothstep(0.0, 0.05, life) * (1.0 - smoothstep(0.75, 1.0, life));
		float inside = 1.0 - smoothstep(radius * 0.8, radius, length(d));
		if (inside > 0.0) {
			vec2 bend = -d / cells * 1.7;
			vec3 seen = textureLod(screen, SCREEN_UV + bend * vec2(size.y / size.x, 1.0), 0.0).rgb;
			float glint = 1.0 - smoothstep(0.0, radius * 0.35, length(d - vec2(-0.3, -0.35) * radius));
			drop = vec4(seen * 1.22 + vec3(0.02, 0.022, 0.028) + glint * 0.18, inside * 0.85);
		}
	}
	vec3 streak = vec3(0.62, 0.67, 0.78);
	float a = drop.a + rain * (1.0 - drop.a);
	COLOR = vec4((drop.rgb * drop.a + streak * rain * (1.0 - drop.a)) / max(a, 0.001), a);
}
