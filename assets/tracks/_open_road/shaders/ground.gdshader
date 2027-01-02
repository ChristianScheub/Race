shader_type spatial;
// Everything that is not built: verge and meadow, bare soil, gravel. Which of them is chosen by
// the measured colour of the mesh; the scans give the grain. UV metres.

#include "frame.gdshaderinc"
#include "gravel.gdshaderinc"
#include "tiled.gdshaderinc"

uniform sampler2D grass_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_normal : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D soil_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D gravel_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D paving_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D asphalt_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D wear_map : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 grass_tint : source_color = vec3(0.196, 0.282, 0.204);
uniform float wetness = 0.0;

varying vec3 world;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = world.xz;
	vec4 large = texture(wear_map, tiled(p, 61.0));
	vec4 mid = texture(wear_map, tiled(p, 9.3) + 0.37);
	vec3 base = COLOR.rgb;
	float lum = max(dot(base, vec3(0.2126, 0.7152, 0.0722)), 0.01);
	float greenness = smoothstep(-0.05, 0.12, (base.g - max(base.r * 0.94, base.b)) / lum);
	float grey = 1.0 - smoothstep(0.12, 0.35, (max(base.r, max(base.g, base.b)) - min(base.r, min(base.g, base.b))) / lum);

	vec2 uv = tiled(p, 2.1);
	vec3 scan = texture(grass_map, uv).rgb * 2.0;
	vec4 huge = texture(wear_map, tiled(p, 197.0) + 0.11);
	vec3 grass = scan * grass_tint;
	// meadows are patchy: lush, dry straw and darker weeds, at three sizes
	vec3 straw = vec3(0.115, 0.125, 0.068) * scan.g;
	grass = mix(grass, straw, smoothstep(0.55, 0.8, mid.b * 0.55 + large.g * 0.45) * 0.5);
	grass *= mix(vec3(0.68, 0.76, 0.7), vec3(1.2, 1.13, 0.95), smoothstep(0.3, 0.72, large.b));
	grass *= 0.72 + 0.6 * huge.g;
	grass *= 0.8 + 0.42 * texture(wear_map, tiled(p, 3.1)).b;
	grass *= 0.86 + 0.28 * texture(wear_map, tiled(p, 0.83)).a;
	vec3 soil_scan = texture(soil_map, tiled(p, 2.3)).rgb;
	vec3 soil = mix(vec3(dot(soil_scan, vec3(0.33))), soil_scan, 0.4) * vec3(0.13, 0.115, 0.095);
	vec3 gravel = texture(gravel_map, tiled(p, 2.0)).rgb * 2.0 * mix(vec3(0.1, 0.095, 0.086), base * 0.55, 0.4);

	float bare = smoothstep(0.62, 0.8, mid.g * 0.6 + large.r * 0.15 + huge.b * 0.35) * 0.7;
	grass = mix(grass, soil, bare);
	// far fields fade towards the dusty tone of real ones
	grass = mix(grass, vec3(dot(grass, vec3(0.33))) * vec3(1.08, 1.04, 0.86), smoothstep(30.0, 260.0, length(VERTEX)) * 0.55);
	// soft, ragged border between the sward and gravel or soil
	float edge = (mid.b - 0.5) * 0.7 + (scan.g - 1.0) * 0.25;
	greenness = smoothstep(0.25, 0.75, greenness + edge);
	vec3 colour = mix(soil * clamp(lum / 0.09, 0.7, 1.25), grass * clamp(lum / 0.11, 0.8, 1.15), greenness);
	// bare brown strips beside a road are gravel shoulder, not ploughed earth
	colour = mix(colour, gravel * 0.9, (1.0 - greenness) * (1.0 - grey) * 0.55);
	colour = mix(colour, gravel * (0.8 + 0.4 * mid.r + 0.2 * large.b), grey * (1.0 - greenness));
	// bare ground is grey-brown, never orange
	colour = mix(colour, vec3(dot(colour, vec3(0.3, 0.55, 0.15))), (1.0 - greenness) * 0.6);
	// grey of middle brightness is the road's shoulder
	float hard = (1.0 - greenness) * smoothstep(0.25, 0.75, grey + smoothstep(0.11, 0.17, lum) * 0.8);
	float shoulder = hard * (1.0 - smoothstep(0.105, 0.135, lum));
	colour = mix(colour, shoulder_gravel(gravel_map, p, large.g), shoulder);
	// brighter bare ground is a yard: asphalt, slabs or gravel, decided by areas of some metres
	float yard = hard * smoothstep(0.105, 0.135, lum);
	if (yard > 0.0) {
		float kind = texture(wear_map, tiled_cell(tiled(p, 14.0), 14.0) * 2.0 / round(WORLD_STEP / 14.0)).b;
		vec3 cover = kind < 0.47 ? texture(asphalt_map, tiled(p, 3.0)).rgb * 0.24 :
				(kind < 0.57 ? texture(paving_map, tiled(p, 1.8)).rgb * 0.34 :
				texture(gravel_map, tiled(p, 2.0)).rgb * vec3(0.3, 0.28, 0.25));
		cover *= 0.8 + 0.25 * mid.r + 0.25 * large.b;
		colour = mix(colour, cover, yard);
	}
	// farmland: parcels of a few hectares, each with its own crop
	// (a grid of 76 x 127 m, turned by 22 degrees, that fits the world step: one step along x is 25
	// and 6 parcels, along z -10 and 15, so a parcel's number counts modulo 25 * 15 + 10 * 6 = 435)
	vec2 q = vec2(dot(p, vec2(25.0, -10.0)), dot(p, vec2(6.0, 15.0))) / WORLD_STEP;
	vec2 size = WORLD_STEP / vec2(length(vec2(25.0, 10.0)), length(vec2(6.0, 15.0)));
	float parcel = mod(dot(floor(q), vec2(-6.0, 25.0)), 435.0);
	float crop = fract(sin(parcel * 12.99) * 43758.5453);
	float field = greenness * smoothstep(0.3, 0.6, large.g + 0.25);
	vec3 tone = crop < 0.4 ? vec3(1.0) : (crop < 0.6 ? vec3(0.76, 0.9, 0.8) :
			(crop < 0.78 ? vec3(1.16, 1.14, 0.86) : (crop < 0.9 ? vec3(1.3, 1.24, 0.98) : vec3(0.92, 0.84, 0.76))));
	colour = mix(colour, colour * tone, field * 0.85);
	// drill rows in the sown fields, fading before they shimmer
	if (crop > 0.6) {
		float rows = q.x * 85.0;
		float wide_px = fwidth(rows);
		colour *= 1.0 - 0.14 * field * sin(rows * TAU) * (1.0 - smoothstep(0.12, 0.35, wide_px));
	}
	// a strip of rough grass between two parcels
	vec2 inside = abs(fract(q) - 0.5) * size;
	float margin = smoothstep(size.x * 0.5 - 1.4, size.x * 0.5 - 0.7, inside.x);
	margin = max(margin, smoothstep(size.y * 0.5 - 1.4, size.y * 0.5 - 0.7, inside.y));
	colour = mix(colour, colour * vec3(0.7, 0.78, 0.62) * (0.7 + mid.g * 0.7), margin * field);
	// mown strips and field boundaries in the meadows
	float strip = mod(floor(dot(p, vec2(300.0, 225.0)) / WORLD_STEP), 75.0);
	colour *= 1.0 + (fract(sin(strip * 12.9) * 437.5) - 0.5) * 0.14 * greenness * smoothstep(8.0, 30.0, length(VERTEX));
	float dist = length(VERTEX);
	float close_up = 1.0 - smoothstep(14.0, 34.0, dist);
	// meadow close to the road: clumps of herbs, clover and flowers
	float sward = smoothstep(0.6, 1.0, greenness) * (1.0 - field * 0.6);
	if (sward > 0.0) {
		vec4 tuft = texture(wear_map, tiled(p, 1.7) + 0.53);
		colour = mix(colour, colour * vec3(0.52, 0.72, 0.42), smoothstep(0.56, 0.72, tuft.g) * sward);
		colour = mix(colour, colour * vec3(1.14, 1.17, 0.85), smoothstep(0.58, 0.76, tuft.b) * sward * 0.8);
		float drift = smoothstep(0.55, 0.7, texture(wear_map, tiled(p, 13.0) + 0.71).g) * sward * close_up;
		if (drift > 0.0) {
			vec2 at = tiled(p, 0.11);
			float one = fract(sin(dot(tiled_cell(at, 0.11), vec2(12.99, 78.23))) * 43758.5453);
			float dot_mask = 1.0 - smoothstep(0.16, 0.36, length(fract(at) - 0.5));
			vec3 bloom = fract(one * 7.3) < 0.55 ? vec3(0.62, 0.62, 0.55) : vec3(0.75, 0.52, 0.03);
			colour = mix(colour, bloom, dot_mask * step(0.86, one) * drift);
		}
	}
	// forest floor: fallen leaves over dark humus, moss cushions and roots
	vec3 litter = vec3(0.0);
	float wood = 1.0 - smoothstep(0.006, 0.02, distance(base, vec3(0.042, 0.068, 0.028)));
	if (wood > 0.0) {
		// summer forest floor: grey-brown humus and old leaves, most of it under moss, ivy and
		// low green, and far darker than the meadow beside it
		float grain = dot(texture(soil_map, tiled(p, 1.6)).rgb, vec3(0.33));
		litter = vec3(grain) * vec3(0.06, 0.052, 0.038);
		vec2 at = tiled(p, 0.13) + (texture(wear_map, tiled(p, 0.9)).bg - 0.5) * 2.5;
		float one = fract(sin(dot(tiled_cell(at, 0.13), vec2(39.35, 11.13))) * 43758.5453);
		vec2 leaf = fract(at) - 0.5;
		leaf = mat2(vec2(cos(one * 20.0), sin(one * 20.0)), vec2(-sin(one * 20.0), cos(one * 20.0))) * leaf;
		float shape = 1.0 - smoothstep(0.35, 0.45, length(leaf * vec2(1.0, 1.9)));
		vec3 old_leaf = mix(vec3(0.05, 0.036, 0.022), vec3(0.085, 0.068, 0.038), fract(one * 5.7));
		litter = mix(litter, old_leaf * (0.75 + 0.5 * fract(one * 13.1)), shape * step(0.45, one) * close_up);
		float cover = smoothstep(0.3, 0.6, mid.g * 0.5 + texture(wear_map, tiled(p, 2.7)).b * 0.6);
		vec3 green = mix(vec3(0.02, 0.036, 0.014), vec3(0.032, 0.055, 0.02), texture(wear_map, tiled(p, 4.4) + 0.19).g);
		litter = mix(litter, green * (0.6 + grain * 0.8), cover * 0.9);
		// single ivy leaves over it
		float ivy = shape * step(one, 0.4) * cover * close_up;
		litter = mix(litter, vec3(0.034, 0.068, 0.022) * (0.7 + fract(one * 9.1)), ivy);
		float root = texture(wear_map, tiled(p, 3.3) + (large.bg - 0.5) * 0.4).r;
		litter = mix(litter, vec3(0.05, 0.037, 0.024), smoothstep(0.25, 0.6, root) * 0.8 * close_up);
		colour = mix(colour, litter * (0.75 + 0.5 * large.b), wood);
	}
	// the generator's gravel strip (its own colour, UV.x = metres from the centre line): grass grows
	// into it from outside, so that the edge is broken and no even band is left
	float strip_here = 1.0 - smoothstep(0.004, 0.012, distance(base, vec3(0.107, 0.097, 0.102)));
	if (strip_here > 0.0) {
		float reach = UV.x - 5.9 + (texture(wear_map, tiled(p, 2.3)).g - 0.5) * 2.2 + (texture(wear_map, tiled(p, 0.61)).a - 0.5) * 0.7;
		colour = mix(colour, scan * grass_tint * (0.7 + 0.6 * mid.b), smoothstep(-0.12, 0.12, reach) * strip_here);
	}
	// dry meadows are straw yellow, never orange
	colour.r = mix(colour.r, min(colour.r, colour.g * 1.08), smoothstep(0.2, 0.8, greenness));
	ALBEDO = colour * mix(0.45, 1.0, COLOR.a) * mix(1.0, 0.6, wetness);
	AO = COLOR.a;
	ROUGHNESS = mix(0.95, 0.55, wetness);
	SPECULAR = 0.2;
	vec3 t;
	vec3 b;
	uv_frame(VERTEX, p, NORMAL, t, b);
	vec3 n = texture(grass_normal, uv).rgb * 2.0 - 1.0;
	float detail = 1.6 * (1.0 - smoothstep(25.0, 90.0, length(VERTEX)));
	NORMAL = normalize(t * n.x * detail - b * n.y * detail + NORMAL * max(n.z, 0.2));
}
