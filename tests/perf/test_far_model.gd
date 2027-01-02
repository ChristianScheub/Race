extends TestCase


func test_rival_swaps_to_the_light_models_with_the_same_paint() -> void:
	var car: Dictionary = GameData.get_car("axon")
	var vehicle: Vehicle = Parts.vehicle() as Vehicle
	vehicle.setup(car, Color.BLUE)
	add_node(vehicle)
	var shell: Node3D = FarModel.attach(vehicle, car, "", 2)
	assert_true(shell != null)
	var body := shell.find_child("Body", true, false) as MeshInstance3D
	assert_eq(body.visibility_range_begin, FarModel.SHELL_DISTANCE[2])
	assert_eq(body.layers, VehicleVisuals.CAR_LAYER)
	var painted: int = 0
	for surface in body.mesh.get_surface_count():
		if body.get_surface_override_material(surface) == vehicle.get_visuals().paint:
			painted += 1
	assert_true(painted > 0)


## The stages of every car stay within their budgets and keep the slots the game paints and lights.
func test_every_car_has_its_stages() -> void:
	for car: Dictionary in Catalog.cars():
		for stage: Array in [["mid", 15000], ["shell", 5000]]:
			var path: String = FarModel.path_for(car, stage[0])
			assert_true(ResourceLoader.exists(path), path)
			var scene: Node = (load(path) as PackedScene).instantiate()
			var total: int = 0
			var slots: Dictionary = {}
			for node: Node in scene.find_children("*", "MeshInstance3D", true, false):
				var mesh: Mesh = (node as MeshInstance3D).mesh
				for surface in mesh.get_surface_count():
					total += (mesh.surface_get_arrays(surface)[Mesh.ARRAY_INDEX] as PackedInt32Array).size() / 3
					slots[mesh.surface_get_material(surface).resource_name] = true
			scene.free()
			assert_true(total <= int(stage[1]), "%s: %d triangles" % [path, total])
			for slot: String in ["paint", "light_front", "light_rear"]:
				assert_true(slots.has(slot), "%s: %s" % [path, slot])


func test_without_a_light_model_nothing_changes() -> void:
	var car: Dictionary = GameData.get_car("axon")
	var vehicle: Vehicle = Parts.vehicle() as Vehicle
	vehicle.setup(car, Color.BLUE)
	add_node(vehicle)
	assert_true(FarModel.attach(vehicle, car, "res://no_such_far.glb") == null)
