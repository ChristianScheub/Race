shader_type spatial;
// Window pane: mirrors the sky, shows a dim interior with curtains; varies from window to window.
varying vec3 world;
void vertex() { world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
float hash(vec3 p) { return fract(sin(dot(p, vec3(12.9898, 78.233, 37.719))) * 43758.5453); }
void fragment() {
	float h = hash(floor(world / 1.6));
	float curtain = step(abs(UV.x - 0.5), 0.5) * step(0.5 - (0.12 + h * 0.22), abs(UV.x - 0.5)) * step(0.3, h);
	float fold = 0.85 + 0.15 * sin(UV.x * 60.0);
	float blind = step(UV.y, fract(h * 7.0) * 0.5) * step(0.72, fract(h * 3.0));
	vec3 inside = mix(vec3(0.012, 0.016, 0.02), vec3(0.34, 0.32, 0.29) * fold, curtain);
	inside = mix(inside, vec3(0.42, 0.42, 0.40) * (0.8 + 0.2 * step(0.4, fract(UV.y * 22.0))), blind);
	ALBEDO = inside;
	ROUGHNESS = 0.03;
	METALLIC = 0.0;
	SPECULAR = 1.0;
	float fresnel = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 2.0);
	METALLIC = 0.25 + 0.5 * fresnel;
	ALBEDO = mix(inside, vec3(0.32, 0.38, 0.45), METALLIC * (0.65 + 0.35 * (1.0 - UV.y)));
}
