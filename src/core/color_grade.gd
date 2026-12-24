class_name ColorGrade
extends RefCounted
## One muted colour tone per mood, laid over what a track has set itself:
## less saturation and a gentle curve with cool shadows and warm highlights.

## Factor on the saturation authored by the track.
const SATURATION: float = 0.84

## Lookup curve per mood: what 0, 25, 50, 75 and 100 % turn into (RGB).
const CURVES: Dictionary = {
	"day": [Color(0.010, 0.013, 0.020), Color(0.235, 0.245, 0.255), Color(0.500, 0.498, 0.490),
			Color(0.762, 0.750, 0.728), Color(0.985, 0.975, 0.945)],
	"night": [Color(0.006, 0.012, 0.024), Color(0.222, 0.244, 0.275), Color(0.492, 0.498, 0.512),
			Color(0.765, 0.752, 0.738), Color(1.000, 0.982, 0.955)],
	"sunset": [Color(0.018, 0.012, 0.022), Color(0.252, 0.236, 0.250), Color(0.520, 0.492, 0.470),
			Color(0.792, 0.742, 0.695), Color(1.000, 0.955, 0.890)],
}

static var _textures: Dictionary = {}


## Mood of a scene from its sun: weak light means night, warm light evening.
static func mood_of(sun: DirectionalLight3D) -> String:
	if sun == null:
		return "day"
	if sun.light_energy < 0.6:
		return "night"
	return "sunset" if sun.light_color.r - sun.light_color.b > 0.28 else "day"


static func texture(mood: String) -> GradientTexture1D:
	if not _textures.has(mood):
		var gradient := Gradient.new()
		gradient.offsets = PackedFloat32Array([0.0, 0.25, 0.5, 0.75, 1.0])
		gradient.colors = PackedColorArray(CURVES[mood])
		var result := GradientTexture1D.new()
		result.gradient = gradient
		_textures[mood] = result
	return _textures[mood]


## `environment` is a copy; `authored` is what the scene set.
static func apply(environment: Environment, authored: Environment, mood: String) -> void:
	var own: float = authored.adjustment_saturation if authored.adjustment_enabled else 1.0
	environment.adjustment_enabled = true
	environment.adjustment_saturation = own * SATURATION
	# A scene that brings its own lookup table keeps it.
	if authored.adjustment_color_correction == null:
		environment.adjustment_color_correction = texture(mood)
	if not authored.adjustment_enabled:
		environment.adjustment_contrast = 1.0
		environment.adjustment_brightness = 1.0
