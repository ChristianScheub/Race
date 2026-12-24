shader_type sky;
// Photo sky (HDRI) with stars and moon; the city in front of it is geometry.
uniform sampler2D panorama : source_color, filter_linear;
uniform float yaw = 0.0;
uniform float energy = 0.5;
void sky() {
	vec3 d = EYEDIR;
	float u = atan(d.x, -d.z) / TAU + 0.5 + yaw / 360.0;
	float v = acos(clamp(d.y, -1.0, 1.0)) / PI;
	// the photographed ground below the horizon is mirror-flat salt pan: keep it dark
	COLOR = min(textureLod(panorama, vec2(u, v), 0.0).rgb, vec3(6.0)) * energy * smoothstep(-0.12, 0.02, d.y);
}
