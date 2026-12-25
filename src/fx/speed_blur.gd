class_name SpeedBlur
extends CanvasLayer
## Full screen edge blur driven by the chase camera. Sits below the HUD.

const SHADER := preload("res://src/fx/speed_blur.gdshader")

var amount: float = 0.0:
	set(value):
		amount = value
		_apply()

## Blur of the outer sides only, from high speed, 0..1.
var rush: float = 0.0:
	set(value):
		rush = value
		_apply()

var _rect := ColorRect.new()


## Nitro tint at the rim, 0..1.
var boost: float = 0.0:
	set(value):
		boost = value
		(_rect.material as ShaderMaterial).set_shader_parameter("boost", value)


## Where the followed car is on screen (UV), so that it stays sharp.
func set_car_area(center: Vector2, radius: Vector2) -> void:
	var material := _rect.material as ShaderMaterial
	material.set_shader_parameter("car_center", center)
	material.set_shader_parameter("car_radius", radius)


func _apply() -> void:
	var show_it: bool = (amount > 0.08 or rush > 0.08) and Graphics.motion_blur
	_rect.visible = show_it
	if show_it:
		var material := _rect.material as ShaderMaterial
		material.set_shader_parameter("amount", amount)
		material.set_shader_parameter("rush", rush)


func _init() -> void:
	layer = -1
	var material := ShaderMaterial.new()
	material.shader = SHADER
	_rect.material = material
	_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	_rect.visible = false
	add_child(_rect)
