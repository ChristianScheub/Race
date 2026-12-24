extends Node
## Autoload "Graphics": quality levels, renderer choice and the safety net that
## keeps the app from staying black.
##
## Menus use: quality / set_quality(), renderer_choice / set_renderer_choice(),
## motion_blur, particles, quality_changed, and call apply(scene) after loading
## a scene with its own environment and lights.

signal quality_changed

enum Quality { LOW, MEDIUM, HIGH, ULTRA }

const QUALITY_NAMES: PackedStringArray = ["Niedrig", "Mittel", "Hoch", "Ultra"]
const RENDERERS: PackedStringArray = ["auto", "forward_plus", "mobile", "gl_compatibility"]
const SETTINGS_PATH: String = "user://graphics.cfg"
const OVERRIDE_PATH: String = "user://override.cfg"
const PRESENT_ERROR: String = "Couldn't present to Vulkan queue"
const CHECK_AFTER_FRAMES: int = 90

var quality: Quality = Quality.HIGH
var renderer_choice: String = "auto"
var motion_blur: bool = true
var particles: bool = true
## True when a renderer change waits for the next start of the app.
var restart_required: bool = false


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
## Set only in the APK for the emulator test (export preset "Android Emulator"):
## the software GPU needs the cheapest picture to get past a few frames a second.
var _ci_low: bool = OS.has_feature("ci_lowgfx")


func _ready() -> void:
	_on_device = OS.has_feature("mobile")
	_config.load(SETTINGS_PATH)
	quality = clampi(_config.get_value("graphics", "quality", _default_quality()), 0, 3) as Quality
	renderer_choice = _config.get_value("graphics", "renderer", "auto")
	motion_blur = _config.get_value("graphics", "motion_blur", quality >= Quality.HIGH)
	particles = _config.get_value("graphics", "particles", true)
	if _ci_low:
		print("RACE_CI_LOWGFX")
		quality = Quality.LOW
		motion_blur = false
		particles = false
	apply_viewport(get_viewport())
	if not _on_device:
		set_process(false)
		return
	OS.add_logger(_present_errors)
	if _config.get_value("renderer", "trial", "") != "":
		if _config.get_value("renderer", "trial_started", false):
			# The last start with the new renderer never drew a good picture.
			_abandon_trial()
		else:
			_config.set_value("renderer", "trial_started", true)
			_config.save(SETTINGS_PATH)


func _process(_delta: float) -> void:
	_frames += 1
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
		elif renderer_choice == "auto":
			_consider_upgrade()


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


## "auto" picks Forward+ on strong devices and the mobile renderer elsewhere.
## Takes effect at the next start (restart_required).
func set_renderer_choice(value: String) -> void:
	assert(value in RENDERERS)
	renderer_choice = value
	_save()
	var method: String = value
	if value == "auto":
		method = "forward_plus" if _is_strong_device() else "mobile"
	if method != _current_method():
		_start_trial(method)
	quality_changed.emit()


## Adjusts every environment and sun below `root` to the quality level.
func apply(root: Node) -> void:
	var nodes: Array[Node] = [root]
	nodes.append_array(root.find_children("*", "", true, false))
	for node: Node in nodes:
		if node is WorldEnvironment and (node as WorldEnvironment).environment != null:
			apply_environment(node as WorldEnvironment)
		elif node is DirectionalLight3D:
			apply_sun(node as DirectionalLight3D)


func apply_environment(world: WorldEnvironment) -> void:
	# Keep the scene's own settings, so that changing levels can restore them.
	if not world.has_meta("authored"):
		world.set_meta("authored", world.environment)
	var authored: Environment = world.get_meta("authored")
	var environment: Environment = authored.duplicate()
	var forward_plus: bool = _current_method() == "forward_plus"
	environment.glow_enabled = authored.glow_enabled and quality >= Quality.MEDIUM
	environment.ssao_enabled = forward_plus and quality >= Quality.HIGH
	environment.ssr_enabled = forward_plus and quality >= Quality.HIGH
	environment.ssil_enabled = forward_plus and quality >= Quality.ULTRA
	environment.volumetric_fog_enabled = forward_plus and quality >= Quality.ULTRA \
			and authored.fog_enabled
	if environment.volumetric_fog_enabled:
		environment.volumetric_fog_density = authored.fog_density * 4.0
		environment.volumetric_fog_albedo = authored.fog_light_color
	world.environment = environment


func apply_sun(sun: DirectionalLight3D) -> void:
	if not sun.has_meta("authored_shadow"):
		sun.set_meta("authored_shadow", sun.shadow_enabled)
		sun.set_meta("authored_distance", sun.directional_shadow_max_distance)
	sun.shadow_enabled = sun.get_meta("authored_shadow") and quality >= Quality.MEDIUM
	var distance: float = sun.get_meta("authored_distance")
	sun.directional_shadow_max_distance = minf(distance, [30.0, 60.0, 120.0, 220.0][quality])
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS \
			if quality >= Quality.HIGH else DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS


func apply_viewport(viewport: Viewport) -> void:
	viewport.msaa_3d = [Viewport.MSAA_DISABLED, Viewport.MSAA_2X, Viewport.MSAA_2X,
			Viewport.MSAA_4X][quality]
	viewport.scaling_3d_scale = [0.67, 0.77, 1.0, 1.0][quality] if _on_device else 1.0
	# Coarser distant meshes and smaller shadow maps on the low levels.
	viewport.mesh_lod_threshold = [4.0, 2.0, 1.0, 0.5][quality]
	RenderingServer.directional_shadow_atlas_set_size([1024, 2048, 4096, 4096][quality], true)
	if _ci_low:
		viewport.scaling_3d_scale = 0.3


## Whether a GPU is fast enough for Forward+ on a phone. Cautious on purpose.
static func is_strong_gpu(adapter: String, system: String, memory_bytes: int) -> bool:
	var pattern := RegEx.new()
	pattern.compile("(?i)adreno \\(tm\\) (7[3-9]\\d|8\\d\\d)|immortalis|mali-g7[1-9]\\d|mali-g9\\d\\d|xclipse 9\\d\\d")
	if pattern.search(adapter) != null:
		return true
	# iPhones and iPads with 6 GB or more.
	return system == "iOS" and adapter.begins_with("Apple") and memory_bytes > 5_500_000_000


func _is_strong_device() -> bool:
	return _on_device and not _config.get_value("renderer", "forward_plus_broken", false) \
			and is_strong_gpu(RenderingServer.get_video_adapter_name(), OS.get_name(),
					OS.get_memory_info().get("physical", 0))


func _default_quality() -> int:
	if not OS.has_feature("mobile"):
		return Quality.HIGH
	return Quality.HIGH if is_strong_gpu(RenderingServer.get_video_adapter_name(), OS.get_name(),
			OS.get_memory_info().get("physical", 0)) else Quality.MEDIUM


func _consider_upgrade() -> void:
	if _current_method() == "mobile" and _is_strong_device() \
			and not _config.get_value("renderer", "vulkan_broken", false):
		_start_trial("forward_plus")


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


func _write_override(method: String) -> void:
	var file: FileAccess = FileAccess.open(OVERRIDE_PATH, FileAccess.WRITE)
	if file == null:
		push_error("Graphics: cannot write %s" % OVERRIDE_PATH)
		return
	file.store_string("[rendering]\n\nrenderer/rendering_method=\"%s\"\nrenderer/rendering_method.mobile=\"%s\"\n"
			% [method, method])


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
	_config.set_value("graphics", "quality", quality)
	_config.set_value("graphics", "renderer", renderer_choice)
	_config.set_value("graphics", "motion_blur", motion_blur)
	_config.set_value("graphics", "particles", particles)
	_config.save(SETTINGS_PATH)
