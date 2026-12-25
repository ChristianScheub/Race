shader_type spatial;
// Wet asphalt: photo textures in world space, puddles, rubber, patches, worn markings,
// lit by the baked light map.
uniform sampler2D albedo_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_map : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rough_map : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D occlusion_map : hint_default_white, filter_linear, repeat_disable;
uniform vec4 occlusion_rect = vec4(0.0);
uniform sampler2D noise_map : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D lightmap : hint_default_black, filter_linear, repeat_disable;
uniform vec2 map_origin;
uniform vec2 map_size;
uniform float wetness = 1.0;
// a dry road with puddles left from the last shower, mostly along its edges (0 = none)
uniform float puddle_patches = 0.0;
// Graphics.reflection_level(): at 0 no lamp reflections and no leftover puddles
uniform int reflections = 2;
uniform float road_half = 7.0;
// distances along the track between which cars brake hard
uniform vec2 braking = vec2(-1.0);
uniform vec3 centre_paint : source_color = vec3(0.73, 0.74, 0.71);
varying vec3 world;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

// Reflections of the lamps (every 24 m, alternating sides) and of the barrier signs (every 17 m)
// in the wet surface. Both positions are known, so no screen-space or planar pass is needed and
// every quality level gets them. A rough wet road stretches a highlight towards the viewer, a
// puddle keeps it compact; `ripple` breaks it up with the grain of the asphalt.
vec3 mirrored(float across, float along, vec3 view, float puddle, vec2 ripple) {
	vec3 sum = vec3(0.0);
	float rise = max(view.z, 0.03);
	float reach = 9.25 / rise;
	vec2 hit = vec2(across, along) - view.xy * reach;
	vec3 ray = normalize(vec3(-view.xy, rise));
	vec2 heading = normalize(ray.xy + vec2(0.0, 1e-5));
	float spread_side = mix(0.0009, 0.00018, puddle);
	float spread_up = mix(0.018, 0.0015, puddle);
	float nearest = floor((along + heading.y * min(length(hit - vec2(across, along)), 70.0) - 10.0) / 24.0 + 0.5);
	for (float k = nearest - 2.0; k <= nearest + 1.0; k += 1.0) {
		float side = mod(k, 2.0) > 0.5 ? 1.0 : -1.0;
		vec3 lamp = vec3(side * 8.5 - across, 10.0 + 24.0 * k - along, 9.25);
		vec3 to_lamp = normalize(lamp);
		vec2 flat_dir = normalize(to_lamp.xy + vec2(0.0, 1e-5));
		float turn = heading.x * flat_dir.y - heading.y * flat_dir.x + ripple.x * mix(0.09, 0.01, puddle);
		float tilt = ray.z - to_lamp.z + ripple.y * mix(0.42, 0.04, puddle);
		float facing = step(0.0, dot(heading, flat_dir));
		float fade = 1.0 / (1.0 + dot(lamp, lamp) / 3000.0);
		sum += vec3(1.0, 0.66, 0.36) * 3.0 * fade * facing * exp(-turn * turn / spread_side - tilt * tilt / spread_up);
	}
	return sum;
}

// Colour of whatever stands behind the barrier (neon, containers, gates): the baked light at the
// foot of that wall knows it, so every coloured patch in the water has a visible source beside it.
vec3 wall_mirror(float across, vec3 view, vec2 right, vec2 ahead, vec2 at, float puddle) {
	if (abs(view.x) < 0.001) {
		return vec3(0.0);
	}
	float wall = view.x < 0.0 ? 9.0 : -9.0;
	float to_wall = (across - wall) / view.x;
	float height = view.z * to_wall;
	if (to_wall <= 0.0 || height > 4.0) {
		return vec3(0.0);
	}
	vec2 foot = at + right * (wall - across) - ahead * view.y * to_wall;
	vec3 stored = textureLod(lightmap, (foot - map_origin) / map_size, 0.0).rgb;
	vec3 tone = stored * stored * 4.0;
	float peak = max(tone.r, max(tone.g, tone.b));
	// cyan, blue, magenta and red only: the amber lamps already have their own streaks
	float cool = smoothstep(0.55, 0.9, tone.b / max(peak, 0.001));
	float red = smoothstep(0.72, 0.9, 1.0 - tone.g / max(peak, 0.001));
	return min(tone, vec3(0.9)) * max(cool, red) * exp(-height * height / mix(4.0, 1.0, puddle)) * 1.1;
}

float line_at(float x, float centre, float half_width) {
	float w = fwidth(x);
	return 1.0 - smoothstep(half_width - w, half_width + w, abs(x - centre));
}

void fragment() {
	// UV is (metres across, metres along) / 3, so markings follow every curve
	float across = UV.x * 3.0;
	float along = UV.y * 3.0;
	vec2 p = world.xz;
	vec3 base = texture(albedo_map, p / 3.6).rgb;
	// the dry road keeps the photo's grain: a large second copy would wash it out
	if (wetness > 0.0) {
		base = mix(base, texture(albedo_map, p.yx / 17.0).rgb, 0.4 * wetness);
	}
	vec3 big = texture(noise_map, p / 47.0).rgb;
	vec3 mid = texture(noise_map, p / 13.0).rgb;
	float puddle = smoothstep(0.49, 0.525, big.r * 0.65 + mid.g * 0.35) * wetness;
	// standing water on an otherwise dry road: a dark pool inside a wider soft rim of damp asphalt
	float pool = 0.0;
	float damp = 0.0;
	if (puddle_patches > 0.0 && reflections > 0) {
		// a third, much larger and turned sample decides where any water stayed, so nothing repeats
		float low = big.g * 0.55 + mid.r * 0.45 + 0.07 * smoothstep(1.5, road_half, abs(across))
				+ 0.22 * (texture(noise_map, vec2(p.y, -p.x) / 173.0).b - 0.55);
		float on_road = puddle_patches * (1.0 - smoothstep(road_half - 0.1, road_half + 0.3, abs(across)));
		damp = smoothstep(0.56, 0.65, low) * on_road;
		pool = smoothstep(0.63, 0.655, low) * on_road;
	}
	float rubber = (exp(-pow((abs(across) - 2.2) / 0.55, 2.0)) + exp(-pow((abs(across) - 4.3) / 0.55, 2.0)))
			* smoothstep(0.3, 0.65, texture(noise_map, vec2(across / 3.0, along / 41.0)).g);
	float edge_paint = line_at(abs(across), road_half - 0.4, 0.09);
	float centre = line_at(across, 0.0, 0.08) * step(fract(along / 9.0), 0.42);
	float paint = max(edge_paint, centre);
	// paint wears off in the wheel tracks and flakes everywhere
	float worn = smoothstep(0.36, 0.56, texture(noise_map, p / 1.9).b + 0.06) * (1.0 - 0.5 * clamp(rubber, 0.0, 1.0));
	// the centre line of a dry road is freshly painted: no ragged bites out of it
	// dry paint fades unevenly but keeps sharp, unbroken edges
	float faded = 0.72 + 0.28 * smoothstep(0.3, 0.7, texture(noise_map, p / 6.0).g) - 0.25 * clamp(rubber, 0.0, 1.0);
	paint *= mix(faded, worn, wetness);
	vec3 colour = base * 0.8 * (1.0 - 0.4 * clamp(rubber, 0.0, 1.0)) * mix(0.88, 1.1, mid.b);
	colour = mix(colour, mix(vec3(0.5, 0.51, 0.48), centre_paint * 0.7, step(0.01, centre)), paint * 0.8);
	if (braking.y > 0.0 && along > braking.x - 8.0 && along < braking.y + 30.0) {
		// pairs of tyre tracks that darken towards the turn-in point and drift with it
		float build = smoothstep(braking.x - 8.0, braking.y, along) * (1.0 - smoothstep(braking.y + 8.0, braking.y + 30.0, along));
		float marks = 0.0;
		for (float k = 0.0; k < 4.0; k += 1.0) {
			float lane = -3.6 + k * 2.1 + 0.5 * sin(along / 19.0 + k * 2.4) + 0.012 * (k - 1.5) * (along - braking.x);
			float grain_of = smoothstep(0.3, 0.6, texture(noise_map, vec2(k * 0.21, along / 63.0)).r);
			marks += (line_at(across, lane - 0.8, 0.13) + line_at(across, lane + 0.8, 0.13)) * grain_of;
		}
		colour *= 1.0 - 0.55 * clamp(marks, 0.0, 1.0) * build * (0.6 + 0.8 * mid.r);
	}
	colour *= mix(1.0, 0.45, puddle);
	colour *= mix(vec3(1.42, 1.53, 1.75), vec3(1.0), wetness);  // dry asphalt is lighter than wet
	// dry mountain roads end in a gravel shoulder
	float gravel = smoothstep(0.0, 0.25, abs(across) - road_half - 0.45 + (mid.r - 0.5) * 0.5) * (1.0 - wetness);
	// loose stones: the same photo so fine and turned that its cracks read as single pebbles
	vec2 turned = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8)) * p;
	float pebble = dot(texture(albedo_map, turned / 0.31).rgb, vec3(0.33)) * 5.5;
	vec3 stones = vec3(0.17, 0.155, 0.13) * clamp(pebble * pebble, 0.45, 1.7) * mix(0.7, 1.25, mid.g);
	colour = mix(colour, stones, gravel);
	// wet asphalt is darker than dry, the water itself darkest
	colour *= mix(1.0, 0.65, damp) * mix(1.0, 0.6, pool);
	ALBEDO = colour;
	ROUGHNESS = mix(clamp(texture(rough_map, p / 3.6).r * mix(0.35, 0.65, mid.r), 0.12, 0.55), 0.03, puddle);
	ROUGHNESS = mix(mix(mix(0.85, ROUGHNESS, wetness), 0.45, damp), 0.07, pool);
	// (low on the leftover puddles: the sky shows in them only faintly and at flat angles)
	SPECULAR = mix(mix(0.55, 0.14, damp), 0.27, pool);
	vec3 grain = texture(normal_map, p / 3.6).rgb;
	NORMAL_MAP = mix(grain, vec3(0.5, 0.5, 1.0), max(max(puddle, pool) * 0.95, 0.45 * wetness));
	NORMAL_MAP_DEPTH = mix(1.5, 1.0, wetness);
	vec3 stored = texture(lightmap, (world.xz - map_origin) / map_size).rgb;
	vec3 light = stored * stored * 4.0;
	// wet surfaces mirror the lamps: stronger in puddles and at flat viewing angles
	float grazing = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	vec3 glow = colour * light + light * grazing * mix(0.05, 0.18, puddle);
	if (wetness > 0.0 && reflections > 0) {
		vec3 to_eye = normalize(CAMERA_POSITION_WORLD - world);
		vec2 ahead = normalize(COLOR.rg * 2.0 - 1.0);
		vec2 right = vec2(-ahead.y, ahead.x);
		vec2 ripple = grain.rg - 0.5 + (texture(normal_map, p / 1.1).rg - 0.5) * 0.6;
		vec3 local = vec3(dot(to_eye.xz, right), dot(to_eye.xz, ahead), to_eye.y);
		local.xy += ripple * mix(0.08, 0.02, puddle);
		// the whole wet film glitters a little, standing water mirrors clearly
		float wet = (0.16 + 0.95 * puddle) * (0.45 + 0.55 * grazing) * wetness * (0.45 + 1.1 * mid.r);
		// patches of rough and smooth asphalt tear the streaks apart
		float patchy = texture(noise_map, p.yx / 1.4).b * mid.g;
		wet *= mix(smoothstep(0.12, 0.42, patchy) * 1.25 + 0.12, 1.0, puddle);
		glow += (mirrored(across, along, local, puddle, ripple) + wall_mirror(across, local, right, ahead, world.xz, puddle)) * wet;
	}
	// the open night sky lies cool and flat on the film between the streaks
	EMISSION = glow + vec3(0.008, 0.012, 0.023) * grazing * wetness * (0.5 + mid.r) * (1.0 + 1.5 * puddle);
	// baked contact shade of rails, stands and houses
	if (occlusion_rect.z > 0.0) {
		vec2 spot = (world.xz - occlusion_rect.xy) / occlusion_rect.zw;
		if (spot == clamp(spot, vec2(0.0), vec2(1.0))) {
			float open_sky = texture(occlusion_map, vec2(spot.x, 1.0 - spot.y)).r;
			ALBEDO *= mix(1.0, open_sky * open_sky, 0.9);
		}
	}
}
