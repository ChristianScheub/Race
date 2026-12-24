class_name Models
extends RefCounted
## Loads car and track models. Always use this instead of load() for .glb files:
## with the Vulkan renderer, load() of a model with several textures can
## deadlock while Godot loads the textures in parallel. Loading them one after
## the other first avoids it.


static func load_scene(path: String) -> PackedScene:
	var held: Dictionary = {}
	_load_dependencies(path, held)
	return load(path) as PackedScene


static func _load_dependencies(path: String, seen: Dictionary) -> void:
	for dependency: String in ResourceLoader.get_dependencies(path):
		# Entries look like "uid://...::Type::res://file" or just a path.
		var file: String = dependency.get_slice("::", dependency.get_slice_count("::") - 1)
		if seen.has(file) or not ResourceLoader.exists(file):
			continue
		seen[file] = true
		_load_dependencies(file, seen)
		# Held in `seen` so that they stay cached until the model is loaded.
		seen[file] = load(file)
