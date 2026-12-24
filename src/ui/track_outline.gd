class_name TrackOutline
extends Control
## The course of a track seen from above, on top of its picture if there is one.

var track: Dictionary = {}
var line_width: float = 6.0
var _picture: Texture2D


static func make(track_data: Dictionary, size_px: Vector2, with_picture: bool = true) -> TrackOutline:
	var node := TrackOutline.new()
	node.track = track_data
	node.custom_minimum_size = size_px
	node.mouse_filter = Control.MOUSE_FILTER_IGNORE
	node.clip_contents = true
	var path: String = "res://src/ui/thumbs/%s.jpg" % track_data["id"]
	if with_picture and ResourceLoader.exists(path):
		node._picture = load(path)
	return node


## Centerline scaled into `area`, keeping the shape.
static func fit(centerline: Array, area: Rect2) -> PackedVector2Array:
	var low := Vector2(INF, INF)
	var high := Vector2(-INF, -INF)
	for p: Array in centerline:
		low = low.min(Vector2(p[0], p[2]))
		high = high.max(Vector2(p[0], p[2]))
	var span: Vector2 = (high - low).max(Vector2.ONE)
	var scale: float = minf(area.size.x / span.x, area.size.y / span.y)
	var offset: Vector2 = area.position + (area.size - span * scale) * 0.5
	var result := PackedVector2Array()
	for p: Array in centerline:
		result.append(offset + (Vector2(p[0], p[2]) - low) * scale)
	return result


func _draw() -> void:
	var area := Rect2(Vector2.ZERO, size)
	if _picture != null:
		var scale: float = maxf(size.x / _picture.get_width(), size.y / _picture.get_height())
		var drawn: Vector2 = _picture.get_size() * scale
		draw_texture_rect(_picture, Rect2((size - drawn) * 0.5, drawn), false)
		area = Rect2(size.x * 0.66, size.y * 0.06, size.x * 0.3, size.y * 0.42)
		draw_rect(area.grow(8.0), Color(0.02, 0.03, 0.05, 0.7))
	else:
		draw_rect(area, Color(0.05, 0.07, 0.11, 0.9))
		area = area.grow(-20.0)
	var points: PackedVector2Array = fit(track["centerline"], area)
	if track["type"] != "sprint":
		points.append(points[0])
	var width: float = line_width if _picture == null else 3.0
	draw_polyline(points, Color(0, 0, 0, 0.7), width + 4.0, true)
	draw_polyline(points, UiTheme.INK, width, true)
	draw_circle(points[0], width * 1.2, UiTheme.ACCENT, true, -1.0, true)
