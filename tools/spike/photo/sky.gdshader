// The photo as sky; its lower half lies flat on the ground as seen from the
// camera (ground projection). Same maths as world() in blender_target.py.
shader_type sky;

uniform sampler2D panorama : source_color, filter_linear, repeat_enable;
uniform float yaw;
uniform float photo_height;
uniform float dome_radius;

vec2 photo_uv(vec3 d) {
	// Godot: -z ahead, x right, y up.
	float u = atan(d.x, -d.z) / TAU + yaw;
	float v = acos(clamp(d.y / length(d), -1.0, 1.0)) / PI;
	return vec2(u, v);
}

void sky() {
	vec3 d = normalize(EYEDIR);
	vec3 offset = POSITION - vec3(0.0, photo_height, 0.0);
	float b = dot(d, offset);
	float t = -b + sqrt(b * b - dot(offset, offset) + dome_radius * dome_radius);
	if (d.y < -0.0001) {
		t = min(t, -POSITION.y / d.y);
	}
	// textureLod: no seam where u wraps around.
	COLOR = textureLod(panorama, photo_uv(offset + d * t), 0.0).rgb;
}
