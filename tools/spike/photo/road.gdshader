// The photographed road as a real surface: colour from the photo, grain, relief
// and gloss from a scanned asphalt, the car's soft shadow from a Cycles bake.
shader_type spatial;
render_mode blend_mix, depth_prepass_alpha;

uniform sampler2D panorama : source_color, filter_linear, repeat_enable;
uniform sampler2D scan : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D scan_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D scan_rough : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D ground_light : filter_linear, repeat_disable;
uniform float yaw;
uniform float photo_height;
uniform vec3 irradiance;
uniform vec3 scan_mean;
uniform float tile_m;
uniform float detail;
uniform float bake_m;
uniform vec2 fade_m;
// Brings the lit road to the brightness of the photo behind it.
uniform float light_match;

varying vec3 world_position;

void vertex() {
	world_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec3 d = world_position - vec3(0.0, photo_height, 0.0);
	vec2 at = vec2(atan(d.x, -d.z) / TAU + yaw, acos(clamp(d.y / length(d), -1.0, 1.0)) / PI);
	vec3 albedo = textureLod(panorama, at, 0.0).rgb / irradiance;
	float grey = clamp((1.0 - albedo.g / max(albedo.r, 0.0001)) * 8.0, 0.0, 1.0);
	vec2 uv = vec2(world_position.x, -world_position.z) / tile_m;
	vec3 grain = texture(scan, uv).rgb / scan_mean;
	vec2 bake_uv = world_position.xz / bake_m + 0.5;
	float open_sky = texture(ground_light, bake_uv).r;
	ALBEDO = albedo * mix(vec3(1.0), grain, grey * detail) * open_sky * light_match;
	AO = open_sky;
	NORMAL_MAP = texture(scan_normal, uv).rgb;
	NORMAL_MAP_DEPTH = grey * 0.8;
	ROUGHNESS = texture(scan_rough, uv).r;
	SPECULAR = 0.1;
	ALPHA = 1.0 - clamp((length(world_position.xz) - fade_m.x) / (fade_m.y - fade_m.x), 0.0, 1.0);
}
