shader_type spatial;
// Self-lit parts; the colour comes from the vertices.
render_mode unshaded, cull_disabled;

void fragment() {
	ALBEDO = COLOR.rgb * 5.0;
}
