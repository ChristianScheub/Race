shader_type spatial;
// Far forest cards (a group of firs each): lit per vertex like a crown from above, no normal map.
render_mode cull_disabled, vertex_lighting, specular_disabled;

uniform sampler2D albedo_map : source_color, filter_linear_mipmap, repeat_disable;
uniform vec3 tint : source_color = vec3(1.0);
uniform float cutout = 0.45;

void vertex() {
	// the card faces carry an upward normal already; nothing to do per pixel
	NORMAL = vec3(0.0, 1.0, 0.0);
}

void fragment() {
	vec4 photo = texture(albedo_map, UV);
	ALBEDO = photo.rgb * tint;
	ALPHA = photo.a;
	ALPHA_SCISSOR_THRESHOLD = cutout;
	ROUGHNESS = 1.0;
}
