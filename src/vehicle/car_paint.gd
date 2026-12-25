class_name CarPaint
extends RefCounted
## The paint material for every surface named "paint" in a car model.

const SHADER := preload("res://src/vehicle/car_paint.gdshader")
## The seven colours offered in the garage.
const COLORS: Dictionary = {
	"Karminrot": "#c8102e",
	"Signalorange": "#e8590c",
	"Sonnengelb": "#f2b705",
	"Smaragdgrün": "#0f6b45",
	"Kobaltblau": "#1446a0",
	"Perlweiß": "#e9e9e4",
	"Obsidianschwarz": "#0c0d10",
}


static func create(color: Color, source: Material = null) -> ShaderMaterial:
	var material := ShaderMaterial.new()
	material.shader = SHADER
	set_color(material, color)
	var standard := source as BaseMaterial3D
	if standard != null and standard.ao_enabled and standard.ao_texture != null:
		var channels: Array[Vector4] = [Vector4(1, 0, 0, 0), Vector4(0, 1, 0, 0),
				Vector4(0, 0, 1, 0), Vector4(0, 0, 0, 1)]
		material.set_shader_parameter("occlusion_map", standard.ao_texture)
		material.set_shader_parameter("occlusion_channel",
				channels[mini(standard.ao_texture_channel, 3)])
		material.set_shader_parameter("occlusion_on_uv2", standard.ao_on_uv2)
	return material


static func set_color(material: ShaderMaterial, color: Color) -> void:
	material.set_shader_parameter("paint_color", color)
	# Very light paints burn out and very dark ones lose their shape if they are
	# as metallic as the mid tones.
	var value: float = color.get_luminance()
	var metallic: float = 0.75
	if value > 0.6:
		metallic = 0.3
	elif value < 0.08:
		metallic = 0.5
	material.set_shader_parameter("metallic", metallic)
