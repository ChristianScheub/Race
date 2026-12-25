class_name PictureCard
extends Button
## A menu choice as a large picture: render, title, one short line and, if it
## has one, the progress as a band along the bottom (UX bar U10, U11).

var picture: Texture2D
var title: String = ""
var detail: String = ""
## Puts the line along the bottom, clear of a picture that fills the middle.
var detail_below: bool = false
## 0..1, or negative for no band.
var progress: float = -1.0
var badge: String = ""
var locked: bool = false
var title_size: int = 40
## Brightens pictures that were rendered in a dim hall.
var exposure: float = 1.0
## 1..3 as a disc bottom left, 0 as an empty ring, negative for none.
var medal: int = -1
## Stars earned in the story.
var stars: int = 0
## Centerline of a track, drawn as a small map.
var course: Array = []
var course_closed: bool = true

const ART: String = "res://src/ui/art/%s.jpg"


static func make(art: String, caption: String, line: String, action: Callable,
		minimum: Vector2 = Vector2(280, 160)) -> PictureCard:
	var card := PictureCard.new()
	card.title = caption
	card.detail = line
	if ResourceLoader.exists(ART % art):
		card.picture = load(ART % art)
	card.custom_minimum_size = minimum
	card.clip_contents = true
	card.focus_mode = Control.FOCUS_NONE
	card.action_mode = BaseButton.ACTION_MODE_BUTTON_RELEASE
	card.pressed.connect(func() -> void:
		Ui.click(card)
		if action.is_valid():
			action.call())
	for state: String in ["normal", "hover", "pressed", "hover_pressed", "disabled", "focus"]:
		card.add_theme_stylebox_override(state, StyleBoxEmpty.new())
	card.button_down.connect(card.queue_redraw)
	card.button_up.connect(card.queue_redraw)
	return card


func _draw() -> void:
	var area := Rect2(Vector2.ZERO, size)
	var held: bool = get_draw_mode() == DRAW_PRESSED or get_draw_mode() == DRAW_HOVER_PRESSED
	draw_rect(area, UiTheme.PANEL_SOLID)
	if picture != null:
		# Cover the card; keep the lower part, where the car stands.
		var full: Vector2 = picture.get_size()
		var scale: float = maxf(size.x / full.x, size.y / full.y)
		var part: Vector2 = size / scale
		var from := Vector2((full.x - part.x) * 0.5, (full.y - part.y) * 0.75)
		var tint := Color(0.68, 0.68, 0.74) if locked else (Color(1.25, 1.2, 1.15) if held else Color(exposure, exposure, exposure))
		draw_texture_rect_region(picture, area, Rect2(from, part), tint)
	# Darkening behind the words, top and bottom.
	var dark := Color(0.01, 0.015, 0.03, 0.88)
	var clear := Color(dark, 0.0)
	var top: float = minf(size.y * 0.6, title_size + 76.0 + 28.0 * detail.count("\n"))
	if detail_below:
		top = title_size + 30.0
		var foot: float = size.y - 56.0
		draw_polygon(PackedVector2Array([Vector2(0, foot), Vector2(size.x, foot), size, Vector2(0, size.y)]),
				PackedColorArray([clear, clear, dark, dark]))
	draw_polygon(PackedVector2Array([Vector2.ZERO, Vector2(size.x, 0), Vector2(size.x, top), Vector2(0, top)]),
			PackedColorArray([dark, dark, clear, clear]))
	# Words shrink to the card instead of being cut off; "\n" makes two lines.
	var room: float = size.x - 32.0
	var used: int = _fit(UiTheme.FONT_TITLE, title, title_size, room - (32.0 if locked else 0.0))
	_words(UiTheme.FONT_TITLE, Vector2(16.0, title_size + 8.0), title, used)
	var lines: PackedStringArray = detail.split("\n", false)
	for i in lines.size():
		var line_y: float = title_size + 38.0 + 28.0 * i
		if detail_below:
			line_y = size.y - 18.0 - 28.0 * (lines.size() - 1 - i)
		_words(UiTheme.FONT_STRONG, Vector2(16.0, line_y), lines[i],
				_fit(UiTheme.FONT_STRONG, lines[i], 24, room))
	if not badge.is_empty():
		var width: float = UiTheme.FONT_HEAD.get_string_size(badge, HORIZONTAL_ALIGNMENT_LEFT, -1, 26).x + 32.0
		var plate := Rect2(size.x - width - 12.0, size.y - 56.0, width, 40.0)
		draw_rect(plate, Color(UiTheme.ACCENT_DARK, 0.95))
		draw_string(UiTheme.FONT_HEAD, plate.position + Vector2(16.0, 29.0), badge,
				HORIZONTAL_ALIGNMENT_LEFT, -1, 26, Color.WHITE)
	if medal >= 0:
		_draw_medal(Vector2(40.0, size.y - 40.0), 26.0)
	if stars > 0:
		draw_string(UiTheme.FONT_HEAD, Vector2(20.0, size.y - 20.0), "★".repeat(stars),
				HORIZONTAL_ALIGNMENT_LEFT, -1, 40, UiTheme.GOLD)
	if not course.is_empty():
		var map := Rect2(size.x - minf(size.x * 0.3, 112.0) - 14.0, size.y * 0.36, minf(size.x * 0.3, 112.0),
				minf(size.y * 0.42, 120.0))
		draw_rect(map.grow(8.0), Color(0.02, 0.03, 0.05, 0.62))
		var line: PackedVector2Array = TrackOutline.fit(course, map)
		if course_closed:
			line.append(line[0])
		draw_polyline(line, UiTheme.INK, 3.0, true)
		draw_circle(line[0], 5.0, UiTheme.ACCENT, true, -1.0, true)
	if locked:
		draw_texture(UiTheme.lock_icon(), Vector2(size.x - 44.0, 16.0))
	if progress >= 0.0:
		draw_rect(Rect2(0, size.y - 8.0, size.x, 8.0), Color(0, 0, 0, 0.7))
		draw_rect(Rect2(0, size.y - 8.0, size.x * clampf(progress, 0.0, 1.0), 8.0), UiTheme.ACCENT)
	draw_rect(area.grow(-1.0), UiTheme.ACCENT if held or button_pressed else Color(1, 1, 1, 0.22), false,
			4.0 if held or button_pressed else 2.0)


func _draw_medal(at: Vector2, radius: float) -> void:
	if medal == 0:
		draw_circle(at, radius, Color(0, 0, 0, 0.55), true, -1.0, true)
		draw_arc(at, radius - 3.0, 0.0, TAU, 40, Color(1, 1, 1, 0.45), 3.0, true)
		return
	var color: Color = [UiTheme.BRONZE, UiTheme.SILVER, UiTheme.GOLD][medal - 1]
	draw_circle(at, radius, color, true, -1.0, true)
	draw_arc(at, radius * 0.76, 0.0, TAU, 40, color.darkened(0.35), 2.5, true)
	draw_string(UiTheme.FONT_HEAD, at + Vector2(-radius, 11.0), str(4 - medal), HORIZONTAL_ALIGNMENT_CENTER,
			radius * 2.0, 32, Color(0.08, 0.06, 0.03))


static func _fit(font: Font, text: String, wanted: int, width: float) -> int:
	var used: int = wanted
	while used > 16 and font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, used).x > width:
		used -= 1
	return used


func _words(font: Font, at: Vector2, text: String, used: int) -> void:
	draw_string_outline(font, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, used, 6, Color(0, 0, 0, 0.7))
	draw_string(font, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, used, UiTheme.INK)
