extends Node
## Autoload "Graphics": quality levels, renderer choice and the safety net that
## keeps the app from staying black.
##
## Menus use: quality / set_quality(), renderer_choice / set_renderer_choice(),
## motion_blur, particles, quality_changed, and call apply(scene) after loading
## a scene with its own environment and lights.

signal quality_changed
## A step of picture quality was given up or taken back to hold the frame rate.
signal relief_changed

enum Quality { LOW, MEDIUM, HIGH, ULTRA }

const QUALITY_NAMES: PackedStringArray = ["Niedrig", "Mittel", "Hoch", "Ultra"]
## "auto" is the project default: "mobile" on phones, Forward+ on computers.
const RENDERERS: PackedStringArray = ["auto", "forward_plus", "gl_compatibility"]
## Raised when the defaults change so much that a stored level must not stay.
const PRESET_VERSION: int = 2
## Phones draw the 3D picture with at most this many lines.
const MAX_LINES: float = 1080.0
const SETTINGS_PATH: String = "user://graphics.cfg"
const OVERRIDE_PATH: String = "user://override.cfg"
const PRESENT_ERROR: String = "Couldn't present to Vulkan queue"
const CHECK_AFTER_FRAMES: int = 90
## Relief for slow devices: above this average frame time the picture gives up
## one step at a time, the least visible first (MSAA, the moving reflection
## probe, then 3D resolution and shadow sharpness), and takes them back when
## frames arrive at the display rate again.
const SLOW_FRAME_MS: float = 19.0
const VERY_SLOW_FRAME_MS: float = 30.0
const FAST_FRAME_MS: float = 17.2
const MIN_SCALE: float = 0.65
const SCALE_STEP: float = 0.05
const MAX_RELIEF: int = 9
## Steps above the 1080 lines towards the screen's own resolution, taken while
## frames arrive at the display rate.
const SHARP_STEPS: int = 4
## Longer windows are loading hitches and say nothing about the picture.
const HITCH_MS: float = 200.0
const SKY_BOOST: float = 1.4
const SCALE_WINDOW_S: float = 2.0

var quality: Quality = Quality.HIGH
var renderer_choice: String = "auto"
var motion_blur: bool = true
var particles: bool = true
## Frames per second in the top left corner, for testing on real phones.
var show_fps: bool = false
## True when a renderer change waits for the next start of the app.
var restart_required: bool = false
## Steps of picture quality currently given up to stay fluid (0 = none).
var relief: int = 0


class PresentErrors extends Logger:
	var count: int = 0

	func _log_error(_function: String, _file: String, _line: int, code: String,
			rationale: String, _editor_notify: bool, _error_type: int,
			_backtraces: Array[ScriptBacktrace]) -> void:
		if code.contains(PRESENT_ERROR) or rationale.contains(PRESENT_ERROR):
			count += 1


var _present_errors := PresentErrors.new()
var _config := ConfigFile.new()
var _frames: int = 0
var _on_device: bool = false
var _window_time: float = 0.0
var _window_frames: int = 0
var _relief_reversals: int = 0
var _relief_direction: int = 0
var _fps_label: Label
var _fps_holder: Control
## Set only in the APK for the emulator test (export preset "Android Emulator"):
## the software GPU needs the cheapest picture to get past a few frames a second.
var _ci_low: bool = OS.has_feature("ci_lowgfx")


func _ready() -> void:
	_on_device = OS.has_feature("mobile")
	_config.load(SETTINGS_PATH)
	if _on_device and int(_config.get_value("graphics", "preset", 1)) < PRESET_VERSION:
		for key: String in ["quality", "motion_blur"]:
			if _config.has_section_key("graphics", key):
				_config.erase_section_key("graphics", key)
	quality = clampi(_config.get_value("graphics", "quality", _default_quality()), 0, 3) as Quality
	renderer_choice = _config.get_value("graphics", "renderer", "auto")
	if not renderer_choice in RENDERERS:
		renderer_choice = "auto"
	motion_blur = _config.get_value("graphics", "motion_blur", quality >= Quality.HIGH)
	particles = _config.get_value("graphics", "particles", true)
	set_show_fps(_config.get_value("graphics", "show_fps", false), false)
	if _ci_low:
		print("RACE_CI_LOWGFX")
		quality = Quality.LOW
		motion_blur = false
		particles = false
	apply_viewport(get_viewport())
	if not _on_device:
		return
	OS.add_logger(_present_errors)
	if _config.get_value("renderer", "trial", "") != "":
		if _config.get_value("renderer", "trial_started", false):
			# The last start with the new renderer never drew a good picture.
			_abandon_trial()
		else:
			_config.set_value("renderer", "trial_started", true)
			_config.save(SETTINGS_PATH)


func _process(delta: float) -> void:
	if _fps_label != null and _fps_label.visible:
		# The safe area moves when the phone is turned over.
		if Engine.get_process_frames() % 60 == 0:
			_place_fps()
		var shown: Vector2 = Vector2(DisplayServer.window_get_size()) * get_viewport().scaling_3d_scale
		_fps_label.text = "%d fps · %d×%d · %s · %s" % [Engine.get_frames_per_second(),
				roundi(shown.x), roundi(shown.y), _current_method(), QUALITY_NAMES[quality]]
	if not _on_device:
		return
	_frames += 1
	_window_time += delta
	_window_frames += 1
	if _window_time >= SCALE_WINDOW_S:
		if quality >= Quality.MEDIUM and not _ci_low:
			_adapt(_window_time * 1000.0 / _window_frames)
		_window_time = 0.0
		_window_frames = 0
	if _present_errors.count >= 3 and _current_method() != "gl_compatibility":
		# Frames are rendered but never reach the screen: switch to OpenGL.
		_config.set_value("renderer", "vulkan_broken", true)
		_config.save(SETTINGS_PATH)
		_write_override("gl_compatibility")
		_restart()
	elif _frames == CHECK_AFTER_FRAMES:
		if _config.get_value("renderer", "trial", "") != "":
			if _picture_is_black(get_viewport().get_texture().get_image()):
				_abandon_trial()
				return
			_config.set_value("renderer", "trial", "")
			_config.set_value("renderer", "trial_started", false)
			_config.save(SETTINGS_PATH)


func set_quality(value: Quality) -> void:
	quality = Quality.LOW if _ci_low else value
	motion_blur = quality >= Quality.HIGH
	_save()
	apply_viewport(get_viewport())
	apply(get_tree().root)
	quality_changed.emit()


func set_motion_blur(value: bool) -> void:
	motion_blur = value and not _ci_low
	_save()
	quality_changed.emit()


func set_particles(value: bool) -> void:
	particles = value
	_save()
	quality_changed.emit()


func set_show_fps(value: bool, store: bool = true) -> void:
	show_fps = value
	if value and _fps_label == null:
		var layer := CanvasLayer.new()
		layer.layer = 100
		add_child(layer)
		_fps_holder = Control.new()
		_fps_holder.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_fps_holder.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		layer.add_child(_fps_holder)
		# Small at the bottom centre: the top row belongs to the HUD and the
		# lower corners to the thumbs.
		_fps_label = Label.new()
		_fps_label.name = "FpsLine"
		_fps_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		_fps_label.add_theme_font_size_override("font_size", 16)
		_fps_label.add_theme_constant_override("outline_size", 4)
		_fps_label.add_theme_color_override("font_outline_color", Color.BLACK)
		_fps_holder.add_child(_fps_label)
		_fps_holder.resized.connect(_place_fps)
		_place_fps.call_deferred()
	if _fps_label != null:
		_fps_label.visible = value
	if store:
		_save()


func _place_fps() -> void:
	var area: Rect2 = SafeArea.rect(_fps_holder)
	var height: float = _fps_label.get_combined_minimum_size().y
	_fps_label.position = Vector2(area.position.x, area.end.y - height)
	_fps_label.size = Vector2(area.size.x, height)


## The relief step after a measuring window with this average frame time.
static func next_relief(current: int, frame_ms: float) -> int:
	if frame_ms > VERY_SLOW_FRAME_MS:
		return mini(current + 2, MAX_RELIEF)
	if frame_ms > SLOW_FRAME_MS:
		return mini(current + 1, MAX_RELIEF)
	if frame_ms < FAST_FRAME_MS:
		return maxi(current - 1, -SHARP_STEPS)
	return current


static func msaa_for(method: String, level: int, given_up: int) -> Viewport.MSAA:
	# 4x costs little on the tile-based GPUs of phones (Mobile renderer) and is
	# what keeps rails, wings and lane edges from stair-stepping. With Forward+
	# "medium" takes 2x, "low" uses FXAA instead.
	var medium: Viewport.MSAA = Viewport.MSAA_2X if method == "forward_plus" \
			else Viewport.MSAA_4X
	var full: Viewport.MSAA = [Viewport.MSAA_DISABLED, medium, Viewport.MSAA_4X,
			Viewport.MSAA_4X][level]
	if given_up <= 0 or full == Viewport.MSAA_DISABLED:
		return full
	if level == Quality.MEDIUM and method == "forward_plus":
		return Viewport.MSAA_DISABLED
	return Viewport.MSAA_2X


static func scale_for(given_up: int) -> float:
	return maxf(1.0 - SCALE_STEP * maxi(given_up - 2, 0), MIN_SCALE)


## The share of the screen's resolution that keeps the picture at MAX_LINES.
static func native_scale(lines: float) -> float:
	return 1.0 if lines <= MAX_LINES else MAX_LINES / lines


## The share of the screen's resolution after `given_up` steps: negative steps
## climb from the 1080-line share `base` towards native.
static func scale_at(base: float, given_up: int) -> float:
	if given_up >= 0:
		return base * scale_for(given_up)
	return lerpf(base, 1.0, minf(float(-given_up) / SHARP_STEPS, 1.0))


## Road reflections and water (tracks): 0 off, 1 the cheap form, 2 full.
func reflection_level() -> int:
	if quality == Quality.LOW or relief >= 5:
		return 0
	return 1 if quality == Quality.MEDIUM or relief >= 2 else 2


## Whether the reflection probe may be re-rendered as the car moves on.
func probe_may_move() -> bool:
	return relief < 2


## Takes one step down or up. A device that sits on the edge would otherwise
## flip forever (and rebuild its buffers each time), so after turning back
## twice the steps are only taken down.
func _adapt(frame_ms: float) -> void:
	if frame_ms > HITCH_MS:
		return
	var next: int = next_relief(relief, frame_ms)
	if next == relief:
		return
	var direction: int = signi(next - relief)
	if direction != _relief_direction and _relief_direction != 0:
		_relief_reversals += 1
	if direction < 0 and _relief_reversals >= 2:
		return
	_relief_direction = direction
	relief = next
	_apply_relief(get_viewport())
	relief_changed.emit()


func _apply_relief(viewport: Viewport) -> void:
	viewport.msaa_3d = msaa_for(_current_method(), quality, relief)
	# FXAA softens the whole picture, so only "low" uses it.
	viewport.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA if quality == Quality.LOW \
			else Viewport.SCREEN_SPACE_AA_DISABLED
	var base: float = 1.0
	if _on_device:
		base = native_scale(float(mini(DisplayServer.window_get_size().x,
				DisplayServer.window_get_size().y)))
		if quality == Quality.LOW:
			base *= 0.75
	viewport.scaling_3d_scale = scale_at(base, relief)
	var atlas: int = [1024, 2048, 4096, 4096][quality]
	RenderingServer.directional_shadow_atlas_set_size(
			atlas if relief < 3 else mini(atlas, 1024), true)
	var world: World3D = viewport.find_world_3d()
	if world != null and world.environment != null:
		world.environment.ssao_enabled = ambient_occlusion(_current_method(), quality, relief)


## Takes effect at the next start (restart_required).
func set_renderer_choice(value: String) -> void:
	assert(value in RENDERERS)
	renderer_choice = value
	_save()
	var method: String = value
	if value == "auto":
		method = str(ProjectSettings.get_setting_with_override("rendering/renderer/rendering_method"))
	if method != _current_method():
		_start_trial(method)
	quality_changed.emit()


## Ambient occlusion grounds walls, stands and houses: from "high" on. It is the
## first thing a slow device gives up again, together with MSAA.
static func ambient_occlusion(method: String, level: int, given_up: int) -> bool:
	return method == "forward_plus" and level >= Quality.HIGH and given_up <= 0


## Screen space reflections and indirect light are too expensive as a phone
## default: only on "ultra".
static func screen_effects(method: String, level: int) -> bool:
	return method == "forward_plus" and level >= Quality.ULTRA


## Adjusts every environment and sun below `root` to the quality level.
func apply(root: Node) -> void:
	var nodes: Array[Node] = [root]
	nodes.append_array(root.find_children("*", "", true, false))
	for node: Node in nodes:
		if node is WorldEnvironment and (node as WorldEnvironment).environment != null:
			apply_environment(node as WorldEnvironment)
		elif node is DirectionalLight3D:
			apply_sun(node as DirectionalLight3D)
		elif node is MeshInstance3D:
			apply_filtering(node as MeshInstance3D)
		elif node is MultiMeshInstance3D and (node as MultiMeshInstance3D).multimesh != null:
			_sharpen_mesh((node as MultiMeshInstance3D).multimesh.mesh)


## Anisotropic filtering, so that road and walls stay sharp at flat angles.
## (Custom shaders have to ask for it themselves.)
func apply_filtering(instance: MeshInstance3D) -> void:
	_sharpen_mesh(instance.mesh)
	_sharpen(instance.material_override)
	if instance.mesh != null:
		for surface in instance.mesh.get_surface_count():
			_sharpen(instance.get_surface_override_material(surface))


func _sharpen_mesh(mesh: Mesh) -> void:
	if mesh == null:
		return
	for surface in mesh.get_surface_count():
		_sharpen(mesh.surface_get_material(surface))


func _sharpen(material: Material) -> void:
	var standard := material as BaseMaterial3D
	if standard != null:
		standard.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC


func apply_environment(world: WorldEnvironment) -> void:
	# Keep the scene's own settings, so that changing levels can restore them.
	if not world.has_meta("authored"):
		world.set_meta("authored", world.environment)
	var authored: Environment = world.get_meta("authored")
	var environment: Environment = authored.duplicate()
	var extras: bool = screen_effects(_current_method(), quality)
	environment.glow_enabled = authored.glow_enabled and quality >= Quality.MEDIUM
	var evening: bool = EveningLight.applies(world)
	var mood: String = "sunset" if evening else ColorGrade.mood_of(_sun_of(world))
	environment.ssao_enabled = ambient_occlusion(_current_method(), quality, relief)
	environment.ssao_radius = 2.0
	environment.ssao_intensity = 4.0
	environment.ssao_power = 1.6
	environment.ssao_light_affect = 0.15
	# Distance takes on the colour of the sky, so that far and near belong to
	# the same picture. Nights keep their own fog.
	if quality >= Quality.MEDIUM and authored.fog_enabled and mood != "night":
		environment.fog_density = maxf(authored.fog_density, 0.001 if mood == "day" else 0.00035)
		environment.fog_aerial_perspective = 0.7 if mood == "day" else 0.5
		environment.fog_sun_scatter = 0.12
	# Daylight as in the photo test (tools/spike/photo): AgX with its contrast
	# raised, shadows lifted so that trees and walls keep their detail.
	if mood == "day":
		environment.tonemap_mode = Environment.TONE_MAPPER_AGX
		environment.tonemap_agx_contrast = 1.45
		environment.tonemap_exposure = authored.tonemap_exposure * 1.3
		environment.ambient_light_energy = authored.ambient_light_energy * 1.6
		environment.glow_hdr_threshold = 1.6
		_brighten_sky(environment)
	# A finer copy of the sky for ambient light and reflections.
	if quality >= Quality.HIGH and environment.sky != null:
		environment.sky.radiance_size = Sky.RADIANCE_SIZE_256
	environment.ssr_enabled = extras
	environment.ssil_enabled = extras
	environment.volumetric_fog_enabled = extras and authored.fog_enabled
	if environment.volumetric_fog_enabled:
		environment.volumetric_fog_density = authored.fog_density * 4.0
		environment.volumetric_fog_albedo = authored.fog_light_color
	ColorGrade.apply(environment, authored, mood)
	if evening:
		EveningLight.apply_environment(environment)
		var low: DirectionalLight3D = _sun_of(world)
		if low != null:
			EveningLight.apply_sun(low)
	world.environment = environment


## The photographed far distance (hills, tree wall) comes out almost black
## otherwise. Works on copies, so that applying again does not add up.
static func _brighten_sky(environment: Environment) -> void:
	if environment.sky == null:
		return
	var material := environment.sky.sky_material as ShaderMaterial
	if material == null or material.get_shader_parameter("energy") == null:
		return
	var brighter := material.duplicate() as ShaderMaterial
	brighter.set_shader_parameter("energy",
			float(material.get_shader_parameter("energy")) * SKY_BOOST)
	environment.sky = environment.sky.duplicate() as Sky
	environment.sky.sky_material = brighter


static func _sun_of(world: WorldEnvironment) -> DirectionalLight3D:
	var scene: Node = world.get_parent()
	if scene == null:
		return null
	var suns: Array[Node] = scene.find_children("*", "DirectionalLight3D", false, false)
	return null if suns.is_empty() else suns[0]


func apply_sun(sun: DirectionalLight3D) -> void:
	if not sun.has_meta("authored_shadow"):
		sun.set_meta("authored_shadow", sun.shadow_enabled)
		sun.set_meta("authored_distance", sun.directional_shadow_max_distance)
	sun.shadow_enabled = sun.get_meta("authored_shadow") and quality >= Quality.MEDIUM
	var distance: float = sun.get_meta("authored_distance")
	# Low suns throw long shadows: they need reach, soft edges and no visible
	# seam between the cascades.
	# From "high" on, shadows reach a bit further than the track asks for.
	var reach: float = distance * 1.3 if quality >= Quality.HIGH else distance
	sun.directional_shadow_max_distance = minf(reach, [30.0, 90.0, 140.0, 220.0][quality])
	# Most of the shadow map goes to the first metres, where edges are seen.
	sun.directional_shadow_split_1 = 0.07
	sun.directional_shadow_split_2 = 0.18
	sun.directional_shadow_split_3 = 0.45
	sun.directional_shadow_blend_splits = quality >= Quality.HIGH
	sun.shadow_blur = [0.5, 1.0, 0.9, 1.1][quality]
	RenderingServer.directional_soft_shadow_filter_set_quality(
			[RenderingServer.SHADOW_QUALITY_HARD, RenderingServer.SHADOW_QUALITY_SOFT_LOW,
			RenderingServer.SHADOW_QUALITY_SOFT_MEDIUM, RenderingServer.SHADOW_QUALITY_SOFT_HIGH][quality])
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS \
			if quality >= Quality.HIGH else DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS


func apply_viewport(viewport: Viewport) -> void:
	# Native resolution from "medium" on. A new choice starts without relief.
	relief = 0
	_relief_reversals = 0
	_relief_direction = 0
	_apply_relief(viewport)
	viewport.anisotropic_filtering_level = Viewport.ANISOTROPY_16X if quality >= Quality.MEDIUM \
			else Viewport.ANISOTROPY_4X
	# Coarser distant meshes and smaller shadow maps on the low levels.
	viewport.mesh_lod_threshold = [2.0, 1.0, 1.0, 0.5][quality]
	if _ci_low:
		viewport.scaling_3d_scale = 0.3
		viewport.msaa_3d = Viewport.MSAA_DISABLED


## Every phone starts on "medium": frame rate comes before effects, and the
## GPU's name says little about it.
func _default_quality() -> int:
	return Quality.MEDIUM if OS.has_feature("mobile") else Quality.HIGH


func _current_method() -> String:
	return RenderingServer.get_current_rendering_method()


## The new renderer is used from the next start on and has to prove that it
## shows a picture, otherwise the app goes back.
func _start_trial(method: String) -> void:
	_write_override(method)
	restart_required = true
	_config.set_value("renderer", "trial", method)
	_config.set_value("renderer", "trial_started", false)
	_config.save(SETTINGS_PATH)


func _abandon_trial() -> void:
	if _config.get_value("renderer", "trial", "") == "forward_plus":
		_config.set_value("renderer", "forward_plus_broken", true)
	_config.set_value("renderer", "trial", "")
	_config.set_value("renderer", "trial_started", false)
	_config.save(SETTINGS_PATH)
	DirAccess.remove_absolute(OVERRIDE_PATH)
	_restart()


func _write_override(method: String) -> bool:
	var file: FileAccess = FileAccess.open(OVERRIDE_PATH, FileAccess.WRITE)
	if file == null:
		push_error("Graphics: cannot write %s" % OVERRIDE_PATH)
		return false
	file.store_string("[rendering]\n\nrenderer/rendering_method=\"%s\"\nrenderer/rendering_method.mobile=\"%s\"\n"
			% [method, method])
	return true


func _restart() -> void:
	set_process(false)
	OS.set_restart_on_exit(true)
	get_tree().quit()


static func _picture_is_black(image: Image) -> bool:
	if image == null or image.is_empty():
		return false
	var small: Image = image.duplicate()
	small.resize(32, 18, Image.INTERPOLATE_BILINEAR)
	for y in small.get_height():
		for x in small.get_width():
			if small.get_pixel(x, y).get_luminance() > 0.02:
				return false
	return true


func _save() -> void:
	_config.set_value("graphics", "preset", PRESET_VERSION)
	_config.set_value("graphics", "quality", quality)
	_config.set_value("graphics", "renderer", renderer_choice)
	_config.set_value("graphics", "motion_blur", motion_blur)
	_config.set_value("graphics", "particles", particles)
	_config.set_value("graphics", "show_fps", show_fps)
	_config.save(SETTINGS_PATH)
