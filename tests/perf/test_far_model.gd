extends TestCase


func test_rival_swaps_to_the_light_model_with_the_same_paint() -> void:
	var car: Dictionary = GameData.get_car("axon")
	var vehicle: Vehicle = Parts.vehicle() as Vehicle
	vehicle.setup(car, Color.BLUE)
	add_node(vehicle)
	# The full model stands in for the light one, which is all the swap needs.
	var far: Node3D = FarModel.attach(vehicle, car, str(car["model"]))
	assert_true(far != null)
	var body := far.find_child("Body", true, false) as MeshInstance3D
	assert_eq(body.visibility_range_begin, FarModel.DISTANCE)
	assert_eq(body.layers, VehicleVisuals.CAR_LAYER)
	var painted: int = 0
	for surface in body.mesh.get_surface_count():
		if body.get_surface_override_material(surface) == vehicle.get_visuals().paint:
			painted += 1
	assert_true(painted > 0)


func test_without_a_light_model_nothing_changes() -> void:
	var car: Dictionary = GameData.get_car("axon")
	var vehicle: Vehicle = Parts.vehicle() as Vehicle
	vehicle.setup(car, Color.BLUE)
	add_node(vehicle)
	assert_true(FarModel.attach(vehicle, car, "res://no_such_far.glb") == null)
