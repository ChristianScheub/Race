// The loose shoulder: the same gravel for the ground and for the crumbling edge of the asphalt,
// laid out in world space, so that no seam shows between the two meshes. Every 2 m: fits the step
// by which the world is moved (tiled.gdshaderinc).
vec3 shoulder_gravel(sampler2D stones, vec2 p, float grain) {
	vec3 scan = texture(stones, p / 2.0).rgb * 2.0;
	return mix(vec3(dot(scan, vec3(0.33))), scan, 0.4) * vec3(0.088, 0.082, 0.071) * (0.85 + 0.3 * grain);
}
