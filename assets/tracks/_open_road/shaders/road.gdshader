shader_type spatial;
// Asphalt of a German country road: scanned aggregate, wheel tracks, repairs, cracks, the seam
// in the middle, manhole covers, grit along the edges and worn markings. When wet, puddles and the
// mirrored street lamps are computed from their known positions (no screen space needed).
// UV.x metres from the centre line, UV.y metres along. UV2.x half width, UV2.y centre line style
// (0 dashed, 1 solid, 2 none, 3 start; + 4 where a kerb borders the road).

#include "frame.gdshaderinc"
#include "gravel.gdshaderinc"

uniform sampler2D albedo_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_map : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D gravel_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D wear_map : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 asphalt : source_color = vec3(0.3, 0.308, 0.322);
uniform float markings = 1.0;
uniform float wetness = 0.0;
uniform int lamp_count = 0;
uniform vec3 lamps[32];
// the player's headlights: world position of both lamps and the way they look (level)
uniform int car_lamp_count = 0;
uniform vec3 car_lamps[2];
uniform vec3 car_heading = vec3(0.0, 0.0, -1.0);
uniform vec3 lamp_colour : source_color = vec3(1.0, 0.72, 0.45);

// where the local origin lies: patterns stay put when the world is moved back to the car
global uniform vec3 world_origin;

float hash(float n) {
	return fract(sin(n * 91.7) * 43758.5453);
}

float line_at(float x, float centre, float half_width, float soft) {
	return 1.0 - smoothstep(half_width - soft, half_width + soft, abs(x - centre));
}

void fragment() {
	float across = UV.x;
	float along = UV.y;
	float half_w = UV2.x > 0.5 ? UV2.x : 3.5;
	float built_up = step(3.5, UV2.y);
	float style = UV2.y - 4.0 * built_up;
	vec2 uv = vec2(across, -along) / 3.0;
	vec3 scan = texture(albedo_map, uv).rgb * 2.0;
	vec4 wide = texture(wear_map, vec2(across / 13.0, along / 17.0));
	vec4 fine = texture(wear_map, vec2(across / 4.3 + 0.31, along / 11.0));
	vec4 drag = texture(wear_map, vec2(across / 2.1, along / 97.0));

	// lanes: two tyre tracks each, polished and a little darker; oil between them
	float lane = abs(across) - half_w * 0.5;
	float track = exp(-pow((abs(lane) - 0.82) / 0.3, 2.0));
	float oil = exp(-pow(lane / 0.35, 2.0)) * smoothstep(0.35, 0.75, drag.g);
	vec3 colour = asphalt * scan;
	colour *= 1.0 + (wide.b - 0.5) * 0.34 + (drag.b - 0.5) * 0.2;
	colour *= 1.0 - 0.13 * track * (0.5 + drag.g) - 0.2 * oil;
	colour *= mix(vec3(1.0), vec3(1.05, 1.0, 0.95), wide.g);

	// repairs: now and then a darker, smoother rectangle in one lane
	float block = floor(along / 27.0);
	float repair = 0.0;
	float joint = 0.0;
	if (hash(block) > 0.62) {
		vec2 centre = vec2((hash(block + 1.0) - 0.5) * half_w * 1.4, block * 27.0 + 6.0 + hash(block + 2.0) * 13.0);
		vec2 size = vec2(0.5 + hash(block + 3.0) * 1.1, 0.8 + hash(block + 4.0) * 4.0);
		vec2 d = abs(vec2(across, along) - centre) - size + (fine.gb - 0.5) * 0.12;
		float e = max(d.x, d.y);
		repair = 1.0 - smoothstep(-0.01, 0.01, e);
		joint = 1.0 - smoothstep(0.012, 0.028, abs(e));
	}
	colour *= 1.0 - repair * (0.28 - (scan.g - 1.0) * 0.25);

	// cracks, the longitudinal seam and its tar
	float seam = line_at(across + (fine.b - 0.5) * 0.14 + (drag.b - 0.5) * 0.3, 0.22, 0.008, 0.012)
			* smoothstep(0.35, 0.55, wide.g);
	float crack = max(texture(wear_map, vec2(across, along) / 7.0).r * smoothstep(0.6, 0.85, fine.g), max(seam, joint));
	colour *= 1.0 - 0.42 * crack;

	// manhole covers
	float cell = floor(along / 38.0);
	vec2 hole = vec2((hash(cell + 7.0) - 0.5) * (half_w * 1.5), cell * 38.0 + 8.0 + hash(cell + 8.0) * 22.0);
	float from_hole = distance(vec2(across, along), hole);
	float cover = (1.0 - smoothstep(0.31, 0.325, from_hole)) * step(0.35, hash(cell + 9.0));
	float ring = (1.0 - smoothstep(0.006, 0.016, abs(from_hole - 0.33))) + cover * (1.0 - smoothstep(0.004, 0.012, abs(from_hole - 0.24)));
	vec2 grid = abs(fract((vec2(across, along) - hole) / 0.075) - 0.5);
	vec3 iron = vec3(0.07, 0.062, 0.055) * (0.75 + 0.6 * step(0.22, min(grid.x, grid.y)) + wide.a * 0.3);
	colour = mix(colour, iron, cover);
	colour *= 1.0 - 0.6 * ring * step(0.35, hash(cell + 9.0));

	// grit and dust at the edges
	float edge = smoothstep(half_w - 0.55, half_w - 0.02, abs(across) + (fine.g - 0.5) * 0.5);
	colour = mix(colour, vec3(0.12, 0.1, 0.075) * (0.4 + fine.a * 1.2), edge * 0.45);
	// outside the marked carriageway the asphalt crumbles into the gravel of the verge
	float ragged_edge = abs(across) - half_w - 0.3 + (fine.g - 0.5) * 1.1 + (wide.a - 0.5) * 0.5;
	float loose = UV2.x > 0.5 ? smoothstep(0.15, 0.4, ragged_edge) * (1.0 - built_up) : 0.0;
	vec3 here = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	colour = mix(colour, shoulder_gravel(gravel_map, here.xz + world_origin.xz, wide.g), loose);

	// markings: rounded by the grain, worn where tyres cross them
	float soft = max(fwidth(across), 0.004);
	float ragged = (fine.a - 0.5) * 0.012;
	float edge_paint = line_at(abs(across) + ragged, half_w - 0.27, 0.06, soft);
	float centre = line_at(across + ragged, 0.0, 0.06, soft);
	if (style < 0.5) {
		float m = mod(along, 9.0);
		float s = max(fwidth(along), 0.004);
		centre *= smoothstep(0.0, s, m) * (1.0 - smoothstep(3.0 - s, 3.0 + s, m));
	} else if (style > 1.5) {
		centre = 0.0;
	}
	float paint = max(edge_paint, centre) * markings;
	// start and finish: a chequered strip across the whole carriageway
	float board = 0.0;
	if (style > 2.5) {
		centre = 0.0;
		vec2 square = floor(vec2(across + half_w, along) / 0.6);
		board = step(abs(across), half_w - 0.3);
		paint = mix(paint, mod(square.x + square.y, 2.0), board);
	}
	float worn = smoothstep(0.08, 0.5, fine.a * 0.5 + scan.g * 0.28 + wide.g * 0.3 - track * 0.12);
	paint *= mix(0.45, 0.95, worn) * (1.0 - crack * 0.7);
	colour = mix(colour, vec3(0.018), board * step(paint, 0.01) * 0.85);
	colour = mix(colour, vec3(0.52, 0.52, 0.49) * (0.75 + 0.25 * scan.g) * (0.85 + 0.3 * drag.b), paint);

	float rough = 0.86 + 0.1 * loose - 0.14 * track - 0.1 * repair - 0.18 * paint - 0.3 * cover - 0.2 * oil + (scan.g - 1.0) * 0.1;
	float spec = 0.32;
	float puddle = 0.0;
	if (wetness > 0.0) {
		float low = wide.b * 0.55 + wide.g * 0.3 + track * 0.16 + edge * 0.2;
		puddle = smoothstep(0.62, 0.72, low) * wetness;
		colour *= mix(1.0, 0.55, wetness * (1.0 - paint * 0.5));
		rough = mix(rough, mix(0.26, 0.12, puddle), wetness);
		spec = 0.5;
	}
	ALBEDO = colour * mix(0.5, 1.0, COLOR.a);
	AO = COLOR.a;
	ROUGHNESS = rough;
	SPECULAR = spec;

	vec3 t;
	vec3 b;
	uv_frame(VERTEX, vec2(across, along), NORMAL, t, b);
	vec3 n = texture(normal_map, uv).rgb * 2.0 - 1.0;
	// fewer bumps far away and under water: no sparkle
	float detail = (1.0 - puddle) * mix(1.0, 0.45, wetness) * (1.0 - smoothstep(20.0, 70.0, length(VERTEX)));
	n.xy *= 1.1 * detail * (1.0 - paint * 0.6);
	NORMAL = normalize(t * n.x + b * n.y + NORMAL * max(n.z, 0.1));

	if (wetness > 0.0 && lamp_count > 0) {
		// mirror image of every known lamp, stretched towards the viewer on the rough film
		vec3 world = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
		vec3 eye = normalize(CAMERA_POSITION_WORLD - world);
		vec3 ray = vec3(-eye.x, eye.y, -eye.z);
		vec2 heading = normalize(ray.xz);
		float spread_side = mix(0.0011, 0.00008, puddle);
		float spread_up = mix(0.03, 0.0012, puddle);
		float shine = 0.0;
		// ripples and the coarse stones tear the mirror image into flecks
		vec2 ripple = texture(normal_map, uv * 2.7).rg - 0.5 + (texture(wear_map, vec2(across, along) / 1.9).bg - 0.5) * 0.5;
		for (int i = 0; i < lamp_count; i++) {
			vec3 to_lamp = lamps[i] - world;
			float far_sq = dot(to_lamp, to_lamp);
			if (far_sq > 14400.0) {
				continue;
			}
			to_lamp *= inversesqrt(far_sq);
			vec2 flat_dir = normalize(to_lamp.xz);
			float turn = heading.x * flat_dir.y - heading.y * flat_dir.x + ripple.x * mix(0.11, 0.01, puddle);
			float rise = ray.y - to_lamp.y + ripple.y * mix(0.5, 0.04, puddle);
			shine += step(0.0, dot(heading, flat_dir)) * exp(-turn * turn / spread_side - rise * rise / spread_up)
					/ (1.0 + far_sq / 2500.0);
		}
		float fresnel = 0.25 + 0.75 * pow(1.0 - max(eye.y, 0.0), 4.0);
		float patchy = smoothstep(0.25, 0.75, fine.a * 0.6 + wide.g * 0.5);
		EMISSION = lamp_colour * shine * fresnel * wetness * mix(0.35 + 2.0 * patchy, 3.0, puddle);
	}
	if (wetness > 0.0) {
		// the night sky with the town's glow lies on the water, brighter at flat angles
		float flat_view = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 2.0);
		EMISSION += vec3(0.016, 0.019, 0.03) * wetness * (0.25 + flat_view) * (0.5 + puddle);
	}
	if (wetness > 0.0 && car_lamp_count > 0) {
		// a wet road throws little of a lamp back, so the two soft cones are added here
		vec3 spot = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
		vec2 ahead = normalize(car_heading.xz);
		float cone = 0.0;
		for (int i = 0; i < car_lamp_count; i++) {
			vec2 to = spot.xz - car_lamps[i].xz;
			float reach = dot(to, ahead);
			float aside = dot(to, vec2(-ahead.y, ahead.x)) / (0.55 + max(reach, 0.0) * 0.15);
			cone += smoothstep(0.5, 5.0, reach) * exp(-aside * aside) / (1.0 + pow(reach / 34.0, 3.0));
		}
		EMISSION += vec3(0.8, 0.86, 1.0) * cone * (ALBEDO * 3.2 + 0.022) * wetness;
	}
}
