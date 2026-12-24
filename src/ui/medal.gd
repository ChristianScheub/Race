class_name Medal
extends Control
## A medal disc with its number, so that the rank does not depend on colour.

var value: int = 0:
	set(v):
		value = v
		queue_redraw()


static func make(medal: int, size_px: float = 56.0) -> Medal:
	var node := Medal.new()
	node.value = medal
	node.custom_minimum_size = Vector2(size_px, size_px)
	node.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return node


func _draw() -> void:
	var c: Vector2 = size * 0.5
	var r: float = minf(size.x, size.y) * 0.5
	if value <= 0:
		draw_arc(c, r - 3.0, 0.0, TAU, 48, Color(1, 1, 1, 0.3), 3.0, true)
		return
	var color: Color = [UiTheme.BRONZE, UiTheme.SILVER, UiTheme.GOLD][value - 1]
	draw_circle(c, r, color, true, -1.0, true)
	draw_arc(c, r * 0.76, 0.0, TAU, 48, color.darkened(0.35), r * 0.08, true)
	var font_size: int = int(r * 1.15)
	draw_string(UiTheme.FONT_HEAD, c + Vector2(-r, font_size * 0.36), str(4 - value),
			HORIZONTAL_ALIGNMENT_CENTER, r * 2.0, font_size, Color(0.08, 0.06, 0.03))
