shader_type spatial;
render_mode cull_disabled, depth_draw_opaque, diffuse_burley, specular_schlick_ggx;
uniform sampler2D albedo_map : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 tint : source_color = vec3(1.0);
void fragment() {
	vec4 t = texture(albedo_map, UV);
	ALBEDO = t.rgb * tint * COLOR.rgb;
	ALPHA = t.a * (1.0 + max(textureQueryLod(albedo_map, UV).x, 0.0) * 0.3);
	ALPHA_SCISSOR_THRESHOLD = 0.45;
	ROUGHNESS = 0.75;
	SPECULAR = 0.25;
	BACKLIGHT = ALBEDO * 0.55;
	if (!FRONT_FACING) { NORMAL = -NORMAL; }
}
