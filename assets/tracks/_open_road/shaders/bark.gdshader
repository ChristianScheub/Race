shader_type spatial;
// Trunks and limbs. UV in metres, COLOR.a baked occlusion.
uniform sampler2D albedo_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float wetness = 0.0;

void fragment() {
	vec2 uv = UV * vec2(1.1, 0.75);
	ALBEDO = texture(albedo_map, uv).rgb * COLOR.rgb * mix(0.4, 1.0, COLOR.a) * mix(1.0, 0.55, wetness);
	ROUGHNESS = mix(0.95, 0.5, wetness);
	SPECULAR = 0.25;
}
