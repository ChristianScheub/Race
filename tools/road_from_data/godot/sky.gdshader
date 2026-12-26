shader_type sky;
uniform sampler2D photo : source_color, filter_linear, repeat_enable;
uniform float turn = 0.0;
uniform float energy = 1.0;
void sky() {
	vec2 uv = vec2((atan(EYEDIR.x, -EYEDIR.z) - turn) / TAU + 0.5, acos(clamp(EYEDIR.y, -1.0, 1.0)) / PI);
	vec3 c = texture(photo, uv).rgb;
	// below the horizon: a dull ground tone instead of the photo's foreign landscape
	COLOR = mix(c, vec3(0.16, 0.17, 0.13), smoothstep(0.0, -0.06, EYEDIR.y)) * energy;
}
