shader_type spatial;
// Automotive paint: tinted metallic base with flakes under a sharp clear coat.
// The flakes disturb only the base normal; Godot shades the clear coat with the
// smooth mesh normal, which gives the two visible layers.

uniform vec3 paint_color : source_color = vec3(0.6, 0.02, 0.04);
uniform float metallic : hint_range(0.0, 1.0) = 0.75;
uniform float base_roughness : hint_range(0.0, 1.0) = 0.16;
uniform float flake_strength : hint_range(0.0, 0.5) = 0.12;
uniform float flake_scale = 520.0;
// Light catching the silhouette, so the shape reads at night.
uniform float rim_strength : hint_range(0.0, 1.0) = 0.22;
// How clearly the clear coat shows the horizon: bright above, dark below. It
// only tints the paint, so it needs light and never glows at night.
uniform float horizon_strength : hint_range(0.0, 1.0) = 1.0;
uniform sampler2D occlusion_map : hint_default_white, filter_linear_mipmap;
uniform vec4 occlusion_channel = vec4(1.0, 0.0, 0.0, 0.0);
uniform bool occlusion_on_uv2 = false;

varying vec3 object_position;

void vertex() {
	object_position = VERTEX;
}

vec3 hash3(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.xxy + p.yxx) * p.zyx);
}

void fragment() {
	vec3 cell = floor(object_position * flake_scale);
	// Fade the flakes out before they become smaller than a pixel.
	float pixel = length(fwidth(object_position)) * flake_scale;
	float fade = 1.0 - smoothstep(0.6, 1.8, pixel);
	vec3 flake = (hash3(cell) - 0.5) * 2.0;
	// Height of the mirrored view ray in the world, from the smooth normal.
	float up = (INV_VIEW_MATRIX * vec4(reflect(-VIEW, normalize(NORMAL)), 0.0)).y;
	float sky = smoothstep(-0.025, 0.025, up);
	float near_horizon = sky * (1.0 - smoothstep(0.03, 0.3, up));
	float horizon = mix(0.62, 1.0, sky) + 0.55 * near_horizon;
	NORMAL = normalize(NORMAL + flake * flake_strength * fade);

	float facing = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	// Deeper colour seen head-on, slightly lighter towards grazing angles.
	ALBEDO = paint_color * mix(1.25, 0.85, facing) * mix(1.0, horizon, horizon_strength);
	METALLIC = metallic;
	ROUGHNESS = base_roughness;
	SPECULAR = 0.5;
	CLEARCOAT = 1.0;
	CLEARCOAT_ROUGHNESS = 0.03;
	EMISSION = (paint_color * 0.6 + vec3(0.04)) * pow(1.0 - facing, 3.0) * rim_strength;
	AO = dot(texture(occlusion_map, occlusion_on_uv2 ? UV2 : UV), occlusion_channel);
	AO_LIGHT_AFFECT = 0.3;
}
