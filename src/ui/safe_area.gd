class_name SafeArea
extends RefCounted
## The part of a full screen control that notches and rounded corners leave.


static func rect(control: Control) -> Rect2:
	var full := Rect2(Vector2.ZERO, control.size)
	if not DisplayServer.is_touchscreen_available():
		return full
	var screen: Vector2 = Vector2(DisplayServer.window_get_size())
	var safe: Rect2 = Rect2(DisplayServer.get_display_safe_area())
	if screen.x <= 0.0 or safe.size.x <= 0.0:
		return full
	var scale: Vector2 = control.size / screen
	return Rect2(safe.position * scale, safe.size * scale).intersection(full)
