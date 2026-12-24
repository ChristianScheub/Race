class_name LensFlare
extends CanvasLayer
## Lens reflections while a low sun is in the picture and not hidden.

const SHADER := preload("res://src/fx/lens_flare.gdshader")
## Sun elevation from which there is no flare any more, degrees.
const HIGH_SUN_DEG: float = 42.0

var _rect := ColorRect.new()
var _strength: float = 0.0


func _init() -> void:
	layer = -1
	var material := ShaderMaterial.new()
	material.shader = SHADER
	_rect.material = material
	_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	_rect.visible = false
	add_child(_rect)


## 0..1: how much a sun at this elevation flares; night suns do not.
static func sun_weight(elevation_deg: float, energy: float) -> float:
	if energy < 0.6 or elevation_deg <= 0.0:
		return 0.0
	return clampf((HIGH_SUN_DEG - elevation_deg) / 20.0, 0.0, 1.0)


func update(camera: Camera3D, sun: DirectionalLight3D, delta: float) -> void:
	var wanted: float = 0.0
	var view: Vector2 = camera.get_viewport().get_visible_rect().size
	var screen := Vector2.ZERO
	if sun != null and view.x > 0.0 and view.y > 0.0:
		# A directional light shines along its -Z, so the sun is towards +Z.
		var towards: Vector3 = sun.global_basis.z.normalized()
		var weight: float = sun_weight(rad_to_deg(asin(clampf(towards.y, -1.0, 1.0))), sun.light_energy)
		var spot: Vector3 = camera.global_position + towards * 900.0
		if weight > 0.0 and not camera.is_position_behind(spot):
			screen = camera.unproject_position(spot) / view
			if screen.x > -0.1 and screen.x < 1.1 and screen.y > -0.15 and screen.y < 1.0:
				var query := PhysicsRayQueryParameters3D.create(camera.global_position,
						camera.global_position + towards * 900.0)
				if camera.get_world_3d().direct_space_state.intersect_ray(query).is_empty():
					wanted = weight
	_strength = move_toward(_strength, wanted, delta * 3.0)
	_rect.visible = _strength > 0.01
	if _rect.visible:
		var material := _rect.material as ShaderMaterial
		if wanted > 0.0:
			material.set_shader_parameter("sun", screen)
			material.set_shader_parameter("tint", sun.light_color)
		material.set_shader_parameter("strength", _strength)
		material.set_shader_parameter("aspect", view.x / view.y)
