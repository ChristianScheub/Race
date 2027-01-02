shader_type sky;
// Photographed clouds (upper half of a Poly Haven HDRI, stored as sqrt(linear / 4)), with a line
// of wooded hills in the haze along the horizon and dull ground below it.

uniform sampler2D photo : filter_linear, repeat_enable;
uniform float energy = 1.0;
uniform float turn = 0.0;
uniform vec3 tint : source_color = vec3(1.0);
uniform vec3 haze : source_color = vec3(0.66, 0.69, 0.72);
uniform vec3 hills : source_color = vec3(0.3, 0.37, 0.35);
uniform vec3 ground : source_color = vec3(0.23, 0.22, 0.18);

float hash(float n) {
	return fract(sin(n * 127.1) * 43758.5453);
}

float wave(float x, float cells) {
	float p = x * cells;
	float i = mod(floor(p), cells);
	float f = fract(p);
	return mix(hash(i), hash(mod(i + 1.0, cells)), f * f * (3.0 - 2.0 * f));
}

void sky() {
	float u = fract(atan(EYEDIR.x, -EYEDIR.z) / TAU + turn);
	float up = asin(clamp(EYEDIR.y, -1.0, 1.0)) / (PI * 0.5);
	vec3 stored = textureLod(photo, vec2(u, clamp(1.0 - up, 0.002, 0.998)), 0.0).rgb;
	vec3 colour = stored * stored * 4.0 * tint;
	// clouds give way to haze just above the horizon
	colour = mix(haze, colour, smoothstep(0.0, 0.09, up));
	float ridge = 0.008 + 0.028 * wave(u, 7.0) + 0.014 * wave(u, 23.0) + 0.004 * wave(u, 97.0) + 0.0018 * wave(u, 900.0);
	if (up < ridge) {
		float wood = 0.75 + 0.5 * wave(u + up * 7.0, 700.0) * wave(up * 3.0 + u * 0.37, 410.0);
		colour = mix(haze, hills * wood, 0.55 * smoothstep(-0.005, 0.02, up));
	}
	if (up < 0.0) {
		colour = mix(haze * 0.75, ground, smoothstep(0.0, 0.12, -up));
	}
	COLOR = colour * energy;
}
