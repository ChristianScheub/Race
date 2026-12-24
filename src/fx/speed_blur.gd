class_name SpeedBlur
extends CanvasLayer
## Full screen edge blur driven by the chase camera. Sits below the HUD.

const SHADER := preload("res://src/fx/speed_blur.gdshader")

var amount: float = 0.0:
	set(value):
		amount = value
		var show_it: bool = value > 0.08 and Graphics.motion_blur
		_rect.visible = show_it
		if show_it:
			(_rect.material as ShaderMaterial).set_shader_parameter("amount", value)

var _rect := ColorRect.new()


func _init() -> void:
	layer = -1
	var material := ShaderMaterial.new()
	material.shader = SHADER
	_rect.material = material
	_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	_rect.visible = false
	add_child(_rect)
