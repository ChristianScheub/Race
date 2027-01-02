shader_type canvas_item;
// Rain on the lens: sitting drops and a few that run down, each bending the picture like a tiny
// lens. One screen read per pixel, and only inside a drop.
uniform sampler2D screen : hint_screen_texture, filter_linear;
uniform float amount = 0.7;

vec2 hash2(vec2 p) {
	return fract(sin(vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)))) * 43758.5453);
}

void fragment() {
	vec2 size = 1.0 / SCREEN_PIXEL_SIZE;
	vec2 p = SCREEN_UV * vec2(size.x / size.y, 1.0);
	vec2 offset = vec2(0.0);
	float cover = 0.0;
	float rim = 0.0;
	for (int layer = 0; layer < 2; layer++) {
		float cells = layer == 0 ? 9.0 : 19.0;
		vec2 q = p * cells;
		vec2 id = floor(q);
		vec2 r = hash2(id + float(layer) * 31.0);
		// drops appear, sit and dry again
		float life = fract(TIME * (0.05 + r.x * 0.08) + r.y);
		if (hash2(id * 1.7 + 5.0).x > (layer == 0 ? 0.22 : 0.3) * amount) {
			continue;
		}
		vec2 centre = 0.5 + (hash2(id + 9.0) - 0.5) * 0.5;
		float radius = (layer == 0 ? 0.16 + r.x * 0.14 : 0.1 + r.y * 0.1) * smoothstep(0.0, 0.05, life) * (1.0 - smoothstep(0.75, 1.0, life));
		vec2 d = fract(q) - centre;
		d.y *= 0.88;
		float inside = 1.0 - smoothstep(radius * 0.7, radius, length(d));
		if (inside > 0.0) {
			offset = -d / cells * 1.4;
			cover = inside;
			rim = smoothstep(radius * 0.45, radius, length(d));
		}
	}
	vec3 colour = textureLod(screen, SCREEN_UV + offset * vec2(size.y / size.x, 1.0), 0.0).rgb;
	COLOR = vec4(colour * (1.08 - rim * 0.3), cover * 0.92);
}
