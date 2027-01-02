shader_type spatial;
// A distant plant: one card that turns to the camera and shows the matching one of eight pictures
// of the model, with its normals, so that sun and sky light it like the real one.
// Atlas: 8 views per row, one row per model. UV2.x = row, UV2.y = size in metres.
render_mode cull_disabled, specular_disabled;

uniform sampler2D albedo_map : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D normal_map : filter_linear_mipmap, repeat_disable;

uniform float fill = 1.0;
// where the local origin lies: patterns stay put when the world is moved back to the car
global uniform vec3 world_origin;
varying vec3 right_world;
varying vec3 ahead_world;
varying vec3 variation;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

void vertex() {
	vec3 origin = MODEL_MATRIX[3].xyz;
	float scale = length(MODEL_MATRIX[0].xyz);
	// face the camera position, not its direction: no swimming at the screen's edge
	vec3 to_eye = INV_VIEW_MATRIX[3].xyz - origin;
	if (PROJECTION_MATRIX[3][3] != 0.0) {
		to_eye = INV_VIEW_MATRIX[2].xyz; // orthographic: the shadow pass
	}
	vec3 ahead = normalize(vec3(to_eye.x, 0.0, to_eye.z) + vec3(0.0, 0.0, 1e-5));
	vec3 right = cross(vec3(0.0, 1.0, 0.0), ahead);
	vec3 world = origin + (right * VERTEX.x + vec3(0.0, VERTEX.y, 0.0)) * scale;
	// which picture: the view direction as seen by the turned model
	vec3 local = vec3(dot(ahead, normalize(MODEL_MATRIX[0].xyz)), 0.0,
			dot(ahead, normalize(MODEL_MATRIX[2].xyz)));
	float view = mod(floor(atan(local.x, local.z) / TAU * 8.0 + 0.5), 8.0);
	UV = vec2((view + clamp(UV.x, 0.004, 0.996)) / 8.0, (UV2.x + clamp(UV.y, 0.004, 0.996)) / 8.0);
	right_world = right;
	ahead_world = ahead;
	vec2 root = floor((origin.xz + world_origin.xz) * 4.0);
	variation = mix(vec3(0.86, 0.94, 1.02), vec3(1.16, 1.07, 0.82), hash(root))
			* mix(0.82, 1.14, hash(root + 17.0));
	VERTEX = (inverse(MODEL_MATRIX) * vec4(world, 1.0)).xyz;
	NORMAL = (inverse(MODEL_MATRIX) * vec4(ahead, 0.0)).xyz;
}

void fragment() {
	vec4 photo = texture(albedo_map, UV);
	vec2 texel = UV * 4096.0;
	float lod = max(0.0, 0.5 * log2(max(dot(dFdx(texel), dFdx(texel)), dot(dFdy(texel), dFdy(texel)))));
	ALPHA = photo.a * (1.0 + lod * 0.25);
	ALPHA_SCISSOR_THRESHOLD = 0.45;
	ALBEDO = photo.rgb * variation * COLOR.rgb;
	// normals are stored as seen by the picture's camera: right, up, towards the eye
	vec3 n = texture(normal_map, UV).rgb * 2.0 - 1.0;
	vec3 world = normalize(right_world * n.x + vec3(0.0, 1.0, 0.0) * n.y + ahead_world * n.z);
	NORMAL = normalize((VIEW_MATRIX * vec4(world, 0.0)).xyz);
	ROUGHNESS = 1.0;
	BACKLIGHT = ALBEDO * vec3(0.5, 0.6, 0.3);
	EMISSION = ALBEDO * 0.07 * fill;
}
