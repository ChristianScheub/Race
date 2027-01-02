// Tangent frame from screen derivatives, so that meshes need no tangents.
// t = direction of growing UV.x, b = of growing UV.y, both in view space.
void uv_frame(vec3 position, vec2 uv, vec3 normal, out vec3 t, out vec3 b) {
	vec3 dp1 = dFdx(position);
	vec3 dp2 = dFdy(position);
	vec2 d1 = dFdx(uv);
	vec2 d2 = dFdy(uv);
	float det = d1.x * d2.y - d2.x * d1.y;
	float flip = det < 0.0 ? -1.0 : 1.0;
	t = (dp1 * d2.y - dp2 * d1.y) * flip;
	b = (dp2 * d1.x - dp1 * d2.x) * flip;
	t = normalize(t - normal * dot(normal, t) + vec3(1e-8));
	b = normalize(b - normal * dot(normal, b) + vec3(1e-8));
}
