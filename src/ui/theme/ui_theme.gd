class_name UiTheme
extends RefCounted
## The one design system: fonts, colours, 8 px grid. No default Godot look.

const ACCENT := Color("#ff6314")
const ACCENT_DARK := Color("#c44508")
const INK := Color("#f5f7fa")
const MUTED := Color("#b4bdcd")
const PANEL := Color(0.035, 0.047, 0.071, 0.84)
const PANEL_SOLID := Color("#0d111a")
const LINE := Color(1, 1, 1, 0.16)
const GOOD := Color("#4be08a")
const GOLD := Color("#ffc53d")
const SILVER := Color("#cfd8e6")
const BRONZE := Color("#d98c4f")

const FONT_TITLE: Font = preload("res://src/ui/fonts/BarlowCondensed-BoldItalic.ttf")
const FONT_HEAD: Font = preload("res://src/ui/fonts/BarlowCondensed-Bold.ttf")
const FONT_TEXT: Font = preload("res://src/ui/fonts/Barlow-Medium.ttf")
const FONT_STRONG: Font = preload("res://src/ui/fonts/Barlow-SemiBold.ttf")

static var _theme: Theme


static func get_theme() -> Theme:
	if _theme == null:
		_theme = _build()
	return _theme


## Digits of equal width, so that running numbers do not jitter.
static func tabular(font: Font) -> Font:
	var variation := FontVariation.new()
	variation.base_font = font
	variation.opentype_features = {"tnum": 1}
	return variation


static func box(color: Color, border: Color = Color.TRANSPARENT, skew: float = 0.0,
		radius: int = 4, margin: float = 16.0) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = color
	style.border_color = border
	style.set_border_width_all(2 if border.a > 0.0 else 0)
	style.set_corner_radius_all(radius)
	style.skew = Vector2(skew, 0.0)
	style.content_margin_left = margin + 8.0
	style.content_margin_right = margin + 8.0
	style.content_margin_top = margin * 0.5
	style.content_margin_bottom = margin * 0.5
	style.anti_aliasing = true
	return style


static func _button(theme: Theme, type: String, normal: StyleBox, hover: StyleBox,
		pressed: StyleBox, disabled: StyleBox, size: int) -> void:
	if type != "Button":
		theme.set_type_variation(type, "Button")
	for entry: Array in [["normal", normal], ["hover", hover], ["pressed", pressed],
			["hover_pressed", pressed], ["disabled", disabled], ["focus", StyleBoxEmpty.new()]]:
		theme.set_stylebox(entry[0], type, entry[1])
	for state: String in ["font_color", "font_hover_color", "font_focus_color"]:
		theme.set_color(state, type, INK)
	theme.set_color("font_pressed_color", type, Color.WHITE)
	theme.set_color("font_hover_pressed_color", type, Color.WHITE)
	theme.set_color("font_disabled_color", type, Color(MUTED, 0.6))
	theme.set_font("font", type, FONT_HEAD)
	theme.set_font_size("font_size", type, size)


static func _label(theme: Theme, type: String, font: Font, size: int, color: Color) -> void:
	theme.set_type_variation(type, "Label")
	theme.set_font("font", type, font)
	theme.set_font_size("font_size", type, size)
	theme.set_color("font_color", type, color)
	theme.set_color("font_shadow_color", type, Color(0, 0, 0, 0.55))
	theme.set_constant("shadow_offset_y", type, 2)


static func _build() -> Theme:
	var theme := Theme.new()
	theme.default_font = FONT_TEXT
	theme.default_font_size = 26
	theme.set_color("font_color", "Label", INK)

	_button(theme, "Button", box(PANEL, LINE, 0.18), box(Color(0.09, 0.11, 0.16, 0.92), Color(1, 1, 1, 0.4), 0.18),
			box(ACCENT_DARK, ACCENT, 0.18), box(Color(0.05, 0.06, 0.08, 0.6), Color(1, 1, 1, 0.06), 0.18), 32)
	_button(theme, "Primary", box(ACCENT, Color.TRANSPARENT, 0.22), box(ACCENT.lightened(0.08), Color.TRANSPARENT, 0.22),
			box(ACCENT_DARK, Color.WHITE, 0.22), box(Color(0.3, 0.2, 0.16, 0.75), Color.TRANSPARENT, 0.22), 52)
	theme.set_font("font", "Primary", FONT_TITLE)
	# Chip: a toggle whose chosen state is filled and framed (not colour alone).
	var chosen: StyleBoxFlat = box(Color(0.77, 0.27, 0.03, 0.95), Color.WHITE, 0.12)
	_button(theme, "Chip", box(PANEL, LINE, 0.12), box(Color(0.09, 0.11, 0.16, 0.92), Color(1, 1, 1, 0.4), 0.12),
			chosen, box(Color(0.05, 0.06, 0.08, 0.6), Color(1, 1, 1, 0.06), 0.12), 28)
	_button(theme, "Card", box(PANEL, LINE, 0.0, 8), box(Color(0.09, 0.11, 0.16, 0.92), Color(1, 1, 1, 0.4), 0.0, 8),
			box(Color(0.2, 0.09, 0.03, 0.95), ACCENT, 0.0, 8, 4.0), box(Color(0.05, 0.06, 0.08, 0.7), Color(1, 1, 1, 0.06), 0.0, 8), 28)

	_label(theme, "Title", FONT_TITLE, 56, INK)
	_label(theme, "Logo", FONT_TITLE, 148, INK)
	_label(theme, "Heading", FONT_HEAD, 36, INK)
	_label(theme, "Number", tabular(FONT_TITLE), 48, INK)
	_label(theme, "Money", tabular(FONT_HEAD), 36, GOLD)
	_label(theme, "Muted", FONT_TEXT, 24, MUTED)
	_label(theme, "Accent", FONT_HEAD, 28, ACCENT.lightened(0.2))

	theme.set_stylebox("panel", "PanelContainer", box(PANEL, LINE, 0.0, 8, 16.0))

	var groove: StyleBoxFlat = box(Color(1, 1, 1, 0.16), Color.TRANSPARENT, 0.0, 6, 0.0)
	groove.content_margin_top = 6.0
	groove.content_margin_bottom = 6.0
	theme.set_stylebox("slider", "HSlider", groove)
	theme.set_stylebox("grabber_area", "HSlider", box(ACCENT, Color.TRANSPARENT, 0.0, 6, 0.0))
	theme.set_stylebox("grabber_area_highlight", "HSlider", box(ACCENT, Color.TRANSPARENT, 0.0, 6, 0.0))
	var knob: ImageTexture = _disc(48)
	theme.set_icon("grabber", "HSlider", knob)
	theme.set_icon("grabber_highlight", "HSlider", knob)
	theme.set_icon("grabber_disabled", "HSlider", knob)

	var bar: StyleBoxFlat = box(Color(1, 1, 1, 0.3), Color.TRANSPARENT, 0.0, 4, 0.0)
	bar.content_margin_left = 4.0
	bar.content_margin_right = 4.0
	for name: String in ["scroll", "scroll_focus"]:
		theme.set_stylebox(name, "VScrollBar", box(Color(1, 1, 1, 0.05), Color.TRANSPARENT, 0.0, 4, 0.0))
	for name: String in ["grabber", "grabber_highlight", "grabber_pressed"]:
		theme.set_stylebox(name, "VScrollBar", bar)
	return theme


static var _lock: ImageTexture


## A padlock for locked things, drawn here so that it matches the style.
static func lock_icon() -> ImageTexture:
	if _lock == null:
		var image := Image.create(24, 28, false, Image.FORMAT_RGBA8)
		for y in 28:
			for x in 24:
				var on: bool = y >= 12 and x >= 2 and x < 22
				var from_bow: float = Vector2(x - 11.5, y - 9.0).length()
				if y < 12 and from_bow >= 4.5 and from_bow <= 8.0:
					on = true
				if y >= 17 and y < 23 and x >= 10 and x < 14:
					on = false
				if on:
					image.set_pixel(x, y, INK)
		_lock = ImageTexture.create_from_image(image)
	return _lock


static func _disc(size: int) -> ImageTexture:
	var image := Image.create(size, size, false, Image.FORMAT_RGBA8)
	var half: float = size * 0.5
	for y in size:
		for x in size:
			var d: float = Vector2(x + 0.5 - half, y + 0.5 - half).length()
			var color: Color = INK if d < half - 6.0 else ACCENT
			color.a = clampf(half - d, 0.0, 1.0)
			image.set_pixel(x, y, color)
	return ImageTexture.create_from_image(image)
