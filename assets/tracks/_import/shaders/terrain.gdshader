shader_type spatial;
render_mode cull_disabled;
// Mountain ground from photo textures: meadow, rock on steep slopes, snow up high.
uniform sampler2D grass_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D snow_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D occlusion_map : hint_default_white, filter_linear, repeat_disable;
uniform vec4 occlusion_rect = vec4(0.0);
uniform sampler2D noise_map : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float snow_line = 235.0;
uniform sampler2D rock_normal : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float desert = 0.0;
uniform float all_rock = 0.0;
uniform vec3 ground_a : source_color = vec3(0.55, 0.72, 0.5);
uniform vec3 ground_b : source_color = vec3(0.78, 0.86, 0.66);
uniform vec3 rock_tint : source_color = vec3(1.0);
// takes the warm cast out of the rock photo: 0 as taken, 1 pure grey
uniform float rock_grey = 0.0;
varying vec3 world;
varying vec3 world_normal;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec3 n = normalize(world_normal);
	vec3 variation = texture(noise_map, world.xz / 230.0).rgb;
	float detail = texture(noise_map, world.xz / 37.0).g;
	// two scales of the same photo hide the tiling
	vec3 grass = texture(grass_map, world.xz / 7.0).rgb * 0.55 + texture(grass_map, world.zx / 53.0).rgb * 0.45;
	grass *= mix(ground_a, ground_b, variation.r);
	// close to the eye a much finer copy of the photo adds blades, crumbs and stones
	float close = 1.0 - smoothstep(12.0, 45.0, distance(CAMERA_POSITION_WORLD, world));
	vec3 fine = texture(grass_map, world.xz / 1.7).rgb;
	grass *= mix(1.0, clamp(dot(fine, vec3(0.3, 0.6, 0.1)) * 4.2, 0.55, 1.6), close * 0.8);
	// sheer faces pick their photo side by the true facet: smoothed normals would paint a ledge from
	// the side and draw the picture out into streaks
	vec3 facet = normalize(cross(dFdx(world), dFdy(world)));
	vec3 weights = pow(abs(mix(n, facet, all_rock)), vec3(mix(4.0, 8.0, all_rock)));
	weights /= weights.x + weights.y + weights.z;
	// shift the rock photo about so that neither rows nor a grid show on large faces
	// (none on sheer faces: there any shift draws the cracks out into streaks)
	vec3 warp = (texture(noise_map, (world.xz + world.y) / 43.0).rgb - 0.5) * 9.0 * (1.0 - all_rock);
	vec3 wp = world + warp;
	vec3 rock = texture(rock_map, wp.zy / 9.0).rgb * weights.x + texture(rock_map, wp.xz / 9.0).rgb * weights.y
			+ texture(rock_map, wp.xy / 9.0).rgb * weights.z;
	// the same way up as the fine layer, so their cracks never cross
	vec3 coarse = texture(rock_map, wp.zy / 31.0).rgb * weights.x + texture(rock_map, wp.xz / 37.0).rgb * weights.y
			+ texture(rock_map, wp.xy / 31.0).rgb * weights.z;
	rock = mix(rock, coarse, 0.45)
			* mix(0.75, 1.2, texture(noise_map, vec2(world.x + world.z, world.y * mix(2.5, 1.0, all_rock)) / 29.0).g);
	rock *= rock_tint * (0.8 + 0.5 * variation.g);
	// layers of darker and paler stone, lying almost level
	float layers = texture(noise_map, vec2((world.x + world.z) / 190.0, world.y / 11.0)).b;
	rock *= mix(1.0, 0.62 + 0.76 * smoothstep(0.3, 0.7, layers), all_rock);
	// far away the photos are stretched much larger, so they do not repeat as a pattern
	float far = smoothstep(120.0, 650.0, length(CAMERA_POSITION_WORLD - world));
	vec3 turned = world + warp * 14.0;
	vec3 broad = texture(rock_map, turned.zy / 170.0).rgb * weights.x + texture(rock_map, turned.xz / 210.0).rgb * weights.y
			+ texture(rock_map, turned.xy / 170.0).rgb * weights.z;
	broad = mix(broad, texture(rock_map, vec2(turned.x + turned.z, turned.y) / 97.0).rgb, 0.4);
	rock = mix(rock, broad * rock_tint * (0.75 + 0.6 * variation.b), far);
	grass = mix(grass, texture(grass_map, world.xz / 190.0).rgb * mix(ground_a, ground_b, variation.g), far);
	rock = mix(rock, vec3(dot(rock, vec3(0.3, 0.6, 0.1))), rock_grey);
	// bare earth and stones break up the meadow
	float bare = smoothstep(0.56, 0.68, texture(noise_map, world.xz / 61.0).b + (detail - 0.5) * 0.3) * (1.0 - all_rock);
	grass = mix(grass, rock * vec3(1.05, 0.9, 0.7), bare * 0.6);
	grass *= 0.8 + 0.45 * texture(noise_map, world.xz / 17.0).r;
	float steep = smoothstep(0.09, 0.26, 1.0 - n.y + (detail - 0.5) * 0.2);
	float meadow_land = (1.0 - desert) * (1.0 - all_rock);
	// rock steps out of the slopes in broken bands that follow the contour
	float band = smoothstep(0.6, 0.72, texture(noise_map, vec2((world.y + warp.x * 2.0) / 37.0, (world.x + world.z) / 260.0)).g
			+ (detail - 0.5) * 0.35);
	steep = max(steep, band * smoothstep(0.03, 0.14, 1.0 - n.y) * meadow_land * 0.9);
	// mountain forest painted on the slopes: stands of dark conifers with single crowns in them,
	// thinning out towards the snow (costs no triangles; near the road real trees stand)
	float away = distance(CAMERA_POSITION_WORLD, world);
	float stand = texture(noise_map, world.xz / 173.0).r * 0.55 + texture(noise_map, world.zx / 41.0).g * 0.45
			+ 0.34 * smoothstep(0.02, 0.2, 1.0 - n.y);
	// two turned scales, so the crowns never line up as a grid; calmer in the distance
	vec2 askew = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8)) * world.xz;
	float crowns = texture(noise_map, askew / 13.7).b * 0.55 + texture(noise_map, world.xz / 31.0).g * 0.45;
	crowns = mix(clamp((crowns - 0.5) * 1.8 + 0.5, 0.0, 1.0), 0.5, smoothstep(180.0, 700.0, away) * 0.7);
	float woods = smoothstep(0.58, 0.7, stand + (crowns - 0.5) * 0.4) * smoothstep(30.0, 140.0, away) * meadow_land
			* (1.0 - smoothstep(snow_line - 90.0, snow_line - 20.0, world.y));
	// the far meadows are lush, not straw
	grass *= mix(vec3(1.0), vec3(0.72, 0.94, 0.62), smoothstep(80.0, 350.0, away) * meadow_land);
	float snow = smoothstep(-12.0, 25.0, world.y - snow_line + (variation.b - 0.5) * 90.0) * smoothstep(0.45, 0.2, 1.0 - n.y);
	steep = max(steep, all_rock);
	snow *= 1.0 - all_rock;
	vec3 colour = mix(grass * 1.3, rock * 1.15, steep);
	colour = mix(colour, texture(snow_map, world.xz / 11.0).rgb, snow);
	vec3 forest = vec3(0.022, 0.047, 0.022) * (0.35 + 2.4 * crowns * crowns) * (0.8 + 0.4 * variation.g);
	colour = mix(colour, forest, woods * (1.0 - snow) * (1.0 - 0.55 * smoothstep(0.35, 0.6, 1.0 - n.y)));
	// thin blue haze with distance
	colour = mix(colour, vec3(0.2, 0.27, 0.38), smoothstep(350.0, 1700.0, length(CAMERA_POSITION_WORLD - world)) * mix(0.25, 0.55, desert) * (1.0 - all_rock));
	// desert floor: gravel fields, pale sand drifts and wind ripples
	float stony = smoothstep(0.52, 0.66, texture(noise_map, world.xz / 23.0).r) * desert * (1.0 - steep) * (1.0 - all_rock);
	colour = mix(colour, texture(rock_map, world.xz / 2.7).rgb * vec3(0.95, 0.72, 0.55), stony * 0.75);
	float drift = smoothstep(0.5, 0.68, texture(noise_map, world.zx / 71.0).g) * desert * (1.0 - steep) * (1.0 - all_rock);
	colour = mix(colour, colour * vec3(1.35, 1.28, 1.12), drift);
	ALBEDO = colour;
	// sheer faces turned from the sun still catch light from the valley around them
	EMISSION = colour * 0.2 * all_rock;
	ROUGHNESS = mix(0.95, 0.6, snow);
	// relief from the photo normal maps, applied in world space (cliffs carry no UVs)
	vec3 bx = texture(rock_normal, wp.zy / 9.0).rgb * 2.0 - 1.0;
	vec3 by = texture(rock_normal, wp.xz / 9.0).rgb * 2.0 - 1.0;
	vec3 bz = texture(rock_normal, wp.xy / 9.0).rgb * 2.0 - 1.0;
	vec3 bumps = vec3(0.0, bx.y, bx.x) * weights.x + vec3(by.x, 0.0, by.y) * weights.y + vec3(bz.x, bz.y, 0.0) * weights.z;
	vec3 soft = texture(grass_normal, world.xz / 7.0).rgb * 2.0 - 1.0;
	bumps = mix(vec3(soft.x, 0.0, soft.y) * 0.8, bumps * 0.8, max(steep, stony)) * (1.0 - far * 0.7);
	// ripples in the sand
	bumps.xz += vec2(0.8, 0.6) * cos(dot(world.xz, vec2(0.8, 0.6)) * 9.0 + warp.x * 2.0) * 0.09 * desert * (1.0 - steep) * (1.0 - stony) * (1.0 - far);
	// (gently on sheer faces: seen along the wall, fine relief squeezes into upright streaks)
	bumps *= mix(1.0, 0.35, all_rock);
	NORMAL = normalize((VIEW_MATRIX * vec4(normalize(n + bumps), 0.0)).xyz);
	// baked contact shade of rails, stands and houses
	if (occlusion_rect.z > 0.0) {
		vec2 spot = (world.xz - occlusion_rect.xy) / occlusion_rect.zw;
		if (spot == clamp(spot, vec2(0.0), vec2(1.0))) {
			float open_sky = texture(occlusion_map, vec2(spot.x, 1.0 - spot.y)).r;
			ALBEDO *= mix(1.0, open_sky * open_sky, 0.9);
		}
	}
}
