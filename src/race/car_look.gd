class_name CarLook
extends RefCounted
## The looks chosen in the garage, applied to a car model or vehicle: kind of
## paint, rim colour, window tint and underbody light. Works by material names
## (docs/ARCHITEKTUR.md), so it fits every car.

const OPTIONS: Dictionary = {
	"paint": ["metallic", "matt", "pearl", "chrome"],
	"rim": ["standard", "black", "gold", "white"],
	"tint": ["standard", "dark", "black"],
	"glow": ["off", "blue", "pink", "green", "orange"],
}
const TITLES: Dictionary = {"paint": "Lackart", "rim": "Felgen", "tint": "Scheiben", "glow": "Unterboden"}
const NAMES: Dictionary = {
	"metallic": "Metallic", "matt": "Matt", "pearl": "Perlmutt", "chrome": "Chrom",
	"standard": "Serie", "black": "Schwarz", "gold": "Gold", "white": "Weiß", "dark": "Dunkel",
	"off": "Aus", "blue": "Blau", "pink": "Pink", "green": "Grün", "orange": "Orange",
}
const RIM_COLORS: Dictionary = {"black": Color(0.025, 0.025, 0.028), "gold": Color(0.83, 0.62, 0.25),
	"white": Color(0.86, 0.87, 0.88)}
const GLOW_COLORS: Dictionary = {"blue": Color(0.1, 0.45, 1.0), "pink": Color(1.0, 0.12, 0.6),
	"green": Color(0.1, 1.0, 0.4), "orange": Color(1.0, 0.42, 0.05)}
const GLOW_NODE: String = "Underglow"


static func choice(look: Dictionary, key: String) -> String:
	var value: String = str(look.get(key, OPTIONS[key][0]))
	return value if (OPTIONS[key] as Array).has(value) else str(OPTIONS[key][0])


static func apply(root: Node3D, look: Dictionary, color: Color) -> void:
	var paint: String = choice(look, "paint")
	var rim: String = choice(look, "rim")
	var tint: String = choice(look, "tint")
	for node: Node in root.find_children("*", "MeshInstance3D", true, false):
		var instance := node as MeshInstance3D
		for surface in instance.mesh.get_surface_count():
			var source: Material = instance.mesh.surface_get_material(surface)
			if source == null:
				continue
			var name: String = source.resource_name
			if name == "paint" and paint != "metallic":
				instance.set_surface_override_material(surface, _paint(paint, color))
			elif (name == "rim" or name.begins_with("rim_")) and name != "rim_caliper" and rim != "standard":
				var copy := source.duplicate() as BaseMaterial3D
				if copy != null:
					copy.albedo_texture = null
					copy.albedo_color = RIM_COLORS[rim]
					instance.set_surface_override_material(surface, copy)
			elif name == "glass" and tint != "standard":
				var glass := source.duplicate() as BaseMaterial3D
				if glass != null:
					glass.albedo_color = Color(0.015, 0.018, 0.022, 0.8 if tint == "dark" else 0.96)
					instance.set_surface_override_material(surface, glass)
	_underglow(root, choice(look, "glow"))


static func _paint(kind: String, color: Color) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.resource_name = "paint"
	material.albedo_color = color
	match kind:
		"matt":
			material.metallic = 0.25
			material.roughness = 0.62
		"pearl":
			material.albedo_color = color.lerp(Color.WHITE, 0.18)
			material.metallic = 0.45
			material.roughness = 0.2
			material.clearcoat_enabled = true
			material.clearcoat_roughness = 0.03
			material.rim_enabled = true
			material.rim = 0.6
			material.rim_tint = 0.3
		"chrome":
			material.albedo_color = color.lerp(Color(0.92, 0.93, 0.95), 0.55)
			material.metallic = 1.0
			material.roughness = 0.06
	return material


static func _underglow(root: Node3D, kind: String) -> void:
	var old: Node = root.get_node_or_null(GLOW_NODE)
	if old != null:
		root.remove_child(old)
		old.queue_free()
	if kind == "off":
		return
	var holder := Node3D.new()
	holder.name = GLOW_NODE
	for z: float in [-1.1, 1.1]:
		var light := OmniLight3D.new()
		light.light_color = GLOW_COLORS[kind]
		light.light_energy = 2.2
		light.omni_range = 2.4
		light.omni_attenuation = 1.6
		light.position = Vector3(0.0, 0.22, z)
		holder.add_child(light)
	root.add_child(holder)
