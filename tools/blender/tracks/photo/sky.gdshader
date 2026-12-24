shader_type sky;
// Photo sky (HDRI); its own horizon (fields, trees) is replaced by the haze of a city.
uniform sampler2D panorama : source_color, filter_linear;
uniform float yaw = 0.0;
uniform float energy = 0.5;
uniform vec3 haze : source_color = vec3(0.16, 0.13, 0.17);

void sky() {
	vec3 d = EYEDIR;
	float u = atan(d.x, -d.z) / TAU + 0.5 + yaw / 360.0;
	// only the upper part of the photograph is shown
	float elevation = clamp(d.y, 0.0, 1.0);
	float v = 0.5 - asin(clamp(0.2 + elevation * 0.8, 0.0, 1.0)) / PI;
	vec3 photo = textureLod(panorama, vec2(u, v), 0.0).rgb * energy;
	vec3 low = haze + vec3(0.14, 0.055, 0.0) * pow(max(0.0, -d.x), 3.0);
	COLOR = mix(low, photo, smoothstep(0.0, 0.3, elevation));
}
