shader_type sky;
// The hall photo: dimmed and a little soft as the backdrop (night, depth of
// field), at full strength for what the paint reflects.

uniform sampler2D panorama : source_color, filter_linear_mipmap, repeat_enable;
uniform float backdrop = 0.22;
uniform float reflection = 1.5;

void sky() {
	if (AT_CUBEMAP_PASS) {
		vec3 light = texture(panorama, SKY_COORDS).rgb;
		// The lamps of the photo are clipped; give them their punch back.
		float lamp = smoothstep(0.75, 1.0, dot(light, vec3(0.333)));
		COLOR = light * reflection * (1.0 + 2.0 * lamp);
	} else {
		vec3 photo = textureLod(panorama, SKY_COORDS, 1.3).rgb;
		// Darker towards the roof, so that the header stays readable.
		COLOR = photo * backdrop * mix(1.0, 0.45, smoothstep(0.02, 0.35, EYEDIR.y));
	}
}
