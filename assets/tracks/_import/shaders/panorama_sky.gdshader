shader_type sky;
// Sky photo plus a sharp band with its mountains (tools/blender/tracks/backdrop.py).
// Both halves start straight ahead (-Z) and turn clockwise, like SKY_COORDS.
uniform sampler2D photo : source_color, filter_linear, repeat_enable;
uniform sampler2D range_a : source_color, filter_linear, repeat_disable;
uniform sampler2D range_b : source_color, filter_linear, repeat_disable;
uniform float energy = 1.0;
// elevation covered by the range pictures, degrees
uniform float lat_min = -28.0;
uniform float lat_max = 32.0;

void sky() {
	vec3 colour = textureLod(photo, SKY_COORDS, 0.0).rgb * energy;
	float lat = degrees(asin(clamp(EYEDIR.y, -1.0, 1.0)));
	if (lat < lat_max) {
		float turn = fract(atan(EYEDIR.x, -EYEDIR.z) / TAU) * 2.0;
		vec2 uv = vec2(fract(turn), clamp((lat_max - lat) / (lat_max - lat_min), 0.0, 1.0));
		vec4 mountain = turn < 1.0 ? textureLod(range_a, uv, 0.0) : textureLod(range_b, uv, 0.0);
		// the band is stored at half brightness
		colour = mix(colour, mountain.rgb * 2.0 * energy, mountain.a);
	}
	COLOR = colour;
}
