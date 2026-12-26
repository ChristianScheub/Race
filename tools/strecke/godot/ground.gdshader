shader_type spatial;
// Splat of grass, paved and soil; the vertex colour holds the weights derived from the aerial photo.
uniform sampler2D grass_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D paved_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
void fragment() {
	vec3 w = COLOR.rgb + vec3(1e-3);
	float patchy = sin(UV.x * 0.83 + sin(UV.y * 0.61) * 2.3) * sin(UV.y * 1.13 + sin(UV.x * 0.37) * 1.9);
	vec3 grass = texture(grass_map, UV / 2.0).rgb * vec3(0.56, 0.8, 0.4) * (1.0 + 0.2 * patchy);
	vec3 paved = texture(paved_map, UV / 2.6).rgb * 1.7;
	vec3 soil = vec3(dot(texture(grass_map, UV / 1.3).rgb, vec3(0.33))) * vec3(0.8, 0.66, 0.44);
	w = w * w; w /= w.x + w.y + w.z;
	ALBEDO = grass * w.r + paved * w.g + soil * w.b;
	ROUGHNESS = 0.93;
	NORMAL_MAP = texture(grass_n, UV / 2.0).rgb;
	NORMAL_MAP_DEPTH = 1.2 * w.r;
}
