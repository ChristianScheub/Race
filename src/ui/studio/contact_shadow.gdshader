shader_type spatial;
render_mode blend_mix, unshaded, depth_draw_never, shadows_disabled;
// The soft shadow of the car on the floor, baked per car in Blender
// (tools/blender/menu/bake_shadows.py): white is open floor.

uniform sampler2D baked : filter_linear, repeat_disable;

void fragment() {
	ALBEDO = vec3(0.0);
	ALPHA = (1.0 - texture(baked, UV).r) * 0.96;
}
