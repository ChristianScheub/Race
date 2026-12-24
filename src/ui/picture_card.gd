class_name PictureCard
extends Button
## A menu choice as a large picture: render, title, one short line and, if it
## has one, the progress as a band along the bottom (UX bar U10, U11).

var picture: Texture2D
var title: String = ""
var detail: String = ""
## 0..1, or negative for no band.
var progress: float = -1.0
var badge: String = ""
var locked: bool = false
var title_size: int = 40
## Brightens pictures that were rendered in a dim hall.
var exposure: float = 1.0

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
	var top: float = minf(size.y * 0.55, title_size + 76.0)
	draw_polygon(PackedVector2Array([Vector2.ZERO, Vector2(size.x, 0), Vector2(size.x, top), Vector2(0, top)]),
			PackedColorArray([dark, dark, clear, clear]))
	var font: Font = UiTheme.FONT_TITLE
	draw_string_outline(font, Vector2(20, title_size + 8.0), title, HORIZONTAL_ALIGNMENT_LEFT, size.x - 40.0,
			title_size, 6, Color(0, 0, 0, 0.5))
	draw_string(font, Vector2(20, title_size + 8.0), title, HORIZONTAL_ALIGNMENT_LEFT, size.x - 40.0,
			title_size, UiTheme.INK)
	if not detail.is_empty():
		draw_string_outline(UiTheme.FONT_STRONG, Vector2(20, title_size + 40.0), detail,
				HORIZONTAL_ALIGNMENT_LEFT, size.x - 40.0, 24, 6, Color(0, 0, 0, 0.7))
		draw_string(UiTheme.FONT_STRONG, Vector2(20, title_size + 40.0), detail, HORIZONTAL_ALIGNMENT_LEFT,
				size.x - 40.0, 24, UiTheme.INK)
	if not badge.is_empty():
		var width: float = UiTheme.FONT_HEAD.get_string_size(badge, HORIZONTAL_ALIGNMENT_LEFT, -1, 26).x + 32.0
		var plate := Rect2(size.x - width - 12.0, size.y - 56.0, width, 40.0)
		draw_rect(plate, Color(UiTheme.ACCENT_DARK, 0.95))
		draw_string(UiTheme.FONT_HEAD, plate.position + Vector2(16.0, 29.0), badge,
				HORIZONTAL_ALIGNMENT_LEFT, -1, 26, Color.WHITE)
	if locked:
		draw_texture(UiTheme.lock_icon(), Vector2(size.x - 44.0, 16.0))
	if progress >= 0.0:
		draw_rect(Rect2(0, size.y - 8.0, size.x, 8.0), Color(0, 0, 0, 0.7))
		draw_rect(Rect2(0, size.y - 8.0, size.x * clampf(progress, 0.0, 1.0), 8.0), UiTheme.ACCENT)
	draw_rect(area.grow(-1.0), UiTheme.ACCENT if held or button_pressed else Color(1, 1, 1, 0.22), false,
			4.0 if held or button_pressed else 2.0)
