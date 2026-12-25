shader_type sky;
// A photographed place: sky, light and reflections, with its lower half laid
// flat on the ground as the camera sees it (ground projection). The JPG holds
// v = (L / (1 + L)) ^ (1/2.2), see tools/blender/menu/pack_photos.py.

uniform sampler2D panorama : filter_linear, repeat_enable;
// Which part of the photo is behind the car, in turns.
uniform float yaw = 0.0;
// Height the photo was taken from, and how far away "far" is.
uniform float photo_height = 1.6;
uniform float radius = 60.0;
uniform float exposure = 1.0;
// The car gets more light than the picture behind it shows, as in a photo
// shoot with a flash.
uniform float light_boost = 1.0;

void sky() {
	vec3 d = normalize(EYEDIR);
	vec3 from = AT_CUBEMAP_PASS ? vec3(0.0, 1.0, 0.0) : POSITION;
	vec3 offset = from - vec3(0.0, photo_height, 0.0);
	float b = dot(d, offset);
	float t = -b + sqrt(b * b - dot(offset, offset) + radius * radius);
	// The mirror camera stands under the floor and only looks up through it.
	if (d.y < -0.0001 && from.y > 0.0) {
		t = min(t, -from.y / d.y);
	}
	vec3 p = offset + d * t;
	vec2 at = vec2(atan(p.x, -p.z) / TAU + yaw, acos(clamp(p.y / length(p), -1.0, 1.0)) / PI);
	// textureLod: no seam where the photo wraps around.
	vec3 v = pow(textureLod(panorama, at, 0.0).rgb, vec3(2.2));
	COLOR = v / max(vec3(1.0) - v, vec3(0.06)) * exposure * (AT_CUBEMAP_PASS ? light_boost : 1.0);
}
