shader_type spatial;
// Walls, roofs, kerbs, paving and other built things. The albedo picture is a scan normalised to
// mid grey, tinted by the measured colour of the mesh. Weathering comes from one noise picture:
// dirt above the ground, streaks, moss, a slightly different shade per house.
// UV metres (y up), COLOR.rgb colour, COLOR.a occlusion, UV2.x house, UV2.y height.
// both faces: the back faces close the shadow casters, or the sun shines through wall seams
render_mode cull_disabled;

#include "frame.gdshaderinc"

uniform sampler2D albedo_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_map : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D wear_map : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec2 tile = vec2(2.0, 2.0);
uniform float normal_strength = 1.0;
uniform float roughness = 0.85;
uniform float specular = 0.3;
uniform float metallic = 0.0;
uniform float dirt = 0.5;
uniform float streaks = 0.25;
uniform float moss = 0.0;
uniform float blotches = 0.16;
uniform float wetness = 0.0;
// joints between kerb stones or slabs, metres apart along UV.x (0 = none)
uniform float joints = 0.0;
uniform float saturation = 1.0;
// how much of the scan's light and dark is kept
uniform float contrast = 1.0;
// 1 = plaster: most walls that measure plain grey get one of the usual house colours instead
// (photos under a grey sky wash colours out, and the owner wants a colourful street)
uniform float repaint = 0.0;
// 1 = paving: the generator also lays it on banks beside yards; where it is steep, grow grass
uniform float banks = 0.0;
// width in metres of upright wooden boards (0 = none)
uniform float boards = 0.0;
// share of houses whose brick or stone walls are plastered over: plaster is the rule here, bare
// masonry is for barns and a few old buildings
uniform float rendered = 0.0;
uniform sampler2D plaster_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
// height of one row of roof tiles in metres (0 = not a tiled roof)
uniform float courses = 0.0;
varying float upright;

vec3 house_colour(float pick) {
	return pick < 0.34 ? vec3(0.74, 0.72, 0.66) : (pick < 0.6 ? vec3(0.72, 0.64, 0.46) :
			(pick < 0.8 ? vec3(0.68, 0.53, 0.28) : (pick < 0.94 ? vec3(0.62, 0.3, 0.2) : vec3(0.36, 0.47, 0.57))));
}

void vertex() {
	upright = (MODEL_MATRIX * vec4(NORMAL, 0.0)).y;
}

void fragment() {
	vec2 uv = vec2(UV.x, -UV.y) / tile + vec2(UV2.x * 7.31, UV2.x * 3.17);
	vec3 scan = mix(vec3(1.0), texture(albedo_map, uv).rgb * 2.0, contrast);
	if (boards > 0.0) {
		// each board has its own shade and grain; dark gaps between them fade out before they flicker
		float at = UV.x / boards;
		float one = floor(at);
		float shade = fract(sin(one * 91.7 + UV2.x * 53.0) * 43758.5453);
		float grain = texture(wear_map, vec2(UV.x * 3.1, UV.y * 0.22 + shade * 7.0)).g;
		float px = fwidth(at);
		float gap = smoothstep(0.5 - 0.05 - px, 0.5 - 0.02, abs(fract(at) - 0.5)) * (1.0 - smoothstep(0.15, 0.5, px));
		scan = vec3(0.78 + shade * 0.4) * (0.75 + grain * 0.5) * (1.0 - gap * 0.65);
	}
	vec4 large = texture(wear_map, UV * vec2(0.11, 0.13) + vec2(UV2.x, UV2.x * 5.0));
	vec3 base = COLOR.rgb;
	float wall = 1.0 - smoothstep(0.35, 0.6, abs(upright));
	// above a plinth of bare stone or brick, most houses are plastered
	float covered = 0.0;
	if (rendered > 0.0) {
		float socle = 0.75 + fract(UV2.x * 13.7) * 0.4;
		covered = step(fract(UV2.x * 31.7), rendered) * step(socle, UV2.y) * wall;
		vec3 render = mix(vec3(1.0), texture(plaster_map, uv * tile / 1.6).rgb * 2.0, 0.35);
		scan = mix(scan, render, covered);
		base = mix(base, house_colour(fract(UV2.x * 17.31)), covered);
	}
	if (repaint > 0.0 && UV2.x < 0.82) {
		float top = max(base.r, max(base.g, base.b));
		float chroma = (top - min(base.r, min(base.g, base.b))) / max(top, 0.001);
		if (chroma < 0.22 && top > 0.12) {
			base = house_colour(fract(UV2.x * 17.31));
		}
	}
	vec3 colour = scan * base;
	colour *= 1.0 + (large.b - 0.5) * blotches * 2.0 + (UV2.x - 0.5) * 0.1;
	// rain streaks: noise squeezed sideways and drawn out downwards
	float run = texture(wear_map, vec2(UV.x * 0.9 + UV2.x * 3.0, UV.y * 0.07)).g;
	colour *= 1.0 - streaks * smoothstep(0.5, 0.85, run) * (0.4 + large.g);
	// On hillsides the generator's ground level is metres above the foot of the wall: only where it
	// agrees with the wall's own height (UV.y, foot half a metre below ground) is there dirt, so that
	// no band runs across the upper floor. 0 = no height (props).
	float grounded = step(0.001, abs(UV2.y)) * (1.0 - smoothstep(0.35, 0.8, abs(UV.y - 0.5 - UV2.y)));
	float splash = (1.0 - smoothstep(0.05, 0.75, UV2.y + (large.g - 0.5) * 0.5)) * grounded;
	colour = mix(colour, colour * vec3(0.55, 0.5, 0.42), splash * dirt);
	// plastered walls: how run down each house is differs
	float plastered = max(repaint * wall, covered);
	if (plastered > 0.0) {
		float age = fract(UV2.x * 7.77);
		float ragged = texture(wear_map, UV * vec2(0.9, 0.7) + UV2.x * 11.0).g;
		// spray and soil at the foot, then rising damp with a tide line
		float foot = (1.0 - smoothstep(0.1, 0.55, UV2.y + (ragged - 0.5) * 0.55)) * grounded;
		float damp = (1.0 - smoothstep(0.2, 1.8, UV2.y + (ragged - 0.5) * 2.2)) * grounded * smoothstep(0.3, 0.9, age);
		colour = mix(colour, colour * vec3(0.6, 0.55, 0.47), foot * (0.45 + age * 0.45) * plastered);
		colour = mix(colour, colour * vec3(0.84, 0.83, 0.78), damp * plastered);
		// narrow dark runs of different length
		float drip = texture(wear_map, vec2(UV.x * 2.6 + UV2.x * 9.0, UV.y * 0.16)).g;
		float where = texture(wear_map, vec2(UV.x * 0.31, UV.y * 0.29) + UV2.x * 3.0).b;
		colour *= 1.0 - 0.3 * smoothstep(0.56, 0.78, drip) * smoothstep(0.45, 0.65, where) * (0.3 + age * 0.7) * plastered;
		// clouds of older paint and hairline cracks in old render
		colour *= 1.0 + (texture(wear_map, UV * 0.47 + UV2.x).b - 0.5) * 0.2 * age * plastered;
		float crack = texture(wear_map, UV / 4.1 + UV2.x * 2.0).r * smoothstep(0.55, 0.85, age);
		colour *= 1.0 - 0.3 * crack * smoothstep(0.45, 0.6, large.g) * plastered;
	}
	// rows of tiles: each overlaps the next and throws a thin shadow, every tile its own shade
	float lap = 0.0;
	if (courses > 0.0) {
		float row = UV.y / courses;
		float column = UV.x / (courses * 0.7) + mod(floor(row), 2.0) * 0.5;
		float near = 1.0 - smoothstep(0.18, 0.5, fwidth(row));
		float one = fract(sin(dot(floor(vec2(column, row)), vec2(12.99, 78.23)) + UV2.x * 40.0) * 43758.5453);
		lap = (fract(row) - 0.5) * near;
		colour *= 1.0 + ((one - 0.5) * 0.3 - smoothstep(0.75, 0.98, fract(row)) * 0.45) * near;
		colour *= mix(0.82, 1.18, fract(UV2.x * 23.1));
	}
	float green = smoothstep(0.52, 0.72, large.g * 0.6 + large.a * 0.25 + (1.0 - scan.g * 0.5) * 0.25) * moss;
	colour = mix(colour, vec3(0.045, 0.055, 0.022) * (0.6 + scan.g * 0.5), green);
	colour = mix(vec3(dot(colour, vec3(0.2126, 0.7152, 0.0722))), colour, saturation);
	if (joints > 0.0) {
		float gap = abs(fract(UV.x / joints) - 0.5) * joints;
		// fades out before it gets thinner than a pixel and turns into a dashed line
		float px = fwidth(UV.x);
		colour *= 1.0 - 0.4 * smoothstep(joints * 0.5 - 0.012 - px, joints * 0.5 - 0.004, gap) * (1.0 - smoothstep(0.008, 0.025, px));
	}
	if (banks > 0.0) {
		float steep = 1.0 - smoothstep(0.93, 0.975, abs(upright) + (large.g - 0.5) * 0.05);
		vec4 clumps = texture(wear_map, UV * 0.37);
		colour = mix(colour, vec3(0.062, 0.082, 0.03) * (0.55 + clumps.a * 0.6 + large.b * 0.5), steep);
	}
	// the generator's occlusion jumps between the far apart vertices of a plaster wall and would show
	// as broad bands, so plaster takes only a hint of it
	float occlusion = mix(1.0, COLOR.a, repaint > 0.0 ? 0.15 : 1.0);
	float open = mix(0.4, 1.0, occlusion);
	ALBEDO = colour * open * mix(1.0, 0.65, wetness);
	AO = occlusion;
	AO_LIGHT_AFFECT = 0.3;
	ROUGHNESS = mix(roughness + (large.a - 0.5) * 0.1, roughness * 0.4, wetness);
	SPECULAR = specular;
	METALLIC = metallic;
	vec3 t;
	vec3 b;
	uv_frame(VERTEX, UV, NORMAL, t, b);
	vec3 n = texture(normal_map, uv).rgb * 2.0 - 1.0;
	n.xy *= mix(normal_strength, 0.25, covered);
	n.y -= lap * 0.7;
	NORMAL = normalize(t * n.x + b * n.y + NORMAL * max(n.z, 0.1));
}
