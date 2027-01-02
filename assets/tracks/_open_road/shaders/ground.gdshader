shader_type spatial;
// Everything that is not built: verge and meadow, bare soil, gravel. Which of them is chosen by
// the measured colour of the mesh; the scans give the grain. UV metres.

#include "frame.gdshaderinc"

uniform sampler2D grass_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_normal : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D soil_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D gravel_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D wear_map : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 grass_tint : source_color = vec3(0.255, 0.325, 0.18);
uniform float wetness = 0.0;

varying vec3 world;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = world.xz;
	vec4 large = texture(wear_map, p / 61.0);
	vec4 mid = texture(wear_map, p / 9.3 + 0.37);
	vec3 base = COLOR.rgb;
	float lum = max(dot(base, vec3(0.2126, 0.7152, 0.0722)), 0.01);
	float greenness = smoothstep(-0.05, 0.12, (base.g - max(base.r * 0.94, base.b)) / lum);
	float grey = 1.0 - smoothstep(0.12, 0.35, (max(base.r, max(base.g, base.b)) - min(base.r, min(base.g, base.b))) / lum);

	vec2 uv = p / 2.1;
	// the scans are normalised to mid grey: the colour of the sward is set here
	vec3 grass = texture(grass_map, uv).rgb * 2.0 * grass_tint;
	// meadows are patchy: lush, yellowish and thin spots
	grass *= mix(vec3(0.82, 0.92, 0.8), vec3(1.18, 1.09, 0.92), smoothstep(0.3, 0.75, large.b));
	grass *= 0.8 + 0.45 * mid.g;
	vec3 soil = texture(soil_map, p / 2.3).rgb * vec3(0.16, 0.12, 0.085);
	vec3 gravel = texture(gravel_map, p / 2.0).rgb * 2.0 * mix(vec3(0.16, 0.15, 0.13), base, 0.5);

	// thin patches let the soil through
	float bare = smoothstep(0.6, 0.8, mid.b * 0.6 + large.g * 0.4) * 0.45;
	grass = mix(grass, soil, bare);
	vec3 colour = mix(soil * clamp(lum / 0.09, 0.7, 1.6), grass * clamp(lum / 0.11, 0.75, 1.25), greenness);
	colour = mix(colour, gravel, grey * (1.0 - greenness));
	ALBEDO = colour * mix(0.45, 1.0, COLOR.a) * mix(1.0, 0.6, wetness);
	AO = COLOR.a;
	ROUGHNESS = mix(0.95, 0.55, wetness);
	SPECULAR = 0.2;
	vec3 t;
	vec3 b;
	uv_frame(VERTEX, p, NORMAL, t, b);
	vec3 n = texture(grass_normal, uv).rgb * 2.0 - 1.0;
	float detail = 1.0 - smoothstep(15.0, 60.0, length(VERTEX));
	NORMAL = normalize(t * n.x * detail - b * n.y * detail + NORMAL * max(n.z, 0.2));
}
