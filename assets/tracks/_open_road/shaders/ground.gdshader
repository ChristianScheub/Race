shader_type spatial;
// Everything that is not built: verge and meadow, bare soil, gravel. Which of them is chosen by
// the measured colour of the mesh; the scans give the grain. UV metres.

#include "frame.gdshaderinc"

uniform sampler2D grass_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_normal : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D soil_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D gravel_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D wear_map : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 grass_tint : source_color = vec3(0.25, 0.302, 0.195);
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
	vec3 scan = texture(grass_map, uv).rgb * 2.0;
	vec4 huge = texture(wear_map, p / 197.0 + 0.11);
	vec3 grass = scan * grass_tint;
	// meadows are patchy: lush, dry straw and darker weeds, at three sizes
	vec3 straw = vec3(0.16, 0.13, 0.065) * scan.g;
	grass = mix(grass, straw, smoothstep(0.55, 0.8, mid.b * 0.55 + large.g * 0.45) * 0.5);
	grass *= mix(vec3(0.68, 0.76, 0.7), vec3(1.2, 1.13, 0.95), smoothstep(0.3, 0.72, large.b));
	grass *= 0.72 + 0.6 * huge.g;
	grass *= 0.8 + 0.42 * texture(wear_map, p / 3.1).b;
	grass *= 0.86 + 0.28 * texture(wear_map, p / 0.83).a;
	vec3 soil_scan = texture(soil_map, p / 2.3).rgb;
	vec3 soil = mix(vec3(dot(soil_scan, vec3(0.33))), soil_scan, 0.4) * vec3(0.13, 0.115, 0.095);
	vec3 gravel = texture(gravel_map, p / 2.0).rgb * 2.0 * mix(vec3(0.1, 0.095, 0.086), base * 0.55, 0.4);

	float bare = smoothstep(0.62, 0.8, mid.g * 0.6 + large.r * 0.15 + huge.b * 0.35) * 0.7;
	grass = mix(grass, soil, bare);
	// far fields fade towards the dusty tone of real ones
	grass = mix(grass, vec3(dot(grass, vec3(0.33))) * vec3(1.08, 1.04, 0.86), smoothstep(30.0, 260.0, length(VERTEX)) * 0.55);
	// soft, ragged border between the sward and gravel or soil
	float edge = (mid.b - 0.5) * 0.7 + (scan.g - 1.0) * 0.25;
	greenness = smoothstep(0.25, 0.75, greenness + edge);
	vec3 colour = mix(soil * clamp(lum / 0.09, 0.7, 1.25), grass * clamp(lum / 0.11, 0.8, 1.15), greenness);
	// bare brown strips beside a road are gravel shoulder, not ploughed earth
	colour = mix(colour, gravel * 0.9, (1.0 - greenness) * (1.0 - grey) * 0.55);
	colour = mix(colour, gravel * (0.8 + 0.4 * mid.r + 0.2 * large.b), grey * (1.0 - greenness));
	// bare ground is grey-brown, never orange
	colour = mix(colour, vec3(dot(colour, vec3(0.3, 0.55, 0.15))), (1.0 - greenness) * 0.6);
	// paved or gravelled yards: darker, with slabs of wear and grit
	colour = mix(colour, vec3(dot(colour, vec3(0.3, 0.55, 0.15))), grey * (1.0 - greenness));
	colour *= 1.0 - grey * (1.0 - greenness) * (0.18 + 0.35 * smoothstep(0.4, 0.75, mid.b) * large.g + 0.2 * (texture(wear_map, p / 1.3).a - 0.5));
	ALBEDO = colour * mix(0.45, 1.0, COLOR.a) * mix(1.0, 0.6, wetness);
	AO = COLOR.a;
	ROUGHNESS = mix(0.95, 0.55, wetness);
	SPECULAR = 0.2;
	vec3 t;
	vec3 b;
	uv_frame(VERTEX, p, NORMAL, t, b);
	vec3 n = texture(grass_normal, uv).rgb * 2.0 - 1.0;
	float detail = 1.6 * (1.0 - smoothstep(25.0, 90.0, length(VERTEX)));
	NORMAL = normalize(t * n.x * detail - b * n.y * detail + NORMAL * max(n.z, 0.2));
}
