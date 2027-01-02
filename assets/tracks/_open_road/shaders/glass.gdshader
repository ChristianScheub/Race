shader_type spatial;
// Window panes: the sky mirrors in the glass, behind it a room is ray-cast in the shader
// (interior mapping) with curtains, blinds and things on the sill, different in every window.
// UV metres from the lower left corner, COLOR.r = width / 4, COLOR.g = height / 4.

#include "frame.gdshaderinc"

uniform sampler2D wear_map : filter_linear_mipmap, repeat_enable;
uniform float daylight = 1.0;
uniform float lit_share = 0.0;
uniform float interiors = 1.0;

// where the local origin lies: patterns stay put when the world is moved back to the car
global uniform vec3 world_origin;
varying vec3 origin_seed;

float hash(float n) {
	return fract(sin(n) * 43758.5453);
}

void vertex() {
	origin_seed = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + world_origin;
}

void fragment() {
	float w = COLOR.r * 4.0;
	float h = COLOR.g * 4.0;
	if (w < 0.25 || h < 0.25) {
		w = 1.2;
		h = 1.3;
	}
	vec3 t;
	vec3 b;
	uv_frame(VERTEX, UV, NORMAL, t, b);
	vec3 dir = normalize(vec3(dot(-VIEW, t), dot(-VIEW, b), min(dot(-VIEW, NORMAL), -0.05)));
	vec2 p = UV;
	// one number per window: its lower left corner in the world
	vec3 right_world = (INV_VIEW_MATRIX * vec4(t, 0.0)).xyz;
	vec3 corner = origin_seed - right_world * UV.x - vec3(0.0, UV.y, 0.0);
	float seed = hash(dot(floor(corner * 2.0 + 0.5), vec3(12.9898, 78.233, 37.719)) + UV2.x * 17.0);
	float r1 = hash(seed * 91.3 + 1.0);
	float r2 = hash(seed * 47.1 + 2.0);
	float r3 = hash(seed * 23.7 + 3.0);
	float r4 = hash(seed * 11.9 + 4.0);

	// the room behind: a box a little larger than the window
	vec3 lo = vec3(-0.9 - r1, -0.9, -3.0 - r2 * 2.0);
	vec3 hi = vec3(w + 0.9 + r3, h + 0.45, 0.0);
	vec3 start = vec3(p, 0.0);
	vec3 far = mix(lo, hi, step(vec3(0.0), dir));
	vec3 reach = (far - start) / dir;
	float d = min(reach.x, min(reach.y, reach.z));
	vec3 hit = start + dir * d;
	vec3 wall = mix(vec3(0.62, 0.58, 0.5), vec3(0.45, 0.5, 0.56), r1);
	wall = mix(wall, vec3(0.6, 0.45, 0.32), step(0.75, r3));
	vec3 room;
	if (reach.y <= min(reach.x, reach.z)) {
		room = dir.y > 0.0 ? vec3(0.55) : vec3(0.16, 0.1, 0.06);
	} else if (reach.z <= reach.x) {
		room = wall;
		// a cupboard or sofa below, a picture above
		vec2 q = hit.xy;
		float furniture = step(abs(q.x - mix(lo.x, hi.x, r2)), 0.7) * step(q.y, lo.y + 0.8 + r4 * 1.3);
		room = mix(room, vec3(0.13, 0.08, 0.05) * (0.6 + r4 * 2.0), furniture);
		float picture = step(abs(q.x - mix(lo.x, hi.x, r4)), 0.35) * step(abs(q.y - h * 0.7), 0.25);
		room = mix(room, vec3(r2, 0.25, r3) * 0.4, picture * (1.0 - furniture));
	} else {
		room = wall * 0.72;
		float door = step(abs(hit.z - lo.z * 0.6), 0.5) * step(hit.y, lo.y + 2.1) * step(0.5, r4);
		room = mix(room, vec3(0.2, 0.14, 0.09), door);
	}
	// light from the window fades into the depth and the corners
	room *= mix(1.0, 0.22, clamp(-hit.z / -lo.z, 0.0, 1.0));

	// curtains just behind the pane
	float cd = 0.14 / -dir.z;
	vec2 c = p + dir.xy * cd;
	vec2 rel = c / vec2(w, h);
	float folds = 0.75 + 0.25 * sin(c.x * 48.0 + sin(c.x * 13.0) * 2.0);
	vec3 cloth = r2 < 0.6 ? vec3(0.72, 0.7, 0.66) : mix(vec3(0.45, 0.16, 0.1), vec3(0.2, 0.27, 0.34), r3);
	float curtain = 0.0;
	if (r1 > 0.35) {
		float open_w = 0.08 + r4 * 0.28;
		float hang = abs(rel.x - 0.5) * 2.0;
		curtain = step(1.0 - open_w * 2.0 - 0.06 * (1.0 - rel.y), hang);
		if (r3 > 0.7) {
			curtain = max(curtain, step(rel.y, 0.55) * step(0.5, r4) * 0.7); // net curtain
		}
		room = mix(room, cloth * folds, curtain);
	}
	// roller shutter or blind from the top
	float drop = r4 > 0.72 ? (r2 * 0.7 + 0.1) : 0.0;
	if (rel.y > 1.0 - drop) {
		room = vec3(0.5, 0.5, 0.48) * (0.75 + 0.25 * step(0.25, fract(c.y * 11.0)));
	}
	// a plant or a vase on the sill
	if (r3 < 0.3) {
		vec2 pot = c - vec2(w * (0.25 + r4 * 0.5), 0.0);
		float leaves = texture(wear_map, c * 2.3 + seed).g;
		if (length(pot - vec2(0.0, 0.3)) < 0.14 + (leaves - 0.5) * 0.25) {
			room = vec3(0.05, 0.09, 0.03) * (0.5 + leaves);
		} else if (abs(pot.x) < 0.08 && pot.y < 0.17) {
			room = vec3(0.35, 0.12, 0.06);
		}
	}
	room = mix(vec3(0.16, 0.15, 0.14), room, interiors);
	float bright = daylight * 0.22;
	float lit = step(hash(seed * 7.7), lit_share);
	vec3 lamp = mix(vec3(1.0, 0.68, 0.38), vec3(0.75, 0.82, 1.0), step(0.85, r4));
	vec3 inside = room * mix(bright, 0.9, lit) * mix(vec3(1.0), lamp, lit);

	// casements: a post in the middle of wide windows, a transom in tall ones
	float post = w > 0.95 ? 1.0 - smoothstep(0.025, 0.032, abs(p.x - w * 0.5)) : 0.0;
	float rim = min(min(p.x, w - p.x), min(p.y, h - p.y));
	float border = 1.0 - smoothstep(0.066, 0.074, rim);
	float frame = max(post, border);
	// some houses have divided lights: thin bars across both casements
	float house = fract(UV2.x * 41.3);
	if (house < 0.38 && w > 0.5) {
		float rows = h > 1.2 ? 3.0 : 2.0;
		float bar = 1.0 - smoothstep(0.012, 0.018, abs(fract(p.y / h * rows + 0.5) - 0.5) * h / rows);
		if (house < 0.16) {
			bar = max(bar, 1.0 - smoothstep(0.012, 0.018, abs(abs(p.x - w * 0.5) - w * 0.25)));
		}
		frame = max(frame, bar * (1.0 - smoothstep(0.004, 0.02, fwidth(p.x))));
	}
	// the reveal shades the top and one side of the pane
	float shade = mix(0.55, 1.0, smoothstep(0.0, 0.22, h - p.y)) * mix(0.75, 1.0, smoothstep(0.0, 0.12, p.x));

	// the inner edge of the casement catches shade: it reads as a profile with depth
	float bevel = 1.0 - 0.45 * smoothstep(0.045, 0.062, rim) * border;
	inside *= mix(0.55, 1.0, smoothstep(0.07, 0.12, rim));
	ALBEDO = mix(vec3(0.24, 0.29, 0.34), vec3(0.62, 0.63, 0.61) * bevel, frame) * shade * mix(0.6, 1.0, COLOR.a);
	ROUGHNESS = mix(0.02, 0.4, frame);
	SPECULAR = mix(1.0, 0.35, frame);
	// panes are coated: they mirror the sky and the houses opposite clearly
	METALLIC = mix(0.55, 0.0, frame);
	// old panes are never quite flat
	vec2 wobble = texture(wear_map, p * 0.6 + seed * 3.0).bg - 0.5;
	NORMAL = normalize(NORMAL + (t * (wobble.x * 0.06 + (r1 - 0.5) * 0.03) + b * (wobble.y * 0.06 + (r2 - 0.5) * 0.03)) * (1.0 - frame));
	float fresnel = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 4.0);
	EMISSION = inside * shade * (1.0 - frame) * (1.0 - fresnel * 0.8);
}
